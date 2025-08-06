"""
Chat API endpoints for real-time messaging and AI interactions.
Handles WebSocket connections, message processing, and AI responses.
"""

from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import List, Dict, Any, Optional
import structlog
import json
import asyncio
from datetime import datetime
import hashlib

from app.core.database import get_db
from app.core.redis import get_redis, CacheKeys
from app.models.user import User
from app.models.conversation import Conversation, ConversationStatus
from app.models.chat_message import ChatMessage, MessageType
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.ai_service import AIService
from app.schemas.chat import (
    MessageCreate, MessageResponse, ConversationResponse,
    ConversationCreate, AIQueryRequest, AIQueryResponse
)

logger = structlog.get_logger()
router = APIRouter()
security = HTTPBearer()

# Initialize services
auth_service = AuthService()
chat_service = ChatService()
ai_service = AIService()

# WebSocket connection manager
class ConnectionManager:
    """Manages WebSocket connections for real-time chat."""
    
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}
        self.conversation_connections: Dict[int, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: int, conversation_id: Optional[int] = None):
        """Connect a new WebSocket client."""
        await websocket.accept()
        
        # Add to user connections
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        
        # Add to conversation connections if provided
        if conversation_id:
            if conversation_id not in self.conversation_connections:
                self.conversation_connections[conversation_id] = []
            self.conversation_connections[conversation_id].append(websocket)
        
        logger.info("WebSocket connected", user_id=user_id, conversation_id=conversation_id)
    
    def disconnect(self, websocket: WebSocket, user_id: int, conversation_id: Optional[int] = None):
        """Disconnect a WebSocket client."""
        # Remove from user connections
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        
        # Remove from conversation connections
        if conversation_id and conversation_id in self.conversation_connections:
            if websocket in self.conversation_connections[conversation_id]:
                self.conversation_connections[conversation_id].remove(websocket)
            if not self.conversation_connections[conversation_id]:
                del self.conversation_connections[conversation_id]
        
        logger.info("WebSocket disconnected", user_id=user_id, conversation_id=conversation_id)
    
    async def send_personal_message(self, message: str, user_id: int):
        """Send a message to a specific user."""
        if user_id in self.active_connections:
            for websocket in self.active_connections[user_id]:
                try:
                    await websocket.send_text(message)
                except Exception as e:
                    logger.error(f"Failed to send message to user {user_id}: {e}")
    
    async def send_conversation_message(self, message: str, conversation_id: int):
        """Send a message to all participants in a conversation."""
        if conversation_id in self.conversation_connections:
            for websocket in self.conversation_connections[conversation_id]:
                try:
                    await websocket.send_text(message)
                except Exception as e:
                    logger.error(f"Failed to send message to conversation {conversation_id}: {e}")
    
    async def broadcast_to_agents(self, message: str):
        """Broadcast a message to all connected agents."""
        # This would require tracking agent connections separately
        # For now, we'll implement basic broadcasting
        for user_connections in self.active_connections.values():
            for websocket in user_connections:
                try:
                    await websocket.send_text(message)
                except Exception as e:
                    logger.error(f"Failed to broadcast message: {e}")


# Global connection manager
manager = ConnectionManager()


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: int,
    conversation_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """WebSocket endpoint for real-time chat."""
    
    await manager.connect(websocket, user_id, conversation_id)
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Process the message based on type
            message_type = message_data.get("type")
            
            if message_type == "chat_message":
                await handle_chat_message(message_data, user_id, conversation_id, db)
            elif message_type == "typing_indicator":
                await handle_typing_indicator(message_data, conversation_id)
            elif message_type == "ai_query":
                await handle_ai_query(message_data, user_id, conversation_id, db)
            else:
                logger.warning(f"Unknown message type: {message_type}")
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id, conversation_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket, user_id, conversation_id)


async def handle_chat_message(message_data: Dict[str, Any], user_id: int, conversation_id: Optional[int], db: AsyncSession):
    """Handle incoming chat message."""
    try:
        content = message_data.get("content")
        if not content:
            return
        
        # Create message in database
        message = await chat_service.create_message(
            db, user_id, conversation_id, content, MessageType.TEXT
        )
        
        # Broadcast to conversation participants
        response_data = {
            "type": "new_message",
            "message": {
                "id": message.id,
                "content": message.content,
                "user_id": message.user_id,
                "conversation_id": message.conversation_id,
                "created_at": message.created_at.isoformat(),
                "message_type": message.message_type
            }
        }
        
        if conversation_id:
            await manager.send_conversation_message(json.dumps(response_data), conversation_id)
        
        # Check if AI should respond
        if message_data.get("request_ai_response", False):
            await generate_ai_response(message.content, user_id, conversation_id, db)
            
    except Exception as e:
        logger.error(f"Failed to handle chat message: {e}")


async def handle_typing_indicator(message_data: Dict[str, Any], conversation_id: Optional[int]):
    """Handle typing indicator."""
    try:
        if conversation_id:
            response_data = {
                "type": "typing_indicator",
                "user_id": message_data.get("user_id"),
                "is_typing": message_data.get("is_typing", False)
            }
            await manager.send_conversation_message(json.dumps(response_data), conversation_id)
            
    except Exception as e:
        logger.error(f"Failed to handle typing indicator: {e}")


async def handle_ai_query(message_data: Dict[str, Any], user_id: int, conversation_id: Optional[int], db: AsyncSession):
    """Handle AI query request."""
    try:
        query = message_data.get("query")
        if not query:
            return
        
        # Generate AI response
        await generate_ai_response(query, user_id, conversation_id, db)
        
    except Exception as e:
        logger.error(f"Failed to handle AI query: {e}")


