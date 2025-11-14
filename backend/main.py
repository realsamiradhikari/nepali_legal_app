from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import sys
import os
import asyncio
from concurrent.futures import ThreadPoolExecutor
import functools
import json

# Add the current directory to path to import our modules
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

# Configuration constants
MEMORY_SIZE = int(os.getenv("MEMORY_SIZE", "10"))  # Number of recent messages to remember
MAX_CONTEXT_LENGTH = int(os.getenv("MAX_CONTEXT_LENGTH", "300"))  # Max characters per message in context

# Try to import optional dependencies
try:
    from vector import retriever
    from langchain_ollama import OllamaLLM
    from langchain.chains import RetrievalQA
    from langchain.prompts import PromptTemplate
    from langchain.callbacks.base import BaseCallbackHandler
    LANGCHAIN_AVAILABLE = True
except ImportError as e:
    print(f"LangChain not available: {e}")
    LANGCHAIN_AVAILABLE = False
    retriever = None

try:
    from chat_db import ChatHistoryDB
    chat_db = ChatHistoryDB()
    CHAT_DB_AVAILABLE = True
except ImportError:
    print("Chat database not available")
    CHAT_DB_AVAILABLE = False
    chat_db = None

try:
    from voice_assistant import get_voice_assistant
    VOICE_ASSISTANT_AVAILABLE = True
except ImportError:
    print("Voice assistant not available")
    VOICE_ASSISTANT_AVAILABLE = False
    def get_voice_assistant():
        return None

try:
    from kokoro_tts import get_kokoro_tts, cleanup_kokoro_tts
    KOKORO_TTS_AVAILABLE = True
except ImportError:
    print("Kokoro TTS not available")
    KOKORO_TTS_AVAILABLE = False
    def get_kokoro_tts():
        return None
    def cleanup_kokoro_tts():
        pass

from typing import List, Dict, Any, Optional
import logging
import time

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class QuestionRequest(BaseModel):
    question: str
    session_id: Optional[str] = None

class StreamQuestionRequest(BaseModel):
    question: str
    session_id: Optional[str] = None

class ChatSessionRequest(BaseModel):
    title: Optional[str] = None

class UpdateSessionRequest(BaseModel):
    title: str

class QuestionResponse(BaseModel):
    question: str
    answer: str
    sources: List[Dict[str, Any]]
    success: bool
    error: str = None
    session_id: Optional[str] = None

class StreamingCallbackHandler(BaseCallbackHandler):
    """Callback handler for streaming LLM responses"""
    def __init__(self):
        self.tokens = []
        
    def on_llm_new_token(self, token: str, **kwargs) -> None:
        self.tokens.append(token)

class MockLegalAssistant:
    """Mock legal assistant when LangChain is not available"""
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.response_cache = {}
    
    async def ask_question_async(self, question: str) -> QuestionResponse:
        """Mock async question processing"""
        await asyncio.sleep(1)  # Simulate processing time
        
        mock_answer = f"I understand you're asking about: '{question}'. However, the full legal AI system is not currently available. This is a demonstration of the conversation mode interface. In the full system, I would provide detailed information about Nepal's Constitution and legal framework."
        
        return QuestionResponse(
            question=question,
            answer=mock_answer,
            sources=[],
            success=True
        )

