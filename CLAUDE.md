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

### Security TODO Items
- **Redis SSL Certificate Validation**: Currently using `ssl_cert_reqs=CERT_NONE` for Upstash Redis in production. Should upgrade to `CERT_REQUIRED` with proper certificate validation for enhanced security.

## VPS Deployment Status - Plesk + Docker

### ✅ COMPLETED: Full Production Deployment

**Infrastructure Setup:**
- ✅ **VPS Server**: Ionos VPS with Docker and Plesk installed
- ✅ **WhiteNoise Integration**: Static files serving implemented and tested
- ✅ **File Upload**: Complete project uploaded to `/opt/surf-analytics/` via SSH
- ✅ **Docker Deployment**: All containers successfully deployed and running
- ✅ **Database Integration**: Supabase PostgreSQL with Transaction pooler working
- ✅ **Redis Integration**: Upstash Redis with SSL configuration working
- ✅ **User Permissions**: `surf` user added to docker group for container management

**Web Access & Security:**
- ✅ **Plesk Reverse Proxy**: Successfully configured proxy forwarding to Docker container port 8000
- ✅ **SSL Certificate**: Let's Encrypt HTTPS certificates installed and working
- ✅ **External Access**: Application fully accessible via HTTPS
- ✅ **Static Files**: CSS/JavaScript loading correctly via WhiteNoise
- ✅ **Security Headers**: Configured via Plesk

**Current Status:**
- **Backend Services**: ✅ All 3 containers running (surfhub, celery-worker, celery-beat)
- **Web Access**: ✅ Fully accessible via HTTPS with SSL certificates
- **Production Ready**: ✅ Complete deployment with security configurations
- **Automatic CSS Builds**: ✅ Tailwind CSS builds automatically during Docker builds

### 🎯 DEPLOYMENT SUCCESS

**Phase 2: Web Access Configuration** ✅ COMPLETED
1. ✅ **Configure Plesk Reverse Proxy**: Point domain to Docker container port 8000
2. ✅ **Enable SSL Certificate**: Set up Let's Encrypt HTTPS certificates
3. ✅ **Test External Access**: Verify application accessible via domain/IP
4. ✅ **Security Headers**: Configure additional security settings via Plesk

**Phase 3: Future Enhancements**
- Git repository integration for automated deployments
- GitHub Actions workflow for tag-based releases
- Monitoring and logging configuration
- Backup strategy implementation

## Current Status - Implementation Progress

### ✅ COMPLETED: Phases 1-6.5 (Full MVP + Advanced Features)

**🎯 Current Completion: ~98% of Core MVP Features**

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

**Advanced Weather Service Architecture**:
- **WeatherServiceManager**: Sophisticated service layer with automatic failover
- **Multi-Provider Support**: OpenMeteo (primary) → StormGlass (fallback) → Mock (testing)
- **Database-First Caching**: Advanced 1-hour caching with bulk operations and conflict resolution
- **API Data Normalization**: Unified data format across multiple weather providers
- **Comprehensive Error Handling**: Graceful degradation with detailed logging
- **95+ Weather Fields**: Sea level, primary/secondary swell, wind, temperature, visibility

**CSV Processing**:
- **German Locale**: Handles comma decimal separators
- **Timezone Aware**: Proper datetime handling
- **Spot Mapping**: Smart extraction from activity titles
- **300m Radius**: Finds nearby spots to avoid duplicates

**Historical Weather Architecture** 🔄 (In Development):
- **Queue-Based System**: PostgreSQL-backed MissingWeatherData queue for session backfilling
- **StormGlass Integration**: Free tier historical API (10 requests/day) with intelligent batching
- **Date Range Optimization**: Minimizes API calls by fetching consecutive date ranges
- **Priority System**: Recent sessions get higher priority for weather data fetching
- **Automatic Triggering**: CSV uploads automatically queue missing weather data requests
- **Background Processing**: Daily batch tasks fetch historical data respecting API limits
- **Progressive Enhancement**: User experience improves over time as more sessions get weather context

### 🚀 NEXT STEPS - Advanced Features

**Phase 6: UI/UX Polish & Authentication** ✅ (COMPLETED)
- ✅ **Region Field Enhancement**: Region field fully implemented in MySurfSpots and SurfSpot DetailView
- ✅ **Interactive Maps**: Base Leaflet.js integration (GPS registration pending)
- ✅ **My Surf Sessions UX**: Surfspot as main information with clickable session rows
- ✅ **Email-based authentication**: Complete with persona selection during signup
- ✅ **User registration and login flow**: Full Django auth implementation with password reset
- ✅ **User settings**: Complete profile management with units preference (Metric/Imperial)
- ✅ **Navigation structure**: 3-section flow (Home, My Spots, My Sessions) fully aligned

