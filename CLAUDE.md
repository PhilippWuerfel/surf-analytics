# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Development Setup
```bash
# First time setup (root directory)
uv sync --extra dev
pre-commit install

# Surfhub service setup (each service has its own .venv)
cd services/surfhub
uv sync --extra test
uv run python manage.py migrate
uv run python manage.py runserver

# Manual virtual environment activation (if needed)
cd services/surfhub && source .venv/bin/activate  # Service-specific venv
```

### Docker Operations
```bash
# Start full stack (includes observability and task monitoring)
docker compose --env-file .envs/.compose up -d --build

# Run tests in container
docker compose exec surfhub pytest .

# Connect to container
docker compose exec -it surfhub sh

# Shutdown
docker compose down
```

### Testing
```bash
# Run tests for Django services
pytest .  # From within service directory

# Run tests for surfhub service
docker compose exec surfhub pytest .

# Test background tasks
docker compose exec surfhub uv run python manage.py shell -c "
from weather.tasks import update_spot_forecasts
result = update_spot_forecasts.delay()
print(result.get(timeout=10))
"

# Setup periodic tasks
docker compose exec surfhub uv run python manage.py setup_periodic_tasks
```

### Code Quality
```bash
# Format and lint code (from services/surfhub directory)
cd services/surfhub
uv run ruff format .
uv run ruff check .
uv run ruff check --fix .  # Auto-fix issues

# Combined format + check
uv run ruff format . && uv run ruff check .

# Note: Run from services/surfhub directory since ruff is installed there
# The root pyproject.toml configuration will be inherited
```

## Architecture Overview

This is a surf analytics platform built with Django and containerized microservices architecture. The system tracks surfing sessions, analyzes surf conditions, and provides recommendations using ML models.

