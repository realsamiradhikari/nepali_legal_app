import pyaudio
import wave
import threading
import queue
import time
import tempfile
import os
import asyncio
import logging
from faster_whisper import WhisperModel
import pyttsx3
from typing import Optional, Callable

logger = logging.getLogger(__name__)

class VoiceAssistant:
    def __init__(self, model_size="large-v3", device="cpu", compute_type="int8"):
        # Audio settings for recording
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        self.RECORD_SECONDS = 1  # Process every 1 second for better responsiveness
        
        # Initialize Whisper model with fallback
        logger.info(f"Loading Whisper model: {model_size} on {device}")
        try:
            self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
            logger.info(f"✅ Whisper model loaded successfully on {device}")
        except Exception as e:
            logger.error(f"❌ Error loading model on {device}: {e}")
            if device == "cuda":
                logger.info("🔄 Falling back to CPU...")
                self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
                logger.info("✅ Whisper model loaded successfully on CPU")
            else:
                raise e
        
        # Initialize TTS engine
        try:
            self.tts_engine = pyttsx3.init()
            # Configure TTS settings
            voices = self.tts_engine.getProperty('voices')
            if voices:
                # Try to find a female voice or use the first available
                for voice in voices:
                    if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                        self.tts_engine.setProperty('voice', voice.id)
                        break
            
            self.tts_engine.setProperty('rate', 180)  # Speaking rate
            self.tts_engine.setProperty('volume', 0.9)  # Volume level
            logger.info("✅ TTS engine initialized successfully")
        except Exception as e:
            logger.error(f"❌ Error initializing TTS engine: {e}")
            self.tts_engine = None
        
        # Audio recording setup
        try:
            self.audio = pyaudio.PyAudio()
            logger.info("✅ PyAudio initialized successfully")
        except Exception as e:
            logger.error(f"❌ Error initializing PyAudio: {e}")
            self.audio = None
        
        self.audio_queue = queue.Queue()
        self.is_recording = False
        self.recording_thread = None
        self.accumulated_audio = []  # Store all audio for final transcription
        self.last_transcription = ""  # Cache of last full transcription
        
    def speak_text(self, text: str) -> bool:
        """Convert text to speech"""
        try:
            if not self.tts_engine:
                logger.warning("TTS engine not available")
                return False
            
            if not text.strip():
                return False
                
            logger.info(f"Speaking: {text[:50]}...")
            
            # Run TTS in a separate thread to avoid blocking
            def speak():
                try:
                    self.tts_engine.say(text)
                    self.tts_engine.runAndWait()
                except Exception as e:
                    logger.error(f"TTS error: {e}")
            
            tts_thread = threading.Thread(target=speak)
            tts_thread.daemon = True
            tts_thread.start()
            
            return True
            
        except Exception as e:
            logger.error(f"Error in speak_text: {e}")
            return False
    
    def audio_callback(self):
        """Continuously record audio and put it in queue"""
        try:
            stream = self.audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK
            )
            
            logger.info("🎤 Voice recording started...")
            
            while self.is_recording:
                frames = []
                for _ in range(int(self.RATE / self.CHUNK * self.RECORD_SECONDS)):
                    if not self.is_recording:
                        break
                    try:
                        data = stream.read(self.CHUNK, exception_on_overflow=False)
                        frames.append(data)
                    except Exception as e:
                        logger.error(f"Audio read error: {e}")
                        break
                
                if frames and self.is_recording:
                    # Store for final transcription
                    self.accumulated_audio.extend(frames)
                    # Also queue for potential real-time processing
                    self.audio_queue.put(frames)
            
            stream.stop_stream()
            stream.close()
            logger.info("🛑 Voice recording stopped")
            
        except Exception as e:
            logger.error(f"Audio callback error: {e}")
    
    def start_recording(self) -> bool:
        """Start recording audio (manual control like ChatGPT)"""
        try:
            if not self.audio:
                raise Exception("Audio system not initialized")
                
            if self.is_recording:
                logger.warning("Recording already in progress")
                return False
            
            # Clear previous audio
            self.accumulated_audio = []
            while not self.audio_queue.empty():
                try:
                    self.audio_queue.get_nowait()
                except queue.Empty:
                    break
            
            self.is_recording = True
            
            # Start audio recording thread
            self.recording_thread = threading.Thread(target=self.audio_callback)
            self.recording_thread.daemon = True
            self.recording_thread.start()
            
            logger.info("🚀 Voice recording started!")
            return True
            
        except Exception as e:
            logger.error(f"Error starting recording: {e}")
            self.is_recording = False
            return False
    
    def stop_recording_and_transcribe(self) -> str:
        """Stop recording and transcribe all accumulated audio"""
        try:
            if not self.is_recording:
                logger.warning("No recording in progress")
                return ""
            
            logger.info("🛑 Stopping voice recording...")
            self.is_recording = False
            
            # Wait for recording thread to finish
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2)
            
            # Transcribe all accumulated audio
            if self.accumulated_audio:
                logger.info("📝 Transcribing recorded audio...")
                transcribed_text = self.transcribe_audio_frames(self.accumulated_audio)
                logger.info(f"✅ Transcription complete: {transcribed_text[:50]}...")
                self.last_transcription = transcribed_text
                return transcribed_text
            else:
                logger.warning("No audio data recorded")
                return ""
                
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            return ""
        finally:
            self.cleanup_recording()
    
    def cleanup_recording(self):
        """Clean up recording resources"""
        self.is_recording = False
        self.accumulated_audio = []
        
        # Clear the queue
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
    
    def transcribe_audio_frames(self, frames) -> str:
        """Transcribe a list of audio frames"""
        try:
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                wf = wave.open(temp_file.name, 'wb')
                wf.setnchannels(self.CHANNELS)
                wf.setsampwidth(self.audio.get_sample_size(self.FORMAT))
                wf.setframerate(self.RATE)
                wf.writeframes(b''.join(frames))
                wf.close()
                
                try:
                    # Transcribe the audio chunk - Force English language
                    segments, info = self.model.transcribe(
                        temp_file.name, 
                        beam_size=5,
                        language="en",  # Force English language
                        word_timestamps=False,  # Disable for speed
                        vad_filter=True,  # Enable Voice Activity Detection
                        vad_parameters=dict(min_silence_duration_ms=500)
                    )
                    
                    # Extract text from segments
                    transcribed_text = ""
                    for segment in segments:
                        text = segment.text.strip()
                        if text:
                            transcribed_text += text + " "
                    
                    return transcribed_text.strip()
                    
                except Exception as e:
                    logger.error(f"Transcription error: {e}")
                    return ""
                finally:
                    # Clean up temporary file
                    try:
                        os.unlink(temp_file.name)
                    except:
                        pass
                        
        except Exception as e:
            logger.error(f"Error in transcribe_audio_frames: {e}")
            return ""
    
    def stop_voice_recording(self):
        """Stop voice recording"""
        if self.is_recording:
            logger.info("🛑 Stopping voice recording...")
            self.is_recording = False
            
            # Wait for recording thread to finish
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2)
    
    def is_voice_recording_active(self) -> bool:
        """Check if voice recording is currently active"""
        return self.is_recording

    def get_last_transcription(self) -> str:
        return self.last_transcription or ""
    
    def cleanup(self):
        """Cleanup resources"""
        self.stop_voice_recording()
        if self.audio:
            self.audio.terminate()
        if self.tts_engine:
            try:
                self.tts_engine.stop()
            except:
                pass

# Global voice assistant instance
voice_assistant = None

def get_voice_assistant():
    """Get or create voice assistant instance"""
    global voice_assistant
    if voice_assistant is None:
        try:
            voice_assistant = VoiceAssistant(
                model_size="base",  # Using base model for faster processing
                device="cpu",       # Using CPU for compatibility
                compute_type="int8" # Optimized for CPU
            )
        except Exception as e:
            logger.error(f"Failed to initialize voice assistant: {e}")
            voice_assistant = None
    return voice_assistant
