"""
Authentication service for user authentication and authorization.
Handles login, token validation, and security operations.
"""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import structlog
from datetime import datetime, timedelta
import secrets
import string

from app.core.database import get_db
from app.core.redis import get_redis, CacheKeys
from app.models.user import User, UserStatus
from app.services.user_service import UserService
from app.utils.jwt import verify_token
from app.core.config import settings

logger = structlog.get_logger()
security = HTTPBearer()


class AuthService:
    """Service class for authentication operations."""
    
    def __init__(self):
        self.user_service = UserService()
        self.redis = get_redis()
    
    async def authenticate_user(self, db: AsyncSession, email: str, password: str) -> Optional[User]:
        """Authenticate user with email and password."""
        try:
            # Get user by email
            user = await self.user_service.get_user_by_email(db, email)
            
            if not user:
                logger.warning("Authentication failed: user not found", email=email)
                return None
            
            # Check if account is locked
            if user.is_locked():
                logger.warning("Authentication failed: account locked", user_id=user.id)
                return None
            
            # Verify password
            if not user.verify_password(password):
                # Increment failed attempts
                await self.user_service.increment_failed_login_attempts(db, user.id)
                logger.warning("Authentication failed: invalid password", user_id=user.id)
                return None
            
            # Check if user is active
            if user.status != UserStatus.ACTIVE or not user.is_active:
                logger.warning("Authentication failed: user not active", user_id=user.id)
                return None
            
            logger.info("User authenticated successfully", user_id=user.id, email=user.email)
            return user
            
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return None
    
    async def get_current_user(
        self,
        credentials: HTTPAuthorizationCredentials = Depends(security),
        db: AsyncSession = Depends(get_db)
    ) -> User:
        """Get current authenticated user from JWT token."""
        
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
        try:
            # Verify token
            payload = verify_token(credentials.credentials, token_type="access")
            user_id = payload.get("sub")
            
            if user_id is None:
                raise credentials_exception
            
            user_id = int(user_id)
            
        except Exception:
            raise credentials_exception
        
        # Get user from database
        user = await self.user_service.get_user_by_id(db, user_id)
        
        if user is None or user.status != UserStatus.ACTIVE:
            raise credentials_exception
        
        # Check if session exists in Redis
        session_key = CacheKeys.user_session(user_id)
        session_data = await self.redis.get(session_key)
        
        if not session_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired or invalid"
            )
        
        return user
    
    async def get_current_active_user(
        self,
        current_user: User = Depends(get_current_user)
    ) -> User:
        """Get current active user (additional check for active status)."""
        
        if not current_user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user"
            )
        
        return current_user
    
    async def get_current_admin_user(
        self,
        current_user: User = Depends(get_current_user)
    ) -> User:
        """Get current user if they are an admin."""
        
        if not current_user.can_access_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )
        
        return current_user
    
    async def create_password_reset_token(self, db: AsyncSession, user: User) -> str:
        """Create password reset token for user."""
        try:
            # Generate secure random token
            token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
            
            # Set expiration (1 hour from now)
            expires_at = datetime.utcnow() + timedelta(hours=1)
            
            # Update user with reset token
            user.password_reset_token = token
            user.password_reset_expires = expires_at
            
            await db.commit()
            
            # Store in Redis for faster lookup
            reset_key = f"password_reset:{token}"
            await self.redis.set(
                reset_key,
                {
                    "user_id": user.id,
                    "email": user.email,
                    "expires_at": expires_at.isoformat()
                },
                expire=3600  # 1 hour
            )
            
            logger.info("Password reset token created", user_id=user.id, email=user.email)
            
            # TODO: Send email with reset link
            # await self.send_password_reset_email(user, token)
            
            return token
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create password reset token: {e}")
            raise
    
    async def reset_password_with_token(
        self, 
        db: AsyncSession, 
        token: str, 
        new_password: str
    ) -> bool:
        """Reset password using reset token."""
        try:
            # Check Redis first
            reset_key = f"password_reset:{token}"
            reset_data = await self.redis.get(reset_key)
            
            if not reset_data:
                # Fallback to database
                result = await db.execute(
                    select(User).where(
                        User.password_reset_token == token,
                        User.password_reset_expires > datetime.utcnow()
                    )
                )
                user = result.scalar_one_or_none()
            else:
                user_id = reset_data.get("user_id")
                user = await self.user_service.get_user_by_id(db, user_id)
            
            if not user:
                logger.warning("Invalid or expired reset token", token=token)
                return False
            
            # Update password
            user.set_password(new_password)
            user.password_reset_token = None
            user.password_reset_expires = None
            user.failed_login_attempts = 0  # Reset failed attempts
            user.locked_until = None  # Unlock account
            
            await db.commit()
            
            # Remove from Redis
            await self.redis.delete(reset_key)
            
            # Invalidate all user sessions
            session_key = CacheKeys.user_session(user.id)
            await self.redis.delete(session_key)
            
            logger.info("Password reset successfully", user_id=user.id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to reset password: {e}")
            return False
    
    async def validate_session(self, user_id: int) -> bool:
        """Validate if user session is active."""
        try:
            session_key = CacheKeys.user_session(user_id)
            session_data = await self.redis.get(session_key)
            return session_data is not None
            
        except Exception as e:
            logger.error(f"Failed to validate session for user {user_id}: {e}")
            return False
    
    async def invalidate_session(self, user_id: int) -> bool:
        """Invalidate user session."""
        try:
            session_key = CacheKeys.user_session(user_id)
            await self.redis.delete(session_key)
            
            logger.info("Session invalidated", user_id=user_id)
            return True
            
        except Exception as e:
            logger.error(f"Failed to invalidate session for user {user_id}: {e}")
            return False
    
    async def invalidate_all_user_sessions(self, user_id: int) -> bool:
        """Invalidate all sessions for a user."""
        try:
            # For now, we only have one session per user
            # In a more complex setup, you might have multiple sessions
            return await self.invalidate_session(user_id)
            
        except Exception as e:
            logger.error(f"Failed to invalidate all sessions for user {user_id}: {e}")
            return False
    
    async def check_rate_limit(self, user_id: int, endpoint: str, limit: int = None) -> bool:
        """Check if user has exceeded rate limit for endpoint."""
        try:
            if not settings.ENABLE_RATE_LIMITING:
                return True
            
            rate_limit = limit or settings.API_RATE_LIMIT
            period = settings.API_RATE_LIMIT_PERIOD
            
            rate_key = CacheKeys.rate_limit(user_id, endpoint)
            
            # Get current count
            current_count = await self.redis.get(rate_key) or 0
            
            if int(current_count) >= rate_limit:
                logger.warning(
                    "Rate limit exceeded",
                    user_id=user_id,
                    endpoint=endpoint,
                    count=current_count,
                    limit=rate_limit
                )
                return False
            
            # Increment count
            await self.redis.increment(rate_key)
            
            # Set expiration if this is the first request
            if int(current_count) == 0:
                await self.redis.client.expire(rate_key, period)
            
            return True
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            # Allow request if rate limiting fails
            return True
    
    async def enable_two_factor_auth(self, db: AsyncSession, user_id: int, secret: str) -> bool:
        """Enable two-factor authentication for user."""
        try:
            user = await self.user_service.get_user_by_id(db, user_id)
            if not user:
                return False
            
            user.two_factor_enabled = True
            user.two_factor_secret = secret
            
            await db.commit()
            
            logger.info("Two-factor authentication enabled", user_id=user_id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to enable 2FA for user {user_id}: {e}")
            return False
    
    async def disable_two_factor_auth(self, db: AsyncSession, user_id: int) -> bool:
        """Disable two-factor authentication for user."""
        try:
            user = await self.user_service.get_user_by_id(db, user_id)
            if not user:
                return False
            
            user.two_factor_enabled = False
            user.two_factor_secret = None
            
            await db.commit()
            
            logger.info("Two-factor authentication disabled", user_id=user_id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to disable 2FA for user {user_id}: {e}")
            return False
    
    async def verify_two_factor_code(self, user: User, code: str) -> bool:
        """Verify two-factor authentication code."""
        try:
            if not user.two_factor_enabled or not user.two_factor_secret:
                return False
            
            # TODO: Implement TOTP verification
            # import pyotp
            # totp = pyotp.TOTP(user.two_factor_secret)
            # return totp.verify(code, valid_window=1)
            
            # For now, return True for development
            return True
            
        except Exception as e:
            logger.error(f"2FA verification failed for user {user.id}: {e}")
            return False
