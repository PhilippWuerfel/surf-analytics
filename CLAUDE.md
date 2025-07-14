# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Development Setup
```bash
# First time setup
pip install -r requirements_development.txt
pre-commit install
```

### Docker Operations
```bash
# Start full stack (includes observability)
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
```

### Code Quality
```bash
# Format code
black .
isort .

# Linting
flake8 .
pylint .
```

## Architecture Overview

This is a surf analytics platform built with Django and containerized microservices architecture. The system tracks surfing sessions, analyzes conditions, and provides recommendations using ML models.

### Core Services
- **Django Backend** (`services/django/`): Deprecated web application with user management, surf session tracking, and data upload which will be integrated into services/surfhub
- **Surfhub Service** (`services/surfhub/`): Main django web application with user management, surf session tracking, and data upload and all other potential future features
- **Observability Stack**: Prometheus (metrics), Loki (logs), Grafana (visualization), Alloy (log shipping)

### Key Components
- **Data Processing**: Garmin activity CSV parsing and surf session analysis
- **Weather Integration**: Public forecast API connectors (Copernicus, Stormglass)
- **ML Pipeline**: Surfspot prediction models and analysis tools
- **MCP Servers**: Model Context Protocol server implementations for extensibility

### Data Flow
1. Users upload Garmin activity CSV files through Django web interface
2. Weather/forecast data retrieved from public APIs
3. Data processed and stored in PostgreSQL
4. ML models analyze patterns for surf recommendations
5. Observability stack monitors system health and performance

### Database
- PostgreSQL as primary database
- Handles user accounts, surf sessions, and forecast data
- Configured with persistent volumes in Docker Compose

### Key Models
- User management with custom Django user model
- Surf session tracking with GPS coordinates
- Weather/forecast data integration
- ML model predictions and recommendations

## Development Notes

### Testing Configuration
- pytest configured for Django in `services/django/pytest.ini` and `services/surfhub/pytest.ini`
- Test paths include user management and surf-related modules
- Tests run in containerized environment for consistency

### Environment Files
- `.envs/.compose`: Docker Compose environment variables
- `.envs/.postgres`: PostgreSQL database configuration
- `.envs/.surfhub`: Surfhub service configuration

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

## Next Steps - Implementation Plan

Based on comprehensive planning documented in `docs/` folder, here are the prioritized next steps:

### Phase 1: Foundation & Migration (2-3 weeks)
**Reference**: `docs/migration-strategy.md`

1. **Infrastructure Setup** (Week 1)
   - Set up PostgreSQL (regular, not TimescaleDB for MVP)
   - Create Django apps: `surf/`, `weather/` (users/ already exists)
   - Migrate models from `services/django/` to `services/surfhub/`
   - Configure `.envs/.surfhub` environment

2. **Model Migration** (Week 1-2)
   - Move SurfSpot, SurfSession, SurfRide models to `surf/` app
   - Move WeatherData, Source models to `weather/` app
   - Create and run Django migrations
   - Test model functionality

3. **Weather Integration** (Week 2)
   - Simple StormGlass API integration (synchronous calls)
   - Basic forecast views and data processing
   - No background tasks initially (keep MVP simple)

### Phase 2: Core MVP Features (3-4 weeks)
**Reference**: `docs/mvp-requirements.md`

4. **User Experience Adaptation** (Week 3)
   - Implement adaptive UI for Basic vs Advanced surfers
   - Set up Tailwind CSS framework
   - Create persona-specific templates and forms

5. **Interactive Maps & Spot Management** (Week 4-5)
   - Leaflet.js integration for interactive maps
   - GPS-based surfspot registration
   - Surfspot selection with persona-adaptive detail levels

6. **Weather Forecast Display** (Week 6-7)
   - 7-day forecast with adaptive complexity
   - Basic users: Traffic light system (🟢🟡🔴)
   - Advanced users: Detailed StormGlass API data display
   - Chart.js for data visualization

### Phase 3: Session Management (2-3 weeks)
**Reference**: `docs/mvp-requirements.md`

7. **Session Tracking** (Week 8-9)
   - Manual session entry for all users
   - CSV upload for advanced users (Garmin data)
   - Persona-appropriate session forms and history

8. **Historical Data & Analytics** (Week 10)
   - Session history with persona-adaptive complexity
   - Basic progress tracking vs detailed analytics
   - Weather correlation for session analysis

### Phase 4: Testing & Quality (1 week)
**Reference**: `docs/implementation-plan.md`

9. **Comprehensive Testing**
   - Unit tests with pytest for all models and views
   - Integration tests for user workflows
   - 90% code coverage target
   - Performance testing and optimization

### Post-MVP Enhancements
**Reference**: `docs/tech-stack-analysis.md`

10. **Background Processing** (Future)
    - Add Celery + Redis for weather updates
    - Email notification system for surf alerts
    - Automated forecast updates

11. **Advanced Features** (Future)
    - TimescaleDB for time-series optimization
    - ML recommendation system
    - Session rating system
    - Mobile API development

### Tech Stack Summary
**Reference**: `docs/tech-stack-analysis.md`
- **Backend**: Django 5.2 + PostgreSQL
- **Frontend**: HTMX + Alpine.js + Tailwind CSS
- **Maps**: Leaflet.js + OpenStreetMap
- **Charts**: Chart.js
- **Weather**: StormGlass API
- **Future**: Celery + Redis + TimescaleDB

### Team Capacity
- **Backend Developer**: 1 Python developer (full-time)
- **Frontend Developer**: 1 junior developer (1-2 days/week)
- **Timeline**: 8-10 weeks for complete MVP

See `docs/` folder for detailed specifications:
- `mvp-requirements.md`: Feature specifications with user personas
- `implementation-plan.md`: Detailed timeline and testing strategy
- `migration-strategy.md`: Step-by-step migration from services/django
- `tech-stack-analysis.md`: Technology choices and comparisons