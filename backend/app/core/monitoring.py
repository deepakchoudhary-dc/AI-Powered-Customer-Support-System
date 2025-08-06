"""
Monitoring and metrics setup.
Handles Prometheus metrics, Sentry error tracking, and structured logging.
"""

import structlog
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
from sentry_sdk.integrations.redis import RedisIntegration
from prometheus_client import Counter, Histogram, Gauge, Info
import sys
import os

from app.core.config import settings

# Prometheus metrics
app_info = Info('app_info', 'Application information')
request_count = Counter(
    'http_requests_total', 
    'Total HTTP requests', 
    ['method', 'endpoint', 'status_code']
)
request_duration = Histogram(
    'http_request_duration_seconds', 
    'HTTP request duration in seconds',
    ['method', 'endpoint']
)
active_connections = Gauge(
    'active_connections_total', 
    'Number of active connections'
)
database_connections = Gauge(
    'database_connections_total', 
    'Number of database connections'
)
redis_connections = Gauge(
    'redis_connections_total', 
    'Number of Redis connections'
)
ai_model_requests = Counter(
    'ai_model_requests_total', 
    'Total AI model requests', 
    ['model', 'status']
)
ai_model_response_time = Histogram(
    'ai_model_response_time_seconds', 
    'AI model response time in seconds',
    ['model']
)
ticket_count = Gauge(
    'tickets_total', 
    'Total number of tickets', 
    ['status']
)
user_count = Gauge(
    'users_total', 
    'Total number of users', 
    ['role']
)


def setup_logging():
    """Setup structured logging with appropriate processors."""
    
    processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="ISO"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    
    if settings.LOG_FORMAT == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())
    
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Set log level
    import logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper())
    )


def setup_sentry():
    """Setup Sentry error tracking."""
    
    if settings.SENTRY_DSN:
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            integrations=[
                FastApiIntegration(auto_enable=True),
                SqlalchemyIntegration(),
                RedisIntegration(),
            ],
            traces_sample_rate=0.1 if settings.is_production else 1.0,
            profiles_sample_rate=0.1 if settings.is_production else 1.0,
            environment=settings.ENVIRONMENT,
            release=settings.APP_VERSION,
        )


def setup_prometheus():
    """Setup Prometheus metrics."""
    
    # Set application info
    app_info.info({
        'version': settings.APP_VERSION,
        'environment': settings.ENVIRONMENT,
        'python_version': f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    })


def setup_monitoring():
    """Setup all monitoring components."""
    
    setup_logging()
    setup_sentry()
    setup_prometheus()
    
    logger = structlog.get_logger()
    logger.info(
        "Monitoring setup completed",
        sentry_enabled=bool(settings.SENTRY_DSN),
        metrics_enabled=settings.METRICS_ENABLED,
        log_level=settings.LOG_LEVEL,
        environment=settings.ENVIRONMENT
    )


# Monitoring utilities
class MetricsCollector:
    """Utility class for collecting custom metrics."""
    
    @staticmethod
    def record_request(method: str, endpoint: str, status_code: int, duration: float):
        """Record HTTP request metrics."""
        request_count.labels(
            method=method,
            endpoint=endpoint,
            status_code=status_code
        ).inc()
        
        request_duration.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)
    
    @staticmethod
    def record_ai_request(model: str, status: str, response_time: float):
        """Record AI model request metrics."""
        ai_model_requests.labels(model=model, status=status).inc()
        ai_model_response_time.labels(model=model).observe(response_time)
    
    @staticmethod
    def set_active_connections(count: int):
        """Set active connections gauge."""
        active_connections.set(count)
    
    @staticmethod
    def set_database_connections(count: int):
        """Set database connections gauge."""
        database_connections.set(count)
    
    @staticmethod
    def set_redis_connections(count: int):
        """Set Redis connections gauge."""
        redis_connections.set(count)
    
    @staticmethod
    def set_ticket_count(status: str, count: int):
        """Set ticket count gauge."""
        ticket_count.labels(status=status).set(count)
    
    @staticmethod
    def set_user_count(role: str, count: int):
        """Set user count gauge."""
        user_count.labels(role=role).set(count)


# Global metrics collector instance
metrics = MetricsCollector()
