# MVP Requirements - Surf Analytics Platform

## Overview
Detailed requirements specification for the Minimum Viable Product (MVP) of the surf analytics platform, focusing on core functionality that serves both basic and advanced surfer personas.

## MVP Goals
- **Primary Goal**: Enable surfers to track their sessions and view surf condition forecasts for their favorite spots
- **Secondary Goal**: Provide different levels of detail based on user expertise
- **Success Metric**: Users can register, add surf spots, view forecasts, and track sessions according to their skill level

## User Flow Structure

The application follows a 3-section navigation structure designed for intuitive surf session management:

```
┌─────────────────────────────────────────────────────┐
│  🏠 Home    📍 My Spots    📊 My Sessions    ⚙️ Settings  │
└─────────────────────────────────────────────────────┘
```

### 🏠 Home Dashboard - "Today's Top 5 Spots"
**Purpose**: Daily surf check and quick decision making for surfers who want to know "where should I surf today?"
**Key Features**:
- Algorithm-based recommendations of top 5 surf spots for the day
- Essential surf condition data (wind, swell height, swell direction)
- Persona-adaptive display (Basic: simple indicators, Advanced: precise angles)
- Quick navigation to detailed spot analysis or session tracking

**Recommendation Algorithm**:
- **Condition Quality**: Wind strength/direction, swell height/period/direction
- **User Preferences**: Favorite spots get priority boost
- **Historical Performance**: Spots where user had good sessions
- **Real-time Updates**: Live condition data from API

### 📍 My Spots - Surf Spot Management
**Purpose**: Comprehensive surf spot analysis and management for detailed condition tracking and discovery
**Key Features**:
- All user's surf spots with live condition data
- Interactive maps with GPS detection for adding new spots (Leaflet.js)
- Detailed spot analysis with 7-day forecasts
- Historical condition analysis and session performance correlation
- Spot discovery and recommendations

### 📊 My Sessions - Session Tracking & Analytics
**Purpose**: Surf session documentation and performance analysis
**Key Features**:
- Session tracking with manual entry and CSV import (Garmin integration)
- Session history with filterable views
- Analytics and progress tracking
- Condition correlation analysis (session quality vs surf conditions)
- Data export capabilities

### User Journey Flows
#### Daily Surf Check Flow:
```
Home → Top 5 Spots → Spot Detail → Check Conditions → Start Session
```

#### Spot Discovery Flow:
```
My Spots → Browse All → Spot Detail → Historical Analysis → Add to Favorites
```

#### Session Analysis Flow:
```
My Sessions → View History → Session Detail → Condition Analysis → Insights
```

### User Experience Examples by Persona

#### Basic User Dashboard
```
🏆 TODAY'S TOP SURF SPOTS
┌─────────────────────────────────────────────────────┐
│ 1. 🟢 Biscarrosse      Wind: 20km/h SW  Swell: 1.2m W │
│ 2. 🟡 Seignosse        Wind: 24km/h NW  Swell: 0.9m NW│
│ 3. 🟢 Saint-Jean-de-Luz Wind: 16km/h S   Swell: 1.5m W │
│ 4. 🔴 Valdoviño        Wind: 40km/h N   Swell: 0.6m N │
│ 5. 🟡 Castrillón       Wind: 29km/h NE  Swell: 0.9m NE│
└─────────────────────────────────────────────────────┘
[View All My Spots] [Check My Sessions]
```

#### Advanced User Dashboard
```
🏆 TODAY'S TOP SURF SPOTS (Detailed Analysis)
┌─────────────────────────────────────────────────────┐
│ 1. Biscarrosse (Score: 8.5/10)                     │
│    Primary: 1.2m @ 12s from 270° (W)              │
│    Secondary: 0.6m @ 8s from 225° (SW)            │
│    Wind: 20km/h SW  Tide: Mid rising               │
│    [View Details] [Start Session]                   │
└─────────────────────────────────────────────────────┘
```

### Units & Direction System
- **Default Units**: Metric system (m, km/h, °C)
- **Alternative**: Imperial system (ft, mph, °F) - user configurable
- **Direction Display**:
  - **Basic Users**: Simple compass directions (N, NE, E, SE, S, SW, W, NW)
  - **Advanced Users**: Precise angles + compass directions (270° (W), 225° (SW))

## 🎯 CURRENT STATUS (July 2025)