async def generate_ai_response(query: str, user_id: int, conversation_id: Optional[int], db: AsyncSession):
    """Generate and send AI response."""
    try:
        # Get AI response
        ai_response = await ai_service.generate_response(query, user_id, conversation_id)
        
        if ai_response:
            # Create AI message in database
            ai_message = await chat_service.create_ai_message(
                db, user_id, conversation_id, ai_response["content"], 
                ai_response["model"], ai_response["confidence"], ai_response["processing_time"]
            )
            
            # Send AI response via WebSocket
            response_data = {
                "type": "ai_response",
                "message": {
                    "id": ai_message.id,
                    "content": ai_message.content,
                    "conversation_id": ai_message.conversation_id,
                    "created_at": ai_message.created_at.isoformat(),
                    "is_ai_generated": True,
                    "ai_model": ai_message.ai_model,
                    "ai_confidence_score": ai_message.ai_confidence_score
                }
            }
            
            if conversation_id:
                await manager.send_conversation_message(json.dumps(response_data), conversation_id)
            else:
                await manager.send_personal_message(json.dumps(response_data), user_id)
                
    except Exception as e:
        logger.error(f"Failed to generate AI response: {e}")


@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(
    conversation_data: ConversationCreate,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new conversation."""
    
    try:
        conversation = await chat_service.create_conversation(
            db, current_user.id, conversation_data
        )
        
        logger.info("Conversation created", conversation_id=conversation.id, user_id=current_user.id)
        
        return ConversationResponse.from_orm(conversation)
        
    except Exception as e:
        logger.error(f"Failed to create conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create conversation"
        )


@router.get("/conversations", response_model=List[ConversationResponse])
async def get_user_conversations(
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = 50
):
    """Get user's conversations."""
    
    try:
        conversations = await chat_service.get_user_conversations(db, current_user.id, limit)
        return [ConversationResponse.from_orm(conv) for conv in conversations]
        
    except Exception as e:
        logger.error(f"Failed to get conversations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversations"
        )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get specific conversation."""
    
    try:
        conversation = await chat_service.get_conversation(db, conversation_id, current_user.id)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        return ConversationResponse.from_orm(conversation)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversation"
        )


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = 100,
    offset: int = 0
):
    """Get messages from a conversation."""
    
    try:
        # Verify user has access to conversation
        conversation = await chat_service.get_conversation(db, conversation_id, current_user.id)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        messages = await chat_service.get_conversation_messages(db, conversation_id, limit, offset)
        return [MessageResponse.from_orm(msg) for msg in messages]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get messages: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve messages"
        )


@router.post("/conversations/{conversation_id}/messages", response_model=MessageResponse)
async def send_message(
    conversation_id: int,
    message_data: MessageCreate,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send a message in a conversation."""
    
    try:
        # Verify user has access to conversation
        conversation = await chat_service.get_conversation(db, conversation_id, current_user.id)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        # Create message
        message = await chat_service.create_message(
            db, current_user.id, conversation_id, message_data.content, message_data.message_type
        )
        
        # Send via WebSocket to other participants
        response_data = {
            "type": "new_message",
            "message": {
                "id": message.id,
                "content": message.content,
                "user_id": message.user_id,
                "conversation_id": message.conversation_id,
                "created_at": message.created_at.isoformat(),
                "message_type": message.message_type
            }
        }
        await manager.send_conversation_message(json.dumps(response_data), conversation_id)
        
        logger.info("Message sent", message_id=message.id, conversation_id=conversation_id)
        
        return MessageResponse.from_orm(message)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to send message: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send message"
        )


@router.post("/ai/query", response_model=AIQueryResponse)
async def query_ai(
    query_data: AIQueryRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis)
):
    """Query AI for a response."""
    
    try:
        # Check rate limiting
        rate_limit_passed = await auth_service.check_rate_limit(
            current_user.id, "ai_query", limit=10
        )
        
        if not rate_limit_passed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded for AI queries"
            )
        
        # Check cache for similar queries
        query_hash = hashlib.md5(query_data.query.encode()).hexdigest()
        cache_key = CacheKeys.ai_response_cache(query_hash)
        
        cached_response = await redis.get(cache_key)
        if cached_response and query_data.use_cache:
            logger.info("AI response served from cache", user_id=current_user.id)
            return AIQueryResponse(**cached_response)
        
        # Generate AI response
        ai_response = await ai_service.generate_response(
            query_data.query, current_user.id, query_data.conversation_id
        )
        
        if not ai_response:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI service is currently unavailable"
            )
        
        # Cache the response
        response_obj = AIQueryResponse(
            response=ai_response["content"],
            confidence=ai_response["confidence"],
            model=ai_response["model"],
            processing_time_ms=ai_response["processing_time"]
        )
        
        await redis.set(cache_key, response_obj.dict(), expire=3600)  # Cache for 1 hour
        
        logger.info("AI query processed", user_id=current_user.id, confidence=ai_response["confidence"])
        
        return response_obj
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to process AI query: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process AI query"
        )


@router.put("/conversations/{conversation_id}/end")
async def end_conversation(
    conversation_id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """End a conversation."""
    
    try:
        conversation = await chat_service.get_conversation(db, conversation_id, current_user.id)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        # End the conversation
        conversation.end_conversation()
        await db.commit()
        
        # Notify participants via WebSocket
        response_data = {
            "type": "conversation_ended",
            "conversation_id": conversation_id
        }
        await manager.send_conversation_message(json.dumps(response_data), conversation_id)
        
        logger.info("Conversation ended", conversation_id=conversation_id, user_id=current_user.id)
        
        return {"message": "Conversation ended successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to end conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to end conversation"
        )
