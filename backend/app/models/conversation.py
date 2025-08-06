"""
Conversation model for tracking customer-agent interactions.
Manages conversation sessions and their metadata.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum

from app.core.database import Base


class ConversationStatus(str, Enum):
    """Conversation status enumeration."""
    ACTIVE = "active"
    PAUSED = "paused"
    ENDED = "ended"
    TRANSFERRED = "transferred"


class ConversationType(str, Enum):
    """Conversation type enumeration."""
    CHAT = "chat"
    EMAIL = "email"
    PHONE = "phone"
    VIDEO = "video"


class Conversation(Base):
    """Conversation model for customer-agent interactions."""
    
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Basic conversation information
    title = Column(String(200), nullable=True)
    type = Column(SQLEnum(ConversationType), default=ConversationType.CHAT, nullable=False)
    status = Column(SQLEnum(ConversationStatus), default=ConversationStatus.ACTIVE, nullable=False)
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=True, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    
    # Conversation metadata
    channel = Column(String(50), default="web", nullable=False)  # web, mobile, api
    session_id = Column(String(100), nullable=True, index=True)
    
    # AI involvement
    ai_assisted = Column(Boolean, default=False, nullable=False)
    ai_suggestions_count = Column(Integer, default=0, nullable=False)
    ai_auto_responses_count = Column(Integer, default=0, nullable=False)
    
    # Quality metrics
    customer_satisfaction_rating = Column(Integer, nullable=True)  # 1-5 scale
    conversation_quality_score = Column(Integer, nullable=True)  # 1-100 scale
    resolution_achieved = Column(Boolean, default=False, nullable=False)
    
    # Transfer information
    transferred_from_agent_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    transfer_reason = Column(String(500), nullable=True)
    
    # Summary and notes
    summary = Column(Text, nullable=True)
    agent_notes = Column(Text, nullable=True)
    
    # External references
    external_conversation_id = Column(String(100), nullable=True)
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="conversations")
    agent = relationship("User", foreign_keys=[agent_id])
    transferred_from_agent = relationship("User", foreign_keys=[transferred_from_agent_id])
    ticket = relationship("Ticket", back_populates="conversations")
    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")
    
    @property
    def is_active(self) -> bool:
        """Check if conversation is active."""
        return self.status == ConversationStatus.ACTIVE
    
    @property
    def duration_minutes(self) -> int:
        """Get conversation duration in minutes."""
        if not self.ended_at:
            from datetime import datetime
            end_time = datetime.utcnow()
        else:
            end_time = self.ended_at.replace(tzinfo=None) if self.ended_at.tzinfo else self.ended_at
        
        start_time = self.started_at.replace(tzinfo=None) if self.started_at.tzinfo else self.started_at
        return int((end_time - start_time).total_seconds() / 60)
    
    @property
    def message_count(self) -> int:
        """Get total number of messages in conversation."""
        return len(self.messages) if self.messages else 0
    
    @property
    def customer_message_count(self) -> int:
        """Get number of customer messages."""
        if not self.messages:
            return 0
        return len([msg for msg in self.messages if msg.user_id == self.user_id])
    
    @property
    def agent_message_count(self) -> int:
        """Get number of agent messages."""
        if not self.messages:
            return 0
        return len([msg for msg in self.messages if msg.user_id != self.user_id and not msg.is_ai_generated])
    
    @property
    def ai_message_count(self) -> int:
        """Get number of AI-generated messages."""
        if not self.messages:
            return 0
        return len([msg for msg in self.messages if msg.is_ai_generated])
    
    def start_conversation(self) -> None:
        """Start the conversation."""
        self.status = ConversationStatus.ACTIVE
        self.started_at = func.now()
    
    def pause_conversation(self) -> None:
        """Pause the conversation."""
        self.status = ConversationStatus.PAUSED
    
    def resume_conversation(self) -> None:
        """Resume the conversation."""
        self.status = ConversationStatus.ACTIVE
    
    def end_conversation(self, summary: str = None, resolution_achieved: bool = False) -> None:
        """End the conversation."""
        self.status = ConversationStatus.ENDED
        self.ended_at = func.now()
        self.resolution_achieved = resolution_achieved
        
        if summary:
            self.summary = summary
    
    def transfer_to_agent(self, new_agent_id: int, reason: str = None) -> None:
        """Transfer conversation to another agent."""
        self.transferred_from_agent_id = self.agent_id
        self.agent_id = new_agent_id
        self.transfer_reason = reason
        self.status = ConversationStatus.TRANSFERRED
    
    def assign_to_agent(self, agent_id: int) -> None:
        """Assign conversation to an agent."""
        self.agent_id = agent_id
        if self.status == ConversationStatus.ACTIVE:
            self.status = ConversationStatus.ACTIVE
    
    def rate_conversation(self, rating: int, quality_score: int = None) -> None:
        """Rate the conversation."""
        self.customer_satisfaction_rating = max(1, min(5, rating))  # Ensure 1-5 range
        
        if quality_score is not None:
            self.conversation_quality_score = max(1, min(100, quality_score))  # Ensure 1-100 range
    
    def add_ai_suggestion(self) -> None:
        """Increment AI suggestions count."""
        self.ai_suggestions_count += 1
        self.ai_assisted = True
    
    def add_ai_response(self) -> None:
        """Increment AI auto responses count."""
        self.ai_auto_responses_count += 1
        self.ai_assisted = True
    
    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, type='{self.type}', status='{self.status}')>"
