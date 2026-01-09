"""
Chat Manager - Multi-chat support with automatic title generation
Handles persistent chat history storage without affecting RAG quality
"""
import sqlite3
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import hashlib

from backend import config

logger = logging.getLogger(__name__)

# Database path
CHAT_DB_PATH = config.DATA_DIR / "chats.db"


class ChatManager:
    """
    Manages multiple chat sessions with automatic title generation
    
    Design principles:
    - Titles generated ONCE from first user message
    - Chat history NEVER embedded (retrieval stateless)
    - SQLite for simplicity (no complex setup)
    - Zero impact on RAG pipeline
    """
    
    def __init__(self, db_path: Path = CHAT_DB_PATH):
        """Initialize chat manager with SQLite database"""
        self.db_path = db_path
        self._init_database()
        logger.info(f"ChatManager initialized with DB: {self.db_path}")
    
    def _init_database(self):
        """Create tables if they don't exist"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Chats table - stores chat metadata
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS chats (
                        chat_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        message_count INTEGER DEFAULT 0
                    )
                """)
                
                # Messages table - stores individual messages
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS messages (
                        message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        chat_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        sources TEXT,
                        timestamp TEXT NOT NULL,
                        FOREIGN KEY (chat_id) REFERENCES chats(chat_id) ON DELETE CASCADE
                    )
                """)
                
                # Indices for faster queries
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_chats_user_id 
                    ON chats(user_id, updated_at DESC)
                """)
                
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_messages_chat_id 
                    ON messages(chat_id, timestamp ASC)
                """)
                
                conn.commit()
                logger.info("✅ Chat database initialized")
                
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            raise
    
    def create_chat(self, user_id: str = "default", first_message: str = "") -> str:
        """
        Create a new chat with auto-generated title
        
        Args:
            user_id: User identifier (default: "default")
            first_message: First user message (for title generation)
            
        Returns:
            chat_id: Unique chat identifier
        """
        try:
            # Generate unique chat_id
            timestamp = datetime.now().isoformat()
            chat_id = hashlib.md5(f"{user_id}_{timestamp}".encode()).hexdigest()[:16]
            
            # Generate title from first message (or use default)
            title = self._generate_title(first_message) if first_message else "New Chat"
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO chats (chat_id, user_id, title, created_at, updated_at, message_count)
                    VALUES (?, ?, ?, ?, ?, 0)
                """, (chat_id, user_id, title, timestamp, timestamp))
                conn.commit()
            
            logger.info(f"✅ Created chat {chat_id}: '{title}'")
            return chat_id
            
        except Exception as e:
            logger.error(f"Failed to create chat: {str(e)}")
            raise
    
    def _generate_title(self, first_message: str, max_length: int = 50) -> str:
        """
        Generate chat title from first user message
        Simple extraction - NO LLM calls to avoid latency
        
        Rules:
        - Take first sentence (up to 50 chars)
        - Remove question marks
        - Capitalize first letter
        - Never regenerate
        
        Args:
            first_message: First user question
            max_length: Maximum title length
            
        Returns:
            Generated title string
        """
        try:
            if not first_message or len(first_message.strip()) == 0:
                return "New Chat"
            
            # Clean message
            message = first_message.strip()
            
            # Take first sentence
            for delimiter in ['.', '?', '!', '\n']:
                if delimiter in message:
                    message = message.split(delimiter)[0]
                    break
            
            # Truncate to max_length
            if len(message) > max_length:
                message = message[:max_length].rsplit(' ', 1)[0] + "..."
            
            # Capitalize and clean
            title = message[0].upper() + message[1:] if message else "New Chat"
            
            return title
            
        except Exception as e:
            logger.warning(f"Title generation failed: {str(e)}")
            return "New Chat"
    
    def add_message(
        self, 
        chat_id: str, 
        role: str, 
        content: str, 
        sources: Optional[List[Dict]] = None
    ) -> bool:
        """
        Add message to chat
        
        Args:
            chat_id: Chat identifier
            role: "user", "assistant", or "system"
            content: Message content
            sources: Optional list of sources (for assistant messages)
            
        Returns:
            Success status
        """
        try:
            timestamp = datetime.now().isoformat()
            sources_json = json.dumps(sources) if sources else None
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Insert message
                cursor.execute("""
                    INSERT INTO messages (chat_id, role, content, sources, timestamp)
                    VALUES (?, ?, ?, ?, ?)
                """, (chat_id, role, content, sources_json, timestamp))
                
                # Update chat metadata
                cursor.execute("""
                    UPDATE chats 
                    SET updated_at = ?, message_count = message_count + 1
                    WHERE chat_id = ?
                """, (timestamp, chat_id))
                
                conn.commit()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to add message to chat {chat_id}: {str(e)}")
            return False
    
    def get_chat_history(self, chat_id: str) -> List[Dict]:
        """
        Retrieve all messages for a chat
        
        Args:
            chat_id: Chat identifier
            
        Returns:
            List of messages with metadata
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT role, content, sources, timestamp
                    FROM messages
                    WHERE chat_id = ?
                    ORDER BY timestamp ASC
                """, (chat_id,))
                
                messages = []
                for row in cursor.fetchall():
                    message = {
                        "role": row["role"],
                        "content": row["content"],
                        "timestamp": row["timestamp"]
                    }
                    
                    # Parse sources if present
                    if row["sources"]:
                        try:
                            message["sources"] = json.loads(row["sources"])
                        except:
                            pass
                    
                    messages.append(message)
                
                return messages
                
        except Exception as e:
            logger.error(f"Failed to get chat history for {chat_id}: {str(e)}")
            return []
    
    def list_chats(self, user_id: str = "default", limit: int = 50) -> List[Dict]:
        """
        List all chats for a user
        
        Args:
            user_id: User identifier
            limit: Maximum number of chats to return
            
        Returns:
            List of chat metadata (sorted by updated_at DESC)
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT chat_id, title, created_at, updated_at, message_count
                    FROM chats
                    WHERE user_id = ?
                    ORDER BY updated_at DESC
                    LIMIT ?
                """, (user_id, limit))
                
                chats = []
                for row in cursor.fetchall():
                    chats.append({
                        "chat_id": row["chat_id"],
                        "title": row["title"],
                        "created_at": row["created_at"],
                        "updated_at": row["updated_at"],
                        "message_count": row["message_count"]
                    })
                
                return chats
                
        except Exception as e:
            logger.error(f"Failed to list chats for user {user_id}: {str(e)}")
            return []
    
    def delete_chat(self, chat_id: str) -> bool:
        """
        Delete a chat and all its messages
        
        Args:
            chat_id: Chat identifier
            
        Returns:
            Success status
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Delete messages (cascades due to foreign key)
                cursor.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
                conn.commit()
            
            logger.info(f"✅ Deleted chat {chat_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete chat {chat_id}: {str(e)}")
            return False
    
    def get_chat_info(self, chat_id: str) -> Optional[Dict]:
        """
        Get metadata for a specific chat
        
        Args:
            chat_id: Chat identifier
            
        Returns:
            Chat metadata or None if not found
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT chat_id, user_id, title, created_at, updated_at, message_count
                    FROM chats
                    WHERE chat_id = ?
                """, (chat_id,))
                
                row = cursor.fetchone()
                if row:
                    return {
                        "chat_id": row["chat_id"],
                        "user_id": row["user_id"],
                        "title": row["title"],
                        "created_at": row["created_at"],
                        "updated_at": row["updated_at"],
                        "message_count": row["message_count"]
                    }
                
                return None
                
        except Exception as e:
            logger.error(f"Failed to get chat info for {chat_id}: {str(e)}")
            return None
    
    def update_title(self, chat_id: str, new_title: str) -> bool:
        """
        Manually update chat title (optional feature)
        
        Args:
            chat_id: Chat identifier
            new_title: New title
            
        Returns:
            Success status
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE chats 
                    SET title = ?, updated_at = ?
                    WHERE chat_id = ?
                """, (new_title, datetime.now().isoformat(), chat_id))
                conn.commit()
            
            logger.info(f"✅ Updated title for chat {chat_id}: '{new_title}'")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update title for chat {chat_id}: {str(e)}")
            return False
