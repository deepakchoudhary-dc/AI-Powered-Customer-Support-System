"""
API client for communicating with the backend services.
Handles HTTP requests, authentication, and error handling.
"""

import requests
import streamlit as st
from typing import Dict, Any, Optional, List
import json
from datetime import datetime
import logging

from frontend.utils.config import load_config

logger = logging.getLogger(__name__)


class APIClient:
    """Client for backend API communication."""
    
    def __init__(self):
        self.config = load_config()
        self.base_url = self.config.api_base_url
        self.timeout = self.config.api_timeout
        self.session = requests.Session()
        
        # Set default headers
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json"
        })
    
    def set_auth_token(self, token: str):
        """Set authentication token for requests."""
        self.session.headers["Authorization"] = f"Bearer {token}"
    
    def clear_auth_token(self):
        """Clear authentication token."""
        if "Authorization" in self.session.headers:
            del self.session.headers["Authorization"]
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Make HTTP request with error handling."""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                timeout=self.timeout,
                **kwargs
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 401:
                st.error("Authentication failed. Please log in again.")
                return None
            elif response.status_code == 403:
                st.error("Access forbidden. You don't have permission for this action.")
                return None
            elif response.status_code == 404:
                st.error("Resource not found.")
                return None
            elif response.status_code == 429:
                st.error("Rate limit exceeded. Please try again later.")
                return None
            else:
                error_msg = f"API request failed with status {response.status_code}"
                try:
                    error_detail = response.json().get("detail", "Unknown error")
                    error_msg += f": {error_detail}"
                except:
                    pass
                
                st.error(error_msg)
                logger.error(f"API request failed: {method} {url} - {response.status_code}")
                return None
                
        except requests.RequestException as e:
            st.error(f"Network error: {str(e)}")
            logger.error(f"Network error: {e}")
            return None
        except Exception as e:
            st.error(f"Unexpected error: {str(e)}")
            logger.error(f"Unexpected error: {e}")
            return None
    
    # Authentication endpoints
    def login(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user and get access token."""
        data = {
            "email": email,
            "password": password
        }
        
        response = self._make_request("POST", "/auth/login", json=data)
        
        if response and "access_token" in response:
            self.set_auth_token(response["access_token"])
            return response
        
        return None
    
    def register(self, email: str, password: str, first_name: str, last_name: str, username: str) -> bool:
        """Register new user account."""
        data = {
            "email": email,
            "password": password,
            "first_name": first_name,
            "last_name": last_name,
            "username": username
        }
        
        response = self._make_request("POST", "/auth/register", json=data)
        return response is not None
    
    def logout(self) -> bool:
        """Logout user and clear token."""
        response = self._make_request("POST", "/auth/logout")
        self.clear_auth_token()
        return response is not None
    
    def get_current_user(self) -> Optional[Dict[str, Any]]:
        """Get current user information."""
        return self._make_request("GET", "/auth/me")
    
    # Chat endpoints
    def create_conversation(self, title: str = None, ticket_id: int = None) -> Optional[Dict[str, Any]]:
        """Create a new conversation."""
        data = {}
        if title:
            data["title"] = title
        if ticket_id:
            data["ticket_id"] = ticket_id
        
        return self._make_request("POST", "/chat/conversations", json=data)
    
    def get_conversations(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's conversations."""
        params = {"limit": limit}
        response = self._make_request("GET", "/chat/conversations", params=params)
        return response if response else []
    
    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        """Get specific conversation."""
        return self._make_request("GET", f"/chat/conversations/{conversation_id}")
    
    def get_conversation_messages(self, conversation_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        """Get messages from a conversation."""
        params = {"limit": limit}
        response = self._make_request(
            "GET", 
            f"/chat/conversations/{conversation_id}/messages",
            params=params
        )
        return response if response else []
    
    def send_message(self, conversation_id: int, content: str, message_type: str = "text") -> Optional[Dict[str, Any]]:
        """Send a message in a conversation."""
        data = {
            "content": content,
            "message_type": message_type
        }
        
        return self._make_request(
            "POST",
            f"/chat/conversations/{conversation_id}/messages",
            json=data
        )
    
    def end_conversation(self, conversation_id: int) -> bool:
        """End a conversation."""
        response = self._make_request("PUT", f"/chat/conversations/{conversation_id}/end")
        return response is not None
    
    def query_ai(self, query: str, conversation_id: int = None, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """Query AI for a response."""
        data = {
            "query": query,
            "use_cache": use_cache
        }
        
        if conversation_id:
            data["conversation_id"] = conversation_id
        
        return self._make_request("POST", "/chat/ai/query", json=data)
    
    def provide_message_feedback(self, message_id: int, liked: bool, feedback: str = None) -> bool:
        """Provide feedback on a message."""
        data = {
            "message_id": message_id,
            "liked": liked
        }
        
        if feedback:
            data["feedback"] = feedback
        
        response = self._make_request("POST", "/chat/feedback", json=data)
        return response is not None
    
    # Ticket endpoints
    def create_ticket(self, subject: str, description: str, category: str = "general", priority: str = "medium") -> Optional[Dict[str, Any]]:
        """Create a new support ticket."""
        data = {
            "subject": subject,
            "description": description,
            "category": category,
            "priority": priority
        }
        
        return self._make_request("POST", "/tickets", json=data)
    
    def get_tickets(self, status: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's tickets."""
        params = {"limit": limit}
        if status:
            params["status"] = status
        
        response = self._make_request("GET", "/tickets", params=params)
        return response if response else []
    
    def get_ticket(self, ticket_id: int) -> Optional[Dict[str, Any]]:
        """Get specific ticket."""
        return self._make_request("GET", f"/tickets/{ticket_id}")
    
    def update_ticket_status(self, ticket_id: int, status: str) -> bool:
        """Update ticket status."""
        data = {"status": status}
        response = self._make_request("PUT", f"/tickets/{ticket_id}/status", json=data)
        return response is not None
    
    def add_ticket_comment(self, ticket_id: int, comment: str) -> Optional[Dict[str, Any]]:
        """Add comment to a ticket."""
        data = {"comment": comment}
        return self._make_request("POST", f"/tickets/{ticket_id}/comments", json=data)
    
    # Admin endpoints (for agents and admins)
    def get_dashboard_stats(self) -> Optional[Dict[str, Any]]:
        """Get dashboard statistics."""
        return self._make_request("GET", "/admin/dashboard/stats")
    
    def get_active_conversations(self) -> List[Dict[str, Any]]:
        """Get all active conversations (for agents)."""
        response = self._make_request("GET", "/admin/conversations/active")
        return response if response else []
    
    def assign_conversation_to_agent(self, conversation_id: int, agent_id: int) -> bool:
        """Assign conversation to an agent."""
        data = {"agent_id": agent_id}
        response = self._make_request("PUT", f"/admin/conversations/{conversation_id}/assign", json=data)
        return response is not None
    
    def get_ticket_queue(self, status: str = None, priority: str = None) -> List[Dict[str, Any]]:
        """Get ticket queue for agents."""
        params = {}
        if status:
            params["status"] = status
        if priority:
            params["priority"] = priority
        
        response = self._make_request("GET", "/admin/tickets/queue", params=params)
        return response if response else []
    
    def assign_ticket_to_agent(self, ticket_id: int, agent_id: int) -> bool:
        """Assign ticket to an agent."""
        data = {"agent_id": agent_id}
        response = self._make_request("PUT", f"/admin/tickets/{ticket_id}/assign", json=data)
        return response is not None
    
    def get_analytics_data(self, period: str = "week") -> Optional[Dict[str, Any]]:
        """Get analytics data."""
        params = {"period": period}
        return self._make_request("GET", "/admin/analytics", params=params)
    
    # Health check
    def health_check(self) -> bool:
        """Check if API is healthy."""
        try:
            response = self._make_request("GET", "/health")
            return response is not None
        except:
            return False
    
    # File upload
    def upload_file(self, file, conversation_id: int = None, ticket_id: int = None) -> Optional[Dict[str, Any]]:
        """Upload a file."""
        files = {"file": file}
        data = {}
        
        if conversation_id:
            data["conversation_id"] = conversation_id
        if ticket_id:
            data["ticket_id"] = ticket_id
        
        # Remove Content-Type header for file upload
        headers = self.session.headers.copy()
        if "Content-Type" in headers:
            del headers["Content-Type"]
        
        try:
            url = f"{self.base_url}/files/upload"
            response = requests.post(
                url,
                files=files,
                data=data,
                headers=headers,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                st.error(f"File upload failed: {response.status_code}")
                return None
                
        except Exception as e:
            st.error(f"File upload error: {str(e)}")
            return None
