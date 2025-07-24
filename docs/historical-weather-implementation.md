# Historical Weather Data Implementation Plan

## Overview

This document outlines the implementation plan for automatic historical weather data fetching for surf sessions. The system addresses the limitation that OpenMeteo Historical API is not available in the free tier by using StormGlass (10 free historical requests/day) with an intelligent queue-based approach.

## Problem Statement

**Current State**:
- Users upload surf sessions via CSV but don't get weather context for those sessions
- Session detail views can only show weather data if it exists in database from forecast caching
- No systematic way to backfill historical weather data for uploaded sessions
- OpenMeteo Historical API requires paid Professional plan ($50-300/month)

**Goal**: 
Automatically fetch historical weather conditions for all surf sessions using free tier APIs with intelligent batching and queue management.

## Solution Architecture

### Core Components

1. **MissingWeatherData Queue Model** - PostgreSQL-backed queue for missing weather data
2. **Queue Population Tasks** - Identify sessions needing weather data 
3. **Intelligent Batch Fetching** - Optimize API usage with date range requests
4. **Historical Weather Service** - Extend StormGlass service for historical data
5. **User Experience** - Progressive loading with status indicators

## Implementation Plan

### Phase 1: Database Models & Queue System

#### 1.1 Create MissingWeatherData Model

```python
# weather/models.py
class MissingWeatherData(models.Model):
    """Queue table for managing historical weather data fetching."""
    
    surfspot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE, related_name='missing_weather_queue')
    date = models.DateField(help_text="Date needing weather data")
    priority = models.IntegerField(default=0, help_text="Higher = more recent/important")
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.IntegerField(default=0, help_text="Number of fetch attempts")
    last_attempt = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, help_text="Last error if fetch failed")
    
    class Meta:
        unique_together = ['surfspot', 'date']
        indexes = [
            models.Index(fields=['surfspot', '-priority']),  # Most important first
            models.Index(fields=['date']),
            models.Index(fields=['attempts']),  # For retry logic
        ]
        
    def __str__(self):
        return f"{self.surfspot.name} - {self.date} (Priority: {self.priority})"
        
    @property
    def should_retry(self):
        """Check if this item should be retried based on attempts and time."""
        if self.attempts >= 5:  # Max 5 attempts
            return False
        if not self.last_attempt:
            return True
        # Exponential backoff: 1h, 4h, 16h, 64h, 256h
        hours_since_attempt = (timezone.now() - self.last_attempt).seconds / 3600
        backoff_hours = 2 ** (self.attempts * 2)
        return hours_since_attempt >= backoff_hours
```

#### 1.2 Add Historical Support to StormGlass Service

```python
# weather/services.py - Extend StormglassWeatherService

def get_historical_conditions(self, latitude: float, longitude: float, 
                            start_date: date, end_date: date = None) -> list[dict]:
    """Fetch historical weather data for date range.
    
    Args:
        latitude: Spot latitude
        longitude: Spot longitude  
        start_date: Start date for historical data
        end_date: End date (optional, defaults to start_date)
        
    Returns:
        List of hourly weather condition dictionaries
    """
    if end_date is None:
        end_date = start_date
        
    # StormGlass historical endpoint
    url = "https://api.stormglass.io/v2/weather/historical"
    
    params = {
        'lat': latitude,
        'lng': longitude,
        'start': start_date.isoformat(),
        'end': end_date.isoformat(),
        'params': ','.join(self.REQUIRED_PARAMS)
    }
    
    headers = {'Authorization': f'Bearer {self.api_key}'}
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        
        raw_data = response.json()
        return self._normalize_stormglass_historical_data(raw_data)
        
    except requests.exceptions.RequestException as e:
        logger.error(f"StormGlass historical API error: {e}")
        return []

def _optimize_date_ranges(self, missing_dates: list[date]) -> list[tuple[date, date]]:
    """Optimize date list into efficient ranges to minimize API calls."""
    if not missing_dates:
        return []
        
    sorted_dates = sorted(missing_dates)
    ranges = []
    current_start = sorted_dates[0]
    current_end = sorted_dates[0]
    
    for date in sorted_dates[1:]:
        # If date is consecutive, extend current range
        if (date - current_end).days == 1:
            current_end = date
        else:
            # Gap found, save current range and start new one
            ranges.append((current_start, current_end))
            current_start = current_end = date
            
    # Add final range
    ranges.append((current_start, current_end))
    
    return ranges
```

### Phase 2: Queue Population Tasks

#### 2.1 Session Upload Integration

```python
# surf/utils.py - Modify session creation
def create_session_from_activity(user: User, activity_data: dict) -> SurfSession:
    """Create SurfSession and trigger weather data fetching."""
    
    # Create session (existing logic)
    session = SurfSession.objects.create(...)
    
    # Dispatch background task to check for missing weather data
    from weather.tasks import populate_missing_weather_queue
    populate_missing_weather_queue.delay(session.id)
    
    return session
```

#### 2.2 Queue Population Task