### ✅ COMPLETED FEATURES

**Phase 1: Foundation & Migration** ✅
- Django apps created: `surf/` and `weather/`
- SQLite database with django_prometheus monitoring
- All models migrated and enhanced for MVP personas
- Database migrations created and applied

**Phase 2: Core MVP Features** ✅
- Tailwind CSS responsive design framework
- Full persona system (Basic vs Advanced users)
- LocalStorage-based persona switching
- Complete template system with adaptive UI components
- HTMX-powered dynamic content loading

**Phase 3: CSV Upload System** ✅
- Comprehensive Garmin CSV parser (German locale support)
- Drag-and-drop file upload with validation
- Automatic session and surf spot creation from CSV
- Smart surf spot name extraction from activity titles
- Error handling and user feedback system

**Tested & Working**:
- 6 surf sessions imported from real Garmin CSV data
- Surf spots: Biscarrosse, Seignosse, Saint-Jean-de-Luz, Valdoviño, Castrillón
- All Garmin metrics: waves, distance, heart rate, speed, training effect
- UI persona switching and responsive design

### 🚧 IN PROGRESS / NEXT STEPS

**Phase 6: UI/UX Polish** (NEXT PRIORITY)
- **Region Field Enhancement**: Add region field to MySurfSpots and SurfSpot DetailView
- **7-Day Forecast Redesign**: Change to 4 forecast fractions per day (6-hour intervals), make days clickable for detail view
- **My Surf Sessions UX**: Use surfspot as main information (clickable), move activity title to secondary position
- **Remove CSV Individual Waves**: Remove Detailed Activity (individual waves) from CSV session upload

**Phase 7: Advanced Features** (FUTURE)
- Interactive maps with Leaflet.js
- Session analytics and progress tracking  
- Advanced user management features

**Phase 8: Future Features** (POST-MVP)
- **Global vs Private Spots**: System for "global" surfspots users can attach to "My Surf Spots" vs "add new spot" for private spots

## Core User Personas

### Primary Persona: Basic Surfer
**Profile**:
- Surfs as hobby with focus on fun less on theory and better technique
- No smartwatch or advanced tracking devices
- Basic understanding of surf conditions
- Wants simple, intuitive interface

**Needs**:
- Simple weather forecasts (wave height, swell direction, wind direction, wind speed behind the hood)
- Easy spot recommendations ("good/bad" conditions)
- Basic session tracking (when, where, how long)
- Clean, uncluttered interface

**Technical Level**: Basic smartphone skills
**Pain Points**:
- Too much technical weather data is overwhelming
- Complex apps with too many features
- Hard to know if conditions are "good" or "bad"

**Key Requirements**:
- Simplified forecast display (traffic light system: green=good, yellow=okay, red=bad)
- Basic wave height and wind information
- Simple spot recommendations
- One-click session tracking
- Clean, minimal interface

### Secondary Persona: Advanced Surfer
**Profile**:
- Surfer with high dedication on theory and eager to improve own performance
- Uses smartwatch/GPS for detailed tracking
- Deep knowledge of weather patterns and surf conditions
- Wants comprehensive data analysis

**Needs**:
- Detailed weather analysis (primary/secondary swell height, primary/secondary swell direction, primary/secondary swell period, wind direction, wind speed, tide data)
- Advanced session metrics (wave count, speed, distance)
- Historical data correlation
- Customizable dashboard with preferred metrics

**Technical Level**: Comfortable with technology and data
**Pain Points**:
- Fragmented data across multiple apps
- Lack of detailed historical analysis
- No correlation between conditions and session quality

**Key Requirements**:
- Comprehensive weather data (swell period, direction, wind patterns)
- Advanced session tracking (CSV upload, detailed metrics)
- Historical data analysis and charts
- Customizable interface with preferred metrics

## MVP Feature Requirements

### 1. User Registration/Login with Profile Settings ✅
**Priority**: Critical
**Complexity**: Low (1-2 days)

#### Functional Requirements
- **Email-based authentication** (no username required)
- **User profile with experience level** (Basic/Advanced)
- **Interface preference selection** during registration
- **Password reset functionality** via email
- **Profile settings** to switch between Basic/Advanced modes

#### User Experience by Persona
**Basic Surfer**:
- Simple registration form with minimal fields
- Default to "Basic" mode with simplified interface
- Optional experience level selection

