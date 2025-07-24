"""Surf spot recommendation and analysis services."""

from django.contrib.auth import get_user_model
from django.db.models import Avg

from weather.services import (
    format_condition_for_display,
    get_condition_indicator,
    weather_service_manager,
)

from .models import SurfSession, SurfSpot

User = get_user_model()


class SpotRecommendationService:
    """Service for recommending surf spots based on conditions and user preferences."""

    def __init__(self):
        """Initialize the recommendation service."""
        self.weather_service = weather_service_manager

    def get_top_spots_for_user(self, user: User, limit: int = 5) -> list[dict]:
        """Get top recommended spots for a user."""
        # Get all spots (in production, might filter by user's region)
        spots = SurfSpot.objects.all()

        spot_scores = []

        for spot in spots:
            try:
                # Get current conditions from cache (database-first)
                if spot.latitude and spot.longitude:
                    conditions = self.weather_service.get_cached_current_conditions(
                        spot
                    )
                else:
                    conditions = None

                # Calculate base score from conditions
                if conditions:
                    base_score = self.weather_service.calculate_spot_score(conditions)
                else:
                    base_score = None  # No score when weather data unavailable

                # Apply user preferences
                user_score = self._apply_user_preferences(spot, user, base_score)

                # Format conditions for display
                if conditions:
                    formatted_conditions = self._format_conditions_for_user(
                        conditions, user
                    )
                else:
                    formatted_conditions = self._get_fallback_conditions(user)

                spot_data = {
                    "spot": spot,
                    "score": user_score,
                    "conditions": formatted_conditions,
                    "raw_conditions": conditions or {},
                    "indicator": get_condition_indicator(user_score),
                }

                spot_scores.append(spot_data)

            except Exception:
                # If we can't get conditions, still include the spot with a neutral score
                spot_scores.append(
                    {
                        "spot": spot,
                        "score": 5.0,
                        "conditions": self._get_fallback_conditions(user),
                        "raw_conditions": {},
                        "indicator": "🟡",
                    }
                )

        # Sort by score (highest first), handling None scores by putting them last
        spot_scores.sort(
            key=lambda x: x["score"] if x["score"] is not None else -1, reverse=True
        )
        return spot_scores[:limit]

    def _apply_user_preferences(
        self, spot: SurfSpot, user: User, base_score: float | None
    ) -> float | None:
        """Apply user preferences to modify the base score."""
        if base_score is None:
            return None  # Can't apply preferences if no base score available

        score = base_score

        # Check if user has sessions at this spot (increase score for familiar spots)
        user_sessions = SurfSession.objects.filter(user=user, surfspot=spot)
        if user_sessions.exists():
            # Boost score for spots where user has surfed
            avg_rating = user_sessions.aggregate(Avg("personal_rating"))[
                "personal_rating__avg"
            ]
            if avg_rating:
                # If user likes this spot historically, boost the score
                score += (avg_rating - 3) * 0.5  # Scale from rating to score boost

        # TODO: Add more user preference factors:
        # - Preferred swell directions
        # - Preferred wind conditions
        # - Distance from user location
        # - Recent activity at the spot

        return min(10.0, max(0.0, score))

    def _format_conditions_for_user(self, conditions: dict, user: User) -> dict:
        """Format conditions based on user preferences."""
        is_advanced = getattr(user, "is_advanced_user", False)
        units = getattr(user, "preferred_units", "metric")

        return format_condition_for_display(conditions, is_advanced, units)

    def _get_condition_indicator(self, score: float) -> str:
        """Get traffic light indicator for conditions."""
        return get_condition_indicator(score)

    def _get_fallback_conditions(self, user: User) -> dict:
        """Get fallback conditions when API is unavailable."""
        return {
            "wind": "N/A",
            "wave_height": "N/A",
            "secondary_wave": "N/A",
            "temperature": "N/A",
        }

    def _get_data_unavailable_message(self) -> str:
        """Get user-friendly message when weather data is unavailable."""
        return "Weather data is being updated. Please refresh the page in a few minutes or check back later."

    def get_spot_details(self, spot: SurfSpot, user: User) -> dict:
        """Get detailed information for a specific spot."""
        try:
            # Get current conditions and forecast from cache (database-first)
            if spot.latitude and spot.longitude:
                conditions = self.weather_service.get_cached_current_conditions(spot)

                # Get 7-day forecast (168 hours)
                forecast = self.weather_service.get_cached_forecast(spot, hours=168)
            else:
                conditions = None
                forecast = []

            # Calculate scores for forecast (group by day)
            forecast_with_scores = []
            if forecast:
                # Group hourly forecast by day
                daily_forecast = {}
                for hour_conditions in forecast:
                    date = hour_conditions["datetime"].date()
                    if date not in daily_forecast:
                        daily_forecast[date] = []
                    daily_forecast[date].append(hour_conditions)

                # Calculate daily averages and scores
                for date, day_hours in daily_forecast.items():
                    # Calculate average conditions for the day
                    avg_conditions = self._calculate_daily_average(day_hours)
                    score = self.weather_service.calculate_spot_score(avg_conditions)
                    user_score = self._apply_user_preferences(spot, user, score)

                    forecast_with_scores.append(
                        {
                            "date": date,
                            "conditions": self._format_conditions_for_user(
                                avg_conditions, user
                            ),
                            "score": user_score,
                            "indicator": self._get_condition_indicator(user_score),
                        }
                    )

            # Get user's session history at this spot
            user_sessions = SurfSession.objects.filter(
                user=user, surfspot=spot
            ).order_by("-datetime")[:10]

            return {
                "spot": spot,
                "current_conditions": self._format_conditions_for_user(conditions, user)
                if conditions
                else self._get_fallback_conditions(user),
                "current_score": self._apply_user_preferences(
                    spot, user, self.weather_service.calculate_spot_score(conditions)
                )
                if conditions
                else None,
                "forecast": forecast_with_scores,
                "detailed_forecast": self._get_detailed_7day_forecast(
                    spot, user, forecast
                ),
                "user_sessions": user_sessions,
                "total_sessions": user_sessions.count(),
                "hourly_forecast": self._get_todays_hourly_forecast(
                    spot, user, forecast
                ),
            }

        except Exception as e:
            return {
                "spot": spot,
                "current_conditions": self._get_fallback_conditions(user),
                "current_score": 5.0,
                "forecast": [],
                "user_sessions": [],
                "total_sessions": 0,
                "hourly_forecast": [],
                "error": str(e),
            }

    def _calculate_daily_average(self, hourly_conditions: list[dict]) -> dict:
        """Calculate daily average from hourly conditions."""
        if not hourly_conditions:
            return {}

        # Fields to average
        numeric_fields = [
            "wave_height",
            "wave_period",
            "wave_direction",
            "wind_speed",
            "wind_direction",
            "secondary_swell_wave_height",
            "secondary_swell_wave_period",
            "secondary_swell_wave_direction",
            "sea_surface_temperature",
            "air_temperature",
            "sea_level_height_msl",
        ]

        averages = {}
        for field in numeric_fields:
            values = [
                h.get(field, 0) for h in hourly_conditions if h.get(field) is not None
            ]
            if values:
                if field.endswith("_direction"):
                    # Handle circular averaging for directions
                    averages[field] = self._average_direction(values)
                else:
                    averages[field] = sum(values) / len(values)
            else:
                averages[field] = 0

        return averages

    def _average_direction(self, directions: list[float]) -> float:
        """Calculate average direction handling circular nature."""
        import math

        # Convert to radians, calculate average, convert back
        x = sum(math.cos(math.radians(d)) for d in directions)
        y = sum(math.sin(math.radians(d)) for d in directions)

        avg_rad = math.atan2(y, x)
        avg_deg = math.degrees(avg_rad)

        # Normalize to 0-360 range
        return (avg_deg + 360) % 360

    def _get_todays_hourly_forecast(
        self, spot: SurfSpot, user: User, forecast: list
    ) -> list:
        """Extract today's hourly forecast with detailed surf conditions."""
        from datetime import date

        if not forecast:
            return []

        today = date.today()
        todays_hours = []

        for hour_conditions in forecast:
            if hour_conditions["datetime"].date() == today:
                # Format conditions for display with detailed surf metrics
                formatted = {
                    "datetime": hour_conditions["datetime"],
                    "hour": hour_conditions["datetime"].strftime("%H:%M"),
                    # Primary swell data
                    "primary_swell": {
                        "height": hour_conditions.get("swell_wave_height", 0) or 0,
                        "direction": hour_conditions.get("swell_wave_direction", 0)
                        or 0,
                        "period": hour_conditions.get("swell_wave_period", 0) or 0,
                    },
                    # Secondary swell data
                    "secondary_swell": {
                        "height": hour_conditions.get("secondary_swell_wave_height", 0)
                        or 0,
                        "direction": hour_conditions.get(
                            "secondary_swell_wave_direction", 0
                        )
                        or 0,
                        "period": hour_conditions.get("secondary_swell_wave_period", 0)
                        or 0,
                    },
                    # Wind data
                    "wind": {
                        "speed": hour_conditions.get("wind_speed", 0) or 0,
                        "direction": hour_conditions.get("wind_direction", 0) or 0,
                    },
                    # Sea level
                    "sea_level": hour_conditions.get("sea_level_height_msl", 0) or 0,
                    # Overall score and indicator
                    "score": self._apply_user_preferences(
                        spot,
                        user,
                        self.weather_service.calculate_spot_score(hour_conditions),
                    ),
                }
                formatted["indicator"] = self._get_condition_indicator(
                    formatted["score"]
                )
                todays_hours.append(formatted)

        return todays_hours

    def _get_detailed_7day_forecast(
        self, spot: SurfSpot, user: User, forecast: list
    ) -> list:
        """Get 7-day forecast with 4 time periods per day (6-hour intervals)."""
        if not forecast:
            return []

        detailed_forecast = []

        # Group hourly forecast by day
        daily_forecast = {}
        for hour_conditions in forecast:
            date = hour_conditions["datetime"].date()
            if date not in daily_forecast:
                daily_forecast[date] = []
            daily_forecast[date].append(hour_conditions)

        # Process each day with 4 time periods (6-hour intervals)
        for date, day_hours in sorted(daily_forecast.items())[:7]:  # Only first 7 days
            day_periods = []

            # Define 4 time periods: 00-06, 06-12, 12-18, 18-24
            time_periods = [
                {"name": "Early Morning", "start": 0, "end": 6, "hours": []},
                {"name": "Morning", "start": 6, "end": 12, "hours": []},
                {"name": "Afternoon", "start": 12, "end": 18, "hours": []},
                {"name": "Evening", "start": 18, "end": 24, "hours": []},
            ]

            # Group hours into time periods
            for hour_data in day_hours:
                hour_of_day = hour_data["datetime"].hour
                for period in time_periods:
                    if period["start"] <= hour_of_day < period["end"]:
                        period["hours"].append(hour_data)
                        break

            # Calculate averages for each time period
            for period in time_periods:
                if period["hours"]:
                    avg_conditions = self._calculate_daily_average(period["hours"])
                    score = self.weather_service.calculate_spot_score(avg_conditions)
                    user_score = self._apply_user_preferences(spot, user, score)

                    day_periods.append(
                        {
                            "time_period": period["name"],
                            "time_range": f"{period['start']:02d}:00-{period['end']:02d}:00",
                            "conditions": self._format_conditions_for_user(
                                avg_conditions, user
                            ),
                            "score": user_score,
                            "indicator": self._get_condition_indicator(user_score),
                        }
                    )

            # Format hourly data for the day
            hourly_data = []
            for hour_data in day_hours:
                score = self.weather_service.calculate_spot_score(hour_data)
                user_score = self._apply_user_preferences(spot, user, score)

                hourly_data.append(
                    {
                        "hour": hour_data["datetime"].strftime("%H:%M"),
                        "datetime": hour_data["datetime"],
                        "conditions": self._format_conditions_for_user(hour_data, user),
                        "score": user_score,
                        "indicator": self._get_condition_indicator(user_score),
                        "primary_swell": {
                            "height": hour_data.get("wave_height", 0),
                            "direction": hour_data.get("wave_direction", 0),
                            "period": hour_data.get("wave_period", 0),
                        },
                        "secondary_swell": {
                            "height": hour_data.get("secondary_swell_wave_height", 0),
                            "direction": hour_data.get(
                                "secondary_swell_wave_direction", 0
                            ),
                            "period": hour_data.get("secondary_swell_wave_period", 0),
                        },
                        "wind": {
                            "speed": hour_data.get("wind_speed", 0),
                            "direction": hour_data.get("wind_direction", 0),
                        },
                        "sea_level": hour_data.get("sea_level_height_msl", 0),
                    }
                )

            detailed_forecast.append(
                {
                    "date": date,
                    "periods": day_periods,
                    "daily_score": sum(p["score"] for p in day_periods)
                    / len(day_periods)
                    if day_periods
                    else 0,
                    "hourly_data": hourly_data,
                }
            )

        return detailed_forecast


# Initialize service instance
recommendation_service = SpotRecommendationService()