```python
# weather/tasks.py
@shared_task
def populate_missing_weather_queue(session_id: int):
    """Add session date to missing weather queue if no data exists."""
    try:
        session = SurfSession.objects.get(id=session_id)
        
        # Check if weather data exists for session date/spot
        existing_data = WeatherData.objects.filter(
            surfspot=session.surfspot,
            datetime__date=session.datetime.date()
        ).exists()
        
        if not existing_data and session.surfspot.latitude and session.surfspot.longitude:
            # Calculate priority (more recent = higher priority)
            days_ago = (timezone.now().date() - session.datetime.date()).days
            priority = max(0, 1000 - days_ago)  # Recent sessions get higher priority
            
            MissingWeatherData.objects.get_or_create(
                surfspot=session.surfspot,
                date=session.datetime.date(),
                defaults={'priority': priority}
            )
            
            logger.info(f"Added missing weather data request for {session.surfspot.name} on {session.datetime.date()}")
            
    except SurfSession.DoesNotExist:
        logger.error(f"Session {session_id} not found")
    except Exception as e:
        logger.error(f"Error populating missing weather queue: {e}")

@shared_task  
def find_sessions_missing_weather():
    """Daily task to find all sessions without weather data and populate queue."""
    sessions_without_data = SurfSession.objects.filter(
        surfspot__latitude__isnull=False,
        surfspot__longitude__isnull=False
    ).exclude(
        surfspot__weather_data__datetime__date=models.F('datetime__date')
    ).distinct()
    
    created_count = 0
    for session in sessions_without_data:
        days_ago = (timezone.now().date() - session.datetime.date()).days
        priority = max(0, 1000 - days_ago)
        
        _, created = MissingWeatherData.objects.get_or_create(
            surfspot=session.surfspot,
            date=session.datetime.date(),
            defaults={'priority': priority}
        )
        
        if created:
            created_count += 1
            
    logger.info(f"Found {created_count} sessions needing weather data")
    return created_count
```

### Phase 3: Intelligent Weather Fetching

#### 3.1 Batch Processing Task

```python
# weather/tasks.py
@shared_task
def fetch_missing_weather_batch():
    """Daily task to fetch missing weather data in optimized batches."""
    from datetime import date, timedelta
    
    # Respect StormGlass free tier limit (10 requests/day)
    MAX_REQUESTS_PER_DAY = 8  # Leave buffer for other API usage
    
    # Get surfspot with most missing data (prioritize completion)
    missing_data = MissingWeatherData.objects.filter(
        attempts__lt=5  # Don't retry failed items too many times
    ).select_related('surfspot')
    
    if not missing_data.exists():
        logger.info("No missing weather data to fetch")
        return
        
    # Group by surfspot and find spot with most missing days
    from collections import defaultdict
    spot_missing_dates = defaultdict(list)
    
    for item in missing_data:
        if item.should_retry:
            spot_missing_dates[item.surfspot].append(item.date)
    
    if not spot_missing_dates:
        logger.info("No retryable missing weather data")
        return
        
    # Sort by number of missing dates (descending)
    spot_with_most_missing = max(spot_missing_dates.items(), key=lambda x: len(x[1]))
    target_spot, missing_dates = spot_with_most_missing
    
    logger.info(f"Processing {len(missing_dates)} missing dates for {target_spot.name}")
    
    # Optimize into date ranges
    weather_service = WeatherServiceManager()
    date_ranges = weather_service._optimize_date_ranges(missing_dates)
    
    # Process ranges within API limit
    requests_made = 0
    processed_dates = []
    
    for start_date, end_date in date_ranges:
        if requests_made >= MAX_REQUESTS_PER_DAY:
            break
            
        try:
            # Fetch historical data for date range
            historical_data = weather_service.get_historical_conditions(
                float(target_spot.latitude),
                float(target_spot.longitude), 
                start_date,
                end_date
            )
            
            if historical_data:
                # Store weather data in database
                weather_records = []
                for hour_data in historical_data:
                    weather_records.append(WeatherData(
                        surfspot=target_spot,
                        datetime=hour_data['datetime'],
                        # Map all weather fields...
                        wave_height=hour_data.get('wave_height', 0),
                        wind_speed=hour_data.get('wind_speed', 0),
                        # ... other fields
                    ))
                
                WeatherData.objects.bulk_create(weather_records, ignore_conflicts=True)
                
                # Mark dates as successfully processed
                current_date = start_date
                while current_date <= end_date:
                    processed_dates.append(current_date)
                    current_date += timedelta(days=1)
                    
                logger.info(f"Successfully fetched weather data for {start_date} to {end_date}")
                
            else:
                # Mark attempt for all dates in range
                current_date = start_date
                while current_date <= end_date:
                    MissingWeatherData.objects.filter(
                        surfspot=target_spot, 
                        date=current_date
                    ).update(
                        attempts=models.F('attempts') + 1,
                        last_attempt=timezone.now(),
                        error_message="No data returned from API"
                    )
                    current_date += timedelta(days=1)
                    
            requests_made += 1
            
        except Exception as e:
            logger.error(f"Error fetching weather data for {start_date}-{end_date}: {e}")
            
            # Mark attempt failed for dates in range
            current_date = start_date
            while current_date <= end_date:
                MissingWeatherData.objects.filter(
                    surfspot=target_spot,
                    date=current_date
                ).update(
                    attempts=models.F('attempts') + 1,
                    last_attempt=timezone.now(),
                    error_message=str(e)
                )
                current_date += timedelta(days=1)
    
    # Remove successfully processed dates from queue
    if processed_dates:
        MissingWeatherData.objects.filter(
            surfspot=target_spot,
            date__in=processed_dates
        ).delete()
        
        logger.info(f"Removed {len(processed_dates)} completed dates from queue")
    
    return {
        'spot': target_spot.name,
        'requests_made': requests_made,
        'dates_processed': len(processed_dates),
        'queue_remaining': MissingWeatherData.objects.filter(surfspot=target_spot).count()
    }
```