class LegalAssistant:
    def __init__(self):
        self.qa_chain = None
        self.llm = None
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.response_cache = {}
        if LANGCHAIN_AVAILABLE:
            self.setup_qa_chain()
    
    def setup_qa_chain(self):
        """Set up the question-answering chain with optimizations"""
        try:
            # Initialize the LLM with connection pooling and optimizations
            self.llm = OllamaLLM(
                model="qwen3:4b",
                base_url="http://localhost:11434",
                # Add connection optimizations
                keep_alive=True,
                num_ctx=2048,  # Reduced context window for faster processing
                temperature=0.1,  # Lower temperature for more consistent responses
            )
            
            # Create a conversational prompt template that handles history
            prompt_template = """
You are a knowledgeable legal assistant specializing in Nepal's Constitution and legal framework. 
Provide accurate, helpful answers based on the provided context.

{context}

Question: {question}

Instructions:
- Answer directly and factually
- Reference specific articles/sections when applicable
- If the question refers to previous parts of our conversation, use that context
- If context is insufficient, state clearly what information is missing
- Keep responses concise and helpful
- Focus on the legal aspects of Nepal's Constitution

Answer:"""
            
            PROMPT = PromptTemplate(
                template=prompt_template, 
                input_variables=["context", "question"]
            )
            
            # Create the QA chain with optimizations
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                chain_type_kwargs={"prompt": PROMPT},
                return_source_documents=True
            )
            
            logger.info("QA chain setup completed successfully with optimizations")
            
        except Exception as e:
            logger.error(f"Error setting up QA chain: {str(e)}")
            raise e
    
    async def ask_question_async(self, question: str, history: Optional[str] = None) -> QuestionResponse:
        """Async wrapper for question processing"""
        if not LANGCHAIN_AVAILABLE or not self.qa_chain:
            # Use mock assistant
            mock_assistant = MockLegalAssistant()
            return await mock_assistant.ask_question_async(question)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.executor, functools.partial(self.ask_question, question, history))
    
    def ask_question(self, question: str, history: Optional[str] = None) -> QuestionResponse:
        """Ask a question and get an answer with optimizations"""
        try:
            if not self.qa_chain:
                raise HTTPException(status_code=500, detail="QA chain not initialized")
            
            # Check cache first
            cache_key = question.lower().strip()
            if cache_key in self.response_cache:
                logger.info(f"Returning cached response for: {question[:50]}...")
                cached_response = self.response_cache[cache_key]
                cached_response.question = question  # Update with original question
                return cached_response
            
            logger.info(f"Processing question: {question}")
            start_time = time.time()
            
            # Incorporate conversation history for better context understanding
            question_for_model = question
            if history and history.strip():
                # Create a more natural conversation context
                question_for_model = f"""
{history}

Current question: {question}

Please answer the current question, considering our previous conversation if relevant."""
            
            # Optimized retry logic with shorter delays
            max_retries = 2  # Reduced from 3
            for attempt in range(max_retries):
                try:
                    result = self.qa_chain.invoke({"query": question_for_model})
                    break
                except Exception as e:
                    logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
                    if attempt == max_retries - 1:
                        raise e
                    # Shorter wait time
                    time.sleep(0.5)  # Reduced from 2 seconds
            
            # Format source documents (limit to top 3 for speed)
            sources = []
            for i, doc in enumerate(result['source_documents'][:3], 1):  # Limited to 3 sources
                sources.append({
                    "id": i,
                    "chunk_id": doc.metadata.get('chunk_id', 'Unknown'),
                    "source": doc.metadata.get('source', 'Unknown'),
                    "preview": doc.page_content[:150] + "..." if len(doc.page_content) > 150 else doc.page_content
                })
            
            response = QuestionResponse(
                question=question,
                answer=result['result'],
                sources=sources,
                success=True
            )
            
            # Cache the response
            self.response_cache[cache_key] = response
            
            # Limit cache size to prevent memory issues
            if len(self.response_cache) > 50:
                # Remove oldest entries
                oldest_key = next(iter(self.response_cache))
                del self.response_cache[oldest_key]
            
            processing_time = time.time() - start_time
            logger.info(f"Question processed in {processing_time:.2f} seconds")
            
            return response
            
        except Exception as e:
            logger.error(f"Error processing question: {str(e)}")
            return QuestionResponse(
                question=question,
                answer="I apologize, but I'm experiencing technical difficulties at the moment. This could be due to the AI model being overloaded. Please try asking a simpler question or try again in a few moments.",
                sources=[],
                success=False,
                error=str(e)
            )

def format_conversation_history(messages: List[Dict[str, Any]], max_messages: int = 10) -> str:
    """Format the last N messages into a compact history string.
    Excludes system/meta content. Each line is Role: truncated content.
    """
    if not messages:
        return ""
    
    # Take only the most recent messages if more than max_messages
    recent = messages[-max_messages:] if len(messages) > max_messages else messages
    formatted_lines = []
    
    for i, m in enumerate(recent):
        role = m.get('role', 'user')
        content = (m.get('content') or '').strip().replace('\n', ' ')
        
        # Truncate long messages but keep important context
        if len(content) > 200:
            content = content[:200] + '...'
        
        # Add message number for context tracking
        formatted_lines.append(f"[{i+1}] {role.capitalize()}: {content}")
    
    return "\n".join(formatted_lines)

