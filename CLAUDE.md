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
# Format code (from root directory)
uv run --extra dev black .
uv run --extra dev isort .

# Linting (from root directory)
uv run --extra dev flake8 .
uv run --extra dev pylint .

# Or from services/surfhub directory
cd services/surfhub
uv run black .
uv run isort .
uv run flake8 .
uv run pylint .
```

## Architecture Overview

This is a surf analytics platform built with Django and containerized microservices architecture. The system tracks surfing sessions, analyzes surf conditions, and provides recommendations using ML models.

### Core Services
- **Surfhub Service** (`services/surfhub/`): Main django web application with user management, surf session tracking, data upload, and forecast caching
- **Django Backend** (`archive/django/`): Deprecated web application (moved to archive) - reference implementation for migration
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
- **SQLite for MVP**: Using SQLite with django_prometheus monitoring for MVP simplicity
- **PostgreSQL**: Planned for production deployment
- Handles user accounts, surf sessions, and forecast data
- Configured with persistent volumes in Docker Compose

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

**Phase 4: Weather Forecast Caching System** ✅
- **Database-First Caching**: 1-hour cache strategy using existing WeatherData model
- **3-Day Forecasts**: My Spots page displays forecast dates with condition indicators
- **Performance Optimization**: Database queries instead of API calls on every page load
- **API Integration**: Open-Meteo Marine API with bulk data saving
- **Documentation**: Comprehensive docstrings for caching behavior and methods

**Phase 5: Foundation Enhancements** ✅ (NEW)
- **Add New Spot Functionality**: Complete form with persona-adaptive fields and region support
- **Today's Hourly Forecast**: Detailed hourly surf conditions in spot detail view
- **Clickable Session Rows**: Improved UX with clickable session list and edit icons
- **Session Weather Context**: Historical weather conditions displayed in session details

### 🔧 TECHNICAL IMPLEMENTATION DETAILS

**Database Schema**:
- **SurfSpot**: Enhanced with nullable coordinates, persona-specific fields, and region support
- **SurfSession**: Complete Garmin data integration with ratings and weather context
- **WeatherData**: Full Open-Meteo Marine API compatibility with sea level, swell data

**Frontend Stack**:
- **Tailwind CSS**: Responsive design framework
- **Alpine.js**: Interactive components
- **HTMX**: Dynamic content loading
- **Persona System**: LocalStorage-based user preference switching

**Weather Service Architecture**:
- **WeatherServiceManager**: Handles multiple API services with fallback
- **Database Caching**: 1-hour cache using WeatherData model with bulk_create optimization
- **Open-Meteo Integration**: Combined Marine + Weather APIs for comprehensive data
- **Graceful Fallbacks**: Mock service when external APIs unavailable

**CSV Processing**:
- **German Locale**: Handles comma decimal separators
- **Timezone Aware**: Proper datetime handling
- **Spot Mapping**: Smart extraction from activity titles
- **300m Radius**: Finds nearby spots to avoid duplicates

### 🚀 NEXT STEPS - Advanced Features

**Phase 6: UI/UX Polish & Authentication** (HIGH PRIORITY)
- **Region Field Enhancement**: Add region field to MySurfSpots and SurfSpot DetailView
- **7-Day Forecast Redesign**: Change to 4 forecast fractions per day (6-hour intervals), make days clickable for detail view
- **My Surf Sessions UX**: Use surfspot as main information (clickable), move activity title to secondary position
- Email-based authentication with persona selection (partially complete)
- User registration and login flow (partially complete)
- User settings with units preference (Metric/Imperial)
- Fix navigation structure alignment with 3-section flow

**Phase 6.5: Session Detail View Consolidation** ✅ (COMPLETED)
- ✅ **Remove CSV Individual Waves**: Eliminated SurfRide model and individual wave tracking from CSV uploads
- ✅ **Unified Session Overview**: Consolidated Session Overview, Session Details, and Health Metrics into single section
- ✅ **Layout Optimization**: Weather section moved to full-width, eliminated sidebar duplication
- ✅ **Persona-Adaptive Layout**: Basic mode shows clean cards, Advanced mode shows comprehensive metrics
- ✅ **Database Migration**: Applied 0004_remove_surfride.py to drop SurfRide table

**Phase 7: Interactive Features** (MEDIUM PRIORITY)
- Enhanced interactive maps with GPS-based spot registration
- Session analytics dashboard with Chart.js visualizations
- CSV export functionality for sessions and spots
- Historical condition analysis and spot performance correlation

**Phase 8: ML & Analytics** (FUTURE)
- **Global vs Private Spots**: Implement system for "global" surfspots users can attach to "My Surf Spots" vs "add new spot" for private spots
- Implement basic ML surf recommendation model (plan completed)
- Session performance correlation with weather conditions
- Predictive surf condition scoring
- Personalized spot recommendations based on user history

**Phase 9: Testing & Quality** (HIGH PRIORITY)
- Unit tests for user flows and caching system
- Integration tests for complete user journeys
- Performance testing of database caching implementation
- 90% code coverage target

### 📊 TESTING STATUS

**Completed Tests**:
- CSV parser functionality (German locale, timezone handling)
- Model creation and relationships with region field
- Session import from real Garmin data
- UI persona switching (Basic/Advanced modes)
- Database-first weather caching system
- 3-day forecast display functionality
- Open-Meteo API integration and data normalization
- Add New Spot form with validation
- Clickable session rows with edit functionality
- Today's hourly forecast display
- Session weather context integration

**Example Data Processed**:
- 6 surf sessions from `/prototypes/garmin/Activities-favs-example.csv`
- Surf spots: Biscarrosse, Seignosse, Saint-Jean-de-Luz, Valdoviño, Castrillón
- All Garmin metrics: waves, distance, heart rate, speed, training effect
- Hourly weather data with primary/secondary swell, wind, sea level

### 🎯 IMMEDIATE NEXT PRIORITIES

1. **Authentication System** - Email-based auth with persona selection (blocking full user flow)
2. **Home Dashboard Polish** - Leverage new caching system for better recommendations
3. **Interactive Maps** - Complete My Spots experience with Leaflet.js integration
4. **User Settings** - Units preference (Metric/Imperial) and persona management
5. **Testing Framework** - Validate caching system and user workflows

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
- **Backend**: Django 5.2 + SQLite (MVP) → PostgreSQL (production)
- **Frontend**: HTMX + Alpine.js + Tailwind CSS
- **Maps**: Leaflet.js + OpenStreetMap
- **Charts**: Chart.js for session analytics
- **Surf Conditions**: Open-Meteo Marine API (wave, swell) + StormGlass fallback
- **Units**: Metric system default, Imperial option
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
