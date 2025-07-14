# Migration Strategy - Django to Surfhub Service

## Overview
Detailed strategy for migrating functionality from `services/django/` to `services/surfhub/` while maintaining the microservices architecture and ensuring zero-downtime transition.

## Migration Scope

### Current State Analysis
- **Source**: `services/django/` - Full-featured surf analytics application
- **Target**: `services/surfhub/` - Minimal implementation with user management only
- **Architecture**: Maintain `services/<service_name>/` structure for future microservices

### Django App Structure
Following existing Django app conventions in `services/surfhub/`:
- `users/` - User management (already exists)
- `surf/` - Surf spots, sessions, and CSV upload functionality
- `weather/` - Weather data and API integration

### Components to Migrate

#### ✅ High Priority - Core Functionality (MVP)
1. **Models**
   - `SurfSpot` - Geographic locations with lat/lng coordinates
   - `SurfSession` - Comprehensive surf session data with Garmin metrics
   - `SurfRide` - Individual wave data within sessions
   - `WeatherData` - Extensive weather/forecast data model (40+ fields)
   - `Source` - Data source tracking for weather providers

2. **Weather Integration** (Simplified for MVP)
   - StormGlass API integration (`attach_weather_to_surf_sessions()`)
   - Weather parameter mapping and data processing
   - Historical weather data retrieval logic
   - **Note**: Direct API calls in views, no background tasks initially

3. **CSV Upload System**
   - Garmin activity data import functionality
   - CSV parsing and validation logic
   - Session data processing workflows

4. **Templates & Static Files**
   - Bulma CSS framework templates
   - Form templates for data entry
   - Navigation and authentication templates
   - Static files and assets

#### ⚠️ Medium Priority - Enhanced Features
1. **Views & URL Patterns**
   - Surf-related view functions
   - URL routing configuration
   - Form handling and validation

2. **Admin Configuration**
   - Model admin interfaces
   - Custom admin actions
   - Admin interface customizations

#### 🔄 Post-MVP - Background Processing
1. **Celery + Redis Integration**
   - Background weather data updates
   - Email notifications for surf alerts
   - Scheduled forecast updates
   - CSV processing optimization

#### ❌ Low Priority - Already Implemented
1. **User Management**
   - CustomUser model (already identical in both services)
   - Authentication views and templates
   - User profile functionality

## Migration Strategy

### Phase 1: Infrastructure Setup (Week 1)
**Goal**: Prepare surfhub service for migration (Keep it Simple)

#### Database Configuration
```python
# services/surfhub/surf_analytics/settings.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'surf_analytics'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}
```

#### Environment Configuration
**Update `.envs/.surfhub`**:
```env
# Database
DB_NAME=surf_analytics
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=postgres
DB_PORT=5432

# Weather API
STORMGLASS_API_KEY=your_api_key_here

# Django
DEBUG=True
SECRET_KEY=your_secret_key_here
```

#### Create Django Apps
```bash
# In services/surfhub/
python manage.py startapp surf
python manage.py startapp weather
```

### Phase 2: Model Migration (Week 1-2)
**Goal**: Move all surf-related models to surfhub

#### App Structure
```
services/surfhub/
├── users/              # Already exists
├── surf/               # New app
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── forms.py
│   ├── services.py     # CSV upload functionality
│   └── admin.py
├── weather/            # New app
│   ├── models.py
│   ├── services.py
│   ├── views.py
│   └── urls.py
```

#### Step 1: Create Models
**File**: `services/surfhub/surf/models.py`

```python
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class SurfSpot(models.Model):
    name = models.CharField(max_length=200)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    country = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['latitude', 'longitude']
    
    def __str__(self):
        return f"{self.name} ({self.country})"

class SurfSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    surf_spot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    
    # Garmin-specific fields
    total_distance = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    avg_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    calories = models.IntegerField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.email} - {self.surf_spot.name} ({self.start_time.date()})"

class SurfRide(models.Model):
    surf_session = models.ForeignKey(SurfSession, on_delete=models.CASCADE, related_name='rides')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    distance = models.DecimalField(max_digits=10, decimal_places=2)
    max_speed = models.DecimalField(max_digits=5, decimal_places=2)
    avg_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    def __str__(self):
        return f"Ride {self.id} - {self.surf_session}"
```

