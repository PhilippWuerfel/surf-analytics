"""Refactored weather service with proper base class and API-specific implementations."""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta

import requests
from django.utils import timezone


class WeatherServiceError(Exception):
    """Base exception for weather service errors."""

    pass


class RateLimitExceededError(WeatherServiceError):
    """Raised when API rate limit is exceeded."""

    pass


class QuotaExceededError(WeatherServiceError):
    """Raised when API quota/payment limit is exceeded."""

    pass


class APIRequestFailedError(WeatherServiceError):
    """Raised when API request fails (network, authentication, etc.)."""

    pass


class BaseWeatherService(ABC):
    """Base class for all weather services."""

    def __init__(self):
        self.session = requests.Session()

    @abstractmethod
    def get_raw_data(
        self,
        latitude: float,
        longitude: float,
        start_date=None,
        end_date=None,
        hours: int = 168,
        **kwargs,
    ) -> dict | None:
        """Get raw data from the API (unified method for forecast and historical)."""
        pass

    @abstractmethod
    def normalize_forecast_data(self, raw_data: dict) -> list[dict]:
        """Convert raw API data to normalized format."""
        pass

    @abstractmethod
    def get_api_field_mapping(self) -> dict[str, str]:
        """Get mapping from API fields to our standard fields."""
        pass

    def get_current_conditions(self, latitude: float, longitude: float) -> dict | None:
        """Get current conditions (first hour of forecast)."""
        forecast = self.get_forecast(latitude, longitude, hours=1)
        return forecast[0] if forecast else None

    def get_forecast(
        self, latitude: float, longitude: float, hours: int = 168
    ) -> list[dict]:
        """Get forecast data for specified hours."""
        raw_data = self.get_raw_data(latitude, longitude, hours=hours)
        if raw_data:
            return self.normalize_forecast_data(raw_data)
        return []

    def calculate_spot_score(self, conditions: dict) -> float:
        """Calculate surf spot score based on conditions (0-10)."""
        # Wave height score (1-2m is ideal)
        wave_height = conditions.get("wave_height", 0)
        if 1.0 <= wave_height <= 2.0:
            height_score = 5.0
        elif 0.5 <= wave_height <= 3.0:
            height_score = 3.0
        else:
            height_score = max(0, 5 - abs(wave_height - 1.5))

        # Wave period score (longer periods are better)
        wave_period = conditions.get("wave_period", 0)
        period_score = min(5.0, wave_period / 2.5)

        # Wind speed score (less wind is better for most spots)
        wind_speed = conditions.get("wind_speed", 0)
        wind_score = max(0, 5 - (wind_speed / 10))

        # Combine scores
        final_score = height_score * 0.4 + period_score * 0.3 + wind_score * 0.3

        return min(10.0, max(0.0, final_score))


