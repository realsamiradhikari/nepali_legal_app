import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional
import uuid

class ChatHistoryDB:
    def __init__(self, db_path: str = "chat_history.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create chat sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                sources TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES chat_sessions (id)
            )
        ''')
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_updated ON chat_sessions(updated_at)')
        
        conn.commit()
        conn.close()
    
    def create_session(self, title: str = None) -> str:
        """Create a new chat session"""
        session_id = str(uuid.uuid4())
        if not title:
            title = f"Legal Chat {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO chat_sessions (id, title)
            VALUES (?, ?)
        ''', (session_id, title))
        
        conn.commit()
        conn.close()
        
        return session_id
    
    def add_message(self, session_id: str, role: str, content: str, sources: List[str] = None) -> str:
        """Add a message to a chat session"""
        message_id = str(uuid.uuid4())
        sources_json = json.dumps(sources) if sources else None
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Add the message
        cursor.execute('''
            INSERT INTO messages (id, session_id, role, content, sources)
            VALUES (?, ?, ?, ?, ?)
        ''', (message_id, session_id, role, content, sources_json))
        
        # Update session timestamp
        cursor.execute('''
            UPDATE chat_sessions 
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (session_id,))
        
        conn.commit()
        conn.close()
        
        return message_id
    
    def get_sessions(self, limit: int = 50) -> List[Dict]:
        """Get all chat sessions ordered by most recent"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, title, created_at, updated_at,
                   (SELECT COUNT(*) FROM messages WHERE session_id = chat_sessions.id) as message_count
            FROM chat_sessions
            ORDER BY updated_at DESC
            LIMIT ?
        ''', (limit,))
        
        sessions = []
        for row in cursor.fetchall():
            sessions.append({
                'id': row[0],
                'title': row[1],
                'created_at': row[2],
                'updated_at': row[3],
                'message_count': row[4]
            })
        
        conn.close()
        return sessions
    
    def get_session_messages(self, session_id: str) -> List[Dict]:
        """Get all messages from a specific session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, role, content, sources, timestamp
            FROM messages
            WHERE session_id = ?
            ORDER BY timestamp ASC
        ''', (session_id,))
        
        messages = []
        for row in cursor.fetchall():
            sources = json.loads(row[3]) if row[3] else []
            messages.append({
                'id': row[0],
                'role': row[1],
                'content': row[2],
                'sources': sources,
                'timestamp': row[4]
            })
        
        conn.close()
        return messages
    
    def update_session_title(self, session_id: str, title: str):
        """Update session title"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE chat_sessions 
            SET title = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (title, session_id))
        
        conn.commit()
        conn.close()
    
    def delete_session(self, session_id: str):
        """Delete a chat session and all its messages"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Delete messages first (due to foreign key constraint)
        cursor.execute('DELETE FROM messages WHERE session_id = ?', (session_id,))
        
        # Delete session
        cursor.execute('DELETE FROM chat_sessions WHERE id = ?', (session_id,))
        
        conn.commit()
        conn.close()
    
    def get_recent_messages(self, session_id: str, limit: int = 10) -> List[Dict]:
        """Get the most recent messages from a session for memory/context purposes"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, role, content, sources, timestamp
            FROM messages
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (session_id, limit))
        
        messages = []
        for row in cursor.fetchall():
            sources = json.loads(row[3]) if row[3] else []
            messages.append({
                'id': row[0],
                'role': row[1],
                'content': row[2],
                'sources': sources,
                'timestamp': row[4]
            })
        
        conn.close()
        # Return in chronological order (oldest first)
        return list(reversed(messages))

    def search_messages(self, query: str, limit: int = 20) -> List[Dict]:
        """Search messages by content"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT m.id, m.session_id, m.role, m.content, m.sources, m.timestamp,
                   s.title as session_title
            FROM messages m
            JOIN chat_sessions s ON m.session_id = s.id
            WHERE m.content LIKE ?
            ORDER BY m.timestamp DESC
            LIMIT ?
        ''', (f'%{query}%', limit))
        
        results = []
        for row in cursor.fetchall():
            sources = json.loads(row[4]) if row[4] else []
            results.append({
                'id': row[0],
                'session_id': row[1],
                'role': row[2],
                'content': row[3],
                'sources': sources,
                'timestamp': row[5],
                'session_title': row[6]
            })
        
        conn.close()
        return results
