// Nepal Legal Assistant - ChatGPT Style Interface
class LegalAssistant {
    constructor() {
        this.messageInput = document.getElementById('questionInput');
        this.sendButton = document.getElementById('sendButton');
        this.voiceConversationBtn = document.getElementById('voiceConversationBtn');
        this.chatMessages = document.getElementById('chatMessages');
        this.messagesWrapper = document.querySelector('.messages-wrapper');
        this.welcomeScreen = document.getElementById('welcomeScreen');
        this.inputForm = document.getElementById('questionForm');
        this.statusIndicator = document.getElementById('statusIndicator');
        
        this.isProcessing = false;
        this.messageHistory = [];
        this.currentSessionId = null;
        this.useStreaming = true; // Enable streaming by default
        this.isRecording = false;
        this.voiceStatus = null;
        this.transcriptionEventSource = null;
        this.ttsEnabled = true;
        this.ttsStatus = null;
        this.conversationMode = false;
        this.conversationActive = false;
        this.conversationTimer = null;
        
        this.initializeEventListeners();
        this.checkServerStatus();
        this.initializeWelcomePrompts();
        this.init(); // Initialize everything including chat history
        this.initializeVoiceFeatures();
    }

    // Initialize the application
    async init() {
        // Initialize TTS state
        this.ttsEnabled = false;
        
        await this.loadChatHistory();
        if (this.loadVoiceStatus) {
            await this.loadVoiceStatus();
        }
        
        // Update TTS button state
        this.updateTTSButton();
    }

