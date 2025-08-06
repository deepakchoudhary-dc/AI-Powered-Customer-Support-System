"""
User service for user management operations.
Handles user CRUD operations and business logic.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
import structlog
from datetime import datetime

from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import UserRegister, UserUpdate
from app.core.redis import get_redis, CacheKeys

logger = structlog.get_logger()


class UserService:
    """Service class for user operations."""
    
    def __init__(self):
        self.redis = get_redis()
    
    async def create_user(self, db: AsyncSession, user_data: UserRegister) -> User:
        """Create a new user."""
        try:
            user = User(
                email=user_data.email.lower(),
                username=user_data.username.lower(),
                first_name=user_data.first_name,
                last_name=user_data.last_name,
                phone_number=user_data.phone_number,
                company=user_data.company,
                department=user_data.department,
                role=UserRole.CUSTOMER,  # Default role
                status=UserStatus.ACTIVE
            )
            
            # Set password
            user.set_password(user_data.password)
            
            db.add(user)
            await db.commit()
            await db.refresh(user)
            
            logger.info("User created successfully", user_id=user.id, email=user.email)
            return user
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create user: {e}")
            raise
    
    async def get_user_by_id(self, db: AsyncSession, user_id: int) -> Optional[User]:
        """Get user by ID."""
        try:
            # Try cache first
            cache_key = CacheKeys.user_profile(user_id)
            cached_user = await self.redis.get(cache_key)
            
            if cached_user:
                logger.debug("User found in cache", user_id=user_id)
                # Note: In a real implementation, you'd need to reconstruct the User object
                # For now, we'll fetch from DB and cache the result
            
            # Fetch from database
            result = await db.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()
            
            if user:
                # Cache user profile
                user_data = {
                    "id": user.id,
                    "email": user.email,
                    "username": user.username,
                    "full_name": user.full_name,
                    "role": user.role,
                    "status": user.status
                }
                await self.redis.set(cache_key, user_data, expire=1800)  # 30 minutes
            
            return user
            
        except Exception as e:
            logger.error(f"Failed to get user by ID {user_id}: {e}")
            raise
    
    async def get_user_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        """Get user by email."""
        try:
            result = await db.execute(
                select(User).where(User.email == email.lower())
            )
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            raise
    
    async def get_user_by_username(self, db: AsyncSession, username: str) -> Optional[User]:
        """Get user by username."""
        try:
            result = await db.execute(
                select(User).where(User.username == username.lower())
            )
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Failed to get user by username {username}: {e}")
            raise
    
    async def update_user(self, db: AsyncSession, user_id: int, user_data: Dict[str, Any]) -> User:
        """Update user information."""
        try:
            # Get current user
            user = await self.get_user_by_id(db, user_id)
            if not user:
                raise ValueError("User not found")
            
            # Update fields
            for field, value in user_data.items():
                if hasattr(user, field) and value is not None:
                    setattr(user, field, value)
            
            await db.commit()
            await db.refresh(user)
            
            # Invalidate cache
            cache_key = CacheKeys.user_profile(user_id)
            await self.redis.delete(cache_key)
            
            logger.info("User updated successfully", user_id=user_id)
            return user
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update user {user_id}: {e}")
            raise
    
    async def update_password(self, db: AsyncSession, user_id: int, new_password: str) -> bool:
        """Update user password."""
        try:
            user = await self.get_user_by_id(db, user_id)
            if not user:
                raise ValueError("User not found")
            
            user.set_password(new_password)
            await db.commit()
            
            logger.info("Password updated successfully", user_id=user_id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update password for user {user_id}: {e}")
            raise
    
    async def update_last_login(self, db: AsyncSession, user_id: int) -> bool:
        """Update user's last login timestamp."""
        try:
            await db.execute(
                update(User)
                .where(User.id == user_id)
                .values(
                    last_login=func.now(),
                    failed_login_attempts=0,  # Reset failed attempts on successful login
                    locked_until=None
                )
            )
            await db.commit()
            
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update last login for user {user_id}: {e}")
            return False
    
    async def increment_failed_login_attempts(self, db: AsyncSession, user_id: int) -> int:
        """Increment failed login attempts for user."""
        try:
            user = await self.get_user_by_id(db, user_id)
            if not user:
                return 0
            
            user.failed_login_attempts += 1
            
            # Lock account after 5 failed attempts for 30 minutes
            if user.failed_login_attempts >= 5:
                from datetime import timedelta
                user.locked_until = datetime.utcnow() + timedelta(minutes=30)
            
            await db.commit()
            
            logger.warning(
                "Failed login attempt recorded",
                user_id=user_id,
                attempts=user.failed_login_attempts,
                locked=user.is_locked()
            )
            
            return user.failed_login_attempts
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to increment login attempts for user {user_id}: {e}")
            return 0
    
    async def get_users_by_role(self, db: AsyncSession, role: UserRole, limit: int = 100) -> List[User]:
        """Get users by role."""
        try:
            result = await db.execute(
                select(User)
                .where(User.role == role)
                .where(User.status == UserStatus.ACTIVE)
                .limit(limit)
            )
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Failed to get users by role {role}: {e}")
            raise
    
    async def search_users(
        self, 
        db: AsyncSession, 
        query: str, 
        role: Optional[UserRole] = None,
        limit: int = 50
    ) -> List[User]:
        """Search users by name, email, or username."""
        try:
            search_filter = (
                User.email.ilike(f"%{query}%") |
                User.username.ilike(f"%{query}%") |
                User.first_name.ilike(f"%{query}%") |
                User.last_name.ilike(f"%{query}%")
            )
            
            stmt = select(User).where(search_filter)
            
            if role:
                stmt = stmt.where(User.role == role)
            
            stmt = stmt.where(User.status == UserStatus.ACTIVE).limit(limit)
            
            result = await db.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Failed to search users with query '{query}': {e}")
            raise
    
    async def deactivate_user(self, db: AsyncSession, user_id: int) -> bool:
        """Deactivate user account."""
        try:
            await db.execute(
                update(User)
                .where(User.id == user_id)
                .values(
                    status=UserStatus.INACTIVE,
                    is_active=False
                )
            )
            await db.commit()
            
            # Invalidate cache
            cache_key = CacheKeys.user_profile(user_id)
            await self.redis.delete(cache_key)
            
            # Invalidate session
            session_key = CacheKeys.user_session(user_id)
            await self.redis.delete(session_key)
            
            logger.info("User deactivated", user_id=user_id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to deactivate user {user_id}: {e}")
            return False
    
    async def activate_user(self, db: AsyncSession, user_id: int) -> bool:
        """Activate user account."""
        try:
            await db.execute(
                update(User)
                .where(User.id == user_id)
                .values(
                    status=UserStatus.ACTIVE,
                    is_active=True
                )
            )
            await db.commit()
            
            # Invalidate cache
            cache_key = CacheKeys.user_profile(user_id)
            await self.redis.delete(cache_key)
            
            logger.info("User activated", user_id=user_id)
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to activate user {user_id}: {e}")
            return False
    
    async def delete_user(self, db: AsyncSession, user_id: int) -> bool:
        """Delete user account (soft delete by setting status)."""
        try:
            # Don't actually delete, just mark as inactive
            return await self.deactivate_user(db, user_id)
            
        except Exception as e:
            logger.error(f"Failed to delete user {user_id}: {e}")
            return False
    
    async def get_user_stats(self, db: AsyncSession) -> Dict[str, Any]:
        """Get user statistics."""
        try:
            # Total users by role
            roles_result = await db.execute(
                select(User.role, func.count(User.id))
                .where(User.status == UserStatus.ACTIVE)
                .group_by(User.role)
            )
            
            role_counts = dict(roles_result.all())
            
            # Total users by status
            status_result = await db.execute(
                select(User.status, func.count(User.id))
                .group_by(User.status)
            )
            
            status_counts = dict(status_result.all())
            
            # Users registered in last 30 days
            from datetime import timedelta
            thirty_days_ago = datetime.utcnow() - timedelta(days=30)
            
            recent_users_result = await db.execute(
                select(func.count(User.id))
                .where(User.created_at >= thirty_days_ago)
            )
            
            recent_users = recent_users_result.scalar()
            
            return {
                "total_users": sum(status_counts.values()),
                "users_by_role": role_counts,
                "users_by_status": status_counts,
                "recent_users_30_days": recent_users
            }
            
        except Exception as e:
            logger.error(f"Failed to get user stats: {e}")
            raise