### Phase 4: User Experience & Management

#### 4.1 Session Detail Enhancement

```python
# surf/views.py - Update session_detail view
def session_detail(request, session_id):
    """Enhanced session detail with weather data status."""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)
    
    # Check for weather data
    weather_data = WeatherData.objects.filter(
        surfspot=session.surfspot,
        datetime__date=session.datetime.date()
    ).first()
    
    # Check if weather fetch is queued
    is_queued = MissingWeatherData.objects.filter(
        surfspot=session.surfspot,
        date=session.datetime.date()
    ).exists()
    
    context = {
        'session': session,
        'weather_data': weather_data,
        'weather_status': {
            'available': bool(weather_data),
            'queued': is_queued and not weather_data,
            'unavailable': not weather_data and not is_queued
        }
    }
    
    return render(request, 'surf/session_detail.html', context)
```

#### 4.2 Django Admin Interface

```python
# weather/admin.py
@admin.register(MissingWeatherData)
class MissingWeatherDataAdmin(admin.ModelAdmin):
    list_display = ['surfspot', 'date', 'priority', 'attempts', 'last_attempt', 'created_at']
    list_filter = ['attempts', 'created_at', 'surfspot']
    search_fields = ['surfspot__name']
    ordering = ['-priority', 'created_at']
    readonly_fields = ['created_at', 'last_attempt']
    
    actions = ['reset_attempts', 'increase_priority']
    
    def reset_attempts(self, request, queryset):
        """Reset attempt count for selected items."""
        count = queryset.update(attempts=0, last_attempt=None, error_message='')
        self.message_user(request, f"Reset attempts for {count} items")
    reset_attempts.short_description = "Reset attempts for selected items"
    
    def increase_priority(self, request, queryset):
        """Increase priority for selected items.""" 
        count = queryset.update(priority=models.F('priority') + 100)
        self.message_user(request, f"Increased priority for {count} items")
    increase_priority.short_description = "Increase priority (+100)"
```

## Scheduling & Configuration

### Celery Beat Schedule

```python
# surfhub/settings.py
CELERY_BEAT_SCHEDULE = {
    # Existing schedules...
    'find-sessions-missing-weather': {
        'task': 'weather.tasks.find_sessions_missing_weather',
        'schedule': crontab(hour=1, minute=0),  # Daily at 1 AM
    },
    'fetch-missing-weather-batch': {
        'task': 'weather.tasks.fetch_missing_weather_batch', 
        'schedule': crontab(hour=2, minute=0),  # Daily at 2 AM
    },
}
```

### StormGlass Configuration

```python
# .envs/.surfhub
STORMGLASS_API_KEY=your_stormglass_api_key_here
STORMGLASS_DAILY_LIMIT=10  # Free tier limit
```

## Expected Benefits

### Immediate Benefits
- **Automatic Weather Context**: All uploaded sessions gradually get weather data
- **Free Tier Compliance**: Respects StormGlass 10 requests/day limit
- **Intelligent Batching**: Minimizes API usage with date range optimization
- **Reliable Processing**: PostgreSQL-backed queue survives restarts and failures

### Long-term Benefits
- **Enhanced Session Analysis**: Rich historical weather context for all sessions
- **Better Recommendations**: ML models trained on historical weather patterns
- **User Engagement**: Users see detailed conditions for their surf sessions
- **Data Completeness**: Gradual improvement of weather data coverage over time

## Monitoring & Maintenance

### Key Metrics to Track
- Queue size (`MissingWeatherData.objects.count()`)
- Daily processing rate (dates removed from queue per day)
- API usage (requests made vs free tier limit)
- Success rate (successful fetches vs attempts)
- User satisfaction (sessions with weather data vs total sessions)

### Maintenance Tasks
- Monitor queue growth vs processing rate
- Review failed items with high attempt counts
- Adjust priorities based on user activity
- Scale up to paid API tier if needed

## Future Enhancements

### Phase 5: Advanced Features
1. **Real-time Updates**: WebSocket notifications when weather data becomes available
2. **User Preferences**: Allow users to prioritize their own sessions
3. **Spot Intelligence**: Prioritize popular spots over unused ones
4. **API Optimization**: Switch to paid tier for high-demand periods
5. **Data Validation**: Cross-reference multiple weather sources for accuracy

This implementation provides a robust, scalable foundation for automatic historical weather data fetching while respecting free API tier limitations.