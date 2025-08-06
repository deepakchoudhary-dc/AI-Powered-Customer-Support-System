# AI-Powered Customer Support System - Streamlit Deployment

## 🚀 Quick Start Guide

This is a complete AI-powered customer support system built with Streamlit. The application provides an enterprise-grade interface for customer support with AI assistance.

### 📋 Prerequisites

- **Python 3.8 or higher**
- **pip** (Python package installer)
- **Internet connection** (for package installation)
- **Optional**: Ollama with Qwen3:1.7b model for real AI responses

### 🎯 Installation & Setup

#### Option 1: Windows Batch Script (Recommended)
```bash
# Simply double-click start.bat or run in Command Prompt:
start.bat
```

#### Option 2: PowerShell Script
```powershell
# Run in PowerShell:
.\start.ps1
```

#### Option 3: Manual Installation
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the application
streamlit run streamlit_app.py
```

### 🌐 Access the Application

Once started, the application will be available at:
- **URL**: http://localhost:8501
- **Default Port**: 8501

## 🔐 Demo Credentials

The application includes built-in demo authentication:

| Role | Username | Features |
|------|----------|----------|
| **Customer** | `demo@example.com` | Chat, Create tickets, View own tickets |
| **Agent** | `agent` | All customer features + Agent dashboard, Manage tickets |
| **Admin** | `admin` | All features + Admin dashboard, Analytics |
| **Quick Demo** | Click "Demo Mode" | Customer-level access |

*Note: Any password works in demo mode*

## 🎯 Key Features

### ✨ Core Features
- **AI-Powered Chat**: Intelligent responses using AI (demo mode or Ollama)
- **Support Tickets**: Create, manage, and track support tickets
- **Real-time Interface**: Interactive chat interface with typing indicators
- **Multi-role Support**: Customer, Agent, and Admin interfaces
- **Dashboard**: Analytics and management dashboard for agents/admins

### 🤖 AI Integration
- **Demo AI**: Built-in rule-based responses for demonstration
- **Ollama Integration**: Connect to local Ollama instance for real AI
- **Confidence Scoring**: AI responses include confidence levels
- **Suggestions**: Smart suggestions for follow-up questions

### 💼 Enterprise Features
- **Role-based Access**: Different interfaces for customers, agents, and admins
- **Ticket Management**: Complete ticketing system with status tracking
- **Analytics Dashboard**: Real-time metrics and performance indicators
- **Message History**: Persistent conversation history
- **Quick Actions**: Pre-defined quick response buttons

## 🔧 Configuration

### Environment Variables

Create a `.env` file to customize settings:

```env
# Ollama Configuration (Optional)
OLLAMA_API_URL=http://localhost:11434
OLLAMA_MODEL=qwen:1.7b

# UI Configuration
APP_TITLE=AI Customer Support
APP_ICON=🤖

# Feature Flags
ENABLE_CHAT=true
ENABLE_TICKETS=true
ENABLE_ADMIN=true
```

### Ollama Setup (Optional)

For real AI responses, install and configure Ollama:

1. **Install Ollama**: Download from [ollama.ai](https://ollama.ai)
2. **Pull Qwen Model**:
   ```bash
   ollama pull qwen:1.7b
   ```
3. **Start Ollama**:
   ```bash
   ollama serve
   ```

The application will automatically detect and use Ollama if available.

## 📱 User Interface Guide

### Customer Interface
1. **Login**: Use demo credentials or Demo Mode
2. **Chat**: Start conversations with AI assistant
3. **Quick Actions**: Use predefined buttons for common issues
4. **Tickets**: Create and track support tickets
5. **History**: View previous conversations

### Agent/Admin Interface
1. **Dashboard**: View system metrics and activity
2. **Active Chats**: Monitor ongoing conversations
3. **Ticket Queue**: Manage support tickets
4. **Analytics**: View performance metrics
5. **User Management**: Handle customer interactions

## 🛠️ Troubleshooting

### Common Issues

#### Port Already in Use
```bash
# Use a different port
streamlit run streamlit_app.py --server.port 8502
```

#### Python/pip Not Found
- Ensure Python 3.8+ is installed
- Add Python to system PATH
- Try `python3` and `pip3` instead

#### Package Installation Fails
```bash
# Upgrade pip first
pip install --upgrade pip

# Try with user flag
pip install --user -r requirements.txt
```

#### Application Won't Start
- Check Python version: `python --version`
- Verify Streamlit installation: `streamlit --version`
- Check for error messages in terminal

### Performance Tips

1. **Browser Cache**: Clear browser cache if UI issues occur
2. **Port Conflicts**: Use different port if 8501 is busy
3. **Memory Usage**: Restart application if it becomes slow
4. **Network**: Ensure stable internet for package downloads

## 📊 System Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Streamlit UI  │────│  Demo AI Logic  │────│  Ollama (Opt.)  │
│                 │    │                 │    │                 │
│ • Chat Interface│    │ • Rule-based    │    │ • Qwen 1.7b     │
│ • Dashboards    │    │ • Simulation    │    │ • Real AI       │
│ • User Mgmt     │    │ • Fallback      │    │ • Enhanced      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                │
                    ┌─────────────────┐
                    │ Session State   │
                    │                 │
                    │ • Messages      │
                    │ • User Data     │
                    │ • Tickets       │
                    │ • Configuration │
                    └─────────────────┘
```

## 🔮 Future Enhancements

The current version provides a complete demo experience. For production deployment, consider:

1. **Backend Integration**: Connect to FastAPI backend
2. **Database**: PostgreSQL for persistent data
3. **Authentication**: JWT-based secure authentication
4. **WebSockets**: Real-time bidirectional communication
5. **File Upload**: Document and image sharing
6. **Voice Chat**: Audio message support
7. **Mobile App**: React Native companion app

## 📞 Support

### Demo Support
- Use the built-in chat system to test AI responses
- Try different question types (billing, technical, account)
- Explore admin features with admin credentials

### Technical Support
- Check console output for error messages
- Verify Python and package versions
- Ensure port 8501 is available

### Feedback
For feedback or questions about this demo:
- Create tickets within the application
- Test the AI assistant with various scenarios
- Explore different user roles and permissions

---

## 🎉 Getting Started Checklist

- [ ] Python 3.8+ installed
- [ ] Run `start.bat` or `start.ps1`
- [ ] Open http://localhost:8501
- [ ] Try demo login credentials
- [ ] Test AI chat functionality
- [ ] Create a support ticket
- [ ] Explore admin dashboard
- [ ] Optional: Set up Ollama for real AI

**Enjoy exploring the AI Customer Support System!** 🚀
