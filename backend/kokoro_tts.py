from kokoro import KPipeline
import soundfile as sf
import torch
import pygame
import numpy as np
import io
import tempfile
import os
import threading
import logging
from typing import Optional, Generator, Tuple
import asyncio

logger = logging.getLogger(__name__)

class KokoroTTS:
    def __init__(self, lang_code='a', voice='af_heart', sample_rate=24000):
        """Initialize Kokoro TTS system"""
        self.lang_code = lang_code
        self.voice = voice
        self.sample_rate = sample_rate
        self.is_enabled = True
        self.is_speaking = False
        self.current_thread = None
        
        try:
            # Initialize pygame mixer
            pygame.mixer.init(
                frequency=self.sample_rate, 
                size=-16, 
                channels=1, 
                buffer=1024
            )
            
            # Initialize Kokoro pipeline
            self.pipeline = KPipeline(lang_code=self.lang_code)
            logger.info(f"✅ Kokoro TTS initialized successfully with voice: {self.voice}")
            
        except Exception as e:
            logger.error(f"❌ Error initializing Kokoro TTS: {e}")
            self.pipeline = None
            raise e
    
    def set_enabled(self, enabled: bool):
        """Enable or disable TTS"""
        self.is_enabled = enabled
        if not enabled and self.is_speaking:
            self.stop_speaking()
        logger.info(f"TTS {'enabled' if enabled else 'disabled'}")
    
    def is_tts_enabled(self) -> bool:
        """Check if TTS is enabled"""
        return self.is_enabled and self.pipeline is not None
    
    def stop_speaking(self):
        """Stop current speech"""
        try:
            pygame.mixer.stop()
            self.is_speaking = False
            logger.info("🛑 Speech stopped")
        except Exception as e:
            logger.error(f"Error stopping speech: {e}")
    
    def speak_text(self, text: str) -> bool:
        """Convert text to speech using Kokoro TTS"""
        if not self.is_tts_enabled():
            logger.warning("TTS is disabled or not available")
            return False
        
        if not text or not text.strip():
            logger.warning("Empty text provided for TTS")
            return False
        
        # Stop any current speech
        if self.is_speaking:
            self.stop_speaking()
        
        # Start speech in a separate thread
        self.current_thread = threading.Thread(
            target=self._speak_text_thread, 
            args=(text.strip(),)
        )
        self.current_thread.daemon = True
        self.current_thread.start()
        
        return True
    
    def _speak_text_thread(self, text: str):
        """Thread function to handle TTS playback"""
        try:
            self.is_speaking = True
            logger.info(f"🔊 Speaking: {text[:50]}...")
            
            # Generate audio using Kokoro pipeline
            generator = self.pipeline(text, voice=self.voice)
            
            segment_count = 0
            for i, (gs, ps, audio) in enumerate(generator):
                if not self.is_speaking:  # Check if stopped
                    break
                
                segment_count += 1
                logger.debug(f"Playing audio segment {i}: {gs}, {ps}")
                
                # Convert audio tensor to numpy array
                audio_np = audio.detach().cpu().numpy()
                audio_int16 = (audio_np * 32767).astype(np.int16)
                
                # Create temporary file for audio
                temp_file = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
                temp_file.close()
                
                try:
                    # Write audio to temporary file
                    sf.write(temp_file.name, audio_int16, self.sample_rate)
                    
                    # Load and play audio
                    sound = pygame.mixer.Sound(temp_file.name)
                    channel = sound.play()
                    
                    # Wait for audio to finish playing
                    while channel.get_busy() and self.is_speaking:
                        pygame.time.wait(50)  # Shorter wait for better responsiveness
                    
                except Exception as e:
                    logger.error(f"Error playing audio segment {i}: {e}")
                
                finally:
                    # Clean up temporary file
                    try:
                        os.unlink(temp_file.name)
                    except (PermissionError, FileNotFoundError) as e:
                        logger.warning(f"Could not delete temporary file {temp_file.name}: {e}")
            
            logger.info(f"✅ Finished speaking text ({segment_count} segments)")
            
        except Exception as e:
            logger.error(f"Error in TTS thread: {e}")
        
        finally:
            self.is_speaking = False
    
    def get_available_voices(self) -> list:
        """Get list of available voices"""
        # This would depend on Kokoro's voice options
        # For now, return some common ones
        return [
            'af_heart', 'af_bella', 'af_sarah', 'af_sky',
            'am_adam', 'am_davis', 'am_kevin', 'am_michael'
        ]
    
    def set_voice(self, voice: str):
        """Set the voice for TTS"""
        if voice in self.get_available_voices():
            self.voice = voice
            logger.info(f"Voice changed to: {voice}")
            return True
        else:
            logger.warning(f"Voice {voice} not available")
            return False
    
    def get_status(self) -> dict:
        """Get TTS status information"""
        return {
            "enabled": self.is_enabled,
            "available": self.pipeline is not None,
            "speaking": self.is_speaking,
            "voice": self.voice,
            "lang_code": self.lang_code,
            "sample_rate": self.sample_rate
        }
    
    def cleanup(self):
        """Cleanup resources"""
        try:
            self.stop_speaking()
            if self.current_thread and self.current_thread.is_alive():
                self.current_thread.join(timeout=2)
            pygame.mixer.quit()
            logger.info("🧹 Kokoro TTS cleanup completed")
        except Exception as e:
            logger.error(f"Error during TTS cleanup: {e}")

# Global TTS instance
kokoro_tts = None

def get_kokoro_tts():
    """Get or create Kokoro TTS instance"""
    global kokoro_tts
    if kokoro_tts is None:
        try:
            kokoro_tts = KokoroTTS(
                lang_code='a',  # English
                voice='af_heart',  # Default female voice
                sample_rate=24000
            )
        except Exception as e:
            logger.error(f"Failed to initialize Kokoro TTS: {e}")
            kokoro_tts = None
    return kokoro_tts

def cleanup_kokoro_tts():
    """Cleanup global TTS instance"""
    global kokoro_tts
    if kokoro_tts:
        kokoro_tts.cleanup()
        kokoro_tts = None
