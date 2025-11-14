#!/usr/bin/env python3
"""
Final test of improved memory system
"""

import os
import sys
import asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_improved_memory():
    """Test the improved memory system"""
    print("=== Testing Improved Memory System ===")
    
    from main import chat_db, get_conversation_context
    
    # Create session
    session_id = chat_db.create_session("Improved Memory Test")
    
    # Test 1: Empty conversation
    context = get_conversation_context(session_id)
    print(f"1. Empty conversation context: '{context}'")
    
    # Test 2: Single exchange
    chat_db.add_message(session_id, "user", "What is Nepal's Constitution about?")
    chat_db.add_message(session_id, "assistant", "Nepal's Constitution, adopted in 2015, establishes Nepal as a federal democratic republic with seven provinces.")
    
    context = get_conversation_context(session_id)
    print(f"\n2. Single exchange context:\n{context}")
    
    # Test 3: Follow-up question that requires memory
    chat_db.add_message(session_id, "user", "How many provinces did you mention?")
    
    context = get_conversation_context(session_id)
    print(f"\n3. Follow-up context:\n{context}")
    
    # Test 4: Reference to earlier conversation
    chat_db.add_message(session_id, "assistant", "I mentioned that Nepal has seven provinces under the federal system.")
    chat_db.add_message(session_id, "user", "What year was that constitution you mentioned adopted?")
    
    context = get_conversation_context(session_id)
    print(f"\n4. Reference to earlier conversation:\n{context}")
    
    # Test 5: Very long messages (test truncation)
    long_question = "Tell me about " + "Nepal's Constitution " * 50  # Very long message
    chat_db.add_message(session_id, "user", long_question)
    
    context = get_conversation_context(session_id)
    print(f"\n5. Long message context (length: {len(context)}):\n{context[:300]}...")
    
    # Test 6: Memory limit (should only show recent messages)
    for i in range(15):
        chat_db.add_message(session_id, "user", f"Question {i+1}")
        chat_db.add_message(session_id, "assistant", f"Answer {i+1}")
    
    context = get_conversation_context(session_id)
    print(f"\n6. Memory limit test (should show only last 10 messages):\n{context}")
    
    # Test 7: Clean formatting (no thinking tags)
    chat_db.add_message(session_id, "user", "Clean question")
    chat_db.add_message(session_id, "assistant", "<think>This is thinking</think>This is the actual answer")
    
    context = get_conversation_context(session_id, max_messages=2)
    print(f"\n7. Clean formatting test:\n{context}")
    
    # Cleanup
    chat_db.delete_session(session_id)
    print("\nMemory test completed!")

async def test_conversation_flow():
    """Test actual conversation flow with memory"""
    print("\n=== Testing Conversation Flow with Memory ===")
    
    from main import legal_assistant, chat_db, get_conversation_context
    
    session_id = chat_db.create_session("Flow Test")
    
    # Question 1
    print("\n1. First question:")
    q1 = "What is Nepal's Constitution?"
    print(f"User: {q1}")
    
    # Get empty context
    context1 = get_conversation_context(session_id)
    chat_db.add_message(session_id, "user", q1)
    
    try:
        response1 = await legal_assistant.ask_question_async(q1, history=context1)
        print(f"Assistant: {response1.answer[:150]}...")
        chat_db.add_message(session_id, "assistant", response1.answer)
    except Exception as e:
        print(f"Error: {e}")
        chat_db.add_message(session_id, "assistant", "Mock response: Nepal's Constitution was adopted in 2015.")
    
    # Question 2 - Should use memory
    print("\n2. Follow-up question:")
    q2 = "When was that constitution adopted?"
    print(f"User: {q2}")
    
    context2 = get_conversation_context(session_id)
    print(f"Memory context:\n{context2}")
    
    # Cleanup
    chat_db.delete_session(session_id)
    print("\nConversation flow test completed!")

if __name__ == "__main__":
    test_improved_memory()
    asyncio.run(test_conversation_flow())