### Core Services
- **Surfhub Service** (`services/surfhub/`): Main Django web application with user management, surf session tracking, data upload, and forecast caching
- **PostgreSQL Database**: Production database with persistent storage
- **Redis**: Message broker and caching layer for background tasks
- **Celery Worker**: Background task processing for weather data and analytics
- **Celery Beat**: Database-backed periodic task scheduler for automated operations
- **Flower**: Celery task monitoring web UI (http://localhost:5555)
- **Observability Stack**: Prometheus (metrics), Loki (logs), Grafana (visualization), Alloy (log shipping)

### User Flow Structure
The application follows a 3-section navigation structure:

1. **🏠 Home Dashboard**: Daily top 5 surf spots with condition recommendations
2. **📍 My Spots**: Surf spot management, forecasting, and historical analysis
3. **📊 My Sessions**: Session tracking, CSV import/export, and analytics

### Key Components
- **Data Processing**: Garmin activity CSV parsing and surf session analysis
- **Surf Condition Integration**: Open-Meteo Marine API for wave data with database caching
- **Weather Caching System**: 1-hour database-first caching for performance optimization
- **Recommendation Engine**: Algorithm-based spot recommendations with personalization
- **Persona System**: Adaptive UI for Basic vs Advanced users
- **Analytics Engine**: Session analysis and condition correlation

### Data Flow
1. Users check daily top 5 surf spots on Home dashboard
2. Surf condition data served from database cache (1-hour refresh from Open-Meteo Marine API)
3. Users navigate to My Spots for detailed spot analysis and 3-day forecasting
4. Session data imported via CSV upload or manual entry in My Sessions
5. Analytics correlate session performance with cached surf conditions
6. Recommendation engine personalizes spot suggestions based on user history and real-time conditions

### Database
- **PostgreSQL**: Production-ready database with django_prometheus monitoring
- **Persistent Storage**: Configured with persistent volumes in Docker Compose
- Handles user accounts, surf sessions, and forecast data
- Database migrations managed through Django ORM

### Key Models
- **CustomUser**: Email-based auth with persona selection (Basic/Advanced) and units preference
- **SurfSpot**: Enhanced with coordinates, persona-specific fields, and condition preferences
- **SurfSession**: Complete Garmin data integration with ratings and condition correlation
- **WeatherData**: Open-Meteo Marine API compatibility for wave, swell data
- **SpotRecommendation**: Algorithm-based daily recommendations with personalization

## Multi-Service Architecture

### Virtual Environment Strategy
Each service maintains its own isolated `.venv` directory:
- **Root `.venv`**: Contains development tools and shared dependencies
- **Service-specific `.venv`**: Each service (e.g., `services/surfhub/.venv`) has isolated dependencies

### Adding New Services
When adding a new Python service:
1. Create service directory under `services/`
2. Add `pyproject.toml` with service-specific dependencies
3. Run `uv sync` to create service-specific `.venv`
4. Update VS Code settings to point to the service you're actively developing

### VS Code Configuration
- Default interpreter: `./services/surfhub/.venv/bin/python`
- When working on different services, update `.vscode/settings.json` to point to the relevant service's `.venv`

## Development Notes

### Testing Configuration
- Tests located in individual app `tests.py` files and dedicated `tests/` directories
- Surfhub service contains: `surf/tests.py`, `users/tests.py`, `weather/tests/`
- Tests run in containerized environment for consistency

### Environment Files
- `.envs/.compose`: Docker Compose environment variables
- `.envs/.postgres`: PostgreSQL database configuration
- `.envs/.surfhub`: Surfhub service configuration

### Background Task System
- **Celery + Redis**: Async task processing for data-intensive operations
- **Django Celery Beat**: Database-backed periodic task scheduling
- **Flower Monitoring**: Web UI for task monitoring at http://localhost:5555
- **Task Categories**:
  - `weather.tasks`: Weather data fetching and forecast updates
  - `surf.tasks`: Session analysis and recommendation scoring
  - `users.tasks`: User analytics and notifications
- **Key Tasks**:
  - `fetch_weather_for_session`: Get historical weather for surf sessions
  - `update_spot_forecasts`: Refresh weather forecasts for all spots (hourly)
  - `analyze_session_performance`: Correlate sessions with conditions
  - `update_spot_recommendations`: Calculate spot recommendation scores (hourly)
  - `cleanup_old_weather_data`: Remove old weather data (daily at 2 AM)
  - `cleanup_inactive_users`: Weekly inactive user cleanup (Mondays at 3 AM)

### Periodic Task Management
- **Django Admin**: `/admin/django_celery_beat/periodictask/` for task management
- **Management Command**: `python manage.py setup_periodic_tasks` to initialize tasks
- **Dynamic Scheduling**: Add/modify/disable tasks without code deployment
- **Database Storage**: All schedules persisted in PostgreSQL database

### Observability
- Prometheus metrics collection on port 9090
- Loki log aggregation on port 3100
- Grafana visualization on port 3000 (anonymous admin access enabled)
- Alloy log shipping from Docker containers

### Planned Features
- Session analysis and documentation
- Surf condition tracking and recommendations
- Surf alerts and monitoring
- Machine learning lifecycle with MLFlow integration


## Development Status

The platform is in **production-ready MVP state** with full Docker containerization, PostgreSQL database, Celery background tasks, and deployed on VPS with HTTPS.

### Current Status Summary
- **Core Features**: ✅ Complete - User auth, CSV imports, weather caching, session tracking
- **Infrastructure**: ✅ Complete - Docker + PostgreSQL + Redis + Celery + production deployment
- **Testing**: ✅ Complete - 26 passing tests with 95% coverage

### Next Development Priorities
See `docs/` for detailed implementation plans:

1. **Interactive Map GPS Registration** - Click-to-place functionality for new surf spots
2. **Historical Weather Queue System** - Background weather data fetching for existing sessions with StormGlass Historical API endpoint
3. **Session Analytics Dashboard** - Chart.js integration with performance correlation

### Phase 4: Testing & Quality
**Reference**: `docs/implementation-plan.md`

9. **Comprehensive Testing**
   - Unit tests with pytest for all models and views
   - Integration tests for user workflows
   - 90% code coverage target
   - Performance testing and optimization

### Post-MVP Enhancements

10. **Email System** (Future)
    - Email verification during user registration
    - Password reset email notifications
    - Surf alerts and condition notifications

11. **Advanced Features** (Future)
    - TimescaleDB for time-series optimization
    - ML recommendation system
    - Session rating system
    - Mobile API development

### Tech Stack Summary
- **Backend**: Django 5.2 + PostgreSQL (production-ready)
- **Frontend**: HTMX + Alpine.js + Tailwind CSS
- **Background Tasks**: Celery + Redis for async processing
- **Database**: PostgreSQL with persistent Docker volumes
- **Maps**: Leaflet.js + OpenStreetMap
- **Charts**: Chart.js for session analytics
- **Surf Conditions**: Open-Meteo Marine API (wave, swell) + StormGlass fallback
- **Units**: Metric system default, Imperial option
- **Future**: TimescaleDB for time-series optimization

### Team Capacity
- **Backend Developer**: 1 Python developer (full-time)
- **Frontend Developer**: 1 junior developer (1-2 days/week)
- **Timeline**: 8-10 weeks for complete MVP

See `docs/` folder for detailed specifications:
- `mvp-requirements.md`: Feature specifications with user personas
- `implementation-plan.md`: Detailed timeline and testing strategy
