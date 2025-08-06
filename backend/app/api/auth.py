"""
Authentication API endpoints.
Handles user registration, login, JWT token management.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
import structlog
from datetime import datetime, timedelta

from app.core.database import get_db
from app.core.redis import get_redis, CacheKeys
from app.core.config import settings
from app.models.user import User, UserRole, UserStatus
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.utils.jwt import create_access_token, create_refresh_token, verify_token
from app.schemas.auth import (
    UserRegister, UserLogin, UserResponse, TokenResponse,
    PasswordReset, PasswordResetConfirm, ChangePassword
)

logger = structlog.get_logger()
router = APIRouter()
security = HTTPBearer()

# Initialize services
auth_service = AuthService()
user_service = UserService()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_data: UserRegister,
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis)
):
    """Register a new user."""
    
    if not settings.ENABLE_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is currently disabled"
        )
    
    try:
        # Check if user already exists
        existing_user = await user_service.get_user_by_email(db, user_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists"
            )
        
        existing_username = await user_service.get_user_by_username(db, user_data.username)
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )
        
        # Create new user
        user = await user_service.create_user(db, user_data)
        
        logger.info(
            "User registered successfully",
            user_id=user.id,
            email=user.email,
            username=user.username
        )
        
        return UserResponse.from_orm(user)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.post("/login", response_model=TokenResponse)
async def login_user(
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis)
):
    """Authenticate user and return JWT tokens."""
    
    try:
        # Authenticate user
        user = await auth_service.authenticate_user(db, login_data.email, login_data.password)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        
        if user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is not active"
            )
        
        if user.is_locked():
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account is temporarily locked"
            )
        
        # Create tokens
        access_token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role}
        )
        refresh_token = create_refresh_token(
            data={"sub": str(user.id)}
        )
        
        # Store session in Redis
        session_data = {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "login_time": datetime.utcnow().isoformat()
        }
        
        session_key = CacheKeys.user_session(user.id)
        await redis.set(session_key, session_data, expire=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        
        # Update last login
        await user_service.update_last_login(db, user.id)
        
        logger.info(
            "User logged in successfully",
            user_id=user.id,
            email=user.email,
            role=user.role
        )
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.from_orm(user)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis)
):
    """Refresh access token using refresh token."""
    
    try:
        # Verify refresh token
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))
        
        # Get user
        user = await user_service.get_user_by_id(db, user_id)
        if not user or user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token or user not active"
            )
        
        # Create new access token
        access_token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role}
        )
        
        # Update session in Redis
        session_data = {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "refresh_time": datetime.utcnow().isoformat()
        }
        
        session_key = CacheKeys.user_session(user.id)
        await redis.set(session_key, session_data, expire=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        
        logger.info("Token refreshed successfully", user_id=user.id)
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=credentials.credentials,  # Keep the same refresh token
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.from_orm(user)
        )
        
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )


@router.post("/logout")
async def logout_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    redis = Depends(get_redis)
):
    """Logout user and invalidate session."""
    
    try:
        # Verify token and get user ID
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))
        
        # Remove session from Redis
        session_key = CacheKeys.user_session(user_id)
        await redis.delete(session_key)
        
        logger.info("User logged out successfully", user_id=user_id)
        
        return {"message": "Logged out successfully"}
        
    except Exception as e:
        logger.error(f"Logout failed: {e}")
        # Don't raise error for logout - just return success
        return {"message": "Logged out"}


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    current_user: User = Depends(auth_service.get_current_user)
):
    """Get current authenticated user information."""
    return UserResponse.from_orm(current_user)


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: dict,  # Will create proper schema later
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update current user profile."""
    
    try:
        updated_user = await user_service.update_user(db, current_user.id, user_update)
        
        logger.info("User profile updated", user_id=current_user.id)
        
        return UserResponse.from_orm(updated_user)
        
    except Exception as e:
        logger.error(f"Profile update failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Profile update failed"
        )


@router.post("/change-password")
async def change_password(
    password_data: ChangePassword,
    current_user: User = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Change user password."""
    
    try:
        # Verify current password
        if not current_user.verify_password(password_data.current_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )
        
        # Update password
        await user_service.update_password(db, current_user.id, password_data.new_password)
        
        logger.info("Password changed successfully", user_id=current_user.id)
        
        return {"message": "Password changed successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password change failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password change failed"
        )


@router.post("/forgot-password")
async def forgot_password(
    reset_data: PasswordReset,
    db: AsyncSession = Depends(get_db)
):
    """Request password reset."""
    
    try:
        # Get user by email
        user = await user_service.get_user_by_email(db, reset_data.email)
        
        if user:
            # Generate reset token and send email
            await auth_service.create_password_reset_token(db, user)
            
            logger.info("Password reset requested", user_id=user.id, email=user.email)
        
        # Always return success to prevent email enumeration
        return {"message": "If the email exists, a password reset link has been sent"}
        
    except Exception as e:
        logger.error(f"Password reset request failed: {e}")
        return {"message": "If the email exists, a password reset link has been sent"}


@router.post("/reset-password")
async def reset_password(
    reset_data: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db)
):
    """Reset password with token."""
    
    try:
        # Verify reset token and update password
        success = await auth_service.reset_password_with_token(
            db, reset_data.token, reset_data.new_password
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token"
            )
        
        logger.info("Password reset completed")
        
        return {"message": "Password reset successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password reset failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset failed"
        )


@router.get("/validate-token")
async def validate_token(
    current_user: User = Depends(auth_service.get_current_user)
):
    """Validate access token."""
    return {
        "valid": True,
        "user_id": current_user.id,
        "email": current_user.email,
        "role": current_user.role
    }