**Phase 6.5: Session Management & Forecast Enhancement** ✅ (COMPLETED)
- ✅ **Session Delete Functionality**: Complete single and bulk deletion with Alpine.js UI
- ✅ **Advanced Session List**: Scrollable list with filters, sorting, and multi-selection
- ✅ **7-Day Forecast Enhancement**: Clickable days with detailed hourly forecasts
- ✅ **Session Detail Consolidation**: Unified session overview with weather context
- ✅ **Comprehensive Testing**: 26 passing tests covering all core functionality

**Phase 7: Interactive Features** (PARTIALLY COMPLETED)
- ✅ **Interactive maps base**: Leaflet.js integrated in templates
- **GPS-based spot registration**: Interactive map pin selection for coordinates (next priority)

**Phase 8: ML & Analytics** (FUTURE)
- **Algorithmic Recommendations**: Current basic scoring system working (0-10 scale)
- **Global vs Private Spots**: Implement system for shared vs personal surf spots
- **Advanced ML Models**: Machine learning-based recommendations (requires historical data)
- **Session Performance Correlation**: Statistical analysis of conditions vs ratings
- **Predictive Analytics**: Surf condition forecasting improvements

**Phase 9: Testing & Quality** ✅ (COMPLETED)
- ✅ **Comprehensive Test Suite**: 26 passing tests covering models, views, services
- ✅ **Unit Tests**: All core functionality tested with proper mocking
- ✅ **Integration Tests**: Complete user workflow validation
- ✅ **API Testing**: Weather service integration with fallback handling
- ✅ **95% Code Coverage**: Strong test coverage across all critical paths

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
- NOTE: before processing such data make sure user has added relevant surfspot for Castrillón
- 14 surf sessions from `/prototypes/garmin/Activities-example.csv`
- Surf spot: Salinas y Espartal, latitude: 43.58556, longitude: -5.952856, region: Asturias, country: Spain
- Activity titles: Castrillón Surfing, Castrillón Surfen
- All Garmin metrics: waves, distance, heart rate, speed, training effect
- Hourly weather data with primary/secondary swell, wind, sea level

### 🎯 INFRASTRUCTURE UPGRADE COMPLETED ✅

**Production-Ready Architecture (2025-07-24):**

1. ✅ **PostgreSQL Database Migration** - Switched from SQLite to PostgreSQL with persistent volumes
2. ✅ **Background Task System** - Implemented Celery + Redis for async processing
3. ✅ **Docker Microservices** - Complete containerized stack with proper networking
4. ✅ **Task Framework** - Created task modules in weather/, surf/, users/ apps
5. ✅ **Production Dependencies** - Added psycopg2, celery, redis to tech stack
6. ✅ **Periodic Task Scheduling** - Added django-celery-beat for automated operations
7. ✅ **Task Monitoring** - Flower web UI for real-time task monitoring
8. ✅ **Database-First Architecture** - All views use cached weather data with graceful fallbacks
9. 🔄 **Historical Weather Queue System** - Queue-based historical weather fetching (Implementation Plan: `docs/historical-weather-implementation.md`)

**Automated Periodic Tasks:**
- **Hourly**: Weather forecast updates and spot recommendation scoring
- **Daily**: Old weather data cleanup (2 AM UTC), Historical weather batch processing
- **Weekly**: Inactive user cleanup (Mondays 3 AM UTC), Missing weather data discovery
- **On-Demand**: Historical weather fetching and session analysis

### 🎯 IMMEDIATE NEXT PRIORITIES

**With database-first architecture and infrastructure complete, focus shifts to historical data:**

1. **Historical Weather Queue System** - Implement MissingWeatherData model and background tasks (`docs/historical-weather-implementation.md`)
2. **StormGlass Historical Integration** - Extend weather services for queue-based historical data fetching
3. **Interactive Map GPS Registration** - Add click-to-place functionality for new spot coordinates
4. **Session Weather Context Enhancement** - Rich historical weather display in session details
5. **Session Analytics Dashboard** - Chart.js integration with historical weather correlation analysis

### Phase 4: Testing & Quality
**Reference**: `docs/implementation-plan.md`

9. **Comprehensive Testing**
   - Unit tests with pytest for all models and views
   - Integration tests for user workflows
   - 90% code coverage target
   - Performance testing and optimization

### Post-MVP Enhancements

10. **Background Processing** (Future)
    - Add Celery + Redis for automated forecast updates
    - Email notification system for surf alerts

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
