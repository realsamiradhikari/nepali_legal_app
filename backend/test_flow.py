#!/usr/bin/env python3
"""
Test proper conversation flow and memory ordering
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_conversation_flow():
    """Test realistic conversation flow"""
    print("=== Testing Conversation Flow ===")
    
    from main import chat_db, get_conversation_context
    
    # Create session and simulate real conversation
    session_id = chat_db.create_session("Flow Test")
    
    # Conversation 1
    chat_db.add_message(session_id, "user", "What is Nepal's Constitution?")
    chat_db.add_message(session_id, "assistant", "Nepal's Constitution was adopted on September 20, 2015. It established Nepal as a federal democratic republic.")
    
    # Conversation 2
    chat_db.add_message(session_id, "user", "When was it promulgated?")
    chat_db.add_message(session_id, "assistant", "The Constitution was promulgated on September 20, 2015, replacing the Interim Constitution of 2007.")
    
    # Conversation 3 - This should reference previous context
    chat_db.add_message(session_id, "user", "What about the previous constitution I asked about?")
    
    print("\n--- Full conversation history ---")
    all_messages = chat_db.get_session_messages(session_id)
    for i, msg in enumerate(all_messages, 1):
        print(f"{i}. {msg['role']}: {msg['content']}")
    
    print("\n--- Recent messages (raw) ---")
    recent = chat_db.get_recent_messages(session_id, limit=5)
    for i, msg in enumerate(recent, 1):
        print(f"{i}. {msg['role']}: {msg['content']}")
    
    print("\n--- Formatted context ---")
    context = get_conversation_context(session_id, max_messages=4)
    print(context)
    
    print("\n--- Testing context with different limits ---")
    for limit in [2, 4, 6]:
        ctx = get_conversation_context(session_id, max_messages=limit)
        print(f"\nLimit {limit}:")
        print(ctx)
    
    # Cleanup
    chat_db.delete_session(session_id)

def test_memory_in_question():
    """Test how memory is actually used in question processing"""
    print("\n=== Testing Memory in Question Processing ===")
    
    from main import chat_db, get_conversation_context, legal_assistant
    
    # Create session and build context
    session_id = chat_db.create_session("Question Test")
    
    # Add some conversation history
    chat_db.add_message(session_id, "user", "Tell me about Nepal's federal structure")
    chat_db.add_message(session_id, "assistant", "Nepal is divided into 7 provinces under the federal system established by the 2015 Constitution.")
    chat_db.add_message(session_id, "user", "How many provinces did you mention?")
    
    # Now test how context is built before asking a question
    print("Context before new question:")
    context = get_conversation_context(session_id)
    print(f"'{context}'")
    
    print(f"\nContext length: {len(context)} characters")
    print(f"Context preview:\n{context[:200]}...")
    
    # Test how this would be passed to the AI
    new_question = "Can you clarify that number?"
    question_with_context = f"Previous conversation:\n{context}\n\nCurrent user question: {new_question}"
    
    print(f"\nFull question with context:\n{question_with_context}")
    
    # Cleanup
    chat_db.delete_session(session_id)

if __name__ == "__main__":
    test_conversation_flow()
    test_memory_in_question()