**Advanced Surfer**:
- Same registration but option to select "Advanced" mode
- Access to detailed settings and preferences
- Ability to customize dashboard layout

#### Acceptance Criteria
- [ ] User can register with email and password
- [ ] User selects experience level (Basic/Advanced) during registration
- [ ] Interface adapts based on user's selected level
- [ ] User can change experience level in profile settings
- [ ] Password reset functionality works
- [ ] Profile settings persist across sessions

### 2. Surfspot Registration (Adaptive Interface) ✅
**Priority**: Critical
**Complexity**: Medium (3-4 days)

#### Functional Requirements
- **Interactive map interface** using Leaflet.js
- **GPS location detection** for current position
- **Manual pin placement** for custom locations
- **Adaptive form fields** based on user level

#### User Experience by Persona
**Basic Surfer**:
- Simple map with easy pin placement
- Basic form: Name, Description (optional)
- Auto-filled location details
- Large, touch-friendly interface elements

**Advanced Surfer**:
- Same map functionality plus:
- Additional fields: Break type, Direction, Best tide, Best swell size
- Detailed spot characteristics
- Ability to add custom tags/categories

#### Acceptance Criteria
- [ ] Map loads with GPS location (with permission)
- [ ] Pin placement works on mobile and desktop
- [ ] Form fields adapt to user's experience level
- [ ] Advanced users can add detailed spot information
- [ ] Basic users see simplified form
- [ ] Duplicate detection works for both user types

### 3. Surfspot Selection (Persona-Adaptive) ✅
**Priority**: Critical
**Complexity**: Medium (2-3 days)

#### Functional Requirements
- **Spot list view** with filtering
- **Map view** with condition indicators
- **Different detail levels** based on user profile

#### User Experience by Persona
**Basic Surfer**:
- Simple list with spot names and basic conditions
- Traffic light system (🟢 Good, 🟡 Okay, 🔴 Poor)
- Distance from current location
- Simple "Surf Here" recommendations

**Advanced Surfer**:
- Detailed list with full weather metrics
- Numerical data (wave height, period, wind speed/direction)
- Historical condition averages
- Customizable sorting and filtering options

#### Acceptance Criteria
- [ ] Spot list adapts to user's experience level
- [ ] Basic users see simplified condition indicators
- [ ] Advanced users see detailed weather metrics
- [ ] Both interfaces are mobile-responsive
- [ ] Filtering works for both user types
- [ ] Favorite spots system works for both levels

### 4. Home Dashboard - Daily Top 5 Spots (COMPLETED ✅)
**Priority**: Critical
**Complexity**: Medium-High (4-5 days)

#### Functional Requirements
- **Spot Recommendation Algorithm**: Daily ranking based on surf conditions + user preferences
- **Condition Display**: Essential surf data with persona-adaptive detail levels  
- **Quick Navigation**: Direct access to spot details and session tracking
- **Region Field Enhancement**: Display regional organization in MySurfSpots and DetailView
- **7-Day Forecast Enhancement**: 4 forecast fractions per day (6-hour intervals) with clickable day navigation

#### User Experience by Persona
**Basic Surfer - Home Dashboard**:
```
🏆 TODAY'S TOP SURF SPOTS
┌─────────────────────────────────────────────────────┐
│ 1. 🟢 Biscarrosse      Wind: 20km/h SW  Swell: 1.2m W │
│ 2. 🟡 Seignosse        Wind: 24km/h NW  Swell: 0.9m NW│
│ 3. 🟢 Saint-Jean-de-Luz Wind: 16km/h S   Swell: 1.5m W │
│ 4. 🔴 Valdoviño        Wind: 40km/h N   Swell: 0.6m N │
│ 5. 🟡 Castrillón       Wind: 29km/h NE  Swell: 0.9m NE│
└─────────────────────────────────────────────────────┘
[View All My Spots] [Check My Sessions]
```

**Advanced Surfer - Home Dashboard**:
```
🏆 TODAY'S TOP SURF SPOTS (Detailed Analysis)
┌─────────────────────────────────────────────────────┐
│ 1. Biscarrosse (Score: 8.5/10)                     │
│    Primary: 1.2m @ 12s from 270° (W)              │
│    Secondary: 0.6m @ 8s from 225° (SW)            │
│    Wind: 20km/h SW  Tide: Mid rising               │
│    [View Details] [Start Session]                   │
└─────────────────────────────────────────────────────┘
```

