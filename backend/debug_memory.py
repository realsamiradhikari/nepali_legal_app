#!/usr/bin/env python3
"""
Detailed diagnosis of memory issues
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_memory_detailed():
    """Detailed test of memory components"""
    print("=== Detailed Memory Diagnosis ===")
    
    # Test 1: Check if chat_db is available
    try:
        from main import chat_db, CHAT_DB_AVAILABLE
        print(f"CHAT_DB_AVAILABLE: {CHAT_DB_AVAILABLE}")
        print(f"chat_db instance: {chat_db}")
        print(f"chat_db type: {type(chat_db)}")
    except Exception as e:
        print(f"Error importing chat_db: {e}")
        return
    
    # Test 2: Create test session
    if not CHAT_DB_AVAILABLE:
        print("Chat DB not available - stopping test")
        return
    
    session_id = chat_db.create_session("Debug Session")
    print(f"Created session: {session_id}")
    
    # Test 3: Add messages
    chat_db.add_message(session_id, "user", "Test message 1")
    chat_db.add_message(session_id, "assistant", "Test response 1")
    chat_db.add_message(session_id, "user", "Test message 2")
    
    # Test 4: Check recent messages directly
    recent = chat_db.get_recent_messages(session_id, limit=5)
    print(f"Recent messages count: {len(recent)}")
    for msg in recent:
        print(f"  - {msg['role']}: {msg['content']}")
    
    # Test 5: Test get_conversation_context function
    try:
        from main import get_conversation_context, MEMORY_SIZE, MAX_CONTEXT_LENGTH
        print(f"MEMORY_SIZE: {MEMORY_SIZE}")
        print(f"MAX_CONTEXT_LENGTH: {MAX_CONTEXT_LENGTH}")
        
        context = get_conversation_context(session_id, max_messages=3)
        print(f"Context result: '{context}'")
        print(f"Context length: {len(context)}")
        
        if not context:
            print("WARNING: get_conversation_context returned empty string!")
            # Debug step by step
            print("\nDebugging step by step:")
            print(f"1. session_id: {session_id}")
            print(f"2. CHAT_DB_AVAILABLE: {CHAT_DB_AVAILABLE}")
            print(f"3. chat_db: {chat_db}")
            
            recent_debug = chat_db.get_recent_messages(session_id, limit=3)
            print(f"4. recent_messages: {recent_debug}")
            
    except Exception as e:
        print(f"Error testing get_conversation_context: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 6: Check if context is being used in ask_question
    print("\n--- Testing ask_question integration ---")
    try:
        from main import legal_assistant
        
        # Simulate the request flow
        print("Simulating conversation flow...")
        print("1. Getting context before asking question...")
        
        # Check how context is built in actual flow
        history_str = get_conversation_context(session_id)
        print(f"History string: '{history_str}'")
        
    except Exception as e:
        print(f"Error in ask_question integration test: {e}")
    
    # Cleanup
    try:
        chat_db.delete_session(session_id)
        print("Cleaned up test session")
    except:
        pass

if __name__ == "__main__":
    test_memory_detailed()
