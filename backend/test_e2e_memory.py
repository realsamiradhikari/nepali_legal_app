#!/usr/bin/env python3
"""
Test end-to-end memory functionality
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_end_to_end_memory():
    """Test complete memory functionality with actual AI responses"""
    print("=== End-to-End Memory Test ===")
    
    from main import legal_assistant, chat_db, get_conversation_context
    
    # Create a session
    session_id = chat_db.create_session("Memory Test Session")
    print(f"Created session: {session_id}")
    
    # Simulate first question
    print("\n1. First question:")
    question1 = "What is Nepal's Constitution?"
    print(f"User: {question1}")
    
    # Get context (should be empty)
    context1 = get_conversation_context(session_id)
    print(f"Context before Q1: '{context1}'")
    
    # Save user message
    chat_db.add_message(session_id, "user", question1)
    
    # Get AI response
    response1 = await legal_assistant.ask_question_async(question1, history=context1)
    print(f"Assistant: {response1.answer[:100]}...")
    
    # Save assistant response
    chat_db.add_message(session_id, "assistant", response1.answer)
    
    # Simulate second question that should reference the first
    print("\n2. Second question:")
    question2 = "When was that constitution promulgated?"  # "that" should reference the previous
    print(f"User: {question2}")
    
    # Get context (should include first Q&A)
    context2 = get_conversation_context(session_id)
    print(f"Context before Q2:\n{context2}")
    
    # Save user message
    chat_db.add_message(session_id, "user", question2)
    
    # Get AI response with memory
    response2 = await legal_assistant.ask_question_async(question2, history=context2)
    print(f"Assistant: {response2.answer[:100]}...")
    
    # Save assistant response
    chat_db.add_message(session_id, "assistant", response2.answer)
    
    # Third question to test deeper memory
    print("\n3. Third question:")
    question3 = "What did you tell me about in your first answer?"
    print(f"User: {question3}")
    
    # Get context (should include both previous Q&As)
    context3 = get_conversation_context(session_id)
    print(f"Context before Q3:\n{context3}")
    
    # Save user message  
    chat_db.add_message(session_id, "user", question3)
    
    # Get AI response with full memory
    response3 = await legal_assistant.ask_question_async(question3, history=context3)
    print(f"Assistant: {response3.answer[:200]}...")
    
    # Final conversation state
    print("\n--- Final Conversation ---")
    all_messages = chat_db.get_session_messages(session_id)
    for i, msg in enumerate(all_messages, 1):
        print(f"{i}. {msg['role']}: {msg['content'][:80]}...")
    
    # Cleanup
    chat_db.delete_session(session_id)
    print("\nTest completed!")

def test_memory_functionality():
    """Test specific memory functions"""
    print("=== Memory Function Tests ===")
    
    from main import chat_db, get_conversation_context, MEMORY_SIZE, MAX_CONTEXT_LENGTH
    
    print(f"Configuration:")
    print(f"  MEMORY_SIZE: {MEMORY_SIZE}")
    print(f"  MAX_CONTEXT_LENGTH: {MAX_CONTEXT_LENGTH}")
    
    # Test context building edge cases
    session_id = chat_db.create_session("Edge Case Test")
    
    # Test empty context
    empty_context = get_conversation_context(session_id)
    print(f"\nEmpty context: '{empty_context}'")
    
    # Test with one message
    chat_db.add_message(session_id, "user", "Short question")
    context_one = get_conversation_context(session_id)
    print(f"One message context:\n{context_one}")
    
    # Test with very long message
    long_message = "This is a very long question about Nepal's Constitution. " * 20  # 1000+ chars
    chat_db.add_message(session_id, "user", long_message)
    context_long = get_conversation_context(session_id)
    print(f"Long message context length: {len(context_long)}")
    print(f"Long message preview:\n{context_long[:200]}...")
    
    # Test memory limit
    for i in range(15):  # Add more than MEMORY_SIZE messages
        chat_db.add_message(session_id, "user", f"Question {i+1}")
        chat_db.add_message(session_id, "assistant", f"Answer {i+1}")
    
    context_many = get_conversation_context(session_id)
    print(f"\nMany messages context (should be limited):")
    print(f"Context length: {len(context_many)}")
    print(f"Context:\n{context_many}")
    
    # Cleanup
    chat_db.delete_session(session_id)

if __name__ == "__main__":
    import asyncio
    
    # Run memory function tests
    test_memory_functionality()
    
    # Run end-to-end test 
    asyncio.run(test_end_to_end_memory())