#### StormGlass API Integration
- **Surf Condition Data**: Wind speed/direction, swell height/period/direction, tide levels
- **Metric Units**: Default to metric (m, km/h, °C) with Imperial option
- **Direction Precision**: 
  - Basic: Compass directions (SW, W, NW)
  - Advanced: Precise angles + compass (270° (W), 225° (SW))
- **Real-time Updates**: Live condition data for accurate recommendations

#### Technical Implementation
```javascript
// Example of adaptive data display
if (user.experience_level === 'basic') {
    displaySimpleforecast(weatherData);
} else {
    displayDetailedForecast(weatherData);
}
```

#### Acceptance Criteria
- [ ] Basic users see simplified forecast with condition ratings
- [ ] Advanced users see comprehensive weather data
- [ ] Charts adapt to user's experience level
- [ ] Both interfaces work on mobile devices
- [ ] Refresh functionality works for both modes
- [ ] API errors handled gracefully for both user types

### 5. Session Tracking (Skill-Appropriate) ✅
**Priority**: High
**Complexity**: Medium-High (4-5 days)

#### Functional Requirements
- **Manual session entry** for all users
- **CSV upload** for advanced users (individual waves processing REMOVED)
- **Different tracking levels** based on user profile
- **Enhanced UX**: Surfspot as main information (clickable), activity title as secondary

#### User Experience by Persona
**Basic Surfer**:
- Simple session form: Date, Time, Spot, Duration, Rating (1-5 stars)
- Optional notes field
- Quick "Rate your session" interface
- Basic session history list

**Advanced Surfer**:
- Detailed session form with additional metrics
- CSV upload for smartwatch data (Garmin, Apple Watch)
- Advanced metrics: Wave count, Max/avg speed, Distance, Calories
- Detailed session analysis with charts
- Session comparison tools

#### Session Models
```python
class SurfSession(models.Model):
    # Common fields for all users
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    surf_spot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    session_date = models.DateTimeField()
    duration = models.DurationField()
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    notes = models.TextField(blank=True)

    # Advanced fields (optional, for advanced users)
    wave_count = models.IntegerField(null=True, blank=True)
    max_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    avg_speed = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    distance = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    calories = models.IntegerField(null=True, blank=True)
```

#### Acceptance Criteria
- [ ] Basic users can track sessions with simple form
- [ ] Advanced users can upload CSV files from smartwatch
- [ ] Session history adapts to user's experience level
- [ ] Both user types can rate and comment on sessions
- [ ] Data export works for both user levels
- [ ] Session comparison available for advanced users

### 6. History Display (Adaptive Complexity) ✅
**Priority**: High
**Complexity**: Medium-High (4-5 days)

#### Functional Requirements
- **Session history** with different detail levels
- **Historical weather correlation**
- **Progress tracking** appropriate to user level

#### User Experience by Persona
**Basic Surfer**:
- Simple session history list
- Basic stats: Total sessions, Favorite spots, Average rating
- Simple progress charts (sessions per month)
- "Your surfing year" summary

**Advanced Surfer**:
- Detailed session analytics with comprehensive metrics
- Weather correlation analysis
- Performance trends and improvement tracking
- Customizable date ranges and filtering
- Export functionality for detailed analysis

#### Acceptance Criteria
- [ ] History display adapts to user's experience level
- [ ] Basic users see simplified progress tracking
- [ ] Advanced users get detailed analytics
- [ ] Both interfaces show session trends
- [ ] Calendar view works for both user types
- [ ] Data export available (different formats for different users)

## Technical Architecture

### Adaptive UI System
```python
# Context processor for template adaptation
def user_experience_context(request):
    if request.user.is_authenticated:
        return {
            'is_basic_user': request.user.experience_level == 'basic',
            'is_advanced_user': request.user.experience_level == 'advanced',
        }
    return {'is_basic_user': True}
```

### Template Structure
```
templates/
├── base.html
├── users/
│   ├── basic/          # Basic user templates
│   └── advanced/       # Advanced user templates
├── surf/
│   ├── basic/
│   │   ├── spot_list.html
│   │   ├── forecast.html
│   │   └── session_form.html
│   └── advanced/
│       ├── spot_list.html
│       ├── forecast.html
│       └── session_form.html
```

### Data Models

