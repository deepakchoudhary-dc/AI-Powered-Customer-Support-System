"""
Model package initialization.
Imports all models for SQLAlchemy discovery.
"""

from app.models.user import User, UserRole, UserStatus
from app.models.ticket import Ticket, TicketStatus, TicketPriority, TicketCategory
from app.models.conversation import Conversation, ConversationStatus, ConversationType
from app.models.chat_message import ChatMessage, MessageType, MessageStatus

__all__ = [
    # User models
    "User",
    "UserRole", 
    "UserStatus",
    
    # Ticket models
    "Ticket",
    "TicketStatus",
    "TicketPriority", 
    "TicketCategory",
    
    # Conversation models
    "Conversation",
    "ConversationStatus",
    "ConversationType",
    
    # Message models
    "ChatMessage",
    "MessageType",
    "MessageStatus"
]