**File**: `services/surfhub/weather/models.py`

```python
from django.db import models
from surf.models import SurfSpot

class Source(models.Model):
    name = models.CharField(max_length=100)
    url = models.URLField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class WeatherData(models.Model):
    surf_spot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    source = models.ForeignKey(Source, on_delete=models.CASCADE)
    timestamp = models.DateTimeField()
    
    # Wave data
    wave_height = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    wave_period = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    wave_direction = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Wind data
    wind_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    wind_direction = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    wind_gusts = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Weather conditions
    air_temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    water_temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    visibility = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Tide data
    tide_height = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['surf_spot', 'source', 'timestamp']
    
    def __str__(self):
        return f"{self.surf_spot.name} - {self.timestamp} ({self.source.name})"
```

#### Step 2: Update Django Settings
**File**: `services/surfhub/surf_analytics/settings.py`

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Local apps
    'users',
    'surf',
    'weather',
]
```

#### Step 3: Create and Run Migrations
```bash
# In services/surfhub/
python manage.py makemigrations surf
python manage.py makemigrations weather
python manage.py migrate
```

### Phase 3: Weather Integration (Week 2)
**Goal**: Simple weather API integration without background tasks

#### Weather Service (Simplified)
**File**: `services/surfhub/weather/services.py`

```python
import requests
from django.conf import settings
from datetime import datetime, timedelta
from .models import WeatherData, Source