#### Extended User Model
```python
class CustomUser(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=30)
    last_name = models.CharField(max_length=30)

    EXPERIENCE_CHOICES = [
        ('basic', 'Basic Surfer'),
        ('advanced', 'Advanced Surfer'),
    ]
    experience_level = models.CharField(
        max_length=20,
        choices=EXPERIENCE_CHOICES,
        default='basic'
    )

    # UI preferences
    preferred_units = models.CharField(
        max_length=10,
        choices=[('metric', 'Metric'), ('imperial', 'Imperial')],
        default='metric'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']
```

#### Enhanced SurfSpot Model
```python
class SurfSpot(models.Model):
    # Basic fields (all users)
    name = models.CharField(max_length=200)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    description = models.TextField(blank=True)
    country = models.CharField(max_length=100)
    region = models.CharField(max_length=100, blank=True)  # NEW: Regional organization

    # Advanced fields (advanced users only)
    break_type = models.CharField(
        max_length=20,
        choices=[
            ('beach', 'Beach Break'),
            ('point', 'Point Break'),
            ('reef', 'Reef Break'),
        ],
        blank=True
    )
    # Tide/Sea Level preferences
    # For basic users - simple tide categories
    best_tide = models.CharField(
        max_length=20,
        choices=[
            ('low', 'Low Tide'),
            ('mid', 'Mid Tide'),
            ('high', 'High Tide'),
            ('all', 'All Tides')
        ],
        blank=True
    )

    # For advanced users - precise sea level ranges (meters)
    best_sea_level_min = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    best_sea_level_max = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    best_sea_level_any = models.BooleanField(default=False)  # True = works at all sea levels
    best_swell_direction = models.CharField(max_length=10, blank=True)
    best_swell_size = models.CharField(max_length=20, blank=True)

    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
```

## User Interface Guidelines

### Basic User Interface
- **Color Scheme**: Traffic light system (Green/Yellow/Red)
- **Typography**: Large, clear fonts
- **Navigation**: Simple, minimal menu
- **Charts**: Basic line/bar charts with clear legends
- **Forms**: Minimal fields, large buttons

### Advanced User Interface
- **Color Scheme**: Professional blue/gray palette
- **Typography**: Smaller, information-dense fonts
- **Navigation**: Detailed menu with categories
- **Charts**: Multi-series charts with detailed data
- **Forms**: Comprehensive fields with validation

## Performance Requirements

### Response Time (Both User Types)
- **Page Load**: < 2 seconds
- **Forecast Data**: < 1 second
- **Session Tracking**: < 1 second
- **Chart Generation**: < 1 second

### Data Volume
- **Basic Users**: Optimize for fast, simple queries
- **Advanced Users**: Handle complex analytical queries
- **CSV Upload**: Process files up to 10MB

## Success Metrics by Persona

### Basic Surfer Success Metrics
- **Ease of Use**: 90% complete registration without help
- **Forecast Usage**: 80% check forecasts weekly
- **Session Tracking**: 60% track sessions regularly
- **Return Rate**: 70% return within 7 days

### Advanced Surfer Success Metrics
- **Feature Adoption**: 80% use CSV upload within 30 days
- **Data Analysis**: 70% use historical analysis features
- **Advanced Features**: 60% customize dashboard
- **Engagement**: 90% use platform for session planning

## Future Enhancements by Persona

### Basic Surfer Enhancements
- **AI Recommendations**: "Best time to surf" suggestions
- **Social Features**: Share sessions with friends
- **Gamification**: Badges and achievements
- **Mobile App**: Simple, focused mobile experience

### Advanced Surfer Enhancements
- **ML Analytics**: Performance prediction models
- **API Integration**: Connect with fitness trackers
- **Custom Dashboards**: Fully customizable interface
- **Data Export**: Integration with analysis tools

## Conclusion

This MVP serves both basic and advanced surfers by providing adaptive interfaces that match their skill level and needs. The system grows with the user - basic surfers can upgrade to advanced features as their interest and expertise develop.

**Key Success Factors:**
1. **Adaptive Design**: Interface matches user expertise level
2. **Progressive Disclosure**: Advanced features available but not overwhelming
3. **Scalable Architecture**: Easy to add persona-specific features
4. **User Choice**: Users can switch between modes
5. **Performance**: Fast for basic users, comprehensive for advanced users

**Timeline**: 8-10 weeks for complete MVP with both persona adaptations.
