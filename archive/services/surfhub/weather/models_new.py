"""
Updated WeatherData model with support for multiple weather services
"""
from django.db import models
from django.utils import timezone
from datetime import datetime
from typing import Dict, List, Optional


class Source(models.Model):
    """Model to track weather data sources"""
    
    name = models.CharField(max_length=50, unique=True)
    display_name = models.CharField(max_length=100, blank=True)
    api_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return self.display_name or self.name


class WeatherData(models.Model):
    """Weather data model supporting multiple APIs"""
    
    # Foreign key relationships
    surfspot = models.ForeignKey(
        "surf.SurfSpot", 
        on_delete=models.CASCADE, 
        related_name="weather_data"
    )
    source = models.ForeignKey(Source, on_delete=models.CASCADE)
    datetime = models.DateTimeField()
    
    # Core wave data (common to all APIs)
    wave_height = models.FloatField(null=True, blank=True, help_text="Significant wave height (m)")
    wave_direction = models.FloatField(null=True, blank=True, help_text="Wave direction (degrees)")
    wave_period = models.FloatField(null=True, blank=True, help_text="Wave period (seconds)")
    
    # Wind wave data
    wind_wave_height = models.FloatField(null=True, blank=True, help_text="Wind wave height (m)")
    wind_wave_direction = models.FloatField(null=True, blank=True, help_text="Wind wave direction (degrees)")
    wind_wave_period = models.FloatField(null=True, blank=True, help_text="Wind wave period (seconds)")
    wind_wave_peak_period = models.FloatField(null=True, blank=True, help_text="Wind wave peak period (seconds)")
    
    # Primary swell data
    swell_wave_height = models.FloatField(null=True, blank=True, help_text="Primary swell height (m)")
    swell_wave_direction = models.FloatField(null=True, blank=True, help_text="Primary swell direction (degrees)")
    swell_wave_period = models.FloatField(null=True, blank=True, help_text="Primary swell period (seconds)")
    swell_wave_peak_period = models.FloatField(null=True, blank=True, help_text="Primary swell peak period (seconds)")
    
    # Secondary swell data (Open-Meteo Marine specific)
    secondary_swell_wave_height = models.FloatField(null=True, blank=True, help_text="Secondary swell height (m)")
    secondary_swell_wave_direction = models.FloatField(null=True, blank=True, help_text="Secondary swell direction (degrees)")
    secondary_swell_wave_period = models.FloatField(null=True, blank=True, help_text="Secondary swell period (seconds)")
    
    # Sea level and environmental data
    sea_level_height_msl = models.FloatField(null=True, blank=True, help_text="Sea level height MSL (m)")
    sea_surface_temperature = models.FloatField(null=True, blank=True, help_text="Sea surface temperature (°C)")
    
    # Wind data (StormGlass specific)
    wind_speed = models.FloatField(null=True, blank=True, help_text="Wind speed (m/s)")
    wind_direction = models.FloatField(null=True, blank=True, help_text="Wind direction (degrees)")
    
    # Additional environmental data (StormGlass specific)
    air_temperature = models.FloatField(null=True, blank=True, help_text="Air temperature (°C)")
    water_temperature = models.FloatField(null=True, blank=True, help_text="Water temperature (°C)")
    
    # Legacy fields for backward compatibility
    sea_level = models.FloatField(null=True, blank=True, help_text="Sea level (legacy)")
    secondary_swell_height = models.FloatField(null=True, blank=True, help_text="Secondary swell height (legacy)")
    secondary_swell_direction = models.FloatField(null=True, blank=True, help_text="Secondary swell direction (legacy)")
    secondary_swell_period = models.FloatField(null=True, blank=True, help_text="Secondary swell period (legacy)")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ["surfspot", "source", "datetime"]
        ordering = ["-datetime"]
        indexes = [
            models.Index(fields=['surfspot', 'datetime']),
            models.Index(fields=['source', 'datetime']),
        ]
    
    def __str__(self):
        return f"{self.surfspot.name} - {self.datetime} ({self.source.name})"
    
    @property
    def has_wave_data(self) -> bool:
        """Check if instance has meaningful wave data"""
        return any([
            self.wave_height,
            self.wind_wave_height,
            self.swell_wave_height,
            self.secondary_swell_wave_height
        ])
    
    @property
    def primary_wave_height(self) -> Optional[float]:
        """Get the primary wave height (prioritizing combined wave height)"""
        return self.wave_height or self.wind_wave_height or self.swell_wave_height
    
    @property
    def primary_wave_period(self) -> Optional[float]:
        """Get the primary wave period"""
        return self.wave_period or self.wind_wave_period or self.swell_wave_period
    
    @property
    def primary_wave_direction(self) -> Optional[float]:
        """Get the primary wave direction"""
        return self.wave_direction or self.wind_wave_direction or self.swell_wave_direction
    
    @classmethod
    def create_from_open_meteo(cls, surfspot, forecast_data: Dict) -> List['WeatherData']:
        """Create WeatherData instances from Open-Meteo Marine API response"""
        # Get or create Open-Meteo source
        source, created = Source.objects.get_or_create(
            name='open-meteo-marine',
            defaults={
                'display_name': 'Open-Meteo Marine',
                'api_url': 'https://marine-api.open-meteo.com/v1/marine',
                'is_active': True
            }
        )
        
        weather_instances = []
        hourly = forecast_data.get('hourly', {})
        
        for i, time_str in enumerate(hourly.get('time', [])):
            # Parse ISO datetime
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            dt_aware = timezone.make_aware(dt.replace(tzinfo=None))
            
            # Create weather data instance with proper field mapping
            weather_data = cls(
                surfspot=surfspot,
                source=source,
                datetime=dt_aware,
                
                # Core wave data
                wave_height=cls._safe_get_value(hourly, 'wave_height', i),
                wave_direction=cls._safe_get_value(hourly, 'wave_direction', i),
                wave_period=cls._safe_get_value(hourly, 'wave_period', i),
                
                # Wind wave data
                wind_wave_height=cls._safe_get_value(hourly, 'wind_wave_height', i),
                wind_wave_direction=cls._safe_get_value(hourly, 'wind_wave_direction', i),
                wind_wave_period=cls._safe_get_value(hourly, 'wind_wave_period', i),
                wind_wave_peak_period=cls._safe_get_value(hourly, 'wind_wave_peak_period', i),
                
                # Primary swell data
                swell_wave_height=cls._safe_get_value(hourly, 'swell_wave_height', i),
                swell_wave_direction=cls._safe_get_value(hourly, 'swell_wave_direction', i),
                swell_wave_period=cls._safe_get_value(hourly, 'swell_wave_period', i),
                swell_wave_peak_period=cls._safe_get_value(hourly, 'swell_wave_peak_period', i),
                
                # Secondary swell data
                secondary_swell_wave_height=cls._safe_get_value(hourly, 'secondary_swell_wave_height', i),
                secondary_swell_wave_direction=cls._safe_get_value(hourly, 'secondary_swell_wave_direction', i),
                secondary_swell_wave_period=cls._safe_get_value(hourly, 'secondary_swell_wave_period', i),
                
                # Environmental data
                sea_level_height_msl=cls._safe_get_value(hourly, 'sea_level_height_msl', i),
                sea_surface_temperature=cls._safe_get_value(hourly, 'sea_surface_temperature', i),
                
                # Set legacy fields for backward compatibility
                sea_level=cls._safe_get_value(hourly, 'sea_level_height_msl', i),
                secondary_swell_height=cls._safe_get_value(hourly, 'secondary_swell_wave_height', i),
                secondary_swell_direction=cls._safe_get_value(hourly, 'secondary_swell_wave_direction', i),
                secondary_swell_period=cls._safe_get_value(hourly, 'secondary_swell_wave_period', i),
                water_temperature=cls._safe_get_value(hourly, 'sea_surface_temperature', i),
            )
            
            weather_instances.append(weather_data)
        
        # Bulk create for performance
        created_instances = cls.objects.bulk_create(weather_instances, ignore_conflicts=True)
        return created_instances
    
    @classmethod
    def create_from_stormglass(cls, surfspot, forecast_data: Dict) -> List['WeatherData']:
        """Create WeatherData instances from StormGlass API response"""
        # Get or create StormGlass source
        source, created = Source.objects.get_or_create(
            name='stormglass',
            defaults={
                'display_name': 'StormGlass',
                'api_url': 'https://api.stormglass.io/v2/weather/point',
                'is_active': True
            }
        )
        
        weather_instances = []
        
        for hour_data in forecast_data.get('hours', []):
            # Parse ISO datetime
            dt = datetime.fromisoformat(hour_data['time'].replace('Z', '+00:00'))
            dt_aware = timezone.make_aware(dt.replace(tzinfo=None))
            
            # Create weather data instance
            weather_data = cls(
                surfspot=surfspot,
                source=source,
                datetime=dt_aware,
                
                # Core wave data
                wave_height=cls._get_stormglass_value(hour_data, 'waveHeight'),
                wave_direction=cls._get_stormglass_value(hour_data, 'waveDirection'),
                wave_period=cls._get_stormglass_value(hour_data, 'wavePeriod'),
                
                # Wind wave data
                wind_wave_height=cls._get_stormglass_value(hour_data, 'windWaveHeight'),
                wind_wave_direction=cls._get_stormglass_value(hour_data, 'windWaveDirection'),
                wind_wave_period=cls._get_stormglass_value(hour_data, 'windWavePeriod'),
                
                # Primary swell data
                swell_wave_height=cls._get_stormglass_value(hour_data, 'swellHeight'),
                swell_wave_direction=cls._get_stormglass_value(hour_data, 'swellDirection'),
                swell_wave_period=cls._get_stormglass_value(hour_data, 'swellPeriod'),
                
                # Secondary swell data
                secondary_swell_wave_height=cls._get_stormglass_value(hour_data, 'secondarySwellHeight'),
                secondary_swell_wave_direction=cls._get_stormglass_value(hour_data, 'secondarySwellDirection'),
                secondary_swell_wave_period=cls._get_stormglass_value(hour_data, 'secondarySwellPeriod'),
                
                # Environmental data
                sea_level_height_msl=cls._get_stormglass_value(hour_data, 'seaLevel'),
                water_temperature=cls._get_stormglass_value(hour_data, 'waterTemperature'),
                air_temperature=cls._get_stormglass_value(hour_data, 'airTemperature'),
                
                # Wind data
                wind_speed=cls._get_stormglass_value(hour_data, 'windSpeed'),
                wind_direction=cls._get_stormglass_value(hour_data, 'windDirection'),
                
                # Set legacy fields
                sea_level=cls._get_stormglass_value(hour_data, 'seaLevel'),
                secondary_swell_height=cls._get_stormglass_value(hour_data, 'secondarySwellHeight'),
                secondary_swell_direction=cls._get_stormglass_value(hour_data, 'secondarySwellDirection'),
                secondary_swell_period=cls._get_stormglass_value(hour_data, 'secondarySwellPeriod'),
                sea_surface_temperature=cls._get_stormglass_value(hour_data, 'waterTemperature'),
            )
            
            weather_instances.append(weather_data)
        
        # Bulk create for performance
        created_instances = cls.objects.bulk_create(weather_instances, ignore_conflicts=True)
        return created_instances
    
    @staticmethod
    def _safe_get_value(data: Dict, key: str, index: int) -> Optional[float]:
        """Safely get a value from nested API data"""
        if key not in data:
            return None
        
        values = data[key]
        if not isinstance(values, list) or index >= len(values):
            return None
        
        value = values[index]
        return float(value) if value is not None else None
    
    @staticmethod
    def _get_stormglass_value(hour_data: Dict, key: str) -> Optional[float]:
        """Get value from StormGlass API data (handles multiple sources)"""
        if key not in hour_data:
            return None
        
        value = hour_data[key]
        if isinstance(value, dict):
            # StormGlass provides multiple sources, take the first available
            for source_key, source_value in value.items():
                if source_value is not None:
                    return float(source_value)
            return None
        
        return float(value) if value is not None else None
    
    def to_dict(self) -> Dict:
        """Convert instance to dictionary for API responses"""
        return {
            'datetime': self.datetime.isoformat(),
            'source': self.source.name,
            
            # Core wave data
            'wave_height': self.wave_height,
            'wave_direction': self.wave_direction,
            'wave_period': self.wave_period,
            
            # Wind wave data
            'wind_wave_height': self.wind_wave_height,
            'wind_wave_direction': self.wind_wave_direction,
            'wind_wave_period': self.wind_wave_period,
            'wind_wave_peak_period': self.wind_wave_peak_period,
            
            # Primary swell data
            'swell_wave_height': self.swell_wave_height,
            'swell_wave_direction': self.swell_wave_direction,
            'swell_wave_period': self.swell_wave_period,
            'swell_wave_peak_period': self.swell_wave_peak_period,
            
            # Secondary swell data
            'secondary_swell_wave_height': self.secondary_swell_wave_height,
            'secondary_swell_wave_direction': self.secondary_swell_wave_direction,
            'secondary_swell_wave_period': self.secondary_swell_wave_period,
            
            # Environmental data
            'sea_level_height_msl': self.sea_level_height_msl,
            'sea_surface_temperature': self.sea_surface_temperature,
            'water_temperature': self.water_temperature,
            'air_temperature': self.air_temperature,
            
            # Wind data
            'wind_speed': self.wind_speed,
            'wind_direction': self.wind_direction,
            
            # Legacy fields
            'sea_level': self.sea_level,
            'secondary_swell_height': self.secondary_swell_height,
            'secondary_swell_direction': self.secondary_swell_direction,
            'secondary_swell_period': self.secondary_swell_period,
        }