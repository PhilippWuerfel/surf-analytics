# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Development Setup
```bash
# First time setup
uv pip install -r requirements_development.txt
pre-commit install

# Surfhub service setup
cd services/surfhub
uv pip install -r requirements.txt
uv run python manage.py migrate
uv run python manage.py runserver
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
uv run python -m black .
uv run python -m isort .

# Linting
uv run python -m flake8 .
uv run python -m pylint .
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
- **SQLite for MVP**: Using SQLite with django_prometheus monitoring for MVP simplicity
- **PostgreSQL**: Planned for production deployment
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

## Current Status - Implementation Progress

### ✅ COMPLETED: Phase 1 & 2 (Foundation & Core MVP)

**Phase 1: Foundation & Migration** ✅
- **SQLite Setup**: Using SQLite with django_prometheus for MVP simplicity
- **Django Apps**: Created `surf/` and `weather/` apps
- **Model Migration**: Successfully migrated all models from `services/django/`
- **Database**: All migrations created and applied
- **Testing**: Model functionality tested and working

**Phase 2: Core MVP Features** ✅
- **Tailwind CSS**: Installed and configured with theme app
- **Adaptive UI**: Full persona system (Basic vs Advanced users)
- **Templates**: Complete template system with persona detection
- **Views & URLs**: All core views implemented and working
- **Weather Display**: HTMX-powered weather data with persona-specific formatting

**Phase 3: CSV Upload System** ✅
- **Garmin CSV Parser**: Comprehensive parser supporting German locale
- **Upload Form**: Drag-and-drop file upload with validation
- **Session Creation**: Automatic session and surf spot creation from CSV
- **Error Handling**: Robust error reporting and user feedback
- **Testing**: Successfully imported 6 sessions from example CSV

### 🔧 TECHNICAL IMPLEMENTATION DETAILS

**Database Schema**:
- **SurfSpot**: Enhanced with nullable coordinates, persona-specific fields
- **SurfSession**: Complete Garmin data integration with ratings
- **SurfRide**: Individual wave tracking
- **WeatherData**: Full StormGlass API compatibility

**Frontend Stack**:
- **Tailwind CSS**: Responsive design framework
- **Alpine.js**: Interactive components
- **HTMX**: Dynamic content loading
- **Persona System**: LocalStorage-based user preference switching

**CSV Processing**:
- **German Locale**: Handles comma decimal separators
- **Timezone Aware**: Proper datetime handling
- **Spot Mapping**: Smart extraction from activity titles
- **300m Radius**: Finds nearby spots to avoid duplicates

### 🚀 NEXT STEPS - Remaining Implementation

**Phase 4: Weather API Integration** (HIGH PRIORITY)
- Implement StormGlass API service integration
- Create background tasks for weather data fetching
- Add weather forecast views and scheduling

**Phase 5: Advanced Features** (MEDIUM PRIORITY)
- Interactive maps with Leaflet.js
- Session analytics and progress tracking
- Advanced user management features

**Phase 6: Testing & Quality** (HIGH PRIORITY)
- Unit tests with pytest
- Integration tests for user workflows
- 90% code coverage target
- Performance optimization

### 📊 TESTING STATUS

**Completed Tests**:
- CSV parser functionality (German locale, timezone handling)
- Model creation and relationships
- Session import from real Garmin data
- UI persona switching

**Example Data Processed**:
- 6 surf sessions from `/prototypes/garmin/Activities-favs-example.csv`
- Surf spots: Biscarrosse, Seignosse, Saint-Jean-de-Luz, Valdoviño, Castrillón
- All Garmin metrics: waves, distance, heart rate, speed, training effect

### 🎯 IMMEDIATE NEXT PRIORITIES

1. **Weather API Integration** - Complete StormGlass service
2. **Background Tasks** - Add Celery/Redis for weather updates
3. **Testing Suite** - Comprehensive test coverage
4. **Interactive Maps** - Leaflet.js integration for spot management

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