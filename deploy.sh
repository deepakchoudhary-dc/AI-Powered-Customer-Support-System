#!/bin/bash

# AI-Powered Customer Support System Deployment Script
# Enterprise-grade deployment automation for production environments

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="ai-customer-support"
ENVIRONMENT=${ENVIRONMENT:-production}
NAMESPACE="customer-support"
DOCKER_REGISTRY=${DOCKER_REGISTRY:-"your-registry.com"}
VERSION=${VERSION:-$(date +%Y%m%d%H%M%S)}

# Logging function
log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

error() {
    echo -e "${RED}[ERROR] $1${NC}" >&2
}

warning() {
    echo -e "${YELLOW}[WARNING] $1${NC}"
}

info() {
    echo -e "${BLUE}[INFO] $1${NC}"
}

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check if Docker is installed and running
    if ! command -v docker &> /dev/null; then
        error "Docker is not installed or not in PATH"
        exit 1
    fi
    
    if ! docker info &> /dev/null; then
        error "Docker daemon is not running"
        exit 1
    fi
    
    # Check if kubectl is installed (for Kubernetes deployment)
    if [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]] && ! command -v kubectl &> /dev/null; then
        error "kubectl is not installed or not in PATH"
        exit 1
    fi
    
    # Check if docker-compose is installed (for Docker deployment)
    if [[ "$DEPLOYMENT_TYPE" == "docker" ]] && ! command -v docker-compose &> /dev/null; then
        error "docker-compose is not installed or not in PATH"
        exit 1
    fi
    
    log "Prerequisites check completed successfully"
}

