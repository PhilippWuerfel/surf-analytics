# Deployment Guide

This document describes how to deploy the Surf Analytics application in different environments.

## Environment Configurations

The project supports two deployment configurations:

### Local Development
- **File**: `docker-compose.yml`
- **Environment**: `.envs/.surfhub`, `.envs/.postgres`
- **Databases**: Local PostgreSQL and Redis containers
- **Purpose**: Development and testing

### Production
- **File**: `docker-compose.prod.yml`
- **Environment**: `.envs/.production`
- **Databases**: External Supabase PostgreSQL + Upstash Redis
- **Purpose**: Production deployment on IONOS VPS

## Local Development Setup

### Prerequisites
- Docker and Docker Compose installed
- Environment files configured

### Commands
```bash
# Start local development environment
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down

# Rebuild after code changes
docker compose up -d --build
```

### Environment Configuration
Local development uses existing `.envs/.surfhub` and `.envs/.postgres` files.
No additional configuration needed for local development.

## Production Deployment

### Prerequisites
- IONOS VPS M (4 vCPU, 4GB RAM) provisioned
- Supabase PostgreSQL database created
- Upstash Redis instance configured
- SSH access to VPS
- **Note**: No domain required - access via VPS IP address

### 1. VPS Setup

#### Initial Server Configuration
```bash
# Connect to your IONOS VPS
ssh root@your-vps-ip

# Update system
apt update && apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Install Docker Compose plugin
apt install docker-compose-plugin -y

# Create application user
adduser surf-analytics
usermod -aG docker surf-analytics
usermod -aG sudo surf-analytics

# Switch to application user
su - surf-analytics
```

#### Application Deployment
```bash
# Clone repository
git clone https://github.com/yourusername/surf-analytics.git
cd surf-analytics

# Create application directory
sudo mkdir -p /opt/surf-analytics
sudo chown surf-analytics:surf-analytics /opt/surf-analytics
cp -r * /opt/surf-analytics/
cd /opt/surf-analytics
```

### 2. Environment Configuration

#### Configure Production Environment
```bash
# Edit production configuration
nano .envs/.production
```

Update the following values:
```bash
# Django Settings
SECRET_KEY=your-secure-random-secret-key-here
DJANGO_ALLOWED_HOSTS=your-vps-ip-address,localhost,127.0.0.1

# Supabase PostgreSQL
DATABASE_URL=postgresql://postgres.project:password@db.project.supabase.co:5432/postgres
POSTGRES_HOST=db.project.supabase.co
POSTGRES_USER=postgres.project
POSTGRES_PASSWORD=your-supabase-password

# Upstash Redis
REDIS_URL=rediss://default:password@redis-url.upstash.io:6380
CELERY_BROKER_URL=rediss://default:password@redis-url.upstash.io:6380
CELERY_RESULT_BACKEND=rediss://default:password@redis-url.upstash.io:6380

# Security Settings (HTTP deployment)
SECURE_SSL_REDIRECT=0
SESSION_COOKIE_SECURE=0
CSRF_COOKIE_SECURE=0
```

### 3. Deploy Application

```bash
# Build and start production services
docker compose -f docker-compose.prod.yml up -d --build

# Run database migrations
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py migrate

# Collect static files
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py collectstatic --noinput

# Set up periodic tasks
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py setup_periodic_tasks

# Check service status
docker compose -f docker-compose.prod.yml ps
```

### 4. Access Your Application

```bash
# Application will be available at:
http://your-vps-ip:8000

# Health check endpoint:
curl http://your-vps-ip:8000/health/
```

**Note**: This deployment uses HTTP on port 8000. For HTTPS and custom domain, additional nginx configuration is needed.

## GitHub Actions CI/CD

### Prerequisites
Configure these GitHub Secrets in your repository:
- `VPS_HOST`: Your IONOS VPS IP address
- `VPS_USER`: SSH username (e.g., surf-analytics)
- `VPS_SSH_KEY`: Private SSH key content
- `VPS_PORT`: SSH port (default: 22)

