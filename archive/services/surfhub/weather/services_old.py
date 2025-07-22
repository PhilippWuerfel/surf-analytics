"""
Weather service for surf condition data integration.
Open-Meteo Marine API implementation for MVP.
"""
import random
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from django.utils import timezone


class OpenMeteoMarineService:
    """Open-Meteo Marine API service for surf condition data"""
    
    BASE_URL = "https://marine-api.open-meteo.com/v1/marine"
    
    def __init__(self):
        self.session = requests.Session()
        # Fallback to mock data if API is unavailable
        self.fallback_service = MockStormGlassService()
    
    def get_marine_forecast(self, latitude: float, longitude: float, params: Optional[List[str]] = None) -> Optional[Dict]:
        """Get marine forecast for a specific location"""
        
        # Default parameters if none specified
        if params is None:
            params = [
                "wave_height",
                "wave_direction", 
                "wave_period",
                "wind_wave_height",
                "wind_wave_direction",
                "wind_wave_period",
                "swell_wave_height",
                "swell_wave_direction",
                "swell_wave_period"
            ]
        
        # Build query parameters
        query_params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(params),
            "timezone": "auto"
        }
        
        try:
            response = self.session.get(self.BASE_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching Open-Meteo data: {e}")
            return None
    
    def get_current_conditions(self, spot_name: str, latitude: float = None, longitude: float = None) -> Dict:
        """Get current surf conditions for a spot"""
        
        # Use coordinates if provided, otherwise fall back to mock data
        if latitude is not None and longitude is not None:
            forecast_data = self.get_marine_forecast(latitude, longitude)
            
            if forecast_data and 'hourly' in forecast_data:
                hourly = forecast_data['hourly']
                
                # Get current conditions (first hourly entry)
                conditions = {
                    'wind_speed': 0.0,  # Open-Meteo Marine API doesn't provide wind speed
                    'wind_direction': 0,  # Open-Meteo Marine API doesn't provide wind direction
                    'wave_height': hourly['wave_height'][0] if hourly['wave_height'][0] else 0.0,
                    'wave_period': hourly['wave_period'][0] if hourly['wave_period'][0] else 0.0,
                    'wave_direction': hourly['wave_direction'][0] if hourly['wave_direction'][0] else 0.0,
                    'secondary_wave_height': hourly['swell_wave_height'][0] if hourly['swell_wave_height'][0] else 0.0,
                    'secondary_wave_period': hourly['swell_wave_period'][0] if hourly['swell_wave_period'][0] else 0.0,
                    'secondary_wave_direction': hourly['swell_wave_direction'][0] if hourly['swell_wave_direction'][0] else 0.0,
                    'sea_level': 0.0,  # Open-Meteo Marine API doesn't provide sea level
                    'water_temperature': 18.0,  # Default fallback
                    'air_temperature': 22.0,  # Default fallback
                    'timestamp': timezone.now(),
                }
                
                return conditions
        
        # Fall back to mock data
        return self.fallback_service.get_current_conditions(spot_name)
    
    def get_forecast(self, spot_name: str, latitude: float = None, longitude: float = None, days: int = 7) -> List[Dict]:
        """Get forecast data for a spot"""
        
        # Use coordinates if provided, otherwise fall back to mock data
        if latitude is not None and longitude is not None:
            forecast_data = self.get_marine_forecast(latitude, longitude)
            
            if forecast_data and 'hourly' in forecast_data:
                hourly = forecast_data['hourly']
                forecast = []
                
                # Group hourly data by days (24 hours per day)
                for day in range(min(days, len(hourly['time']) // 24)):
                    # Get average conditions for each day
                    start_hour = day * 24
                    end_hour = min(start_hour + 24, len(hourly['time']))
                    
                    # Calculate daily averages
                    wave_heights = [h for h in hourly['wave_height'][start_hour:end_hour] if h is not None]
                    wave_periods = [p for p in hourly['wave_period'][start_hour:end_hour] if p is not None]
                    wave_directions = [d for d in hourly['wave_direction'][start_hour:end_hour] if d is not None]
                    swell_heights = [h for h in hourly['swell_wave_height'][start_hour:end_hour] if h is not None]
                    swell_periods = [p for p in hourly['swell_wave_period'][start_hour:end_hour] if p is not None]
                    swell_directions = [d for d in hourly['swell_wave_direction'][start_hour:end_hour] if d is not None]
                    
                    conditions = {
                        'date': timezone.now() + timedelta(days=day),
                        'wind_speed': 0.0,  # Open-Meteo Marine API doesn't provide wind speed
                        'wind_direction': 0,  # Open-Meteo Marine API doesn't provide wind direction
                        'wave_height': sum(wave_heights) / len(wave_heights) if wave_heights else 0.0,
                        'wave_period': sum(wave_periods) / len(wave_periods) if wave_periods else 0.0,
                        'wave_direction': sum(wave_directions) / len(wave_directions) if wave_directions else 0.0,
                        'secondary_wave_height': sum(swell_heights) / len(swell_heights) if swell_heights else 0.0,
                        'secondary_wave_period': sum(swell_periods) / len(swell_periods) if swell_periods else 0.0,
                        'secondary_wave_direction': sum(swell_directions) / len(swell_directions) if swell_directions else 0.0,
                        'sea_level': 0.0,  # Open-Meteo Marine API doesn't provide sea level
                        'water_temperature': 18.0,  # Default fallback
                        'air_temperature': 22.0,  # Default fallback
                    }
                    
                    forecast.append(conditions)
                
                return forecast
        
        # Fall back to mock data
        return self.fallback_service.get_forecast(spot_name, days)
    
    def calculate_spot_score(self, conditions: Dict) -> float:
        """Calculate a surf spot score based on conditions (0-10)"""
        return self.fallback_service.calculate_spot_score(conditions)


class MockStormGlassService:
    """Mock implementation of StormGlass API for surf condition data"""
    
    def __init__(self):
        self.base_conditions = {
            'Biscarrosse': {
                'wind_speed': 20.0,
                'wind_direction': 225,  # SW
                'wave_height': 1.2,
                'wave_period': 12.0,
                'wave_direction': 270,  # W
                'secondary_wave_height': 0.6,
                'secondary_wave_period': 8.0,
                'secondary_wave_direction': 225,  # SW
                'sea_level': 1.2,
                'water_temperature': 18.0,
                'air_temperature': 22.0,
            },
            'Seignosse': {
                'wind_speed': 24.0,
                'wind_direction': 315,  # NW
                'wave_height': 0.9,
                'wave_period': 10.0,
                'wave_direction': 315,  # NW
                'secondary_wave_height': 0.4,
                'secondary_wave_period': 6.0,
                'secondary_wave_direction': 270,  # W
                'sea_level': 0.8,
                'water_temperature': 17.5,
                'air_temperature': 21.0,
            },
            'Saint-Jean-de-Luz': {
                'wind_speed': 16.0,
                'wind_direction': 180,  # S
                'wave_height': 1.5,
                'wave_period': 14.0,
                'wave_direction': 270,  # W
                'secondary_wave_height': 0.8,
                'secondary_wave_period': 9.0,
                'secondary_wave_direction': 225,  # SW
                'sea_level': 1.5,
                'water_temperature': 19.0,
                'air_temperature': 24.0,
            },
            'Valdoviño': {
                'wind_speed': 40.0,
                'wind_direction': 0,  # N
                'wave_height': 0.6,
                'wave_period': 6.0,
                'wave_direction': 0,  # N
                'secondary_wave_height': 0.3,
                'secondary_wave_period': 4.0,
                'secondary_wave_direction': 45,  # NE
                'sea_level': 0.5,
                'water_temperature': 16.0,
                'air_temperature': 18.0,
            },
            'Castrillón': {
                'wind_speed': 29.0,
                'wind_direction': 45,  # NE
                'wave_height': 0.9,
                'wave_period': 8.0,
                'wave_direction': 45,  # NE
                'secondary_wave_height': 0.5,
                'secondary_wave_period': 6.0,
                'secondary_wave_direction': 90,  # E
                'sea_level': 0.7,
                'water_temperature': 16.5,
                'air_temperature': 19.0,
            },
        }
    
    def get_current_conditions(self, spot_name: str) -> Dict:
        """Get current surf conditions for a spot"""
        base = self.base_conditions.get(spot_name, self.base_conditions['Biscarrosse'])
        
        # Add some realistic variation
        variation = random.uniform(0.8, 1.2)
        
        conditions = {
            'wind_speed': max(0, base['wind_speed'] * variation),
            'wind_direction': base['wind_direction'] + random.randint(-15, 15),
            'wave_height': max(0.1, base['wave_height'] * variation),
            'wave_period': max(3, base['wave_period'] * variation),
            'wave_direction': base['wave_direction'] + random.randint(-10, 10),
            'secondary_wave_height': max(0.05, base['secondary_wave_height'] * variation),
            'secondary_wave_period': max(2, base['secondary_wave_period'] * variation),
            'secondary_wave_direction': base['secondary_wave_direction'] + random.randint(-10, 10),
            'sea_level': base['sea_level'] * variation,
            'water_temperature': base['water_temperature'] + random.uniform(-2, 2),
            'air_temperature': base['air_temperature'] + random.uniform(-3, 3),
            'timestamp': timezone.now(),
        }
        
        # Normalize directions to 0-360 range
        conditions['wind_direction'] = conditions['wind_direction'] % 360
        conditions['wave_direction'] = conditions['wave_direction'] % 360
        conditions['secondary_wave_direction'] = conditions['secondary_wave_direction'] % 360
        
        return conditions
    
    def get_forecast(self, spot_name: str, days: int = 7) -> List[Dict]:
        """Get forecast data for a spot"""
        forecast = []
        base = self.base_conditions.get(spot_name, self.base_conditions['Biscarrosse'])
        
        for day in range(days):
            date = timezone.now() + timedelta(days=day)
            
            # Create realistic day-to-day variation
            day_variation = random.uniform(0.7, 1.3)
            
            conditions = {
                'date': date,
                'wind_speed': max(0, base['wind_speed'] * day_variation),
                'wind_direction': (base['wind_direction'] + random.randint(-30, 30)) % 360,
                'wave_height': max(0.1, base['wave_height'] * day_variation),
                'wave_period': max(3, base['wave_period'] * day_variation),
                'wave_direction': (base['wave_direction'] + random.randint(-20, 20)) % 360,
                'secondary_wave_height': max(0.05, base['secondary_wave_height'] * day_variation),
                'secondary_wave_period': max(2, base['secondary_wave_period'] * day_variation),
                'secondary_wave_direction': (base['secondary_wave_direction'] + random.randint(-20, 20)) % 360,
                'sea_level': base['sea_level'] * day_variation,
                'water_temperature': base['water_temperature'] + random.uniform(-3, 3),
                'air_temperature': base['air_temperature'] + random.uniform(-5, 5),
            }
            
            forecast.append(conditions)
        
        return forecast
    
    def calculate_spot_score(self, conditions: Dict) -> float:
        """Calculate a surf spot score based on conditions (0-10)"""
        score = 5.0  # Base score
        
        # Wind score (lower is better for most spots)
        wind_score = max(0, 5 - (conditions['wind_speed'] / 10))
        
        # Wave height score (1-2m is ideal)
        wave_height = conditions['wave_height']
        if 1.0 <= wave_height <= 2.0:
            height_score = 5.0
        elif 0.5 <= wave_height <= 3.0:
            height_score = 3.0
        else:
            height_score = 1.0
        
        # Wave period score (longer periods are better)
        period_score = min(5.0, conditions['wave_period'] / 2.5)
        
        # Combine scores
        final_score = (wind_score * 0.3 + height_score * 0.4 + period_score * 0.3)
        
        # Add some randomness for realism
        final_score *= random.uniform(0.8, 1.2)
        
        return min(10.0, max(0.0, final_score))


def get_direction_display(direction_degrees: float, is_advanced: bool = False) -> str:
    """Convert direction degrees to display string"""
    # Direction mapping
    directions = [
        (0, 'N'), (45, 'NE'), (90, 'E'), (135, 'SE'),
        (180, 'S'), (225, 'SW'), (270, 'W'), (315, 'NW')
    ]
    
    # Find closest direction
    normalized_dir = direction_degrees % 360
    closest_dir = min(directions, key=lambda x: abs(x[0] - normalized_dir))
    
    if is_advanced:
        return f"{int(normalized_dir)}° ({closest_dir[1]})"
    else:
        return closest_dir[1]


def format_condition_for_display(conditions: Dict, is_advanced: bool = False, units: str = 'metric') -> Dict:
    """Format condition data for display based on user preferences"""
    formatted = {}
    
    # Wind
    if units == 'metric':
        wind_speed = f"{conditions['wind_speed']:.0f}km/h"
        wave_height = f"{conditions['wave_height']:.1f}m"
        wave_height_secondary = f"{conditions['secondary_wave_height']:.1f}m"
        temperature = f"{conditions['air_temperature']:.0f}°C"
    else:  # imperial
        wind_speed = f"{conditions['wind_speed'] * 0.621371:.0f}mph"
        wave_height = f"{conditions['wave_height'] * 3.28084:.1f}ft"
        wave_height_secondary = f"{conditions['secondary_wave_height'] * 3.28084:.1f}ft"
        temperature = f"{conditions['air_temperature'] * 9/5 + 32:.0f}°F"
    
    formatted['wind'] = f"{wind_speed} {get_direction_display(conditions['wind_direction'], is_advanced)}"
    formatted['wave_height'] = f"{wave_height} {get_direction_display(conditions['wave_direction'], is_advanced)}"
    formatted['secondary_wave'] = f"{wave_height_secondary} {get_direction_display(conditions['secondary_wave_direction'], is_advanced)}"
    formatted['temperature'] = temperature
    
    # Advanced display includes period information
    if is_advanced:
        formatted['wave_period'] = f"{conditions['wave_period']:.0f}s"
        formatted['secondary_wave_period'] = f"{conditions['secondary_wave_period']:.0f}s"
        formatted['sea_level'] = f"{conditions['sea_level']:.1f}m"
        formatted['water_temperature'] = f"{conditions['water_temperature']:.0f}°C" if units == 'metric' else f"{conditions['water_temperature'] * 9/5 + 32:.0f}°F"
    
    return formatted


def get_condition_indicator(score: float) -> str:
    """Get traffic light indicator for conditions"""
    if score >= 7:
        return "🟢"  # Good
    elif score >= 4:
        return "🟡"  # Okay
    else:
        return "🔴"  # Poor


class ForecastUpdateService:
    """Service for updating forecast data for all registered surf spots"""
    
    def __init__(self):
        self.weather_service = OpenMeteoMarineService()
    
    def update_all_spot_forecasts(self) -> Dict[str, int]:
        """Update forecast data for all surf spots with coordinates"""
        from surf.models import SurfSpot
        from .models import WeatherData
        
        results = {
            'updated_spots': 0,
            'failed_spots': 0,
            'total_records': 0
        }
        
        # Get all spots with coordinates
        spots = SurfSpot.objects.exclude(latitude__isnull=True, longitude__isnull=True)
        
        for spot in spots:
            try:
                # Get forecast data from Open-Meteo Marine API
                forecast_data = self.weather_service.get_marine_forecast(
                    latitude=float(spot.latitude),
                    longitude=float(spot.longitude)
                )
                
                if forecast_data:
                    # Store forecast data in database
                    weather_instances = WeatherData.create_from_open_meteo(spot, forecast_data)
                    results['total_records'] += len(weather_instances)
                    results['updated_spots'] += 1
                    
                    print(f"Updated forecast for {spot.name}: {len(weather_instances)} records")
                else:
                    results['failed_spots'] += 1
                    print(f"Failed to get forecast for {spot.name}")
                    
            except Exception as e:
                results['failed_spots'] += 1
                print(f"Error updating forecast for {spot.name}: {e}")
        
        return results
    
    def update_single_spot_forecast(self, spot_id: int) -> bool:
        """Update forecast data for a single surf spot"""
        from surf.models import SurfSpot
        from .models import WeatherData
        
        try:
            spot = SurfSpot.objects.get(id=spot_id)
            
            if not spot.latitude or not spot.longitude:
                print(f"Spot {spot.name} has no coordinates")
                return False
            
            # Get forecast data from Open-Meteo Marine API
            forecast_data = self.weather_service.get_marine_forecast(
                latitude=float(spot.latitude),
                longitude=float(spot.longitude)
            )
            
            if forecast_data:
                # Store forecast data in database
                weather_instances = WeatherData.create_from_open_meteo(spot, forecast_data)
                print(f"Updated forecast for {spot.name}: {len(weather_instances)} records")
                return True
            else:
                print(f"Failed to get forecast for {spot.name}")
                return False
                
        except SurfSpot.DoesNotExist:
            print(f"Surf spot with id {spot_id} not found")
            return False
        except Exception as e:
            print(f"Error updating forecast for spot {spot_id}: {e}")
            return False
    
    def get_stored_forecast(self, spot_id: int, days: int = 7) -> List[Dict]:
        """Get stored forecast data for a spot"""
        from surf.models import SurfSpot
        from .models import WeatherData
        from django.utils import timezone
        from datetime import timedelta
        
        try:
            spot = SurfSpot.objects.get(id=spot_id)
            
            # Get forecast data from the last 24 hours
            start_time = timezone.now() - timedelta(hours=24)
            end_time = timezone.now() + timedelta(days=days)
            
            weather_data = WeatherData.objects.filter(
                surfspot=spot,
                datetime__gte=start_time,
                datetime__lte=end_time
            ).order_by('datetime')
            
            forecast = []
            for data in weather_data:
                conditions = {
                    'datetime': data.datetime,
                    'wave_height': data.wave_height,
                    'wave_direction': data.wave_direction,
                    'wave_period': data.wave_period,
                    'wind_wave_height': data.wind_wave_height,
                    'wind_wave_direction': data.wind_wave_direction,
                    'wind_wave_period': data.wind_wave_period,
                    'swell_height': data.swell_height,
                    'swell_direction': data.swell_direction,
                    'swell_period': data.swell_period,
                    'source': data.source.name,
                }
                forecast.append(conditions)
            
            return forecast
            
        except SurfSpot.DoesNotExist:
            print(f"Surf spot with id {spot_id} not found")
            return []
        except Exception as e:
            print(f"Error getting stored forecast for spot {spot_id}: {e}")
            return []


# Initialize service instances
weather_service = OpenMeteoMarineService()
forecast_service = ForecastUpdateService()