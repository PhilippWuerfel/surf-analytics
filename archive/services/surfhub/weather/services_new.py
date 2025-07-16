"""
Refactored weather service with proper base class and API-specific implementations.
"""
import random
import requests
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from django.utils import timezone


class BaseWeatherService(ABC):
    """Base class for all weather services"""
    
    def __init__(self):
        self.session = requests.Session()
    
    @abstractmethod
    def get_raw_forecast(self, latitude: float, longitude: float, **kwargs) -> Optional[Dict]:
        """Get raw forecast data from the API"""
        pass
    
    @abstractmethod
    def normalize_forecast_data(self, raw_data: Dict) -> List[Dict]:
        """Convert raw API data to normalized format"""
        pass
    
    @abstractmethod
    def get_api_field_mapping(self) -> Dict[str, str]:
        """Get mapping from API fields to our standard fields"""
        pass
    
    def get_current_conditions(self, latitude: float, longitude: float) -> Optional[Dict]:
        """Get current conditions (first hour of forecast)"""
        forecast = self.get_forecast(latitude, longitude, hours=1)
        return forecast[0] if forecast else None
    
    def get_forecast(self, latitude: float, longitude: float, hours: int = 168) -> List[Dict]:
        """Get forecast data for specified hours"""
        raw_data = self.get_raw_forecast(latitude, longitude, hours=hours)
        if raw_data:
            return self.normalize_forecast_data(raw_data)
        return []
    
    def calculate_spot_score(self, conditions: Dict) -> float:
        """Calculate surf spot score based on conditions (0-10)"""
        score = 5.0  # Base score
        
        # Wave height score (1-2m is ideal)
        wave_height = conditions.get('wave_height', 0)
        if 1.0 <= wave_height <= 2.0:
            height_score = 5.0
        elif 0.5 <= wave_height <= 3.0:
            height_score = 3.0
        else:
            height_score = max(0, 5 - abs(wave_height - 1.5))
        
        # Wave period score (longer periods are better)
        wave_period = conditions.get('wave_period', 0)
        period_score = min(5.0, wave_period / 2.5)
        
        # Wind speed score (less wind is better for most spots)
        wind_speed = conditions.get('wind_speed', 0)
        wind_score = max(0, 5 - (wind_speed / 10))
        
        # Combine scores
        final_score = (height_score * 0.4 + period_score * 0.3 + wind_score * 0.3)
        
        return min(10.0, max(0.0, final_score))


