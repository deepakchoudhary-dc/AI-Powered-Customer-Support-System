"""
Simplified AI Customer Support System for Streamlit deployment.
This version works without the full backend setup for demonstration.
"""

import streamlit as st
import json
import time
import requests
from datetime import datetime
from typing import Dict, Any, List
import os

# Page configuration
st.set_page_config(
    page_title="AI Customer Support System",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    .chat-container {
        background-color: #f8f9fa;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
        border: 1px solid #dee2e6;
        max-height: 500px;
        overflow-y: auto;
    }
    
    .user-message {
        background-color: #007bff;
        color: white;
        padding: 0.8rem 1.2rem;
        border-radius: 18px 18px 5px 18px;
        margin: 0.5rem 0;
        margin-left: 20%;
        text-align: left;
    }
    
    .ai-message {
        background-color: #28a745;
        color: white;
        padding: 0.8rem 1.2rem;
        border-radius: 18px 18px 18px 5px;
        margin: 0.5rem 0;
        margin-right: 20%;
    }
    
    .system-message {
        background-color: #6c757d;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 15px;
        margin: 0.5rem 0;
        text-align: center;
        font-style: italic;
        font-size: 0.9rem;
    }
    
    .confidence-badge {
        background-color: rgba(255, 255, 255, 0.2);
        padding: 0.2rem 0.5rem;
        border-radius: 10px;
        font-size: 0.8rem;
        margin-top: 0.3rem;
        display: inline-block;
    }
    
    .sidebar-section {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
        border: 1px solid #dee2e6;
    }
    
    .metric-card {
        background-color: white;
        padding: 1rem;
        border-radius: 8px;
        border: 1px solid #dee2e6;
        margin: 0.5rem 0;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = []

if 'conversation_active' not in st.session_state:
    st.session_state.conversation_active = False

if 'user_authenticated' not in st.session_state:
    st.session_state.user_authenticated = False

if 'current_user' not in st.session_state:
    st.session_state.current_user = None

if 'tickets' not in st.session_state:
    st.session_state.tickets = []

if 'ai_available' not in st.session_state:
    st.session_state.ai_available = False

# Configuration
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen:1.7b")


def check_ollama_availability():
    """Check if Ollama is available."""
    try:
        response = requests.get(f"{OLLAMA_API_URL}/api/tags", timeout=5)
        return response.status_code == 200
    except:
        return False


def simulate_ollama_response(query: str) -> Dict[str, Any]:
    """
    Simulate Ollama API response for demonstration.
    In production, this would make actual API calls to Ollama.
    """
    
    # Simulate processing time
    time.sleep(1)
    
    # Simple rule-based responses for demo
    query_lower = query.lower()
    
    responses = {
        "billing": "I can help you with billing inquiries. For account-specific billing questions, please provide your account number or contact our billing department at billing@support.com. Common billing topics include payment methods, invoice questions, and subscription changes.",
        
        "technical": "I'm here to help with technical issues. Could you please describe the specific problem you're experiencing? Common solutions include clearing browser cache, checking internet connection, or restarting the application.",
        
        "password": "For password-related issues: 1) Try the 'Forgot Password' link on the login page, 2) Check if Caps Lock is on, 3) Ensure you're using the correct email address. If you continue having issues, I can help you reset your password.",
        
        "account": "I can assist with account-related questions including account settings, profile updates, and access issues. What specific account assistance do you need?",
        
        "login": "If you're having trouble logging in: 1) Verify your email and password, 2) Check if your account is active, 3) Try clearing browser cookies, 4) Use the password reset option if needed.",
        
        "support": "Our support team is here to help! You can: 1) Chat with me for immediate assistance, 2) Create a support ticket for complex issues, 3) Call our support line during business hours, 4) Check our FAQ section for common questions.",
        
        "hello": "Hello! Welcome to our AI Customer Support System. I'm here to help you with any questions or issues you might have. How can I assist you today?",
        
        "help": "I'm here to help! I can assist you with:\n• Account and login issues\n• Billing and payment questions\n• Technical support\n• Product information\n• General inquiries\n\nWhat would you like help with?"
    }
    
    # Find best matching response
    for keyword, response in responses.items():
        if keyword in query_lower:
            return {
                "response": response,
                "confidence": min(95, 75 + (len(keyword) * 3)),  # Higher confidence for longer matches
                "model": "Demo AI Assistant",
                "processing_time": 1200,
                "suggestions": [
                    "Tell me more about this topic",
                    "How can I contact a human agent?",
                    "What are my other options?"
                ]
            }
    
    # Default response
    return {
        "response": f"Thank you for your question about '{query}'. I understand you need assistance. While I'm currently in demo mode, I can help with general inquiries about billing, technical issues, account problems, and login difficulties. For specific issues, please contact our human support team who can provide personalized assistance.",
        "confidence": 75,
        "model": "Demo AI Assistant",
        "processing_time": 1000,
        "suggestions": [
            "Ask about billing issues",
            "Get technical support",
            "Account assistance"
        ]
    }


def try_ollama_api(query: str) -> Dict[str, Any]:
    """
    Try to call actual Ollama API, fallback to simulation if not available.
    """
    try:
        prompt = f"""You are a helpful customer support AI assistant. Please provide a helpful, professional response to this customer inquiry:

Customer: {query}

Please provide a clear, helpful response that addresses their concern. If you cannot fully resolve their issue, suggest contacting human support."""

        response = requests.post(
            f"{OLLAMA_API_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 300
                }
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ai_response = data.get("response", "").strip()
            
            if ai_response:
                return {
                    "response": ai_response,
                    "confidence": 85,
                    "model": OLLAMA_MODEL,
                    "processing_time": 2000,
                    "suggestions": ["Tell me more", "Contact human agent", "Any other questions?"]
                }
    
    except Exception as e:
        st.sidebar.error(f"Ollama API error: {str(e)}")
    
    # Fallback to simulation
    return simulate_ollama_response(query)


def render_message(message: Dict[str, Any]):
    """Render a single message in the chat."""
    message_type = message.get('type', 'user')
    content = message.get('content', '')
    timestamp = message.get('timestamp', datetime.now().strftime("%H:%M"))
    
    if message_type == 'user':
        st.markdown(
            f'<div class="user-message">{content}<br><small>You • {timestamp}</small></div>',
            unsafe_allow_html=True
        )
    elif message_type == 'ai':
        confidence = message.get('confidence', 0)
        model = message.get('model', 'AI')
        processing_time = message.get('processing_time', 0)
        
        st.markdown(
            f'''<div class="ai-message">
                {content}
                <div class="confidence-badge">
                    {model} • Confidence: {confidence}% • {processing_time}ms
                </div>
            </div>''',
            unsafe_allow_html=True
        )
        
        # Add suggestion buttons
        suggestions = message.get('suggestions', [])
        if suggestions:
            st.write("💡 **Suggestions:**")
            cols = st.columns(len(suggestions))
            for i, suggestion in enumerate(suggestions):
                with cols[i]:
                    if st.button(suggestion, key=f"suggestion_{message.get('id', i)}_{i}"):
                        send_message(suggestion)
                        st.experimental_rerun()
    
    elif message_type == 'system':
        st.markdown(
            f'<div class="system-message">{content}</div>',
            unsafe_allow_html=True
        )


def send_message(content: str):
    """Send a message and get AI response."""
    if not content.strip():
        return
    
    # Add user message
    user_message = {
        'type': 'user',
        'content': content,
        'timestamp': datetime.now().strftime("%H:%M"),
        'id': len(st.session_state.messages)
    }
    st.session_state.messages.append(user_message)
    
    # Get AI response
    with st.spinner("🤖 Thinking..."):
        ai_response_data = try_ollama_api(content)
        
        ai_message = {
            'type': 'ai',
            'content': ai_response_data['response'],
            'confidence': ai_response_data['confidence'],
            'model': ai_response_data['model'],
            'processing_time': ai_response_data['processing_time'],
            'suggestions': ai_response_data.get('suggestions', []),
            'timestamp': datetime.now().strftime("%H:%M"),
            'id': len(st.session_state.messages)
        }
        st.session_state.messages.append(ai_message)


def render_login_page():
    """Render simple login interface."""
    st.markdown('<div class="main-header">🤖 AI Customer Support System</div>', unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.markdown("### Welcome! Please sign in to continue")
        
        with st.form("login_form"):
            username = st.text_input("Username/Email", placeholder="Enter your username or email")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            remember_me = st.checkbox("Remember me")
            
            col_login, col_demo = st.columns(2)
            
            with col_login:
                login_clicked = st.form_submit_button("🔐 Login", use_container_width=True)
            
            with col_demo:
                demo_clicked = st.form_submit_button("🚀 Demo Mode", use_container_width=True, type="secondary")
            
            if login_clicked:
                if username and password:
                    # Simulate authentication
                    if username.lower() in ["admin", "agent", "demo"] or "@" in username:
                        st.session_state.user_authenticated = True
                        role = "admin" if username.lower() == "admin" else "agent" if username.lower() == "agent" else "customer"
                        st.session_state.current_user = {
                            "username": username,
                            "role": role,
                            "first_name": "Demo",
                            "last_name": "User"
                        }
                        st.success("Login successful!")
                        st.experimental_rerun()
                    else:
                        st.error("Invalid credentials. Try 'demo@example.com' or 'admin'")
                else:
                    st.error("Please enter both username and password")
            
            if demo_clicked:
                st.session_state.user_authenticated = True
                st.session_state.current_user = {
                    "username": "demo_user",
                    "role": "customer",
                    "first_name": "Demo",
                    "last_name": "Customer"
                }
                st.success("Demo mode activated!")
                st.experimental_rerun()
        
        st.markdown("---")
        st.info("**Demo Credentials:**\n- Username: demo@example.com\n- Username: admin (for admin features)\n- Username: agent (for agent features)\n- Or click Demo Mode for quick access")


def render_sidebar():
    """Render sidebar with user info and navigation."""
    with st.sidebar:
        st.markdown("# 🤖 AI Support")
        
        if st.session_state.user_authenticated and st.session_state.current_user:
            user = st.session_state.current_user
            
            st.markdown(f"### Welcome, {user['first_name']}!")
            st.markdown(f"**Role:** {user['role'].title()}")
            st.markdown(f"**Username:** {user['username']}")
            
            # AI Status
            st.markdown("---")
            st.markdown("### 🤖 AI Status")
            
            if check_ollama_availability():
                st.success("✅ Ollama AI Connected")
                st.session_state.ai_available = True
            else:
                st.warning("⚠️ Using Demo AI")
                st.session_state.ai_available = False
            
            # Quick Stats
            st.markdown("---")
            st.markdown("### 📊 Quick Stats")
            
            col1, col2 = st.columns(2)
            with col1:
                st.markdown('<div class="metric-card"><h4>Messages</h4><h2>'+str(len(st.session_state.messages))+'</h2></div>', unsafe_allow_html=True)
            
            with col2:
                tickets_count = len(st.session_state.tickets)
                st.markdown('<div class="metric-card"><h4>Tickets</h4><h2>'+str(tickets_count)+'</h2></div>', unsafe_allow_html=True)
            
            # Navigation
            st.markdown("---")
            st.markdown("### 🧭 Navigation")
            
            pages = ["💬 Chat", "🎫 Tickets", "📊 Dashboard", "⚙️ Settings"]
            selected_page = st.selectbox("Go to:", pages)
            
            # Actions
            st.markdown("---")
            st.markdown("### ⚡ Quick Actions")
            
            if st.button("🆕 New Conversation", use_container_width=True):
                st.session_state.messages = []
                st.session_state.conversation_active = True
                st.success("New conversation started!")
            
            if st.button("🎫 Create Ticket", use_container_width=True):
                st.session_state.show_ticket_form = True
            
            if st.button("🚪 Logout", use_container_width=True):
                st.session_state.user_authenticated = False
                st.session_state.current_user = None
                st.session_state.messages = []
                st.experimental_rerun()
            
            return selected_page
    
    return "💬 Chat"


def render_chat_page():
    """Render the main chat interface."""
    st.markdown("## 💬 AI Customer Support Chat")
    
    # Chat display area
    chat_container = st.container()
    
    with chat_container:
        if not st.session_state.messages:
            st.markdown("""
            <div class="system-message">
                👋 Welcome to AI Customer Support! I'm here to help you with any questions or issues.
                <br><br>
                Try asking me about:
                • Account and login issues
                • Billing questions  
                • Technical problems
                • General support
            </div>
            """, unsafe_allow_html=True)
        
        # Display messages
        for message in st.session_state.messages:
            render_message(message)
    
    # Message input
    st.markdown("---")
    
    # Quick action buttons
    st.markdown("### 🚀 Quick Actions")
    col1, col2, col3, col4 = st.columns(4)
    
    quick_messages = [
        "I need help with billing",
        "Having login problems", 
        "Technical issue",
        "Talk to human agent"
    ]
    
    for i, (col, msg) in enumerate(zip([col1, col2, col3, col4], quick_messages)):
        with col:
            if st.button(msg, key=f"quick_{i}"):
                send_message(msg)
                st.experimental_rerun()
    
    # Text input
    st.markdown("### ✍️ Type your message")
    
    with st.form("message_form", clear_on_submit=True):
        user_input = st.text_area(
            "How can I help you today?",
            height=100,
            placeholder="Describe your issue or ask a question..."
        )
        
        col_send, col_clear = st.columns([3, 1])
        
        with col_send:
            send_clicked = st.form_submit_button("📤 Send Message", use_container_width=True)
        
        with col_clear:
            clear_clicked = st.form_submit_button("🗑️ Clear Chat", use_container_width=True)
        
        if send_clicked and user_input:
            send_message(user_input)
            st.experimental_rerun()
        
        if clear_clicked:
            st.session_state.messages = []
            st.experimental_rerun()


def render_tickets_page():
    """Render tickets page."""
    st.markdown("## 🎫 Support Tickets")
    
    # Create new ticket
    with st.expander("➕ Create New Ticket"):
        with st.form("ticket_form"):
            subject = st.text_input("Subject")
            category = st.selectbox("Category", ["General", "Technical", "Billing", "Account"])
            priority = st.selectbox("Priority", ["Low", "Medium", "High", "Urgent"])
            description = st.text_area("Description", height=100)
            
            if st.form_submit_button("Create Ticket"):
                if subject and description:
                    ticket = {
                        "id": len(st.session_state.tickets) + 1,
                        "subject": subject,
                        "category": category,
                        "priority": priority,
                        "description": description,
                        "status": "Open",
                        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
                    }
                    st.session_state.tickets.append(ticket)
                    st.success("Ticket created successfully!")
                    st.experimental_rerun()
                else:
                    st.error("Please fill in all required fields")
    
    # Display tickets
    if st.session_state.tickets:
        for ticket in st.session_state.tickets:
            with st.expander(f"Ticket #{ticket['id']}: {ticket['subject']}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write(f"**Category:** {ticket['category']}")
                    st.write(f"**Priority:** {ticket['priority']}")
                
                with col2:
                    st.write(f"**Status:** {ticket['status']}")
                    st.write(f"**Created:** {ticket['created_at']}")
                
                st.write(f"**Description:** {ticket['description']}")
    else:
        st.info("No tickets created yet. Create your first support ticket above.")


def render_dashboard_page():
    """Render admin/agent dashboard."""
    user = st.session_state.current_user
    
    if user['role'] not in ['admin', 'agent']:
        st.error("Access denied. Admin or agent privileges required.")
        return
    
    st.markdown("## 📊 Support Dashboard")
    
    # Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown("""
        <div class="metric-card">
            <h4>Total Conversations</h4>
            <h2 style="color: #007bff;">12</h2>
            <small>+3 today</small>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="metric-card">
            <h4>Open Tickets</h4>
            <h2 style="color: #28a745;">8</h2>
            <small>-2 from yesterday</small>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="metric-card">
            <h4>AI Accuracy</h4>
            <h2 style="color: #17a2b8;">87%</h2>
            <small>Customer satisfaction</small>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div class="metric-card">
            <h4>Avg Response Time</h4>
            <h2 style="color: #ffc107;">2.3s</h2>
            <small>AI responses</small>
        </div>
        """, unsafe_allow_html=True)
    
    # Recent activity
    st.markdown("### 📈 Recent Activity")
    
    activity_data = [
        {"time": "2 min ago", "event": "New conversation started", "user": "customer@example.com"},
        {"time": "5 min ago", "event": "Ticket #123 resolved", "user": "agent@example.com"},
        {"time": "8 min ago", "event": "AI response generated", "user": "system"},
        {"time": "12 min ago", "event": "User logged in", "user": "demo@example.com"},
    ]
    
    for activity in activity_data:
        st.write(f"**{activity['time']}** - {activity['event']} ({activity['user']})")


def main():
    """Main application entry point."""
    # Check authentication
    if not st.session_state.user_authenticated:
        render_login_page()
        return
    
    # Render sidebar and get selected page
    selected_page = render_sidebar()
    
    # Render appropriate page
    if "Chat" in selected_page:
        render_chat_page()
    elif "Tickets" in selected_page:
        render_tickets_page()
    elif "Dashboard" in selected_page:
        render_dashboard_page()
    elif "Settings" in selected_page:
        st.markdown("## ⚙️ Settings")
        st.info("Settings page - Coming soon!")
    else:
        render_chat_page()


if __name__ == "__main__":
    main()