# Build Docker images
build_images() {
    log "Building Docker images..."
    
    # Build backend image
    info "Building backend image..."
    docker build -t ${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:${VERSION} \
        -f docker/Dockerfile.backend backend/
    
    # Build frontend image
    info "Building frontend image..."
    docker build -t ${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:${VERSION} \
        -f docker/Dockerfile.frontend frontend/
    
    # Tag as latest
    docker tag ${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:${VERSION} \
        ${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:latest
    docker tag ${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:${VERSION} \
        ${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:latest
    
    log "Docker images built successfully"
}

# Push images to registry
push_images() {
    if [[ "$PUSH_IMAGES" == "true" ]]; then
        log "Pushing images to registry..."
        
        docker push ${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:${VERSION}
        docker push ${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:latest
        docker push ${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:${VERSION}
        docker push ${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:latest
        
        log "Images pushed successfully"
    fi
}

# Deploy with Docker Compose
deploy_docker() {
    log "Deploying with Docker Compose..."
    
    # Create .env file if it doesn't exist
    if [[ ! -f .env ]]; then
        warning ".env file not found, creating from .env.example"
        cp .env.example .env
        warning "Please update .env file with your configuration"
    fi
    
    # Pull latest Ollama model
    info "Pulling Ollama Qwen model..."
    docker-compose exec ollama ollama pull qwen:1.7b || true
    
    # Start services
    if [[ "$ENVIRONMENT" == "production" ]]; then
        docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
    else
        docker-compose up -d
    fi
    
    # Wait for services to be healthy
    info "Waiting for services to be healthy..."
    sleep 30
    
    # Run database migrations
    info "Running database migrations..."
    docker-compose exec backend alembic upgrade head
    
    log "Docker deployment completed successfully"
}

# Deploy to Kubernetes
deploy_kubernetes() {
    log "Deploying to Kubernetes..."
    
    # Create namespace if it doesn't exist
    kubectl create namespace ${NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -
    
    # Apply configurations
    info "Applying Kubernetes configurations..."
    kubectl apply -f k8s/00-namespace-config.yaml
    kubectl apply -f k8s/01-postgres.yaml
    kubectl apply -f k8s/02-redis.yaml
    kubectl apply -f k8s/03-ollama.yaml
    
    # Wait for databases to be ready
    info "Waiting for databases to be ready..."
    kubectl wait --for=condition=available --timeout=300s deployment/postgres-deployment -n ${NAMESPACE}
    kubectl wait --for=condition=available --timeout=300s deployment/redis-deployment -n ${NAMESPACE}
    kubectl wait --for=condition=available --timeout=600s deployment/ollama-deployment -n ${NAMESPACE}
    
    # Deploy application services
    info "Deploying application services..."
    
    # Update image tags in deployment files
    sed -i "s|customer-support/backend:latest|${DOCKER_REGISTRY}/${PROJECT_NAME}/backend:${VERSION}|g" k8s/04-backend.yaml
    sed -i "s|customer-support/frontend:latest|${DOCKER_REGISTRY}/${PROJECT_NAME}/frontend:${VERSION}|g" k8s/05-frontend.yaml
    
    kubectl apply -f k8s/04-backend.yaml
    kubectl apply -f k8s/05-frontend.yaml
    
    # Wait for deployments to be ready
    info "Waiting for application deployments to be ready..."
    kubectl wait --for=condition=available --timeout=300s deployment/backend-deployment -n ${NAMESPACE}
    kubectl wait --for=condition=available --timeout=300s deployment/frontend-deployment -n ${NAMESPACE}
    
    # Apply ingress if exists
    if [[ -f k8s/06-ingress.yaml ]]; then
        kubectl apply -f k8s/06-ingress.yaml
    fi
    
    # Run database migrations
    info "Running database migrations..."
    kubectl exec -n ${NAMESPACE} deployment/backend-deployment -- alembic upgrade head
    
    log "Kubernetes deployment completed successfully"
}

# Setup monitoring
setup_monitoring() {
    if [[ "$ENABLE_MONITORING" == "true" ]]; then
        log "Setting up monitoring..."
        
        if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
            docker-compose --profile monitoring up -d
        elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
            # Deploy monitoring stack
            kubectl apply -f k8s/monitoring/
        fi
        
        log "Monitoring setup completed"
    fi
}

# Health checks
perform_health_checks() {
    log "Performing health checks..."
    
    if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
        # Check Docker services health
        info "Checking Docker services..."
        
        # Backend health check
        for i in {1..30}; do
            if curl -f http://localhost:8000/health &> /dev/null; then
                info "Backend service is healthy"
                break
            fi
            sleep 10
        done
        
        # Frontend health check
        for i in {1..30}; do
            if curl -f http://localhost:8501/_stcore/health &> /dev/null; then
                info "Frontend service is healthy"
                break
            fi
            sleep 10
        done
        
    elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
        # Check Kubernetes pods health
        info "Checking Kubernetes pods..."
        
        kubectl get pods -n ${NAMESPACE}
        
        # Wait for all pods to be ready
        kubectl wait --for=condition=ready --timeout=300s pod -l tier=api -n ${NAMESPACE}
        kubectl wait --for=condition=ready --timeout=300s pod -l tier=web -n ${NAMESPACE}
    fi
    
    log "Health checks completed successfully"
}

# Cleanup old deployments
cleanup_old_deployments() {
    if [[ "$CLEANUP_OLD" == "true" ]]; then
        log "Cleaning up old deployments..."
        
        if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
            # Remove old containers and images
            docker system prune -f
            docker image prune -f
        elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
            # Cleanup old ReplicaSets
            kubectl delete replicaset -n ${NAMESPACE} --field-selector=status.replicas=0
        fi
        
        log "Cleanup completed"
    fi
}

# Backup before deployment
backup_data() {
    if [[ "$BACKUP_BEFORE_DEPLOY" == "true" ]]; then
        log "Creating backup before deployment..."
        
        BACKUP_DIR="backups/$(date +%Y%m%d_%H%M%S)"
        mkdir -p ${BACKUP_DIR}
        
        if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
            # Backup Docker volumes
            docker run --rm -v postgres_data:/data -v $(pwd)/${BACKUP_DIR}:/backup alpine tar czf /backup/postgres_data.tar.gz -C /data .
            docker run --rm -v redis_data:/data -v $(pwd)/${BACKUP_DIR}:/backup alpine tar czf /backup/redis_data.tar.gz -C /data .
        elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
            # Backup PVC data
            kubectl exec -n ${NAMESPACE} deployment/postgres-deployment -- pg_dump customer_support > ${BACKUP_DIR}/postgres_backup.sql
        fi
        
        log "Backup created at ${BACKUP_DIR}"
    fi
}

# Rollback deployment
rollback_deployment() {
    error "Deployment failed, initiating rollback..."
    
    if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
        docker-compose down
        # Restore from backup if available
        warning "Please manually restore from backup if needed"
    elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
        kubectl rollout undo deployment/backend-deployment -n ${NAMESPACE}
        kubectl rollout undo deployment/frontend-deployment -n ${NAMESPACE}
    fi
    
    error "Rollback completed"
    exit 1
}

# Main deployment function
main() {
    log "Starting AI Customer Support System deployment..."
    log "Environment: ${ENVIRONMENT}"
    log "Deployment Type: ${DEPLOYMENT_TYPE}"
    log "Version: ${VERSION}"
    
    # Set error trap for rollback
    trap rollback_deployment ERR
    
    # Run deployment steps
    check_prerequisites
    
    if [[ "$BACKUP_BEFORE_DEPLOY" == "true" ]]; then
        backup_data
    fi
    
    build_images
    push_images
    
    if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
        deploy_docker
    elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
        deploy_kubernetes
    else
        error "Unknown deployment type: ${DEPLOYMENT_TYPE}"
        exit 1
    fi
    
    setup_monitoring
    perform_health_checks
    cleanup_old_deployments
    
    log "Deployment completed successfully!"
    log "Access the application at:"
    
    if [[ "$DEPLOYMENT_TYPE" == "docker" ]]; then
        info "Frontend: http://localhost:8501"
        info "Backend API: http://localhost:8000"
        info "API Documentation: http://localhost:8000/docs"
    elif [[ "$DEPLOYMENT_TYPE" == "kubernetes" ]]; then
        info "Frontend: kubectl port-forward svc/frontend-service 8501:8501 -n ${NAMESPACE}"
        info "Backend API: kubectl port-forward svc/backend-service 8000:8000 -n ${NAMESPACE}"
    fi
    
    if [[ "$ENABLE_MONITORING" == "true" ]]; then
        info "Prometheus: http://localhost:9090"
        info "Grafana: http://localhost:3000"
    fi
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --type)
            DEPLOYMENT_TYPE="$2"
            shift 2
            ;;
        --env)
            ENVIRONMENT="$2"
            shift 2
            ;;
        --version)
            VERSION="$2"
            shift 2
            ;;
        --push)
            PUSH_IMAGES="true"
            shift
            ;;
        --monitoring)
            ENABLE_MONITORING="true"
            shift
            ;;
        --backup)
            BACKUP_BEFORE_DEPLOY="true"
            shift
            ;;
        --cleanup)
            CLEANUP_OLD="true"
            shift
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo "Options:"
            echo "  --type TYPE        Deployment type (docker|kubernetes)"
            echo "  --env ENV          Environment (development|staging|production)"
            echo "  --version VERSION  Version tag for images"
            echo "  --push             Push images to registry"
            echo "  --monitoring       Enable monitoring stack"
            echo "  --backup           Backup data before deployment"
            echo "  --cleanup          Cleanup old deployments"
            echo "  --help             Show this help message"
            exit 0
            ;;
        *)
            error "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Set defaults
DEPLOYMENT_TYPE=${DEPLOYMENT_TYPE:-docker}
PUSH_IMAGES=${PUSH_IMAGES:-false}
ENABLE_MONITORING=${ENABLE_MONITORING:-false}
BACKUP_BEFORE_DEPLOY=${BACKUP_BEFORE_DEPLOY:-false}
CLEANUP_OLD=${CLEANUP_OLD:-false}

# Run main deployment
main
