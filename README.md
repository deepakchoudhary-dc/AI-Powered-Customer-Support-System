# AI-Powered Customer Support System

An enterprise-grade AI-powered customer support system built with Streamlit and Ollama Qwen3:1.7b model.

## 🏗️ Architecture

This system follows a modular, microservices architecture designed for enterprise scalability:

- **Frontend**: Streamlit-based interactive web UI
- **Backend**: FastAPI-based REST API services
- **AI Engine**: Ollama Qwen3:1.7b integration
- **Database**: PostgreSQL for structured data
- **Cache**: Redis for performance optimization
- **Authentication**: JWT-based secure authentication
- **Deployment**: Docker + Kubernetes for cloud deployment

## 📋 Features

### Core Features
- Real-time AI-powered chat interface
- Ticket management system
- Multi-role user authentication (Customer, Agent, Admin)
- Conversation history and analytics
- Admin dashboard for monitoring and management

### Enterprise Features
- Horizontal scaling with Kubernetes
- Load balancing and high availability
- Comprehensive monitoring and logging
- Data encryption and privacy compliance
- Automated CI/CD pipeline
- Rate limiting and API throttling

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- Docker & Docker Compose
- PostgreSQL
- Redis
- Ollama with Qwen3:1.7b model

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd ai-customer-support
```

2. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. Start with Docker Compose:
```bash
docker-compose up -d
```

4. Access the application:
- Frontend: http://localhost:8501
- Backend API: http://localhost:8000
- Admin Dashboard: http://localhost:8501/admin

## 📁 Project Structure

```
ai-customer-support/
├── backend/                 # FastAPI backend services
│   ├── app/
│   │   ├── api/            # API endpoints
│   │   ├── core/           # Core functionality
│   │   ├── models/         # Database models
│   │   ├── services/       # Business logic
│   │   └── utils/          # Utility functions
│   ├── tests/              # Backend tests
│   └── requirements.txt
├── frontend/               # Streamlit frontend
│   ├── components/         # UI components
│   ├── pages/             # Application pages
│   ├── utils/             # Frontend utilities
│   └── main.py            # Main Streamlit app
├── database/              # Database scripts and migrations
├── docker/                # Docker configuration
├── k8s/                   # Kubernetes manifests
├── monitoring/            # Monitoring configuration
└── docs/                  # Documentation
```

## 🔧 Configuration

### Environment Variables
Key environment variables to configure:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `OLLAMA_API_URL`: Ollama API endpoint
- `JWT_SECRET_KEY`: Secret key for JWT tokens
- `ENVIRONMENT`: Development/staging/production

### Database Setup
Run database migrations:
```bash
cd backend
alembic upgrade head
```

## 📊 Monitoring

- **Prometheus**: Metrics collection at `:9090`
- **Grafana**: Dashboard at `:3000`
- **Sentry**: Error tracking and monitoring

## 🧪 Testing

### Backend Tests
```bash
cd backend
pytest tests/
```

### Frontend Tests
```bash
cd frontend
pytest tests/
```

## 🚢 Deployment

### Docker Deployment
```bash
docker-compose -f docker-compose.prod.yml up -d
```

### Kubernetes Deployment
```bash
kubectl apply -f k8s/
```

## 📈 Scaling

The system is designed for horizontal scaling:

- **Backend**: Scale API instances with load balancer
- **Frontend**: Scale Streamlit instances
- **Database**: Use read replicas for read-heavy workloads
- **Cache**: Redis cluster for high availability

## 🔒 Security

- End-to-end encryption for sensitive data
- JWT-based authentication and authorization
- Rate limiting and API throttling
- Regular security audits and updates
- GDPR and CCPA compliance features

## 📚 Documentation

- [API Documentation](docs/api.md)
- [Deployment Guide](docs/deployment.md)
- [Security Guidelines](docs/security.md)
- [Monitoring Setup](docs/monitoring.md)

## 🤝 Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.
