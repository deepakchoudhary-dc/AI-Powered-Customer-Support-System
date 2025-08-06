"""
JWT token utilities for authentication.
Handles token creation, verification, and validation.
"""

from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import jwt
from jwt.exceptions import InvalidTokenError
import structlog

from app.core.config import settings

logger = structlog.get_logger()


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token."""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "type": "access"})
    
    try:
        encoded_jwt = jwt.encode(
            to_encode, 
            settings.JWT_SECRET_KEY, 
            algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt
    except Exception as e:
        logger.error(f"Failed to create access token: {e}")
        raise


def create_refresh_token(data: Dict[str, Any]) -> str:
    """Create JWT refresh token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({"exp": expire, "type": "refresh"})
    
    try:
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt
    except Exception as e:
        logger.error(f"Failed to create refresh token: {e}")
        raise


def verify_token(token: str, token_type: str = None) -> Dict[str, Any]:
    """Verify and decode JWT token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        
        # Check token type if specified
        if token_type and payload.get("type") != token_type:
            raise InvalidTokenError(f"Invalid token type. Expected {token_type}")
        
        return payload
        
    except jwt.ExpiredSignatureError:
        logger.warning("Token has expired")
        raise InvalidTokenError("Token has expired")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        raise InvalidTokenError(f"Invalid token: {e}")
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise InvalidTokenError(f"Token verification failed: {e}")


def decode_token_without_verification(token: str) -> Optional[Dict[str, Any]]:
    """Decode token without verification (for debugging/logging)."""
    try:
        return jwt.decode(token, options={"verify_signature": False})
    except Exception:
        return None


def get_token_expiry(token: str) -> Optional[datetime]:
    """Get token expiration time."""
    try:
        payload = decode_token_without_verification(token)
        if payload and "exp" in payload:
            return datetime.fromtimestamp(payload["exp"])
        return None
    except Exception:
        return None


def is_token_expired(token: str) -> bool:
    """Check if token is expired."""
    try:
        expiry = get_token_expiry(token)
        if expiry:
            return datetime.utcnow() > expiry
        return True
    except Exception:
        return True


def extract_user_id_from_token(token: str) -> Optional[int]:
    """Extract user ID from token without full verification."""
    try:
        payload = decode_token_without_verification(token)
        if payload and "sub" in payload:
            return int(payload["sub"])
        return None
    except Exception:
        return None
