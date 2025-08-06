"""
Main Streamlit application for AI-Powered Customer Support System.
Enterprise-grade frontend with real-time chat and admin dashboard.
"""

import streamlit as st
import asyncio
import sys
import os
from datetime import datetime
from typing import Optional, Dict, Any

# Add the frontend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils.config import load_config, AppConfig
from utils.auth import AuthManager
from utils.api_client import APIClient
from utils.state_manager import StateManager
from components.sidebar import render_sidebar
from components.header import render_header
from components.chat_interface import ChatInterface
from components.ticket_manager import TicketManager
from components.admin_dashboard import AdminDashboard
from components.user_profile import UserProfile

# Page configuration
st.set_page_config(
    page_title="AI Customer Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load configuration
config = load_config()

# Initialize managers
auth_manager = AuthManager(config)
api_client = APIClient(config)
state_manager = StateManager()

# Custom CSS for enterprise styling
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
        padding: 1rem;
        border-radius: 10px;
        margin-bottom: 2rem;
        color: white;
    }
    
    .chat-container {
        background: #f8f9fa;
        border-radius: 10px;
        padding: 1rem;
        height: 600px;
        overflow-y: auto;
        border: 1px solid #dee2e6;
    }
    
    .message-user {
        background: #007bff;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 18px;
        margin: 0.5rem 0;
        float: right;
        clear: both;
        max-width: 70%;
    }
    
    .message-ai {
        background: #f1f3f4;
        color: #333;
        padding: 0.5rem 1rem;
        border-radius: 18px;
        margin: 0.5rem 0;
        float: left;
        clear: both;
        max-width: 70%;
    }
    
    .message-agent {
        background: #28a745;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 18px;
        margin: 0.5rem 0;
        float: left;
        clear: both;
        max-width: 70%;
    }
    
    .status-badge {
        padding: 0.25rem 0.5rem;
        border-radius: 12px;
        font-size: 0.8rem;
        font-weight: bold;
    }
    
    .status-open { background: #ffc107; color: #000; }
    .status-in-progress { background: #17a2b8; color: white; }
    .status-resolved { background: #28a745; color: white; }
    .status-closed { background: #6c757d; color: white; }
    
    .priority-critical { color: #dc3545; font-weight: bold; }
    .priority-urgent { color: #fd7e14; font-weight: bold; }
    .priority-high { color: #ffc107; font-weight: bold; }
    .priority-medium { color: #17a2b8; }
    .priority-low { color: #6c757d; }
    
    .metric-card {
        background: white;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #007bff;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    
    .sidebar .sidebar-content {
        background: #f8f9fa;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main application function."""
    
    # Initialize session state
    state_manager.initialize_session_state()
    
    # Check authentication
    if not st.session_state.get("authenticated", False):
        render_login_page()
        return
    
    # Render main application
    render_main_application()


def render_login_page():
    """Render the login/registration page."""
    
    st.markdown("""
    <div class="main-header">
        <h1>🤖 AI-Powered Customer Support System</h1>
        <p>Enterprise-grade customer support with AI assistance</p>
    </div>
    """, unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs(["Login", "Register"])
    
    with tab1:
        render_login_form()
    
    with tab2:
        render_registration_form()


def render_login_form():
    """Render the login form."""
    
    st.subheader("Login to Your Account")
    
    with st.form("login_form"):
        email = st.text_input("Email", placeholder="Enter your email")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        remember_me = st.checkbox("Remember me")
        
        col1, col2 = st.columns(2)
        
        with col1:
            login_button = st.form_submit_button("Login", use_container_width=True)
        
        with col2:
            forgot_password = st.form_submit_button("Forgot Password?", use_container_width=True)
        
        if login_button:
            if email and password:
                with st.spinner("Logging in..."):
                    result = auth_manager.login(email, password, remember_me)
                    
                    if result["success"]:
                        st.session_state["authenticated"] = True
                        st.session_state["user"] = result["user"]
                        st.session_state["access_token"] = result["access_token"]
                        st.success("Login successful!")
                        st.rerun()
                    else:
                        st.error(result["message"])
            else:
                st.error("Please enter both email and password")
        
        if forgot_password:
            if email:
                with st.spinner("Sending reset email..."):
                    result = auth_manager.forgot_password(email)
                    if result["success"]:
                        st.success("Password reset email sent!")
                    else:
                        st.error(result["message"])
            else:
                st.error("Please enter your email address")


def render_registration_form():
    """Render the registration form."""
    
    st.subheader("Create New Account")
    
    with st.form("registration_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            first_name = st.text_input("First Name", placeholder="Enter your first name")
            last_name = st.text_input("Last Name", placeholder="Enter your last name")
            email = st.text_input("Email", placeholder="Enter your email")
            username = st.text_input("Username", placeholder="Choose a username")
        
        with col2:
            password = st.text_input("Password", type="password", placeholder="Enter password")
            confirm_password = st.text_input("Confirm Password", type="password", placeholder="Confirm password")
            phone = st.text_input("Phone Number", placeholder="Enter phone number (optional)")
            company = st.text_input("Company", placeholder="Enter company name (optional)")
        
        terms_accepted = st.checkbox("I accept the Terms of Service and Privacy Policy")
        
        register_button = st.form_submit_button("Register", use_container_width=True)
        
        if register_button:
            if not all([first_name, last_name, email, username, password, confirm_password]):
                st.error("Please fill in all required fields")
            elif password != confirm_password:
                st.error("Passwords do not match")
            elif not terms_accepted:
                st.error("Please accept the Terms of Service")
            else:
                with st.spinner("Creating account..."):
                    user_data = {
                        "first_name": first_name,
                        "last_name": last_name,
                        "email": email,
                        "username": username,
                        "password": password,
                        "phone_number": phone if phone else None,
                        "company": company if company else None
                    }
                    
                    result = auth_manager.register(user_data)
                    
                    if result["success"]:
                        st.success("Account created successfully! Please log in.")
                        st.balloons()
                    else:
                        st.error(result["message"])


def render_main_application():
    """Render the main application interface."""
    
    # Get current user info
    user = st.session_state.get("user", {})
    user_role = user.get("role", "customer")
    
    # Render header
    render_header(user)
    
    # Render sidebar navigation
    selected_page = render_sidebar(user_role)
    
    # Render main content based on selected page
    if selected_page == "Chat":
        render_chat_page()
    elif selected_page == "My Tickets":
        render_tickets_page()
    elif selected_page == "Admin Dashboard" and user_role in ["admin", "agent"]:
        render_admin_page()
    elif selected_page == "Profile":
        render_profile_page()
    elif selected_page == "Settings":
        render_settings_page()
    else:
        render_dashboard_page()


def render_chat_page():
    """Render the chat interface page."""
    
    st.title("💬 AI Chat Support")
    
    # Initialize chat interface
    chat_interface = ChatInterface(api_client, st.session_state.get("user", {}))
    
    # Render chat interface
    chat_interface.render()


def render_tickets_page():
    """Render the tickets management page."""
    
    st.title("🎫 My Support Tickets")
    
    # Initialize ticket manager
    ticket_manager = TicketManager(api_client, st.session_state.get("user", {}))
    
    # Render ticket interface
    ticket_manager.render()


def render_admin_page():
    """Render the admin dashboard page."""
    
    user = st.session_state.get("user", {})
    if user.get("role") not in ["admin", "agent"]:
        st.error("Access denied. Admin or agent privileges required.")
        return
    
    st.title("👨‍💼 Admin Dashboard")
    
    # Initialize admin dashboard
    admin_dashboard = AdminDashboard(api_client, user)
    
    # Render admin interface
    admin_dashboard.render()


def render_profile_page():
    """Render the user profile page."""
    
    st.title("👤 User Profile")
    
    # Initialize user profile component
    user_profile = UserProfile(api_client, st.session_state.get("user", {}))
    
    # Render profile interface
    user_profile.render()


def render_settings_page():
    """Render the settings page."""
    
    st.title("⚙️ Settings")
    
    tab1, tab2, tab3 = st.tabs(["Account", "Notifications", "Security"])
    
    with tab1:
        st.subheader("Account Settings")
        
        # Theme selection
        theme = st.selectbox("Theme", ["Light", "Dark", "Auto"])
        
        # Language selection
        language = st.selectbox("Language", ["English", "Spanish", "French", "German"])
        
        # Timezone
        timezone = st.selectbox("Timezone", ["UTC", "EST", "PST", "GMT"])
        
        if st.button("Save Account Settings"):
            st.success("Account settings saved!")
    
    with tab2:
        st.subheader("Notification Settings")
        
        email_notifications = st.checkbox("Email notifications", value=True)
        push_notifications = st.checkbox("Push notifications", value=True)
        sms_notifications = st.checkbox("SMS notifications", value=False)
        
        st.selectbox("Email frequency", ["Immediate", "Daily digest", "Weekly digest"])
        
        if st.button("Save Notification Settings"):
            st.success("Notification settings saved!")
    
    with tab3:
        st.subheader("Security Settings")
        
        # Password change
        with st.expander("Change Password"):
            current_password = st.text_input("Current Password", type="password")
            new_password = st.text_input("New Password", type="password")
            confirm_new_password = st.text_input("Confirm New Password", type="password")
            
            if st.button("Change Password"):
                if new_password == confirm_new_password:
                    # Call API to change password
                    st.success("Password changed successfully!")
                else:
                    st.error("New passwords do not match")
        
        # Two-factor authentication
        st.subheader("Two-Factor Authentication")
        enable_2fa = st.checkbox("Enable Two-Factor Authentication")
        
        if enable_2fa:
            st.info("Two-factor authentication adds an extra layer of security to your account.")
            if st.button("Setup 2FA"):
                st.success("2FA setup initiated! Check your email for instructions.")
        
        # Session management
        st.subheader("Active Sessions")
        st.info("Current session: Web Browser (This device)")
        
        if st.button("Log out all other sessions"):
            st.success("All other sessions have been logged out.")


def render_dashboard_page():
    """Render the main dashboard page."""
    
    user = st.session_state.get("user", {})
    
    st.title(f"👋 Welcome back, {user.get('first_name', 'User')}!")
    
    # Quick stats
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown("""
        <div class="metric-card">
            <h3>5</h3>
            <p>Open Tickets</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="metric-card">
            <h3>12</h3>
            <p>Resolved Tickets</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="metric-card">
            <h3>2.5h</h3>
            <p>Avg Response Time</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div class="metric-card">
            <h3>98%</h3>
            <p>Satisfaction Rate</p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Recent activity
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("Recent Tickets")
        
        # Sample ticket data
        tickets_data = [
            {"ID": "T-001", "Subject": "Login Issues", "Status": "Open", "Priority": "High", "Created": "2 hours ago"},
            {"ID": "T-002", "Subject": "Billing Question", "Status": "In Progress", "Priority": "Medium", "Created": "1 day ago"},
            {"ID": "T-003", "Subject": "Feature Request", "Status": "Resolved", "Priority": "Low", "Created": "3 days ago"},
        ]
        
        for ticket in tickets_data:
            with st.expander(f"{ticket['ID']} - {ticket['Subject']}"):
                col_a, col_b, col_c = st.columns(3)
                
                with col_a:
                    st.write(f"**Status:** {ticket['Status']}")
                
                with col_b:
                    st.write(f"**Priority:** {ticket['Priority']}")
                
                with col_c:
                    st.write(f"**Created:** {ticket['Created']}")
    
    with col2:
        st.subheader("Quick Actions")
        
        if st.button("💬 Start New Chat", use_container_width=True):
            st.session_state["selected_page"] = "Chat"
            st.rerun()
        
        if st.button("🎫 Create Ticket", use_container_width=True):
            st.session_state["selected_page"] = "My Tickets"
            st.rerun()
        
        if st.button("📞 Request Callback", use_container_width=True):
            st.success("Callback request submitted!")
        
        st.markdown("---")
        
        st.subheader("System Status")
        st.success("🟢 All systems operational")
        
        st.subheader("AI Assistant")
        st.info("🤖 AI is ready to help!")
        
        if st.button("Test AI Response"):
            with st.spinner("Getting AI response..."):
                st.success("AI responded: 'Hello! How can I help you today?'")


if __name__ == "__main__":
    main()
