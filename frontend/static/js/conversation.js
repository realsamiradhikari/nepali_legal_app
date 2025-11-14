// Conversation Mode JavaScript
class ConversationMode {
    constructor() {
        this.isActive = false;
        this.isListening = false;
        this.isProcessing = false;
        this.isSpeaking = false;
        this.autoMode = false;
        this.ttsEnabled = true;
        
        // DOM elements
        this.statusIndicator = document.getElementById('statusIndicator');
        this.voiceStatus = document.getElementById('voiceStatus');
        this.voiceVisualizer = document.getElementById('voiceVisualizer');
        this.chatMessages = document.getElementById('chatMessages');
        this.promptTextarea = document.getElementById('promptTextarea');
        this.micButton = document.getElementById('micButton');
        this.stopTtsButton = document.getElementById('stopTtsButton');
        this.ttsToggle = document.getElementById('ttsToggle');
        this.sendButton = document.getElementById('sendButton');
        this.messageOverlay = document.getElementById('messageOverlay');
        
        this.initializeEventListeners();
        this.checkVoiceStatus();
    }
    
    initializeEventListeners() {
        // Microphone button
        if (this.micButton) {
            this.micButton.addEventListener('click', () => this.toggleConversation());
        }
        
        // TTS toggle
        if (this.ttsToggle) {
            this.ttsToggle.addEventListener('click', () => this.toggleTTS());
        }
        
        // Stop TTS button
        if (this.stopTtsButton) {
            this.stopTtsButton.addEventListener('click', () => this.stopCurrentTTS());
        }
        
        // Send button
        if (this.sendButton) {
            this.sendButton.addEventListener('click', () => this.sendTextMessage());
        }
        
        // Textarea
        if (this.promptTextarea) {
            this.promptTextarea.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendTextMessage();
                }
            });
            
            this.promptTextarea.addEventListener('input', () => {
                this.updateSendButton();
            });
        }
        
        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.code === 'Space' && !this.isProcessing && e.target !== this.promptTextarea) {
                e.preventDefault();
                this.toggleConversation();
            } else if (e.key === 'Escape') {
                this.stopConversation();
            } else if (e.key === 's' && e.ctrlKey) {
                e.preventDefault();
                this.stopCurrentTTS();
            }
        });
    }
    
    async sendTextMessage() {
        const text = this.promptTextarea.value.trim();
        if (!text) return;
        
        try {
            this.addMessage(text, 'user');
            this.promptTextarea.value = '';
            this.updateSendButton();
            
            this.setStatus('processing', 'fas fa-brain', 'Processing...', 'AI is thinking about your question');
            
            const response = await fetch('/api/conversation/ask', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.addMessage(data.response, 'assistant');
                
                // Auto-speak if TTS is enabled
                if (this.ttsEnabled) {
                    await this.speakResponse(data.response);
                }
            } else {
                throw new Error(data.message || 'Failed to get response');
            }
            
        } catch (error) {
            console.error('Error sending message:', error);
            this.showMessage('Failed to send message: ' + error.message, 'error');
        } finally {
            this.resetToIdle();
        }
    }
    
    updateSendButton() {
        if (this.sendButton && this.promptTextarea) {
            this.sendButton.disabled = !this.promptTextarea.value.trim();
        }
    }
    
    addMessage(text, sender) {
        if (!this.chatMessages) return;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = `message-bubble ${sender}`;
        
        const messageText = document.createElement('div');
        messageText.className = 'message-text';
        messageText.textContent = text;
        
        messageDiv.appendChild(messageText);
        this.chatMessages.appendChild(messageDiv);
        
        // Scroll to bottom
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    async speakResponse(text) {
        if (!this.ttsEnabled) return;
        
        try {
            this.isSpeaking = true;
            this.setStatus('speaking', 'fas fa-volume-up', 'Speaking...', 'Playing AI response aloud');
            this.showStopTtsButton();
            
            const response = await fetch('/api/voice/tts/speak', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text })
            });
            
            const data = await response.json();
            
            if (!data.success) {
                throw new Error(data.message || 'Failed to speak response');
            }
            
            // Monitor TTS status
            await this.monitorTTSStatus();
            
        } catch (error) {
            console.error('Error speaking response:', error);
            this.showMessage('Failed to speak response: ' + error.message, 'error');
        } finally {
            this.isSpeaking = false;
            this.hideStopTtsButton();
        }
    }
    
    async checkVoiceStatus() {
        try {
            const response = await fetch('/api/voice/status');
            const status = await response.json();
            
            if (!status.stt_available) {
                this.showMessage('Speech-to-text not available. Please check your microphone.', 'error');
                this.setStatus('error', 'fas fa-exclamation-triangle', 'Voice Not Available', 'Microphone or speech recognition not working');
            } else if (!status.tts_available) {
                this.showMessage('Text-to-speech not available. Responses will be text-only.', 'warning');
            }
            
        } catch (error) {
            console.error('Error checking voice status:', error);
            this.showMessage('Error checking voice capabilities', 'error');
        }
    }
    
    async toggleTTS() {
        try {
            const response = await fetch('/api/voice/tts/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.ttsToggle.innerHTML = data.enabled ? 
                    '<i class="fas fa-volume-up"></i>' : 
                    '<i class="fas fa-volume-mute"></i>';
                this.showMessage(data.message, 'success');
            }
            
        } catch (error) {
            console.error('Error toggling TTS:', error);
            this.showMessage('Error toggling text-to-speech', 'error');
        }
    }
    
    async toggleConversation() {
        if (this.isProcessing) return;
        
        if (!this.isActive) {
            await this.startManualRecording();
        } else if (this.isListening) {
            await this.processVoice();
        } else {
            this.stopConversation();
        }
    }
    
    async startManualRecording() {
        try {
            this.isActive = true;
            this.updateButtonState('listening');
            
            await this.startListening();
            
        } catch (error) {
            console.error('Error starting recording:', error);
            this.showMessage('Failed to start recording: ' + error.message, 'error');
            this.resetToIdle();
        }
    }
    
    async startListening() {
        try {
            this.isListening = true;
            this.setStatus('listening', 'fas fa-microphone', 'Recording...', 'Speak your legal question clearly in English');
            this.showVoiceVisualizer(true);
            this.updateButtonState('listening');
            
            const response = await fetch('/api/conversation/voice', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            
            const data = await response.json();
            
            if (!data.success) {
                throw new Error(data.message || 'Failed to start recording');
            }
            
            this.showMessage('🎤 Recording... Speak now in English!', 'info');
            
            // Manual stop after 10 seconds maximum
            this.listenTimer = setTimeout(() => {
                if (this.isListening) {
                    this.processVoice();
                }
            }, 10000);
            
        } catch (error) {
            console.error('Error starting listening:', error);
            this.showMessage('Failed to start listening: ' + error.message, 'error');
            this.resetToIdle();
        }
    }
    
    async processVoice() {
        try {
            if (this.listenTimer) {
                clearTimeout(this.listenTimer);
                this.listenTimer = null;
            }
            
            this.isListening = false;
            this.isProcessing = true;
            this.setStatus('processing', 'fas fa-cog', 'Processing...', 'Converting speech and generating response');
            this.showVoiceVisualizer(false);
            this.updateButtonState('processing');
            
            this.showMessage('🔄 Processing your voice...', 'info');
            
            const response = await fetch('/api/conversation/process', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            
            const data = await response.json();
            
            if (!data.success) {
                if (data.message && (data.message.includes('No recording') || data.message.includes('No speech'))) {
                    this.showMessage('No speech detected. Try again.', 'warning');
                    if (this.autoMode) {
                        setTimeout(() => this.startListening(), 2000);
                    } else {
                        this.resetToIdle();
                    }
                    return;
                }
                throw new Error(data.message || 'Failed to process voice');
            }
            
            // Show user message
            if (data.user_text && data.user_text.trim()) {
                this.addMessage(data.user_text, 'user');
                this.showMessage('✅ Voice understood: "' + data.user_text.substring(0, 40) + '..."', 'success');
            }
            
            // Show AI response
            if (data.ai_response) {
                this.addMessage(data.ai_response, 'assistant');
                
                // Check if TTS is speaking
                if (data.tts_speaking) {
                    this.isSpeaking = true;
                    this.setStatus('speaking', 'fas fa-volume-up', 'Speaking...', 'Playing AI response aloud');
                    this.updateButtonState('speaking');
                    this.showStopTtsButton();
                    
                    // Monitor TTS status
                    this.monitorTTSStatus();
                } else {
                    this.onResponseComplete();
                }
            } else {
                this.onResponseComplete();
            }
            
        } catch (error) {
            console.error('Error processing voice:', error);
            this.showMessage('Failed to process voice: ' + error.message, 'error');
            this.resetToIdle();
        }
    }
    
    async monitorTTSStatus() {
        const checkStatus = async () => {
            try {
                const response = await fetch('/api/voice/status');
                const status = await response.json();
                
                if (!status.tts_speaking) {
                    this.isSpeaking = false;
                    this.hideStopTtsButton();
                    this.onResponseComplete();
                } else {
                    setTimeout(checkStatus, 500);
                }
                
            } catch (error) {
                console.error('Error monitoring TTS:', error);
                this.isSpeaking = false;
                this.onResponseComplete();
            }
        };
        
        setTimeout(checkStatus, 1000);
    }
    
    onResponseComplete() {
        this.isProcessing = false;
        this.hideStopTtsButton();
        this.setStatus('idle', 'fas fa-microphone', 'Ready to Listen', 'Press the microphone button to record another question');
        this.updateButtonState('idle');
        this.showMessage('✅ Response complete. Press microphone to ask another question.', 'success');
    }
    
    stopConversation() {
        this.isActive = false;
        this.autoMode = false;
        this.isListening = false;
        this.isProcessing = false;
        this.isSpeaking = false;
        
        if (this.listenTimer) {
            clearTimeout(this.listenTimer);
            this.listenTimer = null;
        }
        
        // Stop backend conversation
        fetch('/api/conversation/stop', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        }).catch(error => console.error('Error stopping conversation:', error));
        
        this.resetToIdle();
        this.showMessage('🔇 Conversation stopped', 'info');
    }
    
    resetToIdle() {
        this.isActive = false;
        this.isListening = false;
        this.isProcessing = false;
        this.isSpeaking = false;
        this.hideStopTtsButton();
        
        this.setStatus('idle', 'fas fa-microphone', 'Ready to start', 'Click the microphone to begin conversation');
        this.showVoiceVisualizer(false);
        this.updateButtonState('idle');
    }
    
    setStatus(state, icon, text, description) {
        if (this.statusIndicator) {
            this.statusIndicator.className = `status-indicator ${state}`;
            this.statusIndicator.innerHTML = `<i class="${icon}"></i> ${text}`;
        }
        
        if (this.voiceStatus) {
            this.voiceStatus.className = state === 'idle' ? 'voice-status' : 'voice-status active';
        }
    }
    
    updateButtonState(state) {
        if (this.micButton) {
            this.micButton.className = `voice-btn mic-btn ${state}`;
            
            switch (state) {
                case 'listening':
                    this.micButton.classList.add('recording');
                    break;
                case 'processing':
                    this.micButton.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
                    break;
                default:
                    this.micButton.classList.remove('recording');
                    this.micButton.innerHTML = '<i class="fas fa-microphone"></i>';
            }
        }
    }
    
    showVoiceVisualizer(show) {
        if (show) {
            this.voiceVisualizer.classList.add('active');
        } else {
            this.voiceVisualizer.classList.remove('active');
        }
    }
    
    showMessage(text, type = 'info') {
        this.messageOverlay.textContent = text;
        this.messageOverlay.className = `message-overlay ${type} show`;
        
        setTimeout(() => {
            this.messageOverlay.classList.remove('show');
        }, 4000);
    }
    
    showStopTtsButton() {
        if (this.stopTtsButton) {
            this.stopTtsButton.style.display = 'flex';
        }
    }
    
    hideStopTtsButton() {
        if (this.stopTtsButton) {
            this.stopTtsButton.style.display = 'none';
        }
    }
    
    async stopCurrentTTS() {
        try {
            const response = await fetch('/api/voice/tts/stop', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.isSpeaking = false;
                this.hideStopTtsButton();
                this.showMessage('🔇 Speech stopped', 'info');
                this.setStatus('idle', 'fas fa-microphone', 'Ready to Listen', 'Press the microphone button to record another question');
                this.updateButtonState('idle');
            }
            
        } catch (error) {
            console.error('Error stopping TTS:', error);
            this.showMessage('Error stopping speech', 'error');
        }
    }
    
    showStopTtsButton() {
        if (this.stopTtsButton && this.stopLabel) {
            this.stopTtsButton.style.display = 'block';
            this.stopLabel.style.display = 'block';
        }
    }
    
    hideStopTtsButton() {
        if (this.stopTtsButton && this.stopLabel) {
            this.stopTtsButton.style.display = 'none';
            this.stopLabel.style.display = 'none';
        }
    }
}

// Global functions for HTML onclick
function toggleConversation() {
    if (window.conversationMode) {
        window.conversationMode.toggleConversation();
    }
}

function stopCurrentTTS() {
    if (window.conversationMode) {
        window.conversationMode.stopCurrentTTS();
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.conversationMode = new ConversationMode();
});