class WeatherService:
    def __init__(self):
        self.api_key = settings.STORMGLASS_API_KEY
        self.base_url = "https://api.stormglass.io/v2"
    
    def fetch_forecast(self, surf_spot, days=7):
        """Fetch weather forecast for surf spot - Simple synchronous version"""
        end_time = datetime.now() + timedelta(days=days)
        
        params = {
            'lat': surf_spot.latitude,
            'lng': surf_spot.longitude,
            'params': 'waveHeight,wavePeriod,waveDirection,windSpeed,windDirection',
            'start': datetime.now().isoformat(),
            'end': end_time.isoformat(),
        }
        
        headers = {
            'Authorization': self.api_key
        }
        
        try:
            response = requests.get(
                f"{self.base_url}/weather/point",
                params=params,
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            return self._process_weather_data(response.json(), surf_spot)
        except requests.exceptions.RequestException as e:
            print(f"Weather API error: {e}")
            return None
    
    def _process_weather_data(self, data, surf_spot):
        """Process and save weather data"""
        source, created = Source.objects.get_or_create(
            name="StormGlass",
            defaults={'url': 'https://stormglass.io'}
        )
        
        weather_records = []
        for hour_data in data.get('hours', []):
            timestamp = datetime.fromisoformat(hour_data['time'].replace('Z', '+00:00'))
            
            # Create or update weather record
            weather_data, created = WeatherData.objects.get_or_create(
                surf_spot=surf_spot,
                source=source,
                timestamp=timestamp,
                defaults={
                    'wave_height': hour_data.get('waveHeight', {}).get('sg'),
                    'wave_period': hour_data.get('wavePeriod', {}).get('sg'),
                    'wave_direction': hour_data.get('waveDirection', {}).get('sg'),
                    'wind_speed': hour_data.get('windSpeed', {}).get('sg'),
                    'wind_direction': hour_data.get('windDirection', {}).get('sg'),
                }
            )
            weather_records.append(weather_data)
        
        return weather_records
```

#### Weather Views (Simple)
**File**: `services/surfhub/weather/views.py`

```python
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from surf.models import SurfSpot
from .services import WeatherService
from .models import WeatherData

@login_required
def forecast_view(request, spot_id):
    """Simple forecast view - fetches data directly"""
    surf_spot = get_object_or_404(SurfSpot, id=spot_id)
    
    # Try to get existing recent data first
    existing_data = WeatherData.objects.filter(
        surf_spot=surf_spot
    ).order_by('-timestamp')[:168]  # Last 7 days of hourly data
    
    # If no recent data, fetch from API
    if not existing_data.exists():
        weather_service = WeatherService()
        weather_service.fetch_forecast(surf_spot)
        existing_data = WeatherData.objects.filter(
            surf_spot=surf_spot
        ).order_by('-timestamp')[:168]
    
    context = {
        'surf_spot': surf_spot,
        'weather_data': existing_data
    }
    return render(request, 'weather/forecast.html', context)
```

### Phase 4: CSV Upload System (Week 2-3)
**Goal**: Migrate Garmin CSV upload functionality

#### CSV Upload Service
**File**: `services/surfhub/surf/services.py`

```python
import pandas as pd
import io
from django.core.files.uploadedfile import InMemoryUploadedFile
from surf.models import SurfSession, SurfRide, SurfSpot
from datetime import datetime

class GarminCSVProcessor:
    def process_upload(self, csv_file: InMemoryUploadedFile, user):
        """Process Garmin CSV upload - simplified version"""
        try:
            # Read CSV file
            csv_content = csv_file.read().decode('utf-8')
            df = pd.read_csv(io.StringIO(csv_content))
            
            # Process each session
            sessions_created = []
            for _, row in df.iterrows():
                session = self._process_session_row(row, user)
                if session:
                    sessions_created.append(session)
            
            return sessions_created
        except Exception as e:
            print(f"CSV processing error: {e}")
            return []
    
    def _process_session_row(self, row, user):
        """Process individual session row"""
        try:
            # Extract session data
            start_time = datetime.strptime(row['Start Time'], '%Y-%m-%d %H:%M:%S')
            end_time = datetime.strptime(row['End Time'], '%Y-%m-%d %H:%M:%S')
            
            # Find or create surf spot based on GPS coordinates
            surf_spot = self._find_or_create_surf_spot(
                row.get('Start Latitude'),
                row.get('Start Longitude')
            )
            
            # Create session
            session = SurfSession.objects.create(
                user=user,
                surf_spot=surf_spot,
                start_time=start_time,
                end_time=end_time,
                total_distance=row.get('Distance'),
                max_speed=row.get('Max Speed'),
                avg_speed=row.get('Average Speed'),
                calories=row.get('Calories')
            )
            
            return session
        except Exception as e:
            print(f"Session processing error: {e}")
            return None
    
    def _find_or_create_surf_spot(self, lat, lng):
        """Find or create surf spot based on coordinates"""
        if not lat or not lng:
            # Default spot if no coordinates
            spot, created = SurfSpot.objects.get_or_create(
                name="Unknown Location",
                defaults={
                    'latitude': 0.0,
                    'longitude': 0.0,
                    'country': 'Unknown'
                }
            )
            return spot
        
        # Try to find existing spot within small radius
        # For simplicity, create new spot for now
        spot, created = SurfSpot.objects.get_or_create(
            latitude=round(float(lat), 6),
            longitude=round(float(lng), 6),
            defaults={
                'name': f"Spot {lat:.4f}, {lng:.4f}",
                'country': 'Unknown'
            }
        )
        return spot
```

### Phase 5: Template Migration (Week 3)
**Goal**: Move frontend templates with proper app structure

#### Directory Structure
```
services/surfhub/
├── templates/
│   ├── base.html
│   ├── users/              # User management templates
│   │   ├── login.html
│   │   ├── register.html
│   │   └── profile.html
│   ├── surf/               # Surf-related templates
│   │   ├── spot_list.html
│   │   ├── spot_detail.html
│   │   ├── spot_form.html
│   │   ├── session_list.html
│   │   └── session_detail.html
│   ├── weather/            # Weather templates
│   │   ├── forecast.html
│   │   └── history.html
│   │   └── csv_upload.html
├── static/
│   ├── css/
│   │   └── bulma/
│   ├── js/
│   │   ├── htmx.min.js
│   │   └── alpine.min.js
│   └── images/
└── surf/
    ├── templates/surf/     # App-specific templates
    └── static/surf/        # App-specific static files
```

### Phase 6: View Migration (Week 3-4)
**Goal**: Move view functions and URL patterns

#### Main URL Configuration
**File**: `services/surfhub/surf_analytics/urls.py`

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('surf.urls')),
    path('users/', include('users.urls')),
    path('weather/', include('weather.urls')),
]
```

#### Surf App URLs
**File**: `services/surfhub/surf/urls.py`

```python
from django.urls import path
from . import views

app_name = 'surf'

urlpatterns = [
    path('', views.home, name='home'),
    path('spots/', views.spot_list, name='spot_list'),
    path('spots/<int:spot_id>/', views.spot_detail, name='spot_detail'),
    path('spots/add/', views.spot_create, name='spot_create'),
    path('sessions/', views.session_list, name='session_list'),
    path('sessions/<int:session_id>/', views.session_detail, name='session_detail'),
    path('sessions/upload/', views.csv_upload, name='csv_upload'),
]
```

## Post-MVP Enhancements

### Phase 7: Background Processing (Post-MVP)
**Goal**: Add Celery + Redis for background tasks

#### Add Dependencies
```bash
# Add to requirements.txt
celery==5.3.4
redis==5.0.1
```

#### Celery Configuration
**File**: `services/surfhub/surf_analytics/celery.py`

```python
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'surf_analytics.settings')

app = Celery('surf_analytics')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
```

#### Background Tasks
**File**: `services/surfhub/weather/tasks.py`

```python
from celery import shared_task
from .services import WeatherService
from surf.models import SurfSpot

@shared_task
def update_weather_data():
    """Background task to update weather data for all spots"""
    weather_service = WeatherService()
    spots = SurfSpot.objects.all()
    
    for spot in spots:
        weather_service.fetch_forecast(spot)
    
    return f"Updated weather data for {spots.count()} spots"

@shared_task
def send_surf_alerts():
    """Background task to send surf condition alerts"""
    # Implementation for email alerts
    pass
```

## Migration Execution Plan

### Pre-Migration Checklist
- [ ] Backup existing Django service database
- [ ] Set up development environment for surfhub service
- [ ] Configure PostgreSQL (regular, not TimescaleDB for MVP)
- [ ] Create comprehensive test suite
- [ ] Set up proper app structure

### Migration Steps
1. **Infrastructure Setup** (Days 1-2)
   - Configure database and environment
   - Create Django apps (surf, weather, uploads)
   - Set up basic project structure

2. **Model Migration** (Days 3-5)
   - Create models in appropriate apps
   - Run migrations
   - Test model functionality

3. **Simple Weather Integration** (Days 6-8)
   - Create weather service (synchronous)
   - Basic forecast views
   - Test API integration

4. **CSV Upload System** (Days 9-11)
   - Create upload service
   - CSV processing functionality
   - Test upload workflow

5. **Template Migration** (Days 12-14)
   - Move templates to proper app structure
   - Update static files
   - Test rendering

6. **View Migration** (Days 15-17)
   - Move view functions
   - Update URL patterns
   - Test all endpoints

7. **Testing & Validation** (Days 18-21)
   - Comprehensive testing
   - Performance validation
   - Security audit

### Post-Migration Tasks
- [ ] Remove `services/django/` directory
- [ ] Update documentation
- [ ] Update Docker Compose configuration
- [ ] Deploy to production environment
- [ ] Monitor for issues

## Success Criteria

### MVP Functional Requirements
- [ ] All models migrated to proper apps
- [ ] Simple weather integration working (synchronous)
- [ ] CSV upload functionality preserved
- [ ] All templates rendering correctly in proper app structure
- [ ] All views responding correctly
- [ ] User authentication working with `users/` app
- [ ] Admin interface functional

### Post-MVP Enhancements
- [ ] Celery + Redis background tasks
- [ ] Email notification system
- [ ] Automated weather updates
- [ ] Performance optimization

## Conclusion

This corrected migration strategy:

1. **Proper App Structure**: Uses Django conventions with `users/`, `surf/`, `weather/` apps
2. **Simplified MVP**: No Celery+Redis initially, direct API calls for weather data
3. **Clear Post-MVP Path**: Background processing added after core functionality is stable
4. **Maintainable Code**: Proper separation of concerns across Django apps

**Key Benefits:**
- **Faster MVP Development**: Less complexity initially
- **Proper Django Structure**: Following Django best practices
- **Clear Upgrade Path**: Easy to add background processing later
- **Easier Testing**: Synchronous code is easier to test initially

**Estimated Timeline**: 3 weeks for MVP migration, additional 1 week for Celery+Redis post-MVP.