class OpenMeteoWeatherService(BaseWeatherService):
    """Combined Open-Meteo service using both Marine and Weather APIs."""

    MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

    def get_api_field_mapping(self) -> dict[str, str]:
        """Map combined Open-Meteo API fields to our standard fields."""
        return {
            # Marine API fields
            "wave_height": "wave_height",
            "wave_direction": "wave_direction",
            "wave_period": "wave_period",
            "wind_wave_peak_period": "wind_wave_peak_period",
            "wind_wave_height": "wind_wave_height",
            "wind_wave_direction": "wind_wave_direction",
            "wind_wave_period": "wind_wave_period",
            "swell_wave_height": "swell_wave_height",
            "swell_wave_direction": "swell_wave_direction",
            "swell_wave_period": "swell_wave_period",
            "swell_wave_peak_period": "swell_wave_peak_period",
            "secondary_swell_wave_height": "secondary_swell_wave_height",
            "secondary_swell_wave_direction": "secondary_swell_wave_direction",
            "secondary_swell_wave_period": "secondary_swell_wave_period",
            "sea_level_height_msl": "sea_level_height_msl",
            "sea_surface_temperature": "sea_surface_temperature",
            # Weather API fields (mapped to existing database fields)
            "wind_speed_10m": "wind_speed",
            "wind_direction_10m": "wind_direction",
            "wind_gusts_10m": "gust",
            "temperature_2m": "air_temperature",
            "surface_pressure": "pressure",
            "cloud_cover": "cloud_cover",
        }

    def get_marine_parameters(self) -> list[str]:
        """Get parameters for Open-Meteo Marine API."""
        return [
            "wave_height",
            "wave_direction",
            "wave_period",
            "wind_wave_peak_period",
            "wind_wave_height",
            "wind_wave_direction",
            "wind_wave_period",
            "swell_wave_height",
            "swell_wave_direction",
            "swell_wave_period",
            "swell_wave_peak_period",
            "secondary_swell_wave_height",
            "secondary_swell_wave_direction",
            "secondary_swell_wave_period",
            "sea_level_height_msl",
            "sea_surface_temperature",
        ]

    def get_weather_parameters(self) -> list[str]:
        """Get parameters for Open-Meteo Weather API."""
        return [
            "wind_speed_10m",
            "wind_direction_10m",
            "wind_gusts_10m",
            "temperature_2m",
            "surface_pressure",
            "cloud_cover",
        ]

    def _get_marine_data(
        self, latitude: float, longitude: float, **kwargs
    ) -> dict | None:
        """Get raw forecast data from Open-Meteo Marine API."""
        params = kwargs.get("marine_params", self.get_marine_parameters())
        hours = kwargs.get("hours", 168)  # 7 days default

        query_params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(params),
            "timezone": "auto",
            "forecast_days": min(16, max(1, hours // 24 + 1)),  # API limit is 16 days
        }

        try:
            response = self.session.get(self.MARINE_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException:
            return None

    def _get_weather_data(
        self, latitude: float, longitude: float, **kwargs
    ) -> dict | None:
        """Get raw forecast data from Open-Meteo Weather API."""
        params = kwargs.get("weather_params", self.get_weather_parameters())
        hours = kwargs.get("hours", 168)  # 7 days default

        query_params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(params),
            "timezone": "auto",
            "forecast_days": min(16, max(1, hours // 24 + 1)),  # API limit is 16 days
        }

        try:
            response = self.session.get(self.WEATHER_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException:
            return None

    def _align_time_series(
        self, data_values: list, data_times: list[str], target_times: list[str]
    ) -> list:
        """Align time series data to match target timeline."""
        aligned_data = []

        for target_time in target_times:
            # Find matching time in data_times
            try:
                index = data_times.index(target_time)
                aligned_data.append(
                    data_values[index] if index < len(data_values) else None
                )
            except ValueError:
                # If time not found, append None
                aligned_data.append(None)

        return aligned_data

    def _combine_api_data(
        self, marine_data: dict | None, weather_data: dict | None
    ) -> dict | None:
        """Combine marine and weather API responses."""
        if not marine_data and not weather_data:
            return None

        combined = {"hourly": {"time": []}}

        # Use marine API times as reference, or weather API times if marine fails
        if marine_data and "hourly" in marine_data:
            combined["hourly"]["time"] = marine_data["hourly"]["time"]

            # Add marine fields
            for field in self.get_marine_parameters():
                if field in marine_data["hourly"]:
                    combined["hourly"][field] = marine_data["hourly"][field]

        elif weather_data and "hourly" in weather_data:
            combined["hourly"]["time"] = weather_data["hourly"]["time"]

        # Add weather fields (aligned by time)
        if weather_data and "hourly" in weather_data:
            weather_times = weather_data["hourly"].get("time", [])

            # Map weather fields to marine timeline
            for field in self.get_weather_parameters():
                if field in weather_data["hourly"]:
                    if combined["hourly"]["time"] == weather_times:
                        # Times match exactly, use data directly
                        combined["hourly"][field] = weather_data["hourly"][field]
                    else:
                        # Times don't match, align the data
                        combined["hourly"][field] = self._align_time_series(
                            weather_data["hourly"][field],
                            weather_times,
                            combined["hourly"]["time"],
                        )

        return combined

    def get_raw_data(
        self,
        latitude: float,
        longitude: float,
        start_date=None,
        end_date=None,
        hours: int = 168,
        **kwargs,
    ) -> dict | None:
        """Get combined data from both Marine and Weather APIs.

        Note: OpenMeteo only supports forecast data, not historical.
        Historical requests (start_date provided) will return None.
        """
        if start_date is not None:
            # OpenMeteo doesn't support historical data - fail clearly
            raise APIRequestFailedError(
                "OpenMeteo service does not support historical data. "
                "Use StormGlass service for historical weather data."
            )

        # Fetch from both APIs for forecast data
        marine_data = self._get_marine_data(latitude, longitude, hours=hours, **kwargs)
        weather_data = self._get_weather_data(
            latitude, longitude, hours=hours, **kwargs
        )

        # Combine the data
        return self._combine_api_data(marine_data, weather_data)

    def normalize_forecast_data(self, raw_data: dict) -> list[dict]:
        """Convert combined Open-Meteo API data to normalized format."""
        if "hourly" not in raw_data:
            return []

        hourly = raw_data["hourly"]
        time_data = hourly.get("time", [])

        normalized_data = []
        for i, time_str in enumerate(time_data):
            # Parse ISO datetime
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))

            # Build normalized conditions dict
            conditions = {
                "datetime": dt,
                "timestamp": timezone.make_aware(dt.replace(tzinfo=None)),
            }

            # Map API fields to our standard fields
            field_mapping = self.get_api_field_mapping()
            for api_field, standard_field in field_mapping.items():
                if api_field in hourly:
                    value = hourly[api_field][i] if i < len(hourly[api_field]) else None
                    conditions[standard_field] = value

            # Set defaults if data is missing (for resilience)
            if conditions.get("wind_speed") is None:
                conditions["wind_speed"] = 0.0
            if conditions.get("wind_direction") is None:
                conditions["wind_direction"] = 0
            if conditions.get("air_temperature") is None:
                conditions["air_temperature"] = 20.0

            normalized_data.append(conditions)

        return normalized_data


class StormGlassService(BaseWeatherService):
    """StormGlass API service implementation."""

    BASE_URL = "https://api.stormglass.io/v2/weather/point"

    def __init__(self, api_key: str):
        super().__init__()
        if not api_key or not api_key.strip():
            raise ValueError("StormGlass API key cannot be empty")
        self.api_key = api_key
        self.session.headers.update({"Authorization": api_key})

    def get_api_field_mapping(self) -> dict[str, str]:
        """Map StormGlass API fields to our standard fields."""
        return {
            # Wave data
            "waveHeight": "wave_height",
            "waveDirection": "wave_direction",
            "wavePeriod": "wave_period",
            # Wind wave data
            "windWaveHeight": "wind_wave_height",
            "windWaveDirection": "wind_wave_direction",
            "windWavePeriod": "wind_wave_period",
            # Swell data
            "swellHeight": "swell_height",
            "swellDirection": "swell_direction",
            "swellPeriod": "swell_period",
            # Secondary swell data
            "secondarySwellHeight": "secondary_swell_height",
            "secondarySwellDirection": "secondary_swell_direction",
            "secondarySwellPeriod": "secondary_swell_period",
            # Environmental data
            "seaLevel": "sea_level",
            "waterTemperature": "water_temperature",
            "airTemperature": "air_temperature",
            "windSpeed": "wind_speed",
            "windDirection": "wind_direction",
        }

    def get_default_parameters(self) -> list[str]:
        """Get default parameters for StormGlass API."""
        return [
            "waveHeight",
            "waveDirection",
            "wavePeriod",
            "windWaveHeight",
            "windWaveDirection",
            "windWavePeriod",
            "swellHeight",
            "swellDirection",
            "swellPeriod",
            "secondarySwellHeight",
            "secondarySwellDirection",
            "secondarySwellPeriod",
            "seaLevel",
            "waterTemperature",
            "airTemperature",
            "windSpeed",
            "windDirection",
        ]

    def get_raw_data(self, latitude: float, longitude: float, **kwargs) -> dict | None:
        """Unified method to get raw data from StormGlass API.

        Auto-detects whether to use historical or forecast endpoint based on parameters:
        - If start_date/end_date provided: Uses historical endpoint for past data
        - If hours provided or no dates: Uses forecast endpoint for future data
        """
        from datetime import datetime, time

        params = kwargs.get("params", self.get_default_parameters())
        start_date = kwargs.get("start_date")
        end_date = kwargs.get("end_date")
        hours = kwargs.get("hours", 168)  # 7 days default

        # Auto-detect: Historical vs Forecast
        if start_date is not None:
            # Historical data request
            # Convert dates to datetime with timezone
            if isinstance(start_date, str):
                start_date = datetime.fromisoformat(start_date).date()
            if isinstance(end_date, str):
                end_date = datetime.fromisoformat(end_date).date()

            # If no end_date provided, use same as start_date
            if end_date is None:
                end_date = start_date

            # Convert date objects (e.g., 2023-09-28) to datetime timestamps
            # StormGlass API needs datetime timestamps (e.g., 2023-09-28 00:00:00 to 2023-09-28 23:59:59)
            start_datetime = datetime.combine(start_date, time.min)  # 00:00:00
            end_datetime = datetime.combine(end_date, time.max)  # 23:59:59

            query_params = {
                "lat": latitude,
                "lng": longitude,
                "params": ",".join(params),
                "start": int(start_datetime.timestamp()),
                "end": int(end_datetime.timestamp()),
            }
        else:
            # Forecast data request
            end_time = datetime.now() + timedelta(hours=hours)

            query_params = {
                "lat": latitude,
                "lng": longitude,
                "params": ",".join(params),
                "end": end_time.isoformat(),
            }

        try:
            response = self.session.get(self.BASE_URL, params=query_params)

            # Handle different API limits
            if response.status_code == 429:
                import logging

                logger = logging.getLogger(__name__)
                logger.warning("StormGlass rate limit exceeded (daily limit)")
                raise RateLimitExceededError("StormGlass daily rate limit exceeded")
            elif response.status_code == 402:
                import logging

                logger = logging.getLogger(__name__)
                logger.warning("StormGlass quota exceeded (payment required)")
                raise QuotaExceededError(
                    "StormGlass API quota exceeded - upgrade plan or wait for billing cycle reset"
                )

            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"StormGlass API request failed: {str(e)}")
            raise APIRequestFailedError(
                f"StormGlass API request failed: {str(e)}"
            ) from e

    def normalize_forecast_data(self, raw_data: dict) -> list[dict]:
        """Convert StormGlass API data to normalized format."""
        if "hours" not in raw_data:
            return []

        normalized_data = []
        field_mapping = self.get_api_field_mapping()

        for hour_data in raw_data["hours"]:
            dt = datetime.fromisoformat(hour_data["time"].replace("Z", "+00:00"))

            conditions = {
                "datetime": dt,
                "timestamp": timezone.make_aware(dt.replace(tzinfo=None)),
            }

            # Map StormGlass fields to standard fields
            for api_field, standard_field in field_mapping.items():
                if api_field in hour_data:
                    # StormGlass provides multiple sources, take the first available
                    value = hour_data[api_field]
                    if isinstance(value, dict):
                        # Get first available source value
                        for source_value in value.values():
                            if source_value is not None:
                                conditions[standard_field] = source_value
                                break
                    else:
                        conditions[standard_field] = value

            # Map StormGlass legacy fields to Open-Meteo field names for consistency
            conditions["secondary_swell_wave_height"] = conditions.get(
                "secondary_swell_height", 0
            )
            conditions["secondary_swell_wave_period"] = conditions.get(
                "secondary_swell_period", 0
            )
            conditions["secondary_swell_wave_direction"] = conditions.get(
                "secondary_swell_direction", 0
            )
            conditions["sea_surface_temperature"] = conditions.get(
                "water_temperature", 18.0
            )
            conditions["sea_level_height_msl"] = conditions.get("sea_level", 0.0)
            conditions["swell_wave_height"] = conditions.get("swell_height", 0)
            conditions["swell_wave_period"] = conditions.get("swell_period", 0)
            conditions["swell_wave_direction"] = conditions.get("swell_direction", 0)

            normalized_data.append(conditions)

        return normalized_data


class WeatherServiceManager:
    """Manager class to handle multiple weather services with fallback."""

    def __init__(self):
        self._setup_services()

    def _setup_services(self):
        """Set up weather services for specific use cases."""
        # For current conditions and future forecasts: Open-Meteo (free, reliable)
        self.forecast_service = OpenMeteoWeatherService()

        # For historical data: StormGlass (when API key available)
        import os

        stormglass_api_key = os.getenv("STORMGLASS_API_KEY")
        if stormglass_api_key:
            self.historical_service = StormGlassService(stormglass_api_key)
        else:
            self.historical_service = None

        # Set primary service for current operations
        self.current_service = self.forecast_service

    def get_nowcast(self, latitude: float, longitude: float) -> dict | None:
        """Get nowcast conditions (present + immediate future up to 6 hours).

        Uses OpenMeteo to get current surf conditions and immediate forecast.
        Nowcast provides real-time conditions for immediate decision making.
        """
        try:
            return self.forecast_service.get_current_conditions(latitude, longitude)
        except Exception as e:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Failed to get nowcast: {e}")
            return None

    def get_forecast(
        self, latitude: float, longitude: float, hours: int = 168
    ) -> list[dict]:
        """Get forecast conditions (future predictions beyond nowcast window).

        Uses OpenMeteo to get surf condition forecasts up to 7 days ahead.
        Forecast provides planned conditions for trip planning.
        """
        try:
            return self.forecast_service.get_forecast(latitude, longitude, hours=hours)
        except Exception as e:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Failed to get forecast: {e}")
            return []

    def get_historical(
        self, latitude: float, longitude: float, start_date, end_date=None
    ) -> list[dict]:
        """Get historical surf conditions for past sessions and analysis.

        Uses StormGlass Historical API to retrieve past surf conditions.
        Historical data enables session analysis and condition correlation.
        """
        # Get raw historical data from StormGlass API
        raw_data = self.historical_service.get_raw_data(
            latitude, longitude, start_date=start_date, end_date=end_date
        )

        # Normalize StormGlass data to standard format
        return self.historical_service.normalize_forecast_data(raw_data)

    def get_cached_nowcast(self, surfspot, max_age_hours: int = 1) -> dict | None:
        """Get nowcast surf conditions from database cache or API if stale.

        This method implements a database-first caching strategy for nowcast conditions.
        It looks for recent weather data around the current time and only calls external
        APIs if no suitable cached data exists.

        Args:
            surfspot: SurfSpot model instance with coordinates
            max_age_hours: Maximum age of cached data before considered stale (default: 1)

        Returns:
            dict: Single conditions dictionary with current weather data, or None if unavailable.
                 Contains fields like wave_height, wind_speed, air_temperature, etc.

        Time Range:
            - Searches for data within 30 minutes before to 1 hour after current time
            - This window captures "current conditions" rather than historical data

        Caching Logic:
            1. Check database for recent data (created within max_age_hours)
            2. If found, convert to conditions dict and return
            3. If not found, fetch from API and cache to database
            4. Return fresh API data or None on failure

        Use Cases:
            - Current spot scoring and condition indicators
            - "What's it like right now?" displays
            - Real-time condition checks

        """
        from datetime import timedelta

        from django.utils import timezone

        # Check if we have recent cached data
        cutoff_time = timezone.now() - timedelta(hours=max_age_hours)
        cached_data = surfspot.weather_data.filter(
            created_at__gte=cutoff_time,
            datetime__gte=timezone.now()
            - timedelta(minutes=30),  # Current conditions (within 30min)
            datetime__lte=timezone.now() + timedelta(hours=1),  # Not too far in future
        ).first()

        if cached_data:
            # Convert database record to conditions dict
            return self._weather_data_to_conditions_dict(cached_data)

        # No recent data, fetch from API and cache
        if surfspot.latitude and surfspot.longitude:
            return self._fetch_and_cache_forecast(surfspot, hours=1)

        return None

    def get_cached_forecast(
        self, surfspot, hours: int = 72, max_age_hours: int = 1
    ) -> list[dict]:
        """Get future surf forecast from database cache or API if stale.

        This method implements a database-first caching strategy for forecast data.
        It retrieves multiple time points of weather data covering the requested
        future time range, only calling external APIs when insufficient cached data exists.

        Args:
            surfspot: SurfSpot model instance with coordinates
            hours: Number of hours of forecast data to retrieve (default: 72 = 3 days)
            max_age_hours: Maximum age of cached data before considered stale (default: 1)

        Returns:
            list[dict]: List of conditions dictionaries ordered by time, each containing
                       weather data for a specific hour. Empty list if no data available.
                       Each dict has fields like wave_height, wind_speed, datetime, etc.

        Time Range:
            - Searches for data from current time to X hours in the future
            - Does not include historical data (datetime >= now)
            - Default 72 hours provides 3-day forecast coverage

        Caching Logic:
            1. Check database for recent forecast data (created within max_age_hours)
            2. If sufficient data exists (≥50% of requested hours), return cached data
            3. If insufficient data, fetch fresh forecast from API and cache
            4. Return fresh API data or empty list on failure

        Use Cases:
            - 3-day forecast displays on spot pages
            - Surf trip planning and condition analysis
            - Daily condition summaries and averages
            - Future condition scoring and recommendations

        """
        from datetime import timedelta

        from django.utils import timezone

        # Check if we have recent cached data
        cutoff_time = timezone.now() - timedelta(hours=max_age_hours)
        cached_data = surfspot.weather_data.filter(
            created_at__gte=cutoff_time,
            datetime__gte=timezone.now(),  # Future data only
            datetime__lte=timezone.now() + timedelta(hours=hours),
        ).order_by("datetime")

        # Check if we have enough recent data
        if cached_data.count() >= hours // 2:  # At least half the requested hours
            # Convert database records to forecast list
            return [self._weather_data_to_conditions_dict(data) for data in cached_data]

        # No sufficient recent data, fetch from API and cache
        if surfspot.latitude and surfspot.longitude:
            return self._fetch_and_cache_forecast(surfspot, hours=hours)

        return []

    def _fetch_and_cache_forecast(
        self, surfspot, hours: int = 72
    ) -> list[dict] | dict | None:
        """Fetch forecast from external API and save to database cache.

        This method handles the API call and database caching when no suitable
        cached data exists. It fetches raw data, saves it to the database using
        the existing bulk creation method, and returns normalized data.

        Args:
            surfspot: SurfSpot model instance with coordinates
            hours: Number of hours of forecast data to fetch (default: 72)

        Returns:
            - dict: Single conditions dict if hours=1 (current conditions)
            - list[dict]: Multiple conditions dicts if hours>1 (forecast)
            - None/[]: None for single conditions or empty list for forecast on failure

        Process:
            1. Call current weather service API with spot coordinates
            2. Save raw API response to database using WeatherData.create_from_open_meteo()
            3. Normalize API data to standard conditions format
            4. Return appropriate format based on hours parameter

        Error Handling:
            - Logs errors but doesn't raise exceptions
            - Returns None/empty list to allow graceful fallbacks
            - Preserves existing cached data if API fails

        Database Impact:
            - Uses bulk_create with update_conflicts for efficient storage
            - Overwrites existing data for same spot/source/datetime
            - Automatically sets created_at timestamp for cache aging

        """
        try:
            # Get raw forecast data from API
            raw_data = self.current_service.get_raw_data(
                float(surfspot.latitude), float(surfspot.longitude), hours=hours
            )

            if raw_data:
                # Save to database using existing method
                from weather.models import WeatherData

                WeatherData.create_from_open_meteo(surfspot, raw_data)

                # Convert to normalized forecast format
                normalized_forecast = self.current_service.normalize_forecast_data(
                    raw_data
                )

                if hours == 1:
                    # Return single conditions dict for current conditions
                    return normalized_forecast[0] if normalized_forecast else None
                else:
                    # Return full forecast list
                    return normalized_forecast

        except Exception:
            pass

        return [] if hours > 1 else None

    def _weather_data_to_conditions_dict(self, weather_data) -> dict:
        """Convert WeatherData database model to standard conditions dictionary.

        This method transforms a database record into the same format returned by
        external weather APIs, ensuring consistency throughout the application.
        All consuming code can work with the same data structure regardless of
        whether data comes from cache or fresh API calls.

        Args:
            weather_data: WeatherData model instance from database

        Returns:
            dict: Standardized conditions dictionary with all weather fields.
                 Contains wave data, wind data, temperatures, and timestamps.
                 Null database values are converted to sensible defaults.

        Field Mapping:
            - Database null values → Default values (e.g., 0 for heights/speeds)
            - Database datetime → Both 'datetime' and 'timestamp' keys for compatibility
            - All numeric fields preserved with float/int types
            - Temperature defaults: air=20°C, water=18°C
            - Pressure default: 1013 hPa (sea level standard)

        Consistency:
            - Maintains exact same field names as external API responses
            - Compatible with existing recommendation and scoring algorithms
            - Works seamlessly with persona-based formatting functions
            - Preserves timezone information from database

        """
        return {
            "datetime": weather_data.datetime,
            "timestamp": weather_data.datetime,
            "wave_height": weather_data.wave_height or 0,
            "wave_direction": weather_data.wave_direction or 0,
            "wave_period": weather_data.wave_period or 0,
            "wind_wave_height": weather_data.wind_wave_height or 0,
            "wind_wave_direction": weather_data.wind_wave_direction or 0,
            "wind_wave_period": weather_data.wind_wave_period or 0,
            "swell_wave_height": weather_data.swell_wave_height or 0,
            "swell_wave_direction": weather_data.swell_wave_direction or 0,
            "swell_wave_period": weather_data.swell_wave_period or 0,
            "secondary_swell_wave_height": weather_data.secondary_swell_wave_height
            or 0,
            "secondary_swell_wave_direction": weather_data.secondary_swell_wave_direction
            or 0,
            "secondary_swell_wave_period": weather_data.secondary_swell_wave_period
            or 0,
            "sea_level_height_msl": weather_data.sea_level_height_msl or 0,
            "sea_surface_temperature": weather_data.sea_surface_temperature or 18,
            "wind_speed": weather_data.wind_speed or 0,
            "wind_direction": weather_data.wind_direction or 0,
            "air_temperature": weather_data.air_temperature or 20,
            "pressure": weather_data.pressure or 1013,
            "cloud_cover": weather_data.cloud_cover or 0,
        }

    def calculate_spot_score(self, conditions: dict) -> float:
        """Calculate spot score using forecast service."""
        return self.forecast_service.calculate_spot_score(conditions)


# Initialize global service manager
weather_service_manager = WeatherServiceManager()


def get_direction_display(direction_degrees: float, is_advanced: bool = False) -> str:
    """Convert direction degrees to display string."""
    # Direction mapping
    directions = [
        (0, "N"),
        (45, "NE"),
        (90, "E"),
        (135, "SE"),
        (180, "S"),
        (225, "SW"),
        (270, "W"),
        (315, "NW"),
    ]

    # Find closest direction
    normalized_dir = direction_degrees % 360
    closest_dir = min(directions, key=lambda x: abs(x[0] - normalized_dir))

    if is_advanced:
        return f"{int(normalized_dir)}° ({closest_dir[1]})"
    else:
        return closest_dir[1]


def format_condition_for_display(
    conditions: dict, is_advanced: bool = False, units: str = "metric"
) -> dict:
    """Format condition data for display based on user preferences."""
    formatted = {}

    # Wind
    if units == "metric":
        wind_speed = f"{conditions.get('wind_speed', 0):.0f}km/h"
        wave_height = f"{conditions.get('wave_height', 0):.1f}m"
        secondary_wave_height = (
            f"{conditions.get('secondary_swell_wave_height', 0):.1f}m"
        )
        temperature = f"{conditions.get('air_temperature', 20):.0f}°C"
    else:  # imperial
        wind_speed = f"{conditions.get('wind_speed', 0) * 0.621371:.0f}mph"
        wave_height = f"{conditions.get('wave_height', 0) * 3.28084:.1f}ft"
        secondary_wave_height = (
            f"{conditions.get('secondary_swell_wave_height', 0) * 3.28084:.1f}ft"
        )
        temperature = f"{conditions.get('air_temperature', 20) * 9 / 5 + 32:.0f}°F"

    formatted["wind"] = (
        f"{wind_speed} {get_direction_display(conditions.get('wind_direction', 0), is_advanced)}"
    )
    formatted["wave_height"] = (
        f"{wave_height} {get_direction_display(conditions.get('wave_direction', 0), is_advanced)}"
    )
    formatted["secondary_wave"] = (
        f"{secondary_wave_height} {get_direction_display(conditions.get('secondary_swell_wave_direction', 0), is_advanced)}"
    )
    formatted["temperature"] = temperature

    # Advanced display includes period information
    if is_advanced:
        formatted["wave_period"] = f"{conditions.get('wave_period', 0):.0f}s"
        formatted["secondary_wave_period"] = (
            f"{conditions.get('secondary_swell_wave_period', 0):.0f}s"
        )
        formatted["sea_level"] = f"{conditions.get('sea_level_height_msl', 0):.1f}m"
        formatted["water_temperature"] = (
            f"{conditions.get('sea_surface_temperature', 18):.0f}°C"
            if units == "metric"
            else f"{conditions.get('sea_surface_temperature', 18) * 9 / 5 + 32:.0f}°F"
        )

    return formatted


def get_condition_indicator(score: float | None) -> str:
    """Get traffic light indicator for conditions."""
    if score is None:
        return "⚪"  # Unknown/No data
    elif score >= 7:
        return "🟢"  # Good
    elif score >= 4:
        return "🟡"  # Okay
    else:
        return "🔴"  # Poor
