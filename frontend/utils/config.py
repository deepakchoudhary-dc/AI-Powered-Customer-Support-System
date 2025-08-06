"""
Configuration management for Streamlit frontend.
Loads settings from environment variables and config files.
"""

import os
from typing import Dict, Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class AppConfig:
    """Application configuration class."""
    
    # API Configuration
    api_base_url: str
    api_timeout: int
    
    # Authentication
    jwt_secret_key: str
    token_refresh_threshold: int
    
    # UI Configuration
    app_title: str
    app_icon: str
    theme: str
    
    # Chat Configuration
    max_message_length: int
    chat_history_limit: int
    typing_indicator_delay: float
    
    # File Upload
    max_file_size: int
    allowed_file_types: list
    
    # AI Configuration
    ai_model_name: str
    ai_response_timeout: int
    ai_confidence_threshold: float
    
    # Monitoring
    enable_analytics: bool
    sentry_dsn: Optional[str]
    
    # Feature Flags
    enable_chat: bool
    enable_tickets: bool
    enable_admin: bool
    enable_file_upload: bool
    enable_voice_chat: bool
    
    # Cache Configuration
    enable_caching: bool
    cache_ttl: int
    
    # WebSocket Configuration
    websocket_url: str
    websocket_reconnect_interval: int


def load_config() -> AppConfig:
    """Load application configuration from environment variables."""
    
    return AppConfig(
        # API Configuration
        api_base_url=os.getenv("API_BASE_URL", "http://localhost:8000"),
        api_timeout=int(os.getenv("API_TIMEOUT", "30")),
        
        # Authentication
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "your-secret-key"),
        token_refresh_threshold=int(os.getenv("TOKEN_REFRESH_THRESHOLD", "300")),  # 5 minutes
        
        # UI Configuration
        app_title=os.getenv("APP_TITLE", "AI Customer Support"),
        app_icon=os.getenv("APP_ICON", "🤖"),
        theme=os.getenv("UI_THEME", "light"),
        
        # Chat Configuration
        max_message_length=int(os.getenv("MAX_MESSAGE_LENGTH", "2000")),
        chat_history_limit=int(os.getenv("CHAT_HISTORY_LIMIT", "100")),
        typing_indicator_delay=float(os.getenv("TYPING_INDICATOR_DELAY", "1.0")),
        
        # File Upload
        max_file_size=int(os.getenv("MAX_FILE_SIZE", "10485760")),  # 10MB
        allowed_file_types=os.getenv("ALLOWED_FILE_TYPES", "pdf,doc,docx,txt,png,jpg,jpeg").split(","),
        
        # AI Configuration
        ai_model_name=os.getenv("AI_MODEL_NAME", "qwen:1.7b"),
        ai_response_timeout=int(os.getenv("AI_RESPONSE_TIMEOUT", "30")),
        ai_confidence_threshold=float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.7")),
        
        # Monitoring
        enable_analytics=os.getenv("ENABLE_ANALYTICS", "true").lower() == "true",
        sentry_dsn=os.getenv("SENTRY_DSN"),
        
        # Feature Flags
        enable_chat=os.getenv("ENABLE_CHAT", "true").lower() == "true",
        enable_tickets=os.getenv("ENABLE_TICKETS", "true").lower() == "true",
        enable_admin=os.getenv("ENABLE_ADMIN", "true").lower() == "true",
        enable_file_upload=os.getenv("ENABLE_FILE_UPLOAD", "true").lower() == "true",
        enable_voice_chat=os.getenv("ENABLE_VOICE_CHAT", "false").lower() == "true",
        
        # Cache Configuration
        enable_caching=os.getenv("ENABLE_CACHING", "true").lower() == "true",
        cache_ttl=int(os.getenv("CACHE_TTL", "3600")),  # 1 hour
        
        # WebSocket Configuration
        websocket_url=os.getenv("WEBSOCKET_URL", "ws://localhost:8000/ws"),
        websocket_reconnect_interval=int(os.getenv("WEBSOCKET_RECONNECT_INTERVAL", "5"))
    )


def get_database_config() -> Dict[str, Any]:
    """Get database configuration for any direct DB access."""
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "database": os.getenv("DB_NAME", "customer_support"),
        "username": os.getenv("DB_USERNAME", "postgres"),
        "password": os.getenv("DB_PASSWORD", "password"),
        "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "10"))
    }


def get_redis_config() -> Dict[str, Any]:
    """Get Redis configuration for caching."""
    return {
        "host": os.getenv("REDIS_HOST", "localhost"),
        "port": int(os.getenv("REDIS_PORT", "6379")),
        "db": int(os.getenv("REDIS_DB", "0")),
        "password": os.getenv("REDIS_PASSWORD"),
        "decode_responses": True
    }


def get_email_config() -> Dict[str, Any]:
    """Get email configuration for notifications."""
    return {
        "smtp_host": os.getenv("SMTP_HOST", "smtp.gmail.com"),
        "smtp_port": int(os.getenv("SMTP_PORT", "587")),
        "smtp_username": os.getenv("SMTP_USERNAME"),
        "smtp_password": os.getenv("SMTP_PASSWORD"),
        "from_email": os.getenv("FROM_EMAIL", "noreply@customercare.com"),
        "use_tls": os.getenv("SMTP_USE_TLS", "true").lower() == "true"
    }


def get_ollama_config() -> Dict[str, Any]:
    """Get Ollama AI configuration."""
    return {
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        "model": os.getenv("OLLAMA_MODEL", "qwen:1.7b"),
        "timeout": int(os.getenv("OLLAMA_TIMEOUT", "30")),
        "max_retries": int(os.getenv("OLLAMA_MAX_RETRIES", "3")),
        "temperature": float(os.getenv("OLLAMA_TEMPERATURE", "0.7")),
        "max_tokens": int(os.getenv("OLLAMA_MAX_TOKENS", "1000"))
    }


def get_logging_config() -> Dict[str, Any]:
    """Get logging configuration."""
    return {
        "level": os.getenv("LOG_LEVEL", "INFO"),
        "format": os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
        "file_path": os.getenv("LOG_FILE_PATH"),
        "max_file_size": int(os.getenv("LOG_MAX_FILE_SIZE", "10485760")),  # 10MB
        "backup_count": int(os.getenv("LOG_BACKUP_COUNT", "5"))
    }


def is_development() -> bool:
    """Check if running in development mode."""
    return os.getenv("ENVIRONMENT", "development").lower() == "development"


def is_production() -> bool:
    """Check if running in production mode."""
    return os.getenv("ENVIRONMENT", "development").lower() == "production"


def get_feature_flags() -> Dict[str, bool]:
    """Get all feature flags."""
    config = load_config()
    return {
        "chat": config.enable_chat,
        "tickets": config.enable_tickets,
        "admin": config.enable_admin,
        "file_upload": config.enable_file_upload,
        "voice_chat": config.enable_voice_chat,
        "analytics": config.enable_analytics,
        "caching": config.enable_caching
    }