class OpenMeteoMarineService(BaseWeatherService):
    """Open-Meteo Marine API service implementation"""
    
    BASE_URL = "https://marine-api.open-meteo.com/v1/marine"
    
    def get_api_field_mapping(self) -> Dict[str, str]:
        """Map Open-Meteo Marine API fields to our standard fields"""
        return {
            # Wave data
            'wave_height': 'wave_height',
            'wave_direction': 'wave_direction', 
            'wave_period': 'wave_period',
            'wind_wave_peak_period': 'wind_wave_peak_period',
            
            # Wind wave data
            'wind_wave_height': 'wind_wave_height',
            'wind_wave_direction': 'wind_wave_direction',
            'wind_wave_period': 'wind_wave_period',
            
            # Primary swell data
            'swell_wave_height': 'swell_wave_height',
            'swell_wave_direction': 'swell_wave_direction',
            'swell_wave_period': 'swell_wave_period',
            'swell_wave_peak_period': 'swell_wave_peak_period',
            
            # Secondary swell data
            'secondary_swell_wave_height': 'secondary_swell_wave_height',
            'secondary_swell_wave_direction': 'secondary_swell_wave_direction',
            'secondary_swell_wave_period': 'secondary_swell_wave_period',
            
            # Environmental data
            'sea_level_height_msl': 'sea_level_height_msl',
            'sea_surface_temperature': 'sea_surface_temperature',
        }
    
    def get_default_parameters(self) -> List[str]:
        """Get default parameters for Open-Meteo Marine API"""
        return [
            'wave_height',
            'wave_direction',
            'wave_period',
            'wind_wave_peak_period',
            'wind_wave_height',
            'wind_wave_direction',
            'wind_wave_period',
            'swell_wave_height',
            'swell_wave_direction',
            'swell_wave_period',
            'swell_wave_peak_period',
            'secondary_swell_wave_height',
            'secondary_swell_wave_direction',
            'secondary_swell_wave_period',
            'sea_level_height_msl',
            'sea_surface_temperature',
        ]
    
    def get_raw_forecast(self, latitude: float, longitude: float, **kwargs) -> Optional[Dict]:
        """Get raw forecast data from Open-Meteo Marine API"""
        params = kwargs.get('params', self.get_default_parameters())
        hours = kwargs.get('hours', 168)  # 7 days default
        
        query_params = {
            'latitude': latitude,
            'longitude': longitude,
            'hourly': ','.join(params),
            'timezone': 'auto',
            'forecast_days': min(16, max(1, hours // 24 + 1))  # API limit is 16 days
        }
        
        try:
            response = self.session.get(self.BASE_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching Open-Meteo Marine data: {e}")
            return None
    
    def normalize_forecast_data(self, raw_data: Dict) -> List[Dict]:
        """Convert Open-Meteo Marine API data to normalized format"""
        if 'hourly' not in raw_data:
            return []
        
        hourly = raw_data['hourly']
        time_data = hourly.get('time', [])
        
        normalized_data = []
        for i, time_str in enumerate(time_data):
            # Parse ISO datetime
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            
            # Build normalized conditions dict
            conditions = {
                'datetime': dt,
                'timestamp': timezone.make_aware(dt.replace(tzinfo=None))
            }
            
            # Map API fields to our standard fields
            field_mapping = self.get_api_field_mapping()
            for api_field, standard_field in field_mapping.items():
                if api_field in hourly:
                    value = hourly[api_field][i] if i < len(hourly[api_field]) else None
                    conditions[standard_field] = value
            
            # Add derived fields for backward compatibility
            conditions['wave_direction_deg'] = conditions.get('wave_direction', 0)
            conditions['wind_speed'] = 0.0  # Open-Meteo Marine doesn't provide wind speed
            conditions['wind_direction'] = 0  # Open-Meteo Marine doesn't provide wind direction
            
            # Use primary swell as secondary wave for compatibility
            conditions['secondary_wave_height'] = conditions.get('swell_wave_height', 0)
            conditions['secondary_wave_period'] = conditions.get('swell_wave_period', 0)
            conditions['secondary_wave_direction'] = conditions.get('swell_wave_direction', 0)
            
            # Temperature mappings
            conditions['water_temperature'] = conditions.get('sea_surface_temperature', 18.0)
            conditions['air_temperature'] = 20.0  # Default, Open-Meteo Marine doesn't provide this
            
            # Sea level mapping
            conditions['sea_level'] = conditions.get('sea_level_height_msl', 0.0)
            
            normalized_data.append(conditions)
        
        return normalized_data


class StormGlassService(BaseWeatherService):
    """StormGlass API service implementation"""
    
    BASE_URL = "https://api.stormglass.io/v2/weather/point"
    
    def __init__(self, api_key: str):
        super().__init__()
        self.api_key = api_key
        self.session.headers.update({
            'Authorization': api_key
        })
    
    def get_api_field_mapping(self) -> Dict[str, str]:
        """Map StormGlass API fields to our standard fields"""
        return {
            # Wave data
            'waveHeight': 'wave_height',
            'waveDirection': 'wave_direction',
            'wavePeriod': 'wave_period',
            
            # Wind wave data
            'windWaveHeight': 'wind_wave_height',
            'windWaveDirection': 'wind_wave_direction',
            'windWavePeriod': 'wind_wave_period',
            
            # Swell data
            'swellHeight': 'swell_height',
            'swellDirection': 'swell_direction',
            'swellPeriod': 'swell_period',
            
            # Secondary swell data
            'secondarySwellHeight': 'secondary_swell_height',
            'secondarySwellDirection': 'secondary_swell_direction',
            'secondarySwellPeriod': 'secondary_swell_period',
            
            # Environmental data
            'seaLevel': 'sea_level',
            'waterTemperature': 'water_temperature',
            'airTemperature': 'air_temperature',
            'windSpeed': 'wind_speed',
            'windDirection': 'wind_direction',
        }
    
    def get_default_parameters(self) -> List[str]:
        """Get default parameters for StormGlass API"""
        return [
            'waveHeight',
            'waveDirection',
            'wavePeriod',
            'windWaveHeight',
            'windWaveDirection',
            'windWavePeriod',
            'swellHeight',
            'swellDirection',
            'swellPeriod',
            'secondarySwellHeight',
            'secondarySwellDirection',
            'secondarySwellPeriod',
            'seaLevel',
            'waterTemperature',
            'airTemperature',
            'windSpeed',
            'windDirection',
        ]
    
    def get_raw_forecast(self, latitude: float, longitude: float, **kwargs) -> Optional[Dict]:
        """Get raw forecast data from StormGlass API"""
        params = kwargs.get('params', self.get_default_parameters())
        hours = kwargs.get('hours', 168)  # 7 days default
        
        end_time = datetime.now() + timedelta(hours=hours)
        
        query_params = {
            'lat': latitude,
            'lng': longitude,
            'params': ','.join(params),
            'end': end_time.isoformat(),
        }
        
        try:
            response = self.session.get(self.BASE_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching StormGlass data: {e}")
            return None
    
    def normalize_forecast_data(self, raw_data: Dict) -> List[Dict]:
        """Convert StormGlass API data to normalized format"""
        if 'hours' not in raw_data:
            return []
        
        normalized_data = []
        field_mapping = self.get_api_field_mapping()
        
        for hour_data in raw_data['hours']:
            dt = datetime.fromisoformat(hour_data['time'].replace('Z', '+00:00'))
            
            conditions = {
                'datetime': dt,
                'timestamp': timezone.make_aware(dt.replace(tzinfo=None))
            }
            
            # Map StormGlass fields to standard fields
            for api_field, standard_field in field_mapping.items():
                if api_field in hour_data:
                    # StormGlass provides multiple sources, take the first available
                    value = hour_data[api_field]
                    if isinstance(value, dict):
                        # Get first available source value
                        for source_key, source_value in value.items():
                            if source_value is not None:
                                conditions[standard_field] = source_value
                                break
                    else:
                        conditions[standard_field] = value
            
            # Add derived fields for backward compatibility
            conditions['wave_direction_deg'] = conditions.get('wave_direction', 0)
            conditions['secondary_wave_height'] = conditions.get('secondary_swell_height', 0)
            conditions['secondary_wave_period'] = conditions.get('secondary_swell_period', 0)
            conditions['secondary_wave_direction'] = conditions.get('secondary_swell_direction', 0)
            
            normalized_data.append(conditions)
        
        return normalized_data


class MockWeatherService(BaseWeatherService):
    """Mock weather service for testing and fallback"""
    
    def __init__(self):
        super().__init__()
        self.base_conditions = {
            'default': {
                'wave_height': 1.2,
                'wave_direction': 270,
                'wave_period': 10.0,
                'wind_wave_height': 0.8,
                'wind_wave_direction': 280,
                'wind_wave_period': 8.0,
                'swell_wave_height': 0.6,
                'swell_wave_direction': 225,
                'swell_wave_period': 12.0,
                'secondary_swell_wave_height': 0.4,
                'secondary_swell_wave_direction': 200,
                'secondary_swell_wave_period': 8.0,
                'sea_level_height_msl': 1.0,
                'sea_surface_temperature': 18.0,
                'wind_speed': 15.0,
                'wind_direction': 225,
                'air_temperature': 22.0,
            }
        }
    
    def get_api_field_mapping(self) -> Dict[str, str]:
        """Mock service uses direct field mapping"""
        return {field: field for field in self.base_conditions['default'].keys()}
    
    def get_raw_forecast(self, latitude: float, longitude: float, **kwargs) -> Optional[Dict]:
        """Generate mock forecast data"""
        hours = kwargs.get('hours', 168)
        
        # Generate hourly data
        hourly_data = {}
        base = self.base_conditions['default']
        
        for field in base.keys():
            hourly_data[field] = []
            for hour in range(hours):
                # Add realistic variation
                variation = random.uniform(0.8, 1.2)
                if field.endswith('_direction'):
                    value = (base[field] + random.randint(-30, 30)) % 360
                else:
                    value = base[field] * variation
                hourly_data[field].append(value)
        
        # Generate time data
        time_data = []
        for hour in range(hours):
            dt = datetime.now() + timedelta(hours=hour)
            time_data.append(dt.isoformat())
        
        return {
            'hourly': {
                'time': time_data,
                **hourly_data
            }
        }
    
    def normalize_forecast_data(self, raw_data: Dict) -> List[Dict]:
        """Normalize mock data"""
        if 'hourly' not in raw_data:
            return []
        
        hourly = raw_data['hourly']
        time_data = hourly.get('time', [])
        
        normalized_data = []
        for i, time_str in enumerate(time_data):
            dt = datetime.fromisoformat(time_str)
            
            conditions = {
                'datetime': dt,
                'timestamp': timezone.make_aware(dt.replace(tzinfo=None))
            }
            
            # Map all fields
            for field in self.base_conditions['default'].keys():
                if field in hourly:
                    conditions[field] = hourly[field][i]
            
            # Add compatibility fields
            conditions['secondary_wave_height'] = conditions.get('swell_wave_height', 0)
            conditions['secondary_wave_period'] = conditions.get('swell_wave_period', 0)
            conditions['secondary_wave_direction'] = conditions.get('swell_wave_direction', 0)
            conditions['water_temperature'] = conditions.get('sea_surface_temperature', 18.0)
            conditions['sea_level'] = conditions.get('sea_level_height_msl', 0.0)
            
            normalized_data.append(conditions)
        
        return normalized_data


class WeatherServiceManager:
    """Manager class to handle multiple weather services with fallback"""
    
    def __init__(self):
        self.services = []
        self.current_service = None
        self._setup_services()
    
    def _setup_services(self):
        """Setup weather services in order of preference"""
        # Primary: Open-Meteo Marine (free, no API key required)
        self.services.append(OpenMeteoMarineService())
        
        # Secondary: StormGlass (requires API key)
        # TODO: Add StormGlass service if API key is available
        
        # Fallback: Mock service
        self.services.append(MockWeatherService())
        
        self.current_service = self.services[0]
    
    def get_current_conditions(self, latitude: float, longitude: float) -> Optional[Dict]:
        """Get current conditions with fallback"""
        for service in self.services:
            try:
                conditions = service.get_current_conditions(latitude, longitude)
                if conditions:
                    return conditions
            except Exception as e:
                print(f"Error with {service.__class__.__name__}: {e}")
                continue
        
        return None
    
    def get_forecast(self, latitude: float, longitude: float, hours: int = 168) -> List[Dict]:
        """Get forecast with fallback"""
        for service in self.services:
            try:
                forecast = service.get_forecast(latitude, longitude, hours=hours)
                if forecast:
                    return forecast
            except Exception as e:
                print(f"Error with {service.__class__.__name__}: {e}")
                continue
        
        return []
    
    def calculate_spot_score(self, conditions: Dict) -> float:
        """Calculate spot score using current service"""
        return self.current_service.calculate_spot_score(conditions)


# Initialize global service manager
weather_service_manager = WeatherServiceManager()