"""
Authentication manager for Streamlit frontend.
Handles user authentication, session management, and token refresh.
"""

import streamlit as st
import jwt
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import logging

from frontend.utils.api_client import APIClient
from frontend.utils.config import load_config

logger = logging.getLogger(__name__)


class AuthManager:
    """Manages user authentication and session state."""
    
    def __init__(self):
        self.config = load_config()
        self.api_client = APIClient()
        
        # Initialize session state variables
        if 'auth_token' not in st.session_state:
            st.session_state.auth_token = None
        
        if 'refresh_token' not in st.session_state:
            st.session_state.refresh_token = None
        
        if 'user_info' not in st.session_state:
            st.session_state.user_info = None
        
        if 'token_expiry' not in st.session_state:
            st.session_state.token_expiry = None
    
    def login(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user with email and password."""
        try:
            # Call API login endpoint
            response = self.api_client.login(email, password)
            
            if response and "access_token" in response:
                # Store tokens in session state
                st.session_state.auth_token = response["access_token"]
                st.session_state.refresh_token = response.get("refresh_token")
                
                # Decode token to get expiry
                try:
                    decoded_token = jwt.decode(
                        response["access_token"],
                        options={"verify_signature": False}
                    )
                    st.session_state.token_expiry = datetime.fromtimestamp(decoded_token.get("exp", 0))
                except:
                    # Fallback: assume token expires in 30 minutes
                    st.session_state.token_expiry = datetime.now() + timedelta(minutes=30)
                
                # Get user information
                user_info = self.get_current_user()
                if user_info:
                    st.session_state.user_info = user_info
                    logger.info(f"User logged in: {user_info.get('email')}")
                    return user_info
                else:
                    # Clear tokens if user info fetch failed
                    self.logout()
                    return None
            
            return None
            
        except Exception as e:
            logger.error(f"Login error: {e}")
            st.error("Login failed. Please try again.")
            return None
    
    def register(self, email: str, password: str, first_name: str, last_name: str, username: str) -> bool:
        """Register a new user account."""
        try:
            success = self.api_client.register(email, password, first_name, last_name, username)
            
            if success:
                logger.info(f"User registered: {email}")
                return True
            else:
                return False
                
        except Exception as e:
            logger.error(f"Registration error: {e}")
            st.error("Registration failed. Please try again.")
            return False
    
    def logout(self):
        """Logout user and clear session state."""
        try:
            # Call API logout endpoint
            self.api_client.logout()
            
            # Clear session state
            st.session_state.auth_token = None
            st.session_state.refresh_token = None
            st.session_state.user_info = None
            st.session_state.token_expiry = None
            
            # Clear API client token
            self.api_client.clear_auth_token()
            
            logger.info("User logged out")
            
        except Exception as e:
            logger.error(f"Logout error: {e}")
    
    def is_authenticated(self) -> bool:
        """Check if user is currently authenticated."""
        if not st.session_state.auth_token:
            return False
        
        # Check if token is expired
        if st.session_state.token_expiry:
            if datetime.now() >= st.session_state.token_expiry:
                # Try to refresh token
                if not self.refresh_token():
                    return False
        
        # Set token in API client
        self.api_client.set_auth_token(st.session_state.auth_token)
        return True
    
    def refresh_token(self) -> bool:
        """Refresh the access token using refresh token."""
        if not st.session_state.refresh_token:
            return False
        
        try:
            # This would call a refresh token endpoint
            # For now, we'll just return False to trigger re-login
            # In a real implementation, you'd have a refresh endpoint
            return False
            
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            return False
    
    def get_current_user(self) -> Optional[Dict[str, Any]]:
        """Get current user information."""
        if not self.is_authenticated():
            return None
        
        try:
            user_info = self.api_client.get_current_user()
            if user_info:
                st.session_state.user_info = user_info
            return user_info
            
        except Exception as e:
            logger.error(f"Get current user error: {e}")
            return None
    
    def get_user_role(self) -> Optional[str]:
        """Get current user's role."""
        if st.session_state.user_info:
            return st.session_state.user_info.get("role")
        return None
    
    def is_admin(self) -> bool:
        """Check if current user is an admin."""
        role = self.get_user_role()
        return role in ["admin", "agent"]
    
    def is_agent(self) -> bool:
        """Check if current user is an agent."""
        role = self.get_user_role()
        return role == "agent"
    
    def is_customer(self) -> bool:
        """Check if current user is a customer."""
        role = self.get_user_role()
        return role == "customer"
    
    def require_authentication(self):
        """Decorator/helper to require authentication."""
        if not self.is_authenticated():
            st.error("Please log in to access this feature.")
            st.stop()
    
    def require_admin(self):
        """Decorator/helper to require admin privileges."""
        self.require_authentication()
        if not self.is_admin():
            st.error("Access denied. Admin privileges required.")
            st.stop()
    
    def require_agent(self):
        """Decorator/helper to require agent privileges."""
        self.require_authentication()
        if not (self.is_agent() or self.is_admin()):
            st.error("Access denied. Agent privileges required.")
            st.stop()
    
    def get_token_time_remaining(self) -> Optional[timedelta]:
        """Get time remaining until token expires."""
        if st.session_state.token_expiry:
            remaining = st.session_state.token_expiry - datetime.now()
            return remaining if remaining.total_seconds() > 0 else None
        return None
    
    def should_refresh_token(self) -> bool:
        """Check if token should be refreshed."""
        remaining = self.get_token_time_remaining()
        if remaining:
            # Refresh if less than 5 minutes remaining
            return remaining.total_seconds() < self.config.token_refresh_threshold
        return True
    
    def get_user_permissions(self) -> Dict[str, bool]:
        """Get user permissions based on role."""
        role = self.get_user_role()
        
        if role == "admin":
            return {
                "view_dashboard": True,
                "manage_users": True,
                "manage_tickets": True,
                "view_analytics": True,
                "manage_conversations": True,
                "access_admin_panel": True
            }
        elif role == "agent":
            return {
                "view_dashboard": True,
                "manage_users": False,
                "manage_tickets": True,
                "view_analytics": True,
                "manage_conversations": True,
                "access_admin_panel": False
            }
        elif role == "customer":
            return {
                "view_dashboard": False,
                "manage_users": False,
                "manage_tickets": False,
                "view_analytics": False,
                "manage_conversations": False,
                "access_admin_panel": False
            }
        else:
            return {
                "view_dashboard": False,
                "manage_users": False,
                "manage_tickets": False,
                "view_analytics": False,
                "manage_conversations": False,
                "access_admin_panel": False
            }
    
    def can_access_feature(self, feature: str) -> bool:
        """Check if user can access a specific feature."""
        permissions = self.get_user_permissions()
        return permissions.get(feature, False)
    
    def get_user_display_name(self) -> str:
        """Get user's display name."""
        if st.session_state.user_info:
            first_name = st.session_state.user_info.get("first_name", "")
            last_name = st.session_state.user_info.get("last_name", "")
            if first_name or last_name:
                return f"{first_name} {last_name}".strip()
            return st.session_state.user_info.get("username", "User")
        return "User"
    
    def auto_refresh_check(self):
        """Automatically check and refresh token if needed."""
        if self.is_authenticated() and self.should_refresh_token():
            if not self.refresh_token():
                st.warning("Your session is about to expire. Please log in again.")
                # Could trigger a re-login flow here