    initializeEventListeners() {
        // Prevent form submission from reloading page
        if (this.inputForm) {
            this.inputForm.addEventListener('submit', (e) => {
                e.preventDefault(); // Prevent page reload
                this.sendMessage();
            });
        }
        
        // Send button click
        if (this.sendButton) {
            this.sendButton.addEventListener('click', (e) => {
                e.preventDefault(); // Prevent form submission
                this.sendMessage();
            });
        }
        
        // Enter key handling for textarea
        if (this.messageInput) {
            this.messageInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault(); // Prevent new line
                    this.sendMessage();
                } else if (e.key === 'Enter' && e.shiftKey) {
                    // Allow Shift+Enter for new lines - don't prevent default
                    return;
                }
            });
            
            // Auto-resize textarea
            this.messageInput.addEventListener('input', () => {
                this.autoResizeTextarea();
            });
        }
        
        // Voice Conversation button click
        if (this.voiceConversationBtn) {
            this.voiceConversationBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.openVoiceConversation();
            });
        }
        
        // New chat button
        const newChatBtn = document.getElementById('newChatBtn');
        if (newChatBtn) {
            newChatBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.clearChat();
            });
        }
    }

    initializeWelcomePrompts() {
        const promptCards = document.querySelectorAll('.prompt-card');
        promptCards.forEach(card => {
            card.addEventListener('click', (e) => {
                e.preventDefault();
                const promptText = card.querySelector('span').textContent;
                
                // Map the card text to actual questions
                let question = '';
                switch(promptText) {
                    case 'Fundamental Rights':
                        question = 'What are the fundamental rights guaranteed by Nepal Constitution?';
                        break;
                    case 'Drug Laws':
                        question = 'What is the penalty for marijuana possession in Nepal?';
                        break;
                    case 'Citizenship Laws':
                        question = 'What are the citizenship provisions in Nepal Constitution?';
                        break;
                    case 'Judicial System':
                        question = 'How does the court system work in Nepal?';
                        break;
                    default:
                        question = promptText;
                }
                
                if (this.messageInput) {
                    this.messageInput.value = question;
                    this.sendMessage();
                }
            });
        });
    }

    autoResizeTextarea() {
        if (this.messageInput) {
            this.messageInput.style.height = 'auto';
            this.messageInput.style.height = Math.min(this.messageInput.scrollHeight, 120) + 'px';
        }
    }

    async checkServerStatus() {
        try {
            const response = await fetch('/api/health');
            const data = await response.json();
            
            if (data.status === 'healthy') {
                this.updateStatusIndicator('ऑनलाइन', true);
            } else {
                this.updateStatusIndicator('समस्या', false);
            }
        } catch (error) {
            console.error('Server status check failed:', error);
            this.updateStatusIndicator('अफलाइन', false);
        }
    }

    updateStatusIndicator(text, isOnline) {
        if (!this.statusIndicator) return;
        
        const statusText = this.statusIndicator.querySelector('span');
        const statusDot = this.statusIndicator.querySelector('.status-dot');
        
        if (statusText) statusText.textContent = text;
        if (statusDot) {
            statusDot.style.background = isOnline ? '#10B981' : '#EF4444';
        }
    }

    clearChat() {
        this.messageHistory = [];
        this.currentSessionId = null; // Reset session
        if (this.chatMessages) {
            this.chatMessages.innerHTML = '';
        }
        if (this.welcomeScreen) {
            this.welcomeScreen.style.display = 'flex';
        }
        if (this.messageInput) {
            this.messageInput.value = '';
            this.messageInput.style.height = 'auto';
            this.messageInput.focus();
        }
    }

    async sendMessage() {
        if (!this.messageInput) return;
        
        const message = this.messageInput.value.trim();
        
        if (!message || this.isProcessing) return;
        
        this.isProcessing = true;
        this.hideWelcomeScreen();
        
        // Add user message
        this.addMessage(message, 'user');
        
        // Clear input and reset height
        this.messageInput.value = '';
        this.messageInput.style.height = 'auto';
        
        // Show typing indicator
        const typingIndicator = this.addTypingIndicator();
        
        // Disable send button
        this.toggleSendButton(false);
        
        try {
            if (this.useStreaming) {
                await this.sendStreamingMessage(message, typingIndicator);
            } else {
                await this.sendRegularMessage(message, typingIndicator);
            }
        } catch (error) {
            console.error('Error:', error);
            this.removeTypingIndicator(typingIndicator);
            this.addMessage('माफ गर्नुहोस्, त्रुटि भयो। कृपया फेरि प्रयास गर्नुहोस्।', 'assistant', true);
        } finally {
            this.isProcessing = false;
            this.toggleSendButton(true);
            if (this.messageInput) {
                this.messageInput.focus();
            }
        }
    }

    async sendStreamingMessage(message, typingIndicator) {
        try {
            const response = await fetch('/api/ask/stream', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ 
                    question: message,
                    session_id: this.currentSessionId 
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            // Remove typing indicator
            this.removeTypingIndicator(typingIndicator);
            
            // Create message container for streaming
            const messageDiv = this.createAssistantMessageContainer();
            const messageText = messageDiv.querySelector('.message-text');
            
            // Handle streaming response
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let sources = [];
            
            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                
                const chunk = decoder.decode(value);
                const lines = chunk.split('\n');
                
                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        try {
                            const data = JSON.parse(line.slice(6));
                            
                            if (data.type === 'metadata') {
                                this.currentSessionId = data.session_id;
                                sources = data.sources || [];
                            } else if (data.type === 'token') {
                                // Add token with animation
                                const tokenSpan = document.createElement('span');
                                tokenSpan.className = 'streaming-text';
                                tokenSpan.textContent = data.content;
                                messageText.appendChild(tokenSpan);
                                this.scrollToBottom();
                            } else if (data.type === 'complete') {
                                // Add sources if available
                                if (sources.length > 0) {
                                    const sourcesDiv = this.createSourcesSection(sources);
                                    messageDiv.querySelector('.message-content').appendChild(sourcesDiv);
                                }
                                // Auto TTS for streaming messages
                                if (this.ttsEnabled && this.voiceStatus?.tts_available && this.voiceOverlay && this.voiceOverlay.classList.contains('visible')) {
                                    const fullText = messageText.textContent.trim();
                                    if (fullText) {
                                        this.speakText(fullText);
                                    }
                                }
                                this.loadChatHistory(); // Refresh sidebar
                            } else if (data.type === 'error') {
                                messageText.textContent = data.message;
                                messageDiv.querySelector('.message-content').style.background = 'var(--nepal-crimson)';
                            }
                        } catch (e) {
                            console.error('Error parsing streaming data:', e);
                        }
                    }
                }
            }
        } catch (error) {
            throw error;
        }
    }

    async sendRegularMessage(message, typingIndicator) {
        try {
            const response = await fetch('/api/ask', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ 
                    question: message,
                    session_id: this.currentSessionId 
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const data = await response.json();
            
            // Update session ID
            if (data.session_id) {
                this.currentSessionId = data.session_id;
            }
            
            // Remove typing indicator
            this.removeTypingIndicator(typingIndicator);
            
            // Add assistant response with streaming animation
            await this.addStreamingMessage(data.answer, data.sources);
            
            // Refresh chat history
            this.loadChatHistory();
            
        } catch (error) {
            throw error;
        }
    }

    createAssistantMessageContainer() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = '<i class="fas fa-balance-scale"></i>';
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        const messageText = document.createElement('div');
        messageText.className = 'message-text';
        
        messageContent.appendChild(messageText);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(messageContent);
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
        
        return messageDiv;
    }

    async loadChatHistory() {
        try {
            const response = await fetch('/api/sessions');
            const data = await response.json();
            
            this.updateChatHistorySidebar(data.sessions);
        } catch (error) {
            console.error('Error loading chat history:', error);
        }
    }

    // (Re-added) Voice status loader used during init
    async loadVoiceStatus() {
        try {
            const response = await fetch('/api/voice/status');
            this.voiceStatus = await response.json();
            this.updateMicrophoneButton();
            this.updateTTSButton();
            this.updateConversationButton && this.updateConversationButton();
        } catch (e) {
            console.error('Error loading voice status:', e);
        }
    }

    updateChatHistorySidebar(sessions) {
        const chatHistory = document.querySelector('.chat-history');
        if (!chatHistory) return;
        
        // Clear existing history
        chatHistory.innerHTML = `
            <div class="history-section">
                <h3>Recent Chats</h3>
                <div class="history-list"></div>
            </div>
        `;
        
        const historyList = chatHistory.querySelector('.history-list');
        
        sessions.forEach(session => {
            const sessionItem = document.createElement('div');
            sessionItem.className = 'history-item';
            sessionItem.innerHTML = `
                <div class="history-item-content" onclick="legalAssistant.loadSession('${session.id}')">
                    <div class="history-title">${this.truncateText(session.title, 30)}</div>
                    <div class="history-meta">${this.formatDate(session.updated_at)} • ${session.message_count} messages</div>
                </div>
                <div class="history-actions">
                    <button class="history-action-btn" onclick="legalAssistant.deleteSession('${session.id}')" title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            `;
            historyList.appendChild(sessionItem);
        });
    }

    async loadSession(sessionId) {
        try {
            const response = await fetch(`/api/sessions/${sessionId}/messages`);
            const data = await response.json();
            
            // Clear current chat
            this.chatMessages.innerHTML = '';
            this.welcomeScreen.style.display = 'none';
            this.currentSessionId = sessionId;
            
            // Load messages
            data.messages.forEach(msg => {
                this.addMessage(msg.content, msg.role, false, msg.sources);
            });
            
            this.scrollToBottom();
        } catch (error) {
            console.error('Error loading session:', error);
        }
    }

    async deleteSession(sessionId) {
        if (!confirm('Are you sure you want to delete this chat?')) return;
        
        try {
            await fetch(`/api/sessions/${sessionId}`, { method: 'DELETE' });
            
            // If this is the current session, start new chat
            if (this.currentSessionId === sessionId) {
                this.clearChat();
            }
            
            // Reload chat history
            this.loadChatHistory();
        } catch (error) {
            console.error('Error deleting session:', error);
        }
    }

    truncateText(text, maxLength) {
        return text.length > maxLength ? text.substring(0, maxLength) + '...' : text;
    }

    formatDate(dateString) {
        const date = new Date(dateString);
        const now = new Date();
        const diffTime = now - date;
        const diffDays = Math.floor(diffTime / (1000 * 60 * 60 * 24));
        
        if (diffDays === 0) {
            return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
        } else if (diffDays === 1) {
            return 'Yesterday';
        } else if (diffDays < 7) {
            return `${diffDays} days ago`;
        } else {
            return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        }
    }

    hideWelcomeScreen() {
        if (this.welcomeScreen) {
            this.welcomeScreen.style.display = 'none';
        }
    }

    addMessage(content, type, isError = false) {
        if (!this.chatMessages) return;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = type === 'user' ? '<i class="fas fa-user"></i>' : '<i class="fas fa-balance-scale"></i>';
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        if (isError) {
            messageContent.style.background = 'var(--nepal-crimson)';
            messageContent.style.color = 'white';
        }
        
        const messageText = document.createElement('div');
        messageText.className = 'message-text';
        messageText.textContent = content;
        
        messageContent.appendChild(messageText);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(messageContent);
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
        
        // Start TTS for assistant messages if enabled
    if (type === 'assistant' && !isError && this.ttsEnabled && this.voiceStatus?.tts_available && this.voiceOverlay && this.voiceOverlay.classList.contains('visible')) {
            setTimeout(() => {
                this.speakText(content);
            }, 300);
        }
        
        return messageDiv;
    }

    async addStreamingMessage(content, sources = []) {
        if (!this.chatMessages) return;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = '<i class="fas fa-balance-scale"></i>';
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        const messageText = document.createElement('div');
        messageText.className = 'message-text';
        
        messageContent.appendChild(messageText);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(messageContent);
        
        this.chatMessages.appendChild(messageDiv);
        
        // Stream the text token by token
        await this.streamText(messageText, content);
        
        // Add sources if available
        if (sources && sources.length > 0) {
            const sourcesDiv = this.createSourcesSection(sources);
            messageContent.appendChild(sourcesDiv);
        }
        
        // Add TTS button for assistant messages
        const actionsDiv = this.createMessageActions(content);
        messageContent.appendChild(actionsDiv);
        
        this.scrollToBottom();
        return messageDiv;
    }

    async streamText(element, text) {
        const words = text.split(' ');
        const cursor = document.createElement('span');
        cursor.className = 'cursor-blink';
        cursor.innerHTML = '|';
        
        element.appendChild(cursor);
        
        for (let i = 0; i < words.length; i++) {
            // Remove cursor temporarily
            if (cursor.parentNode) {
                cursor.parentNode.removeChild(cursor);
            }
            
            // Add word with streaming animation
            const wordSpan = document.createElement('span');
            wordSpan.className = 'streaming-text';
            wordSpan.textContent = (i > 0 ? ' ' : '') + words[i];
            
            element.appendChild(wordSpan);
            element.appendChild(cursor);
            
            // Scroll to bottom during streaming
            this.scrollToBottom();
            
            // Delay between tokens (ChatGPT-like timing)
            await this.delay(Math.random() * 50 + 30); // 30-80ms delay
        }
        
        // Remove cursor when done
        if (cursor.parentNode) {
            cursor.parentNode.removeChild(cursor);
        }
        
        // Start TTS if enabled
    if (this.ttsEnabled && this.voiceStatus?.tts_available && this.voiceOverlay && this.voiceOverlay.classList.contains('visible')) {
            setTimeout(() => {
                this.speakText(text);
            }, 500); // Small delay after streaming completes
        }
    }

    createSourcesSection(sources) {
        const sourcesDiv = document.createElement('div');
        sourcesDiv.className = 'message-sources';
        
        const sourcesTitle = document.createElement('div');
        sourcesTitle.className = 'sources-title';
        sourcesTitle.innerHTML = '<i class="fas fa-book"></i> स्रोतहरू';
        sourcesDiv.appendChild(sourcesTitle);
        
        sources.forEach((source, index) => {
            const sourceItem = document.createElement('div');
            sourceItem.className = 'source-item';
            sourceItem.innerHTML = `
                <strong>स्रोत ${index + 1}:</strong>
                <div class="source-preview">${source}</div>
            `;
            sourcesDiv.appendChild(sourceItem);
        });
        
        return sourcesDiv;
    }

    createMessageActions(messageText) {
        const actionsDiv = document.createElement('div');
        actionsDiv.className = 'message-actions';
        
        // TTS button
        if (this.voiceStatus?.tts_available) {
            const ttsButton = document.createElement('button');
            ttsButton.className = 'tts-btn';
            ttsButton.innerHTML = '<i class="fas fa-volume-up"></i> <span>Listen</span>';
            ttsButton.title = 'Read aloud';
            ttsButton.onclick = () => this.speakText(messageText);
            actionsDiv.appendChild(ttsButton);
        }
        
        return actionsDiv;
    }

    addTypingIndicator() {
        if (!this.chatMessages) return null;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant typing-indicator';
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = '<i class="fas fa-balance-scale"></i>';
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        const typingAnimation = document.createElement('div');
        typingAnimation.className = 'typing-animation';
        typingAnimation.innerHTML = `
            <div class="typing-dots">
                <span></span>
                <span></span>
                <span></span>
            </div>
            <span class="typing-text">जवाफ तयार गर्दै...</span>
        `;
        
        messageContent.appendChild(typingAnimation);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(messageContent);
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
        
        return messageDiv;
    }

    removeTypingIndicator(indicator) {
        if (indicator && indicator.parentNode) {
            indicator.parentNode.removeChild(indicator);
        }
    }

    toggleSendButton(enabled) {
        if (this.sendButton) {
            this.sendButton.disabled = !enabled;
            this.sendButton.style.opacity = enabled ? '1' : '0.5';
        }
    }

    scrollToBottom() {
        console.log('Scrolling to bottom...'); // Debug log
        if (this.messagesWrapper) {
            console.log('Messages wrapper found, scrolling...'); // Debug log
            setTimeout(() => {
                this.messagesWrapper.scrollTop = this.messagesWrapper.scrollHeight;
                console.log(`Scrolled to: ${this.messagesWrapper.scrollTop}, max: ${this.messagesWrapper.scrollHeight}`); // Debug log
            }, 100);
        } else {
            console.log('Messages wrapper not found!'); // Debug log
        }
    }

    // Smooth scroll to bottom with animation
    smoothScrollToBottom() {
        console.log('Smooth scrolling to bottom...'); // Debug log
        if (this.messagesWrapper) {
            this.messagesWrapper.scrollTo({
                top: this.messagesWrapper.scrollHeight,
                behavior: 'smooth'
            });
        }
    }

    delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // Voice Features
    async initializeVoiceFeatures() {
        try {
            const response = await fetch('/api/voice/status');
            this.voiceStatus = await response.json();
            
            // Update microphone button
            if (this.micButton) {
                this.micButton.disabled = !this.voiceStatus.stt_available;
                if (!this.voiceStatus.stt_available) {
                    this.micButton.title = 'Voice input not available';
                }
            }
            
            // Update TTS button
            if (this.ttsToggleBtn) {
                this.updateTTSButton();
                this.ttsToggleBtn.disabled = !this.voiceStatus.tts_available;
                if (!this.voiceStatus.tts_available) {
                    this.ttsToggleBtn.title = 'Text-to-speech not available';
                }
            }
            
            this.ttsEnabled = this.voiceStatus.tts_enabled;
            
            console.log('Voice features status:', this.voiceStatus);
        } catch (error) {
            console.error('Error initializing voice features:', error);
            if (this.micButton) {
                this.micButton.disabled = true;
                this.micButton.title = 'Voice input not available';
            }
            if (this.ttsToggleBtn) {
                this.ttsToggleBtn.disabled = true;
                this.ttsToggleBtn.title = 'Text-to-speech not available';
            }
        }
    }

    async toggleVoiceRecording() {
        if (!this.voiceStatus?.stt_available) {
            alert('Voice input is not available. Please check if the microphone is connected and voice libraries are installed.');
            return;
        }

        if (this.isRecording) {
            await this.stopVoiceRecording();
        } else {
            await this.startVoiceRecording();
        }
    }

    async startVoiceRecording() {
        try {
            // Start recording
            const response = await fetch('/api/voice/start-recording', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            if (data.success) {
                this.isRecording = true;
                this.updateMicButton();
                this.showRecordingIndicator();
                
                // Start listening to transcription stream
                this.startTranscriptionStream();
                
                console.log('Voice recording started');
            } else {
                throw new Error(data.message || 'Failed to start recording');
            }
        } catch (error) {
            console.error('Error starting voice recording:', error);
            alert('Failed to start voice recording: ' + error.message);
        }
    }

    async stopVoiceRecording() {
        try {
            // Stop the transcription stream first
            if (this.transcriptionEventSource) {
                this.transcriptionEventSource.close();
                this.transcriptionEventSource = null;
            }

            const response = await fetch('/api/voice/stop-recording', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            this.isRecording = false;
            this.updateMicButton();
            this.hideRecordingIndicator();
            
            console.log('Voice recording stopped');
            
        } catch (error) {
            console.error('Error stopping voice recording:', error);
            this.isRecording = false;
            this.updateMicButton();
            this.hideRecordingIndicator();
        }
    }

    startTranscriptionStream() {
        // Close existing stream if any
        if (this.transcriptionEventSource) {
            this.transcriptionEventSource.close();
        }

        this.transcriptionEventSource = new EventSource('/api/voice/transcription-stream');
        
        this.transcriptionEventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                
                switch (data.type) {
                    case 'transcription':
                        this.updateTranscriptionDisplay(data.text, data.accumulated);
                        break;
                    case 'complete':
                        this.finalizeTranscription(data.final_text);
                        this.transcriptionEventSource.close();
                        this.transcriptionEventSource = null;
                        break;
                    case 'error':
                        console.error('Transcription error:', data.message);
                        this.stopVoiceRecording();
                        break;
                    case 'heartbeat':
                        // Keep connection alive
                        break;
                }
            } catch (error) {
                console.error('Error parsing transcription data:', error);
            }
        };

        this.transcriptionEventSource.onerror = (error) => {
            console.error('Transcription stream error:', error);
            this.stopVoiceRecording();
        };
    }

    updateTranscriptionDisplay(newText, accumulated) {
        // Update the recording indicator with real-time transcription
        const indicator = document.getElementById('recordingIndicator');
        if (indicator) {
            const transcriptionContent = indicator.querySelector('.transcription-content');
            
            if (transcriptionContent && newText && newText.trim()) {
                // Add new word with animation
                const wordSpan = document.createElement('span');
                wordSpan.className = 'transcription-word';
                wordSpan.textContent = newText + ' ';
                transcriptionContent.appendChild(wordSpan);
                
                // Animate the new word
                setTimeout(() => wordSpan.classList.add('visible'), 10);
                
                // Also update the input field gradually
                this.messageInput.value = accumulated;
                
                // Auto-resize the textarea
                this.autoResizeTextarea();
                
                // Scroll to show latest words
                transcriptionContent.scrollTop = transcriptionContent.scrollHeight;
            }
        }
    }

    createTranscriptionDisplay(indicator) {
        const transcriptionDiv = indicator.querySelector('.transcription-text');
        return transcriptionDiv;
    }

    finalizeTranscription(finalText) {
        if (finalText && finalText.trim()) {
            this.messageInput.value = finalText.trim();
            this.messageInput.focus();
            
            // Auto-resize the textarea
            this.autoResizeTextarea();
        }
        
        this.isRecording = false;
        this.updateMicButton();
        this.hideRecordingIndicator();
    }

    updateMicButton() {
        if (!this.micButton) return;
        
        if (this.isRecording) {
            this.micButton.classList.add('recording');
            this.micButton.innerHTML = '<i class="fas fa-stop"></i>';
            this.micButton.title = 'Stop recording';
        } else {
            this.micButton.classList.remove('recording');
            this.micButton.innerHTML = '<i class="fas fa-microphone"></i>';
            this.micButton.title = 'Start voice input';
        }
    }

    showRecordingIndicator() {
        // Create or update recording indicator
        let indicator = document.getElementById('recordingIndicator');
        if (!indicator) {
            indicator = document.createElement('div');
            indicator.id = 'recordingIndicator';
            indicator.className = 'recording-indicator';
            indicator.innerHTML = `
                <div class="recording-header">
                    <div class="recording-icon">
                        <i class="fas fa-microphone"></i>
                    </div>
                    <div class="recording-info">
                        <div class="recording-title">Recording...</div>
                        <div class="recording-subtitle">Click microphone to stop</div>
                    </div>
                    <button class="recording-close" onclick="chatInterface.stopVoiceRecording()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="transcription-text">
                    <div class="transcription-label">Transcribing:</div>
                    <div class="transcription-content"></div>
                </div>
            `;
            document.body.appendChild(indicator);
        }
        
        // Clear previous transcription
        const transcriptionContent = indicator.querySelector('.transcription-content');
        if (transcriptionContent) {
            transcriptionContent.innerHTML = '';
        }
        
        indicator.style.display = 'block';
        
        // Add entrance animation
        setTimeout(() => {
            indicator.classList.add('visible');
        }, 10);
    }

    hideRecordingIndicator() {
        const indicator = document.getElementById('recordingIndicator');
        if (indicator) {
            indicator.classList.remove('visible');
            setTimeout(() => {
                indicator.style.display = 'none';
            }, 300);
        }
    }

    async speakText(text) {
        try {
            if (!this.voiceStatus?.tts_available) {
                console.log('Text-to-speech not available');
                return false;
            }

            const response = await fetch('/api/voice/speak', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ text: text })
            });

            const data = await response.json();
            if (data.success && this.vcoStopTTSBtn) {
                this.vcoStopTTSBtn.style.display='flex';
            }
            return data.success;
        } catch (error) {
            console.error('Error with text-to-speech:', error);
            return false;
        }
    }

    async stopTTSPlayback(){
        try {
            await fetch('/api/voice/tts/stop',{method:'POST'});
        } catch(e){ console.error(e); }
        if (this.vcoStopTTSBtn) this.vcoStopTTSBtn.style.display='none';
    }

    // Voice Recording Methods (ChatGPT-style)
    async toggleVoiceRecording() {
        if (!this.voiceStatus?.stt_available) {
            alert('Voice input is not available. Please check if the microphone is connected and voice libraries are installed.');
            return;
        }

        if (this.isRecording) {
            await this.stopVoiceRecording();
        } else {
            await this.startVoiceRecording();
        }
    }

    async startVoiceRecording() {
        try {
            const response = await fetch('/api/voice/start-recording', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            if (data.success) {
                this.isRecording = true;
                this.updateMicButton();
                this.showRecordingIndicator();
                
                // Start listening to transcription stream
                this.startTranscriptionStream();
                
                console.log('Voice recording started');
            } else {
                throw new Error(data.message || 'Failed to start recording');
            }
        } catch (error) {
            console.error('Error starting voice recording:', error);
            alert('Failed to start voice recording: ' + error.message);
        }
    }

    async stopVoiceRecording() {
        try {
            this.updateRecordingIndicator('Processing...');
            
            const response = await fetch('/api/voice/stop-recording', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            this.isRecording = false;
            this.updateMicButton();
            this.hideRecordingIndicator();
            
            console.log('Voice recording stopped');
            
            if (data.text && data.text.trim()) {
                this.messageInput.value = data.text.trim();
                this.messageInput.focus();
                this.autoResizeTextarea();
                this.showTranscriptionSuccess(data.text);
            }
            
        } catch (error) {
            console.error('Error stopping voice recording:', error);
            this.isRecording = false;
            this.updateMicButton();
            this.hideRecordingIndicator();
            alert('Error processing voice recording: ' + error.message);
        }
    }

    updateMicrophoneButton() {
        if (!this.micButton) return;
        
        if (!this.voiceStatus?.stt_available) {
            this.micButton.classList.add('disabled');
            this.micButton.title = 'Speech-to-text not available';
        } else {
            this.micButton.classList.remove('disabled');
            this.micButton.title = this.isRecording ? 'Stop recording' : 'Start voice recording';
        }
    }

    // Added after overlay refactor: maintain compatibility with previous conversation button logic
    updateConversationButton(state = null) {
        // If legacy conversation button exists, keep prior behavior (not present in current layout)
        if (this.conversationBtn) {
            // Minimal safe handling: mark disabled if voice features unavailable
            if (!this.voiceStatus?.stt_available || !this.voiceStatus?.tts_available) {
                this.conversationBtn.classList.add('disabled');
                this.conversationBtn.title = 'Voice features not available';
            } else {
                this.conversationBtn.classList.remove('disabled');
            }
            return;
        }
        // Fallback: adapt the existing voiceConversationBtn styling to show overlay / recording state
        if (!this.voiceConversationBtn) return;
        const btn = this.voiceConversationBtn;
        btn.classList.remove('recording','active');
        if (!this.voiceStatus?.stt_available) {
            btn.classList.add('disabled');
            btn.title = 'Speech-to-text not available';
            return;
        }
        btn.classList.remove('disabled');
        if (this.overlayRecording) {
            btn.classList.add('recording');
            btn.title = 'Recording... click to open overlay';
        } else if (this.voiceOverlay && this.voiceOverlay.classList.contains('visible')) {
            btn.classList.add('active');
            btn.title = 'Voice overlay open';
        } else {
            btn.title = 'Start voice conversation';
        }
    }

    // Kokoro TTS Methods
    async speakText(text) {
        try {
            if (!this.voiceStatus?.tts_available || !this.ttsEnabled) {
                console.log('Text-to-speech not available or disabled');
                return false;
            }

            const response = await fetch('/api/voice/speak', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ text: text })
            });

            const data = await response.json();
            
            if (data.success) {
                // Update TTS button to show speaking state
                this.updateTTSButton(true);
                
                // Poll for speaking status
                this.pollTTSStatus();
            }
            
            return data.success;
        } catch (error) {
            console.error('Error with text-to-speech:', error);
            return false;
        }
    }

    async toggleTTS() {
        try {
            if (!this.voiceStatus?.tts_available) {
                alert('Text-to-speech is not available.');
                return;
            }

            const response = await fetch('/api/voice/tts/toggle', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            if (data.success) {
                this.ttsEnabled = data.enabled;
                this.updateTTSButton();
                
                // Show notification
                this.showNotification(data.message, data.enabled ? 'success' : 'info');
            }
            
        } catch (error) {
            console.error('Error toggling TTS:', error);
            alert('Failed to toggle TTS: ' + error.message);
        }
    }

    async stopTTS() {
        try {
            const response = await fetch('/api/voice/tts/stop', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();
            
            if (data.success) {
                this.updateTTSButton(false);
            }
            
        } catch (error) {
            console.error('Error stopping TTS:', error);
        }
    }

    updateTTSButton(speaking = null) {
        if (!this.ttsToggleBtn) return;
        
        // Remove all state classes
        this.ttsToggleBtn.classList.remove('disabled', 'speaking');
        
        if (speaking === true || (speaking === null && this.voiceStatus?.tts_speaking)) {
            this.ttsToggleBtn.classList.add('speaking');
            this.ttsToggleBtn.innerHTML = '<i class="fas fa-stop"></i><span class="tts-status">Stop</span>';
            this.ttsToggleBtn.title = 'Stop text-to-speech';
            this.ttsToggleBtn.onclick = () => this.stopTTS();
        } else if (!this.ttsEnabled || !this.voiceStatus?.tts_available) {
            this.ttsToggleBtn.classList.add('disabled');
            this.ttsToggleBtn.innerHTML = '<i class="fas fa-volume-mute"></i><span class="tts-status">OFF</span>';
            this.ttsToggleBtn.title = 'Text-to-speech disabled';
            this.ttsToggleBtn.onclick = () => this.toggleTTS();
        } else {
            this.ttsToggleBtn.innerHTML = '<i class="fas fa-volume-up"></i><span class="tts-status">TTS</span>';
            this.ttsToggleBtn.title = 'Text-to-speech enabled - Click to disable';
            this.ttsToggleBtn.onclick = () => this.toggleTTS();
        }
    }

    async pollTTSStatus() {
        // Poll every 500ms to update TTS status
        const poll = async () => {
            try {
                const response = await fetch('/api/voice/status');
                const status = await response.json();
                
                if (status.tts_speaking) {
                    this.updateTTSButton(true);
                    setTimeout(poll, 500);
                } else {
                    this.updateTTSButton(false);
                }
            } catch (error) {
                console.error('Error polling TTS status:', error);
                this.updateTTSButton(false);
            }
        };
        
        setTimeout(poll, 500);
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.innerHTML = `
            <i class="fas fa-${type === 'success' ? 'check' : 'info'}-circle"></i>
            <span>${message}</span>
        `;
        
        document.body.appendChild(notification);
        
        // Show notification
        setTimeout(() => notification.classList.add('visible'), 100);
        
        // Hide and remove after 3 seconds
        setTimeout(() => {
            notification.classList.remove('visible');
            setTimeout(() => document.body.removeChild(notification), 300);
        }, 3000);
    }

    // Voice Conversation Methods
    openVoiceConversation() {
        // Instead of navigating to new page, show in-page overlay
        this.ensureVoiceOverlay();
        this.showVoiceOverlay();
    }

    ensureVoiceOverlay() {
        if (this.voiceOverlayInitialized) return;
        this.voiceOverlayInitialized = true;
        this.voiceOverlay = document.getElementById('voiceConversationOverlay');
        this.vcoStatus = document.getElementById('vcoStatus');
        this.vcoWave = document.getElementById('vcoWave');
        this.vcoTranscription = document.getElementById('vcoTranscription');
    this.vcoRecordBtn = document.getElementById('vcoRecordBtn');
        this.vcoStopTTSBtn = document.getElementById('vcoStopTTSBtn');
        
        // Event listeners
        this.voiceOverlay.addEventListener('click', (e)=>{
            if (e.target.hasAttribute('data-close-overlay')) this.hideVoiceOverlay();
        });
        this.voiceOverlay.querySelectorAll('[data-close-overlay]').forEach(btn=>btn.addEventListener('click', ()=>this.hideVoiceOverlay()));
        const minimizeBtn = this.voiceOverlay.querySelector('[data-minimize-overlay]');
        if (minimizeBtn) minimizeBtn.addEventListener('click', ()=>{
            this.voiceOverlay.classList.toggle('minimized');
        });
        
    this.vcoRecordBtn.addEventListener('click', ()=>this.toggleOverlayRecording());
        if (this.vcoStopTTSBtn) {
            this.vcoStopTTSBtn.addEventListener('click', ()=>this.stopTTSPlayback());
        }
    }

    showVoiceOverlay() {
        if (!this.voiceOverlay) return;
        this.voiceOverlay.style.display='block';
        requestAnimationFrame(()=>{
            this.voiceOverlay.classList.add('visible');
        });
        this.setOverlayStatus('Idle');
    }

    hideVoiceOverlay() {
        if (!this.voiceOverlay) return;
        this.voiceOverlay.classList.remove('visible');
        setTimeout(()=>{ if(this.voiceOverlay && !this.voiceOverlay.classList.contains('visible')) this.voiceOverlay.style.display='none'; },300);
        if (this.overlayRecording) this.stopOverlayRecording(true);
        // Stop any speaking when overlay closed
        this.stopTTSPlayback();
    }

    setOverlayStatus(text, waveState=null) {
        if (this.vcoStatus) this.vcoStatus.textContent=text;
        if (this.vcoWave) {
            if (waveState==='listen') this.vcoWave.classList.add('listening'); else this.vcoWave.classList.remove('listening');
        }
    }

    async toggleOverlayRecording(){
        if (this.overlayRecording){
            await this.stopOverlayRecording();
        } else {
            await this.startOverlayRecording();
        }
    }

    async startOverlayRecording(){
        if (!this.voiceStatus?.stt_available) { this.setOverlayStatus('STT unavailable'); return; }
        if (this.overlayRecording) return;
        try {
            // Ensure TTS is on for conversation mode
            if (!this.ttsEnabled && this.voiceStatus?.tts_available) {
                try { await this.toggleTTS(); } catch(e){ console.warn('Failed to auto-enable TTS', e); }
            }
            this.vcoRecordBtn.classList.add('recording');
            if (this.vcoRecordBtn) {
                this.vcoRecordBtn.innerHTML = '<i class="fas fa-stop"></i>';
            }
            this.setOverlayStatus('Listening...', 'listen');
            this.overlayRecording=true;
            const r = await fetch('/api/voice/start-recording',{method:'POST',headers:{'Content-Type':'application/json'}});
            const d = await r.json();
            if(!d.success) throw new Error(d.message||'Failed');
            this.startOverlayTranscriptionStream();
        } catch(err){
            console.error(err); this.setOverlayStatus('Error'); this.overlayRecording=false; this.vcoRecordBtn.classList.remove('recording'); if (this.vcoRecordBtn) this.vcoRecordBtn.innerHTML='<i class="fas fa-microphone"></i>';
        }
    }

    async stopOverlayRecording(silent=false){
        if(!this.overlayRecording) return;
        try { await fetch('/api/voice/stop-recording',{method:'POST',headers:{'Content-Type':'application/json'}});}catch(e){console.error(e);}        
        this.overlayRecording=false;
        this.vcoRecordBtn.classList.remove('recording');
        if (this.vcoRecordBtn) this.vcoRecordBtn.innerHTML='<i class="fas fa-microphone"></i>';
        this.setOverlayStatus(silent?'Idle':'Processing...');
        // Auto process once SSE completes or immediately if no stream
        // Poll for overlayFinalText then send
        this.autoProcessAfterStop();
    }

    autoProcessAfterStop(){
        const attemptSend = async ()=>{
            const text = (this.overlayFinalText || this.overlayAccumulated || '').trim();
            if (text) {
                if (this.messageInput){ this.messageInput.value=text; }
                await this.sendMessage();
                this.setOverlayStatus('Sent. Start again or close');
            } else {
                // Retry a few times waiting for SSE completion
                if (!this._autoProcRetries) this._autoProcRetries = 0;
                if (this._autoProcRetries < 5) {
                    this._autoProcRetries++; setTimeout(attemptSend, 600); return;
                } else {
                    this.setOverlayStatus('No speech captured');
                }
            }
        };
        attemptSend();
    }

    startOverlayTranscriptionStream(){
        if (this.overlayEventSource) this.overlayEventSource.close();
        this.vcoTranscription.innerHTML='';
        this.overlayAccumulated='';
        this.overlayEventSource = new EventSource('/api/voice/transcription-stream');
        this.overlayEventSource.onmessage = (ev)=>{
            try { const data = JSON.parse(ev.data); switch(data.type){
                case 'transcription':
                    if (data.text){
                        this.overlayAccumulated = data.accumulated || this.overlayAccumulated + data.text + ' ';
                        const span=document.createElement('span'); span.textContent=data.text+' '; span.className='partial'; this.vcoTranscription.appendChild(span); this.vcoTranscription.scrollTop=this.vcoTranscription.scrollHeight;
                    }
                    break;
                case 'complete':
                    this.overlayEventSource.close();
                    this.overlayEventSource=null;
                    this.overlayFinalText=data.final_text?.trim();
                    this.vcoTranscription.innerHTML = this.overlayFinalText || this.overlayAccumulated;
                    this.setOverlayStatus('Captured');
                    break;
                case 'error':
                    this.setOverlayStatus('Error');
                    this.overlayEventSource.close(); this.overlayEventSource=null; break;
            }} catch(e){ console.error(e); }
        };
        this.overlayEventSource.onerror =()=>{ this.setOverlayStatus('Stream error'); };
    }

    finishOverlayConversation(){
        this.hideVoiceOverlay();
    }
}

// Global function for onclick handlers in HTML
function askSampleQuestion(question) {
    const messageInput = document.getElementById('questionInput');
    if (messageInput && window.legalAssistant) {
        messageInput.value = question;
        window.legalAssistant.sendMessage();
    }
}

// Initialize the application
document.addEventListener('DOMContentLoaded', async () => {
    const app = new LegalAssistant();
    window.legalAssistant = app; // Make it globally accessible
    window.chatInterface = app; // Also available as chatInterface for HTML onclick handlers
    
    // Add global error handler
    window.addEventListener('error', (e) => {
        console.error('Global error:', e.error);
    });
    
    // Add unhandled promise rejection handler
    window.addEventListener('unhandledrejection', (e) => {
        console.error('Unhandled promise rejection:', e.reason);
    });
    
    // Focus on input when page loads
    setTimeout(() => {
        const messageInput = document.getElementById('questionInput');
        if (messageInput) {
            messageInput.focus();
        }
    }, 500);
    
    // Cleanup on page unload
    window.addEventListener('beforeunload', () => {
        if (app.transcriptionEventSource) {
            app.transcriptionEventSource.close();
        }
        if (app.isRecording) {
            app.stopVoiceRecording();
        }
    });
});
