#!/usr/bin/env python3
"""
Test script to diagnose memory issues in the legal assistant
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chat_db import ChatHistoryDB
import json

def test_chat_db():
    """Test the chat database functionality"""
    print("Testing ChatHistoryDB...")
    
    # Initialize database
    chat_db = ChatHistoryDB("test_chat.db")
    
    # Create a session
    session_id = chat_db.create_session("Test Memory Session")
    print(f"Created session: {session_id}")
    
    # Add some messages
    chat_db.add_message(session_id, "user", "What is Nepal's Constitution?")
    chat_db.add_message(session_id, "assistant", "Nepal's Constitution was adopted on September 20, 2015.")
    chat_db.add_message(session_id, "user", "When was it promulgated?")
    chat_db.add_message(session_id, "assistant", "It was promulgated on September 20, 2015.")
    chat_db.add_message(session_id, "user", "What about the previous question I asked?")
    
    # Test recent messages retrieval
    print("\n--- Testing get_recent_messages ---")
    recent_messages = chat_db.get_recent_messages(session_id, limit=5)
    print(f"Retrieved {len(recent_messages)} recent messages:")
    for i, msg in enumerate(recent_messages):
        print(f"  {i+1}. {msg['role']}: {msg['content'][:50]}...")
    
    # Test session messages
    print("\n--- Testing get_session_messages ---")
    all_messages = chat_db.get_session_messages(session_id)
    print(f"Retrieved {len(all_messages)} total messages:")
    for i, msg in enumerate(all_messages):
        print(f"  {i+1}. {msg['role']}: {msg['content'][:50]}...")
    
    return session_id, chat_db

def test_memory_context():
    """Test the memory context formatting"""
    print("\n=== Testing Memory Context ===")
    
    session_id, chat_db = test_chat_db()
    
    # Import the context function from main
    from main import get_conversation_context, format_conversation_history
    
    # Test context formatting
    context = get_conversation_context(session_id, max_messages=3)
    print(f"\n--- Conversation Context (last 3 messages) ---")
    print(context)
    
    # Test with different limits
    context_all = get_conversation_context(session_id)
    print(f"\n--- Full Conversation Context ---")
    print(context_all)
    
    # Test format_conversation_history function
    recent_messages = chat_db.get_recent_messages(session_id, limit=5)
    formatted = format_conversation_history(recent_messages, max_messages=3)
    print(f"\n--- Formatted History ---")
    print(formatted)
    
    # Cleanup
    os.remove("test_chat.db")

def test_memory_integration():
    """Test memory integration with the legal assistant"""
    print("\n=== Testing Memory Integration ===")
    
    try:
        from main import legal_assistant, CHAT_DB_AVAILABLE
        
        if not CHAT_DB_AVAILABLE:
            print("Chat DB not available - memory tests skipped")
            return
        
        print("Memory integration test would require full system...")
        print("Check these potential issues:")
        print("1. Session ID persistence across requests")
        print("2. History context being passed to AI model")
        print("3. Message ordering and context length")
        print("4. Cache conflicts with memory")
        
    except Exception as e:
        print(f"Error testing memory integration: {e}")

if __name__ == "__main__":
    test_memory_context()
    test_memory_integration()
