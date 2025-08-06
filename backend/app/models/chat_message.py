"""
Chat message model for storing individual messages in conversations.
Handles both user and AI-generated messages with metadata.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from typing import Optional, Dict, Any

from app.core.database import Base


class MessageType(str, Enum):
    """Message type enumeration."""
    TEXT = "text"
    IMAGE = "image"
    FILE = "file"
    SYSTEM = "system"
    AI_RESPONSE = "ai_response"
    SUGGESTED_RESPONSE = "suggested_response"


class MessageStatus(str, Enum):
    """Message status enumeration."""
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"


class ChatMessage(Base):
    """Chat message model for conversation messages."""
    
    __tablename__ = "chat_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Message content
    content = Column(Text, nullable=False)
    message_type = Column(SQLEnum(MessageType), default=MessageType.TEXT, nullable=False)
    status = Column(SQLEnum(MessageStatus), default=MessageStatus.SENT, nullable=False)
    
    # Relationships
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Message metadata
    is_ai_generated = Column(Boolean, default=False, nullable=False)
    ai_model = Column(String(100), nullable=True)  # e.g., "qwen:1.7b"
    ai_confidence_score = Column(Integer, nullable=True)  # 0-100
    ai_processing_time_ms = Column(Integer, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    
    # Message threading
    parent_message_id = Column(Integer, ForeignKey("chat_messages.id"), nullable=True)
    thread_id = Column(String(100), nullable=True, index=True)
    
    # File attachments
    file_url = Column(String(500), nullable=True)
    file_name = Column(String(255), nullable=True)
    file_size = Column(Integer, nullable=True)
    file_type = Column(String(100), nullable=True)
    
    # Rich content and formatting
    formatted_content = Column(Text, nullable=True)  # HTML or markdown formatted content
    metadata = Column(JSON, nullable=True)  # Additional metadata as JSON
    
    # Message reactions and feedback
    customer_liked = Column(Boolean, nullable=True)  # For AI responses
    customer_feedback = Column(String(500), nullable=True)
    
    # System and admin fields
    is_internal = Column(Boolean, default=False, nullable=False)  # Internal agent notes
    is_edited = Column(Boolean, default=False, nullable=False)
    edited_at = Column(DateTime(timezone=True), nullable=True)
    edited_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # External references
    external_message_id = Column(String(100), nullable=True)
    source_channel = Column(String(50), default="web", nullable=False)
    
    # Relationships
    conversation = relationship("Conversation", back_populates="messages")
    user = relationship("User", foreign_keys=[user_id], back_populates="chat_messages")
    edited_by_user = relationship("User", foreign_keys=[edited_by_user_id])
    parent_message = relationship("ChatMessage", remote_side=[id])
    
    @property
    def is_from_customer(self) -> bool:
        """Check if message is from customer."""
        return self.conversation and self.user_id == self.conversation.user_id
    
    @property
    def is_from_agent(self) -> bool:
        """Check if message is from agent."""
        return not self.is_from_customer and not self.is_ai_generated
    
    @property
    def is_read(self) -> bool:
        """Check if message has been read."""
        return self.read_at is not None
    
    @property
    def has_attachment(self) -> bool:
        """Check if message has file attachment."""
        return self.file_url is not None
    
    @property
    def attachment_info(self) -> Optional[Dict[str, Any]]:
        """Get attachment information."""
        if not self.has_attachment:
            return None
        
        return {
            "url": self.file_url,
            "name": self.file_name,
            "size": self.file_size,
            "type": self.file_type
        }
    
    @property
    def age_minutes(self) -> int:
        """Get message age in minutes."""
        from datetime import datetime
        
        now = datetime.utcnow()
        created = self.created_at.replace(tzinfo=None) if self.created_at.tzinfo else self.created_at
        
        return int((now - created).total_seconds() / 60)
    
    def mark_as_read(self) -> None:
        """Mark message as read."""
        if not self.is_read:
            self.read_at = func.now()
            self.status = MessageStatus.READ
    
    def add_customer_feedback(self, liked: bool, feedback: str = None) -> None:
        """Add customer feedback for AI response."""
        if self.is_ai_generated:
            self.customer_liked = liked
            self.customer_feedback = feedback
    
    def edit_content(self, new_content: str, edited_by_user_id: int) -> None:
        """Edit message content."""
        self.content = new_content
        self.is_edited = True
        self.edited_at = func.now()
        self.edited_by_user_id = edited_by_user_id
    
    def set_attachment(self, file_url: str, file_name: str, file_size: int, file_type: str) -> None:
        """Set file attachment information."""
        self.file_url = file_url
        self.file_name = file_name
        self.file_size = file_size
        self.file_type = file_type
        self.message_type = MessageType.FILE
    
    def set_ai_metadata(self, model: str, confidence: int, processing_time: int) -> None:
        """Set AI-related metadata."""
        self.is_ai_generated = True
        self.ai_model = model
        self.ai_confidence_score = max(0, min(100, confidence))
        self.ai_processing_time_ms = processing_time
        self.message_type = MessageType.AI_RESPONSE
    
    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata to the message."""
        if self.metadata is None:
            self.metadata = {}
        self.metadata[key] = value
    
    def get_metadata(self, key: str, default: Any = None) -> Any:
        """Get metadata value."""
        if self.metadata is None:
            return default
        return self.metadata.get(key, default)
    
    @classmethod
    def create_ai_response(
        cls,
        conversation_id: int,
        user_id: int,
        content: str,
        model: str,
        confidence: int,
        processing_time: int
    ) -> "ChatMessage":
        """Create an AI-generated response message."""
        message = cls(
            conversation_id=conversation_id,
            user_id=user_id,
            content=content,
            message_type=MessageType.AI_RESPONSE,
            is_ai_generated=True,
            ai_model=model,
            ai_confidence_score=max(0, min(100, confidence)),
            ai_processing_time_ms=processing_time
        )
        return message
    
    @classmethod
    def create_system_message(
        cls,
        conversation_id: int,
        content: str,
        metadata: Dict[str, Any] = None
    ) -> "ChatMessage":
        """Create a system message."""
        # Use a system user ID (should be created during setup)
        system_user_id = 1  # Assuming system user has ID 1
        
        message = cls(
            conversation_id=conversation_id,
            user_id=system_user_id,
            content=content,
            message_type=MessageType.SYSTEM,
            is_internal=True,
            metadata=metadata
        )
        return message
    
    def __repr__(self) -> str:
        return f"<ChatMessage(id={self.id}, type='{self.message_type}', ai_generated={self.is_ai_generated})>"
