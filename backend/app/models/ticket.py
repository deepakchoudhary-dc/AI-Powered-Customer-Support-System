"""
Ticket model for customer support ticket management.
Handles ticket lifecycle, priority, and assignments.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from typing import Optional

from app.core.database import Base


class TicketStatus(str, Enum):
    """Ticket status enumeration."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_CUSTOMER = "pending_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TicketPriority(str, Enum):
    """Ticket priority enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"
    CRITICAL = "critical"


class TicketCategory(str, Enum):
    """Ticket category enumeration."""
    TECHNICAL = "technical"
    BILLING = "billing"
    ACCOUNT = "account"
    PRODUCT = "product"
    GENERAL = "general"
    COMPLAINT = "complaint"
    FEATURE_REQUEST = "feature_request"


class Ticket(Base):
    """Ticket model for customer support."""
    
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True, index=True)
    ticket_number = Column(String(20), unique=True, index=True, nullable=False)
    
    # Basic ticket information
    subject = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    
    # Status and priority
    status = Column(SQLEnum(TicketStatus), default=TicketStatus.OPEN, nullable=False, index=True)
    priority = Column(SQLEnum(TicketPriority), default=TicketPriority.MEDIUM, nullable=False, index=True)
    category = Column(SQLEnum(TicketCategory), default=TicketCategory.GENERAL, nullable=False, index=True)
    
    # User relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assigned_agent_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Resolution information
    resolution = Column(Text, nullable=True)
    resolution_time_minutes = Column(Integer, nullable=True)
    
    # Customer satisfaction
    customer_rating = Column(Integer, nullable=True)  # 1-5 scale
    customer_feedback = Column(Text, nullable=True)
    
    # AI-related fields
    ai_suggested_resolution = Column(Text, nullable=True)
    ai_confidence_score = Column(Integer, nullable=True)  # 0-100
    auto_resolved = Column(Boolean, default=False, nullable=False)
    
    # Metadata
    tags = Column(String(500), nullable=True)  # Comma-separated tags
    is_escalated = Column(Boolean, default=False, nullable=False)
    escalation_reason = Column(String(500), nullable=True)
    
    # External references
    external_ticket_id = Column(String(100), nullable=True)
    source_channel = Column(String(50), default="web", nullable=False)  # web, email, chat, phone
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="tickets")
    assigned_agent = relationship("User", foreign_keys=[assigned_agent_id])
    conversations = relationship("Conversation", back_populates="ticket", cascade="all, delete-orphan")
    
    @property
    def is_open(self) -> bool:
        """Check if ticket is open."""
        return self.status in [TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.PENDING_CUSTOMER]
    
    @property
    def is_resolved(self) -> bool:
        """Check if ticket is resolved."""
        return self.status in [TicketStatus.RESOLVED, TicketStatus.CLOSED]
    
    @property
    def is_overdue(self) -> bool:
        """Check if ticket is overdue based on priority and creation time."""
        from datetime import datetime, timedelta
        
        if self.is_resolved:
            return False
        
        now = datetime.utcnow()
        created = self.created_at.replace(tzinfo=None) if self.created_at.tzinfo else self.created_at
        
        # Define SLA hours based on priority
        sla_hours = {
            TicketPriority.CRITICAL: 2,
            TicketPriority.URGENT: 4,
            TicketPriority.HIGH: 8,
            TicketPriority.MEDIUM: 24,
            TicketPriority.LOW: 72
        }
        
        due_time = created + timedelta(hours=sla_hours.get(self.priority, 24))
        return now > due_time
    
    @property
    def age_hours(self) -> int:
        """Get ticket age in hours."""
        from datetime import datetime
        
        now = datetime.utcnow()
        created = self.created_at.replace(tzinfo=None) if self.created_at.tzinfo else self.created_at
        
        return int((now - created).total_seconds() / 3600)
    
    @property
    def tag_list(self) -> list:
        """Get tags as a list."""
        if not self.tags:
            return []
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]
    
    def add_tag(self, tag: str) -> None:
        """Add a tag to the ticket."""
        current_tags = self.tag_list
        if tag not in current_tags:
            current_tags.append(tag)
            self.tags = ", ".join(current_tags)
    
    def remove_tag(self, tag: str) -> None:
        """Remove a tag from the ticket."""
        current_tags = self.tag_list
        if tag in current_tags:
            current_tags.remove(tag)
            self.tags = ", ".join(current_tags) if current_tags else None
    
    def assign_to_agent(self, agent_id: int) -> None:
        """Assign ticket to an agent."""
        self.assigned_agent_id = agent_id
        if self.status == TicketStatus.OPEN:
            self.status = TicketStatus.IN_PROGRESS
    
    def resolve(self, resolution: str, agent_id: Optional[int] = None) -> None:
        """Resolve the ticket."""
        self.status = TicketStatus.RESOLVED
        self.resolution = resolution
        self.resolved_at = func.now()
        
        if agent_id and not self.assigned_agent_id:
            self.assigned_agent_id = agent_id
        
        # Calculate resolution time
        if self.created_at and self.resolved_at:
            created = self.created_at.replace(tzinfo=None) if self.created_at.tzinfo else self.created_at
            resolved = self.resolved_at.replace(tzinfo=None) if self.resolved_at.tzinfo else self.resolved_at
            self.resolution_time_minutes = int((resolved - created).total_seconds() / 60)
    
    def close(self) -> None:
        """Close the ticket."""
        self.status = TicketStatus.CLOSED
        self.closed_at = func.now()
    
    def escalate(self, reason: str) -> None:
        """Escalate the ticket."""
        self.is_escalated = True
        self.escalation_reason = reason
        self.priority = TicketPriority.HIGH if self.priority in [TicketPriority.LOW, TicketPriority.MEDIUM] else self.priority
    
    def __repr__(self) -> str:
        return f"<Ticket(id={self.id}, number='{self.ticket_number}', status='{self.status}')>"
