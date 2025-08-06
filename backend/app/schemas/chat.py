"""
Chat-related Pydantic schemas for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

from app.models.chat_message import MessageType, MessageStatus
from app.models.conversation import ConversationType, ConversationStatus


class MessageCreate(BaseModel):
    """Schema for creating a new message."""
    content: str = Field(..., min_length=1, max_length=10000)
    message_type: MessageType = MessageType.TEXT
    conversation_id: Optional[int] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class MessageResponse(BaseModel):
    """Schema for message response."""
    id: int
    content: str
    message_type: MessageType
    status: MessageStatus
    conversation_id: int
    user_id: int
    is_ai_generated: bool
    ai_model: Optional[str] = None
    ai_confidence_score: Optional[int] = None
    created_at: datetime
    read_at: Optional[datetime] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    customer_liked: Optional[bool] = None
    
    class Config:
        from_attributes = True


class ConversationCreate(BaseModel):
    """Schema for creating a new conversation."""
    title: Optional[str] = None
    type: ConversationType = ConversationType.CHAT
    ticket_id: Optional[int] = None
    agent_id: Optional[int] = None


class ConversationResponse(BaseModel):
    """Schema for conversation response."""
    id: int
    title: Optional[str] = None
    type: ConversationType
    status: ConversationStatus
    user_id: int
    agent_id: Optional[int] = None
    ticket_id: Optional[int] = None
    created_at: datetime
    started_at: datetime
    ended_at: Optional[datetime] = None
    ai_assisted: bool
    message_count: int = 0
    
    class Config:
        from_attributes = True


class AIQueryRequest(BaseModel):
    """Schema for AI query request."""
    query: str = Field(..., min_length=1, max_length=5000)
    conversation_id: Optional[int] = None
    use_cache: bool = True
    context: Optional[Dict[str, Any]] = None


class AIQueryResponse(BaseModel):
    """Schema for AI query response."""
    response: str
    confidence: int = Field(..., ge=0, le=100)
    model: str
    processing_time_ms: int
    cached: bool = False
    suggestions: Optional[List[str]] = None


class TypingIndicator(BaseModel):
    """Schema for typing indicator."""
    user_id: int
    conversation_id: int
    is_typing: bool


class MessageFeedback(BaseModel):
    """Schema for message feedback."""
    message_id: int
    liked: bool
    feedback: Optional[str] = None