### Deployment Process
1. Push code to `main` branch
2. GitHub Actions automatically deploys to production
3. Services are rebuilt and restarted
4. Database migrations run automatically
5. Static files are collected
6. Health check verifies deployment

### Manual Deployment Trigger
You can also trigger deployment manually from GitHub Actions tab.

## Database Management

### Backup (Production)
```bash
# Supabase provides automatic backups
# Additional manual backup:
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py dumpdata --natural-foreign --natural-primary > backup.json
```

### Migration Management
```bash
# Create new migration
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py makemigrations

# Apply migrations
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py migrate
```

## Monitoring and Troubleshooting

### Log Management
```bash
# View application logs
docker compose -f docker-compose.prod.yml logs -f surfhub

# View Celery worker logs
docker compose -f docker-compose.prod.yml logs -f celery-worker

# View all services
docker compose -f docker-compose.prod.yml logs -f
```

### Health Checks
```bash
# Check application health
curl http://your-vps-ip:8000/health/

# Check service status
docker compose -f docker-compose.prod.yml ps
```

### Performance Monitoring
- Application metrics: Available via Django Prometheus at `/metrics`
- Database performance: Monitor via Supabase dashboard
- Redis performance: Monitor via Upstash dashboard

## Security Considerations

### Environment Variables
- Never commit `.envs/.production` to version control
- Use strong, unique passwords for all services
- Rotate credentials regularly

### Network Security
- Configure firewall to only allow necessary ports (80, 443, 22)
- Use SSH key authentication only
- Disable root SSH login
- Enable automatic security updates

### Application Security
- SSL/TLS enabled by default in production
- Security headers configured
- Debug mode disabled in production
- Static files served securely

## Scaling Considerations

### Vertical Scaling (Single Server)
- Upgrade IONOS VPS to higher tier
- Increase Docker service resources
- Monitor memory and CPU usage

### Horizontal Scaling (Multiple Servers)
- Add load balancer (IONOS Load Balancer €4.50/month)
- Separate Celery workers to dedicated instances
- Use shared external databases (already configured)

## Cost Optimization

### Current Architecture Costs
- **IONOS VPS M**: €4-6/month
- **Supabase PostgreSQL**: FREE (up to 500MB)
- **Upstash Redis**: FREE (up to 500K commands/month)
- **Domain**: NOT REQUIRED (access via IP)
- **SSL**: NOT INCLUDED (HTTP deployment)
- **Total**: €4-6/month

### Monitoring Usage
- Monitor Supabase database size
- Monitor Upstash Redis command usage
- Set up alerts for approaching limits

## Optional: Adding Domain and SSL Later

If you want to upgrade to a custom domain with HTTPS:

1. **Purchase Domain**: Buy domain from any registrar (~€10-15/year)
2. **Add Nginx**: Restore nginx service in `docker-compose.prod.yml`
3. **Create Config**: Create `nginx/nginx.conf` with SSL proxy
4. **Setup SSL**: Use Let's Encrypt for free certificates
5. **Update Settings**: Enable SSL redirects in `.envs/.production`

## Troubleshooting Common Issues

### Database Connection Issues
```bash
# Test database connection
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py dbshell
```

### Redis Connection Issues
```bash
# Test Redis connection
docker compose -f docker-compose.prod.yml exec surfhub uv run python -c "import redis; r=redis.from_url('your-redis-url'); print(r.ping())"
```

### Certificate Issues
```bash
# Renew SSL certificate
sudo certbot renew

# Check certificate status
sudo certbot certificates
```

### Application Won't Start
```bash
# Check logs for errors
docker compose -f docker-compose.prod.yml logs surfhub

# Check environment variables
docker compose -f docker-compose.prod.yml exec surfhub env | grep DATABASE
```

## Rollback Procedure

```bash
# Stop current deployment
docker compose -f docker-compose.prod.yml down

# Checkout previous version
git checkout previous-working-commit

# Rebuild and deploy
docker compose -f docker-compose.prod.yml up -d --build

# Run migrations if needed
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py migrate
```