"""
Chat service for managing conversations and messages.
Handles conversation lifecycle, message creation, and chat operations.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_
from sqlalchemy.orm import selectinload
import structlog
from datetime import datetime

from app.models.conversation import Conversation, ConversationStatus, ConversationType
from app.models.chat_message import ChatMessage, MessageType, MessageStatus
from app.models.user import User
from app.schemas.chat import ConversationCreate

logger = structlog.get_logger()


class ChatService:
    """Service for chat and conversation management."""
    
    async def create_conversation(
        self, 
        db: AsyncSession, 
        user_id: int, 
        conversation_data: ConversationCreate
    ) -> Conversation:
        """Create a new conversation."""
        
        try:
            conversation = Conversation(
                user_id=user_id,
                title=conversation_data.title,
                type=conversation_data.type,
                ticket_id=conversation_data.ticket_id,
                agent_id=conversation_data.agent_id,
                status=ConversationStatus.ACTIVE
            )
            
            db.add(conversation)
            await db.commit()
            await db.refresh(conversation)
            
            logger.info("Conversation created", conversation_id=conversation.id, user_id=user_id)
            
            # Create initial system message
            welcome_message = await self.create_system_message(
                db, conversation.id, 
                "Welcome! How can I help you today?"
            )
            
            return conversation
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create conversation: {e}")
            raise
    
    async def get_conversation(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        user_id: int
    ) -> Optional[Conversation]:
        """Get conversation by ID if user has access."""
        
        try:
            result = await db.execute(
                select(Conversation)
                .options(selectinload(Conversation.messages))
                .where(
                    and_(
                        Conversation.id == conversation_id,
                        # User can access if they are the customer, assigned agent, or admin
                        # For simplicity, we'll check if user_id matches user_id or agent_id
                        (Conversation.user_id == user_id) | (Conversation.agent_id == user_id)
                    )
                )
            )
            
            conversation = result.scalar_one_or_none()
            
            if conversation:
                logger.info("Conversation retrieved", conversation_id=conversation_id, user_id=user_id)
            
            return conversation
            
        except Exception as e:
            logger.error(f"Failed to get conversation: {e}")
            return None
    
    async def get_user_conversations(
        self, 
        db: AsyncSession, 
        user_id: int, 
        limit: int = 50
    ) -> List[Conversation]:
        """Get conversations for a user."""
        
        try:
            result = await db.execute(
                select(Conversation)
                .where(
                    (Conversation.user_id == user_id) | (Conversation.agent_id == user_id)
                )
                .order_by(desc(Conversation.updated_at))
                .limit(limit)
            )
            
            conversations = result.scalars().all()
            
            logger.info("User conversations retrieved", user_id=user_id, count=len(conversations))
            
            return list(conversations)
            
        except Exception as e:
            logger.error(f"Failed to get user conversations: {e}")
            return []
    
    async def create_message(
        self, 
        db: AsyncSession, 
        user_id: int, 
        conversation_id: int, 
        content: str, 
        message_type: MessageType = MessageType.TEXT
    ) -> ChatMessage:
        """Create a new message in a conversation."""
        
        try:
            message = ChatMessage(
                conversation_id=conversation_id,
                user_id=user_id,
                content=content,
                message_type=message_type,
                status=MessageStatus.SENT
            )
            
            db.add(message)
            
            # Update conversation timestamp
            conversation_result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = conversation_result.scalar_one_or_none()
            
            if conversation:
                conversation.updated_at = datetime.utcnow()
            
            await db.commit()
            await db.refresh(message)
            
            logger.info(
                "Message created", 
                message_id=message.id, 
                conversation_id=conversation_id, 
                user_id=user_id
            )
            
            return message
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create message: {e}")
            raise
    
    async def create_ai_message(
        self, 
        db: AsyncSession, 
        user_id: int, 
        conversation_id: int, 
        content: str, 
        ai_model: str, 
        confidence: int, 
        processing_time: int
    ) -> ChatMessage:
        """Create an AI-generated message."""
        
        try:
            message = ChatMessage(
                conversation_id=conversation_id,
                user_id=user_id,  # Still associate with user for conversation context
                content=content,
                message_type=MessageType.AI_RESPONSE,
                status=MessageStatus.SENT,
                is_ai_generated=True,
                ai_model=ai_model,
                ai_confidence_score=confidence,
                ai_processing_time_ms=processing_time
            )
            
            db.add(message)
            
            # Update conversation timestamp and AI flags
            conversation_result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = conversation_result.scalar_one_or_none()
            
            if conversation:
                conversation.updated_at = datetime.utcnow()
                conversation.ai_assisted = True
                conversation.ai_auto_responses_count += 1
            
            await db.commit()
            await db.refresh(message)
            
            logger.info(
                "AI message created", 
                message_id=message.id, 
                conversation_id=conversation_id, 
                confidence=confidence
            )
            
            return message
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create AI message: {e}")
            raise
    
    async def create_system_message(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        content: str
    ) -> ChatMessage:
        """Create a system message."""
        
        try:
            # Use system user ID (assuming ID 1 is system user)
            system_user_id = 1
            
            message = ChatMessage(
                conversation_id=conversation_id,
                user_id=system_user_id,
                content=content,
                message_type=MessageType.SYSTEM,
                status=MessageStatus.SENT,
                is_internal=True
            )
            
            db.add(message)
            await db.commit()
            await db.refresh(message)
            
            logger.info("System message created", message_id=message.id, conversation_id=conversation_id)
            
            return message
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create system message: {e}")
            raise
    
    async def get_conversation_messages(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        limit: int = 100, 
        offset: int = 0
    ) -> List[ChatMessage]:
        """Get messages from a conversation."""
        
        try:
            result = await db.execute(
                select(ChatMessage)
                .options(selectinload(ChatMessage.user))
                .where(ChatMessage.conversation_id == conversation_id)
                .order_by(ChatMessage.created_at)
                .offset(offset)
                .limit(limit)
            )
            
            messages = result.scalars().all()
            
            logger.info(
                "Conversation messages retrieved", 
                conversation_id=conversation_id, 
                count=len(messages)
            )
            
            return list(messages)
            
        except Exception as e:
            logger.error(f"Failed to get conversation messages: {e}")
            return []
    
    async def mark_messages_as_read(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        user_id: int
    ) -> int:
        """Mark all unread messages in conversation as read."""
        
        try:
            # Get unread messages not from this user
            result = await db.execute(
                select(ChatMessage)
                .where(
                    and_(
                        ChatMessage.conversation_id == conversation_id,
                        ChatMessage.user_id != user_id,
                        ChatMessage.read_at.is_(None)
                    )
                )
            )
            
            messages = result.scalars().all()
            marked_count = 0
            
            for message in messages:
                message.mark_as_read()
                marked_count += 1
            
            await db.commit()
            
            logger.info(
                "Messages marked as read", 
                conversation_id=conversation_id, 
                user_id=user_id, 
                count=marked_count
            )
            
            return marked_count
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to mark messages as read: {e}")
            return 0
    
    async def end_conversation(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        user_id: int, 
        summary: Optional[str] = None
    ) -> bool:
        """End a conversation."""
        
        try:
            result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = result.scalar_one_or_none()
            
            if not conversation:
                return False
            
            conversation.end_conversation(summary)
            
            # Create system message
            await self.create_system_message(
                db, conversation_id, 
                "Conversation has been ended."
            )
            
            await db.commit()
            
            logger.info("Conversation ended", conversation_id=conversation_id, user_id=user_id)
            
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to end conversation: {e}")
            return False
    
    async def transfer_conversation(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        new_agent_id: int, 
        current_user_id: int, 
        reason: Optional[str] = None
    ) -> bool:
        """Transfer conversation to another agent."""
        
        try:
            result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = result.scalar_one_or_none()
            
            if not conversation:
                return False
            
            old_agent_id = conversation.agent_id
            conversation.transfer_to_agent(new_agent_id, reason)
            
            # Create system message
            await self.create_system_message(
                db, conversation_id, 
                f"Conversation transferred to new agent. Reason: {reason or 'No reason provided'}"
            )
            
            await db.commit()
            
            logger.info(
                "Conversation transferred", 
                conversation_id=conversation_id, 
                from_agent=old_agent_id, 
                to_agent=new_agent_id, 
                by_user=current_user_id
            )
            
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to transfer conversation: {e}")
            return False
    
    async def add_message_feedback(
        self, 
        db: AsyncSession, 
        message_id: int, 
        user_id: int, 
        liked: bool, 
        feedback: Optional[str] = None
    ) -> bool:
        """Add customer feedback to a message (typically AI responses)."""
        
        try:
            result = await db.execute(
                select(ChatMessage).where(ChatMessage.id == message_id)
            )
            message = result.scalar_one_or_none()
            
            if not message or not message.is_ai_generated:
                return False
            
            message.add_customer_feedback(liked, feedback)
            await db.commit()
            
            logger.info(
                "Message feedback added", 
                message_id=message_id, 
                user_id=user_id, 
                liked=liked
            )
            
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to add message feedback: {e}")
            return False
    
    async def get_conversation_stats(
        self, 
        db: AsyncSession, 
        conversation_id: int
    ) -> Dict[str, Any]:
        """Get conversation statistics."""
        
        try:
            # Get conversation
            conversation_result = await db.execute(
                select(Conversation)
                .options(selectinload(Conversation.messages))
                .where(Conversation.id == conversation_id)
            )
            conversation = conversation_result.scalar_one_or_none()
            
            if not conversation:
                return {}
            
            messages = conversation.messages
            
            total_messages = len(messages)
            customer_messages = len([m for m in messages if m.is_from_customer])
            agent_messages = len([m for m in messages if m.is_from_agent])
            ai_messages = len([m for m in messages if m.is_ai_generated])
            
            # Calculate average response time (simplified)
            avg_response_time = 0
            if total_messages > 1:
                response_times = []
                for i in range(1, len(messages)):
                    if messages[i].is_from_agent or messages[i].is_ai_generated:
                        prev_msg = messages[i-1]
                        if prev_msg.is_from_customer:
                            time_diff = (messages[i].created_at - prev_msg.created_at).total_seconds()
                            response_times.append(time_diff)
                
                if response_times:
                    avg_response_time = sum(response_times) / len(response_times)
            
            return {
                "conversation_id": conversation_id,
                "total_messages": total_messages,
                "customer_messages": customer_messages,
                "agent_messages": agent_messages,
                "ai_messages": ai_messages,
                "duration_minutes": conversation.duration_minutes,
                "avg_response_time_seconds": avg_response_time,
                "ai_assisted": conversation.ai_assisted,
                "status": conversation.status,
                "customer_satisfaction": conversation.customer_satisfaction_rating
            }
            
        except Exception as e:
            logger.error(f"Failed to get conversation stats: {e}")
            return {}