def get_conversation_context(session_id: str, max_messages: int = None) -> str:
    """Get formatted conversation context for AI processing"""
    if not CHAT_DB_AVAILABLE or not session_id:
        return ""
    
    # Use configuration default if not specified
    if max_messages is None:
        max_messages = MEMORY_SIZE
    
    try:
        # Get recent messages - they come in chronological order (oldest first)
        recent_messages = chat_db.get_recent_messages(session_id, limit=max_messages)
        if not recent_messages:
            return ""
        
        logger.info(f"Using conversation memory: {len(recent_messages)} messages from session {session_id[:8]}...")
        
        # Format conversation in proper chronological order for AI understanding
        context_lines = ["Recent conversation history:"]
        
        # Process messages in chronological order (the way they were received)
        for i, msg in enumerate(recent_messages):
            role = msg.get('role', 'user')
            content = (msg.get('content') or '').strip()
            
            # Clean up any AI thinking tags or meta content
            if content.startswith('<think>'):
                # Extract the actual response after thinking
                parts = content.split('</think>')
                if len(parts) > 1:
                    content = parts[1].strip()
                else:
                    content = content.replace('<think>', '').strip()
            
            # Keep more content for recent messages using config
            if len(content) > MAX_CONTEXT_LENGTH:
                content = content[:MAX_CONTEXT_LENGTH] + '...'
            
            # Number the exchanges for clarity
            exchange_num = (i // 2) + 1 if role == 'user' else ((i + 1) // 2)
            context_lines.append(f"{role.capitalize()}: {content}")
        
        return "\n".join(context_lines)
    
    except Exception as e:
        logger.warning(f"Error getting conversation context: {e}")
        return ""

# Initialize the legal assistant
legal_assistant = LegalAssistant()

app = FastAPI(
    title="Nepal Legal Assistant API",
    description="AI-powered legal assistant for Nepal's Constitution and legal framework",
    version="1.0.0"
)

# CORS middleware with more specific configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000", "*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "frontend", "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "..", "frontend", "templates"))

@app.get("/")
async def home(request: Request):
    """Serve the main page"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/conversation")
async def conversation_page(request: Request):
    """Serve the conversation mode page"""
    return templates.TemplateResponse("conversation.html", {"request": request})

@app.post("/api/ask", response_model=QuestionResponse)
async def ask_question(request: QuestionRequest):
    """Ask a legal question with async processing"""
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    # Create session if not provided and chat DB is available
    session_id = request.session_id
    if not session_id and CHAT_DB_AVAILABLE:
        session_id = chat_db.create_session()
        # Generate title from first question
        title = request.question[:50] + "..." if len(request.question) > 50 else request.question
        chat_db.update_session_title(session_id, title)
    # Build conversation history BEFORE adding current question
    history_str = ""
    if CHAT_DB_AVAILABLE and session_id:
        # Use the enhanced context function for better memory
        history_str = get_conversation_context(session_id)

    # Save current user message
    if CHAT_DB_AVAILABLE and session_id:
        chat_db.add_message(session_id, "user", request.question)

    # Use async processing with history
    response = await legal_assistant.ask_question_async(request.question, history=history_str)
    
    # Save assistant message if chat DB is available
    if CHAT_DB_AVAILABLE and session_id and response.success:
        clean_answer = clean_ai_answer(response.answer)
        chat_db.add_message(session_id, "assistant", clean_answer, response.sources)
    
    # Return response even if there was an error, but with a user-friendly message
    if not response.success:
        error_message = "I apologize, but I'm experiencing technical difficulties right now. This might be due to the AI model being overloaded or restarting. Please try again in a few moments."
        if CHAT_DB_AVAILABLE and session_id:
            chat_db.add_message(session_id, "assistant", error_message)
        return QuestionResponse(
            question=request.question,
            answer=error_message,
            sources=[],
            success=False,
            error="Service temporarily unavailable",
            session_id=session_id
        )
    
    # Add session_id to response
    response.session_id = session_id
    return response

@app.post("/api/ask/stream")
async def ask_question_stream(request: StreamQuestionRequest):
    """Ask a legal question with streaming response"""
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    # Create session if not provided
    session_id = request.session_id
    if not session_id:
        session_id = chat_db.create_session()
        # Generate title from first question
        title = request.question[:50] + "..." if len(request.question) > 50 else request.question
        chat_db.update_session_title(session_id, title)
    # Build conversation history BEFORE adding current question
    history_str = ""
    if CHAT_DB_AVAILABLE and session_id:
        # Use the enhanced context function for better memory
        history_str = get_conversation_context(session_id)

    # Save user message
    chat_db.add_message(session_id, "user", request.question)
    
    async def generate_response():
        try:
            # Get relevant documents
            docs = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: retriever.get_relevant_documents(request.question)
            )
            
            # Prepare context
            context = "\n\n".join([doc.page_content for doc in docs])
            sources = [doc.page_content[:200] + "..." for doc in docs]
            
            # Send initial metadata
            initial_data = {
                "type": "metadata",
                "session_id": session_id,
                "sources": sources
            }
            yield f"data: {json.dumps(initial_data)}\n\n"
            
            # Create streaming callback
            streaming_handler = StreamingCallbackHandler()
            
            # Configure LLM for streaming
            streaming_llm = OllamaLLM(
                model="llama3:8b",
                temperature=0.1,
                num_ctx=2048,
                callbacks=[streaming_handler]
            )
            
            # Prepare prompt
            prompt_template = """
You are a knowledgeable legal assistant specializing in Nepal's Constitution and legal framework. 
Provide accurate, helpful answers based on the provided context.

Context:
{context}

Question: {question}

Please provide a clear, accurate answer in a helpful tone. If the question is not related to Nepal's legal framework, 
politely redirect the conversation to legal topics you can help with.
"""
            
            prompt = PromptTemplate(
                template=prompt_template,
                input_variables=["context", "question"]
            )
            
            # Format the prompt
            # Append short history to question to give conversational context
            conversational_question = request.question
            if history_str:
                conversational_question = (
                    "Contextual conversation so far:\n" + history_str +
                    "\n\nCurrent user question: " + request.question
                )
            formatted_prompt = prompt.format(
                context=context,
                question=conversational_question
            )
            
            # Stream the response
            full_response = ""
            async for token in streaming_llm.astream(formatted_prompt):
                full_response += token
                token_data = {
                    "type": "token",
                    "content": token
                }
                yield f"data: {json.dumps(token_data)}\n\n"
            
            # Send completion signal
            completion_data = {
                "type": "complete",
                "full_response": full_response
            }
            yield f"data: {json.dumps(completion_data)}\n\n"
            
            # Save assistant message to database
            chat_db.add_message(session_id, "assistant", clean_ai_answer(full_response), sources)
            
        except Exception as e:
            logger.error(f"Streaming error: {str(e)}")
            error_data = {
                "type": "error",
                "message": "Sorry, I encountered an error while processing your question."
            }
            yield f"data: {json.dumps(error_data)}\n\n"
    
    return StreamingResponse(
        generate_response(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream"
        }
    )

# Chat History Endpoints
@app.post("/api/sessions")
async def create_session(request: ChatSessionRequest):
    """Create a new chat session"""
    if not CHAT_DB_AVAILABLE:
        return {"session_id": "mock_session", "message": "Chat history not available"}
    
    session_id = chat_db.create_session(request.title)
    return {"session_id": session_id, "message": "Session created successfully"}

@app.get("/api/sessions")
async def get_sessions():
    """Get all chat sessions"""
    if not CHAT_DB_AVAILABLE:
        return {"sessions": []}
    
    sessions = chat_db.get_sessions()
    return {"sessions": sessions}

@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(session_id: str):
    """Get all messages from a specific session"""
    if not CHAT_DB_AVAILABLE:
        return {"messages": [], "session_id": session_id}
    
    messages = chat_db.get_session_messages(session_id)
    return {"messages": messages, "session_id": session_id}

@app.get("/api/sessions/{session_id}/memory")
async def get_session_memory(session_id: str, limit: int = 10):
    """Get recent messages for memory/context (limited to last N messages)"""
    if not CHAT_DB_AVAILABLE:
        return {"memory": [], "session_id": session_id, "limit": limit}
    
    # Get recent messages for memory purposes
    recent_messages = chat_db.get_recent_messages(session_id, limit=limit)
    formatted_history = format_conversation_history(recent_messages, max_messages=limit)
    
    return {
        "memory": recent_messages,
        "formatted_history": formatted_history,
        "session_id": session_id,
        "limit": limit,
        "count": len(recent_messages)
    }

@app.post("/api/conversation/voice")
async def voice_conversation():
    """Complete voice conversation flow: record -> transcribe -> get answer -> speak"""
    try:
        if not VOICE_ASSISTANT_AVAILABLE:
            raise HTTPException(status_code=501, detail="Voice assistant not available in this demo")
        
        voice_assistant = get_voice_assistant()
        kokoro_tts = get_kokoro_tts() if KOKORO_TTS_AVAILABLE else None
        
        if not voice_assistant:
            raise HTTPException(status_code=500, detail="Voice assistant not available")
        
        # Stop any ongoing TTS first
        if kokoro_tts:
            kokoro_tts.stop_speaking()
            await asyncio.sleep(0.3)
        
        # Force stop and cleanup any existing recording
        try:
            if voice_assistant.is_voice_recording_active():
                voice_assistant.stop_voice_recording()
                await asyncio.sleep(0.5)
            
            # Additional cleanup
            voice_assistant.cleanup_recording()
            await asyncio.sleep(0.3)
            
        except Exception as cleanup_error:
            logger.warning(f"Cleanup warning: {cleanup_error}")
        
        # Start new recording with retry mechanism
        max_retries = 3
        for attempt in range(max_retries):
            try:
                success = voice_assistant.start_recording()
                if success:
                    break
                else:
                    logger.warning(f"Recording start attempt {attempt + 1} failed")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(0.5)
                    
            except Exception as e:
                logger.warning(f"Recording attempt {attempt + 1} error: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.5)
                else:
                    raise e
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to start recording after multiple attempts")
        
        return {
            "success": True,
            "message": "Recording started - speak your question",
            "recording": True,
            "conversation_mode": True
        }
        
    except Exception as e:
        logger.error(f"Voice conversation start error: {str(e)}")
        # Force cleanup on error
        try:
            voice_assistant = get_voice_assistant()
            if voice_assistant:
                voice_assistant.cleanup_recording()
        except:
            pass
        raise HTTPException(status_code=500, detail=f"Voice conversation error: {str(e)}")

@app.post("/api/conversation/process")
async def process_voice_conversation():
    """Process recorded voice and return complete response with auto-TTS"""
    try:
        if not VOICE_ASSISTANT_AVAILABLE:
            # For demo purposes, return a mock response
            return {
                "success": True,
                "message": "Demo mode - voice conversation processed",
                "recording": False,
                "user_text": "This is a demo of voice conversation mode",
                "ai_response": "Voice conversation mode is working! In the full version, I would transcribe your speech, process your legal question, and speak the response back to you automatically.",
                "sources": [],
                "tts_speaking": False,
                "conversation_mode": True
            }
        
        voice_assistant = get_voice_assistant()
        kokoro_tts = get_kokoro_tts() if KOKORO_TTS_AVAILABLE else None
        
        if not voice_assistant:
            raise HTTPException(status_code=500, detail="Voice assistant not available")
        
        # Stop recording and get transcription
        if not voice_assistant.is_voice_recording_active():
            return {
                "success": False,
                "message": "No recording in progress",
                "recording": False
            }
        
        transcribed_text = voice_assistant.stop_recording_and_transcribe()
        
        if not transcribed_text or transcribed_text.strip() == "":
            return {
                "success": False,
                "message": "No speech detected. Please try again.",
                "recording": False,
                "text": ""
            }
        
        # Get AI response
        response = await legal_assistant.ask_question_async(transcribed_text)
        
        # Automatically speak the response if TTS is available and enabled
        if kokoro_tts and kokoro_tts.is_tts_enabled() and response.success:
            kokoro_tts.speak_text(response.answer)
        
        return {
            "success": True,
            "message": "Voice conversation processed",
            "recording": False,
            "user_text": transcribed_text,
            "ai_response": response.answer,
            "sources": response.sources,
            "tts_speaking": kokoro_tts.is_speaking if kokoro_tts else False,
            "conversation_mode": True
        }
        
    except Exception as e:
        logger.error(f"Voice conversation process error: {str(e)}")
        # Force cleanup
        if VOICE_ASSISTANT_AVAILABLE:
            try:
                voice_assistant = get_voice_assistant()
                if voice_assistant:
                    voice_assistant.cleanup_recording()
            except:
                pass
        raise HTTPException(status_code=500, detail=f"Voice conversation error: {str(e)}")

@app.post("/api/conversation/stop")
async def stop_voice_conversation():
    """Stop conversation mode and cleanup"""
    try:
        voice_assistant = get_voice_assistant() if VOICE_ASSISTANT_AVAILABLE else None
        kokoro_tts = get_kokoro_tts() if KOKORO_TTS_AVAILABLE else None
        
        # Stop recording if active
        if voice_assistant and voice_assistant.is_voice_recording_active():
            voice_assistant.stop_voice_recording()
        
        # Stop TTS if speaking
        if kokoro_tts:
            kokoro_tts.stop_speaking()
        
        return {
            "success": True,
            "message": "Conversation mode stopped",
            "recording": False,
            "conversation_mode": False
        }
        
    except Exception as e:
        logger.error(f"Stop conversation error: {str(e)}")
        return {
            "success": False,
            "message": f"Error stopping conversation: {str(e)}",
            "recording": False,
            "conversation_mode": False
        }

@app.put("/api/sessions/{session_id}")
async def update_session(session_id: str, request: UpdateSessionRequest):
    """Update session title"""
    chat_db.update_session_title(session_id, request.title)
    return {"message": "Session updated successfully"}

@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a chat session"""
    chat_db.delete_session(session_id)
    return {"message": "Session deleted successfully"}

# Configuration Endpoints
@app.get("/api/config/memory")
async def get_memory_config():
    """Get current memory configuration"""
    return {
        "memory_size": MEMORY_SIZE,
        "max_context_length": MAX_CONTEXT_LENGTH,
        "description": f"Remembers last {MEMORY_SIZE} messages, up to {MAX_CONTEXT_LENGTH} characters each"
    }

class MemoryConfigRequest(BaseModel):
    memory_size: Optional[int] = None
    max_context_length: Optional[int] = None

@app.post("/api/config/memory")
async def update_memory_config(request: MemoryConfigRequest):
    """Update memory configuration (session-based, resets on restart)"""
    global MEMORY_SIZE, MAX_CONTEXT_LENGTH
    
    if request.memory_size is not None:
        if 1 <= request.memory_size <= 50:  # Reasonable limits
            MEMORY_SIZE = request.memory_size
        else:
            raise HTTPException(status_code=400, detail="Memory size must be between 1 and 50")
    
    if request.max_context_length is not None:
        if 50 <= request.max_context_length <= 1000:  # Reasonable limits
            MAX_CONTEXT_LENGTH = request.max_context_length
        else:
            raise HTTPException(status_code=400, detail="Max context length must be between 50 and 1000")
    
    return {
        "memory_size": MEMORY_SIZE,
        "max_context_length": MAX_CONTEXT_LENGTH,
        "message": "Memory configuration updated successfully"
    }

@app.get("/api/search")
async def search_messages(q: str, limit: int = 20):
    """Search messages by content"""
    results = chat_db.search_messages(q, limit)
    return {"results": results, "query": q}

# Voice Assistant Endpoints
@app.post("/api/voice/speak")
async def speak_text(request: dict):
    """Convert text to speech using Kokoro TTS"""
    try:
        text = request.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        kokoro_tts = get_kokoro_tts()
        if not kokoro_tts:
            raise HTTPException(status_code=500, detail="Kokoro TTS not available")
        
        if not kokoro_tts.is_tts_enabled():
            return {
                "success": False,
                "message": "TTS is disabled",
                "text": text
            }
        
        success = kokoro_tts.speak_text(text)
        
        return {
            "success": success,
            "message": "Text-to-speech initiated" if success else "TTS failed",
            "text": text
        }
        
    except Exception as e:
        logger.error(f"Kokoro TTS error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"TTS error: {str(e)}")

@app.post("/api/voice/tts/toggle")
async def toggle_tts():
    """Toggle TTS on/off"""
    try:
        kokoro_tts = get_kokoro_tts()
        if not kokoro_tts:
            raise HTTPException(status_code=500, detail="Kokoro TTS not available")
        
        # Toggle enabled state
        current_state = kokoro_tts.is_tts_enabled()
        kokoro_tts.set_enabled(not current_state)
        new_state = kokoro_tts.is_tts_enabled()
        
        return {
            "success": True,
            "enabled": new_state,
            "message": f"TTS {'enabled' if new_state else 'disabled'}"
        }
        
    except Exception as e:
        logger.error(f"TTS toggle error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"TTS toggle error: {str(e)}")

@app.post("/api/voice/tts/stop")
async def stop_tts():
    """Stop current TTS playback"""
    try:
        kokoro_tts = get_kokoro_tts()
        if not kokoro_tts:
            raise HTTPException(status_code=500, detail="Kokoro TTS not available")
        
        kokoro_tts.stop_speaking()
        
        return {
            "success": True,
            "message": "TTS playback stopped"
        }
        
    except Exception as e:
        logger.error(f"TTS stop error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"TTS stop error: {str(e)}")

@app.get("/api/voice/tts/voices")
async def get_tts_voices():
    """Get available TTS voices"""
    try:
        kokoro_tts = get_kokoro_tts()
        if not kokoro_tts:
            raise HTTPException(status_code=500, detail="Kokoro TTS not available")
        
        voices = kokoro_tts.get_available_voices()
        current_voice = kokoro_tts.voice
        
        return {
            "voices": voices,
            "current_voice": current_voice,
            "success": True
        }
        
    except Exception as e:
        logger.error(f"Get voices error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Get voices error: {str(e)}")

@app.post("/api/voice/tts/voice")
async def set_tts_voice(request: dict):
    """Set TTS voice"""
    try:
        voice = request.get("voice", "").strip()
        if not voice:
            raise HTTPException(status_code=400, detail="Voice name cannot be empty")
        
        kokoro_tts = get_kokoro_tts()
        if not kokoro_tts:
            raise HTTPException(status_code=500, detail="Kokoro TTS not available")
        
        success = kokoro_tts.set_voice(voice)
        
        return {
            "success": success,
            "voice": voice,
            "message": f"Voice set to {voice}" if success else f"Voice {voice} not available"
        }
        
    except Exception as e:
        logger.error(f"Set voice error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Set voice error: {str(e)}")

@app.post("/api/voice/start-recording")
async def start_voice_recording():
    """Start voice recording for speech-to-text with manual control (like ChatGPT)"""
    try:
        voice_assistant = get_voice_assistant()
        if not voice_assistant:
            raise HTTPException(status_code=500, detail="Voice assistant not available")
        
        # Force stop any existing recording
        if voice_assistant.is_voice_recording_active():
            voice_assistant.stop_voice_recording()
            await asyncio.sleep(0.3)
        
        # Start recording
        success = voice_assistant.start_recording()
        
        if success:
            return {
                "success": True,
                "message": "Voice recording started",
                "recording": True
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to start recording")
        
    except Exception as e:
        logger.error(f"Voice recording start error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Voice recording error: {str(e)}")

@app.post("/api/voice/stop-recording")
async def stop_voice_recording():
    """Stop voice recording and return transcribed text (like ChatGPT)"""
    try:
        voice_assistant = get_voice_assistant()
        if not voice_assistant:
            raise HTTPException(status_code=500, detail="Voice assistant not available")
        
        if not voice_assistant.is_voice_recording_active():
            return {
                "success": False,
                "message": "No recording in progress",
                "recording": False,
                "text": ""
            }
        
        # Stop recording and get transcription
        transcribed_text = voice_assistant.stop_recording_and_transcribe()
        
        return {
            "success": True,
            "message": "Voice recording stopped and transcribed",
            "recording": False,
            "text": transcribed_text
        }
        
    except Exception as e:
        logger.error(f"Voice recording stop error: {str(e)}")
        # Force cleanup
        try:
            voice_assistant = get_voice_assistant()
            if voice_assistant:
                voice_assistant.cleanup_recording()
        except:
            pass
        raise HTTPException(status_code=500, detail=f"Voice recording error: {str(e)}")

@app.get("/api/voice/status")
async def get_voice_status():
    """Get voice assistant status including Kokoro TTS"""
    try:
        voice_assistant = get_voice_assistant() if VOICE_ASSISTANT_AVAILABLE else None
        kokoro_tts = get_kokoro_tts() if KOKORO_TTS_AVAILABLE else None
        
        stt_available = voice_assistant is not None
        if voice_assistant and hasattr(voice_assistant, 'model'):
            stt_available = voice_assistant.model is not None
        
        tts_available = kokoro_tts is not None
        tts_enabled = kokoro_tts.is_tts_enabled() if kokoro_tts else False
        tts_speaking = kokoro_tts.is_speaking if kokoro_tts else False
        
        return {
            "available": stt_available or tts_available,
            "recording": voice_assistant.is_voice_recording_active() if voice_assistant else False,
            "tts_available": tts_available,
            "tts_enabled": tts_enabled,
            "tts_speaking": tts_speaking,
            "stt_available": stt_available,
            "kokoro_status": kokoro_tts.get_status() if kokoro_tts else None
        }
        
    except Exception as e:
        logger.error(f"Voice status error: {str(e)}")
        return {
            "available": False,
            "recording": False,
            "tts_available": False,
            "tts_enabled": False,
            "tts_speaking": False,
            "stt_available": False,
            "error": str(e)
        }

@app.get("/api/voice/transcription-stream")
async def voice_transcription_stream():
    """SSE endpoint providing pseudo real-time transcription updates.
    We approximate streaming by periodically sampling recent audio frames.
    """
    if not VOICE_ASSISTANT_AVAILABLE:
        raise HTTPException(status_code=500, detail="Voice assistant not available")

    voice_assistant = get_voice_assistant()
    if not voice_assistant:
        raise HTTPException(status_code=500, detail="Voice assistant not initialized")

    async def event_generator():
        last_sent = ""
        while True:
            # Recording ended
            if not voice_assistant.is_voice_recording_active():
                final_text = voice_assistant.get_last_transcription()
                yield f"data: {json.dumps({'type':'complete','final_text': final_text})}\n\n"
                break

            # Attempt interim transcription every second
            try:
                if voice_assistant.accumulated_audio:
                    # Use last N chunks for a quick interim sample
                    recent = voice_assistant.accumulated_audio[-5:]
                    interim = voice_assistant.transcribe_audio_frames(recent).strip()
                    if interim and interim != last_sent:
                        last_sent = interim
                        payload = {
                            'type': 'transcription',
                            'text': interim,
                            'accumulated': voice_assistant.get_last_transcription() or interim
                        }
                        yield f"data: {json.dumps(payload)}\n\n"
            except Exception as e:
                logger.error(f"Interim transcription error: {e}")
                yield f"data: {json.dumps({'type':'error','message': str(e)})}\n\n"
                break

            # Heartbeat to keep connection alive
            yield f"data: {json.dumps({'type':'heartbeat'})}\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/api/health")
async def health_check():
    """Health check endpoint with detailed status"""
    try:
        # Test if the legal assistant is working
        if legal_assistant and legal_assistant.qa_chain:
            return {
                "status": "healthy", 
                "message": "Nepal Legal Assistant API is running",
                "qa_chain": "initialized",
                "timestamp": time.time()
            }
        else:
            return {
                "status": "degraded",
                "message": "Legal assistant not fully initialized",
                "qa_chain": "not_initialized",
                "timestamp": time.time()
            }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "message": f"Health check failed: {str(e)}",
            "timestamp": time.time()
        }

@app.get("/api/debug")
async def debug_info():
    """Debug endpoint to check system status"""
    import platform
    return {
        "system": {
            "platform": platform.system(),
            "python_version": platform.python_version(),
            "current_dir": os.getcwd(),
        },
        "legal_assistant": {
            "initialized": legal_assistant is not None,
            "qa_chain_ready": legal_assistant.qa_chain is not None if legal_assistant else False,
            "cache_size": len(legal_assistant.response_cache) if legal_assistant else 0,
        },
        "static_files": {
            "static_dir": os.path.join(os.path.dirname(__file__), "..", "frontend", "static"),
            "templates_dir": os.path.join(os.path.dirname(__file__), "..", "frontend", "templates"),
        }
    }

@app.get("/api/info")
async def get_api_info():
    """Get API information"""
    return {
        "name": "Nepal Legal Assistant API",
        "version": "1.0.0",
        "description": "AI-powered legal assistant for Nepal's Constitution and legal framework",
        "features": [
            "Constitutional law queries",
            "Legal provision search",
            "Article and section references",
            "Nepali legal framework assistance"
        ]
    }

def clean_ai_answer(answer: str) -> str:
    """Remove AI thinking tags and extra whitespace from answers."""
    import re
    # Remove <think>...</think> blocks
    answer = re.sub(r'<think>.*?</think>', '', answer, flags=re.DOTALL)
    # Remove stray <think> tags
    answer = answer.replace('<think>', '').replace('</think>', '')
    return answer.strip()

if __name__ == "__main__":
    import uvicorn
    import atexit
    
    # Register cleanup function
    atexit.register(cleanup_kokoro_tts)
    
    print("🇳🇵 Nepal Legal Assistant - Starting Server...")
    print("=" * 50)
    print("📚 Legal documents loaded successfully!")
    print("🤖 AI assistant ready!")
    print("🔊 Kokoro TTS integrated!")
    print("🌐 Web interface: http://localhost:8000")
    print("=" * 50)
    print("Press Ctrl+C to stop the server")
    print()
    
    try:
        uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
    except KeyboardInterrupt:
        print("\n🛑 Server stopping...")
        cleanup_kokoro_tts()
        print("✅ Cleanup completed")
