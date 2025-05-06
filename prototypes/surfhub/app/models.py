# import uuid
# from datetime import datetime, timedelta
from enum import Enum

# from typing import List, Optional

# from sqlmodel import Field, Relationship, SQLModel

STAR_RATING_CHOICES = [1, 2, 3, 4, 5]  # for reference in validation


class CountryCode(str, Enum):
    """
    Enum for country codes.
    Format: ISO 3166-1 alpha-2 code
    """

    ES = "ES"
    FR = "FR"
    PT = "PT"


# class SurfSpot(SQLModel, table=True):
#     "Model to describe surf spots."
#     id: int | None = Field(default=None, primary_key=True)
#     name: str = Field(index=True, unique=True, max_length=50)
#     latitude: float
#     longitude: float
#     country_code: Optional[str] = Field(default=None, max_length=2)

#     weather_data: List["WeatherData"] = Relationship(back_populates="surfspot")
#     surf_sessions: List["SurfSession"] = Relationship(back_populates="surfspot")


# class Source(SQLModel, table=True):
#     id: Optional[int] = Field(default=None, primary_key=True)
#     name: str = Field(max_length=20)

#     weather_data: List["WeatherData"] = Relationship(back_populates="source")


# class SurfSession(SQLModel, table=True):
#     id: Optional[int] = Field(default=None, primary_key=True)
#     surfspot_id: int = Field(foreign_key="surfspot.id")
#     user_id: int = Field(foreign_key="user.id")  # assumes a separate User table
#     datetime: datetime
#     crowd_rating: Optional[int] = Field(default=None)
#     surf_condition_rating: Optional[int] = Field(default=None)
#     comment: Optional[str] = Field(default=None, max_length=500)

#     favorite: Optional[bool] = Field(default=False)
#     title: Optional[str] = Field(default=None, max_length=100)
#     distance: Optional[float] = None
#     calories: Optional[int] = None
#     session_time: Optional[timedelta] = None
#     avg_hr: Optional[int] = None
#     max_hr: Optional[int] = None
#     aerobic_te: Optional[float] = None
#     avg_speed: Optional[float] = None
#     max_speed: Optional[float] = None
#     total_waves: Optional[int] = None
#     longest_wave: Optional[float] = None
#     surf_time: Optional[timedelta] = None
#     surf_distance: Optional[float] = None
#     avg_surf_speed: Optional[float] = None
#     moving_time: Optional[timedelta] = None
#     elapsed_time: Optional[timedelta] = None

#     surfspot: Optional[SurfSpot] = Relationship(back_populates="surf_sessions")
#     rides: List["SurfRide"] = Relationship(back_populates="surfsession")


# class SurfRide(SQLModel, table=True):
#     id: Optional[int] = Field(default=None, primary_key=True)
#     surfsession_id: int = Field(foreign_key="surfsession.id")
#     wave_number: Optional[int] = None
#     time: Optional[timedelta] = None
#     distance: Optional[float] = None
#     max_speed: Optional[float] = None
#     avg_speed: Optional[float] = None

#     surfsession: Optional[SurfSession] = Relationship(back_populates="rides")


# class WeatherData(SQLModel, table=True):
#     id: Optional[int] = Field(default=None, primary_key=True)
#     surfspot_id: int = Field(foreign_key="surfspot.id")
#     source_id: int = Field(foreign_key="source.id")
#     datetime: datetime

#     air_temperature: Optional[float] = None
#     air_temperature_1000hpa: Optional[float] = None
#     air_temperature_100m: Optional[float] = None
#     air_temperature_200hpa: Optional[float] = None
#     air_temperature_500hpa: Optional[float] = None
#     air_temperature_800hpa: Optional[float] = None
#     air_temperature_80m: Optional[float] = None
#     cloud_cover: Optional[float] = None
#     current_direction: Optional[float] = None
#     current_speed: Optional[float] = None
#     gust: Optional[float] = None
#     humidity: Optional[float] = None
#     ice_cover: Optional[float] = None
#     precipitation: Optional[float] = None
#     pressure: Optional[float] = None
#     sea_level: Optional[float] = None
#     secondary_swell_direction: Optional[float] = None
#     secondary_swell_height: Optional[float] = None
#     secondary_swell_period: Optional[float] = None
#     snow_depth: Optional[float] = None
#     swell_direction: Optional[float] = None
#     swell_height: Optional[float] = None
#     swell_period: Optional[float] = None
#     visibility: Optional[float] = None
#     water_temperature: Optional[float] = None
#     wave_direction: Optional[float] = None
#     wave_height: Optional[float] = None
#     wave_period: Optional[float] = None
#     wind_direction: Optional[float] = None
#     wind_direction_1000hpa: Optional[float] = None
#     wind_direction_100m: Optional[float] = None
#     wind_direction_200hpa: Optional[float] = None
#     wind_direction_20m: Optional[float] = None
#     wind_direction_30m: Optional[float] = None
#     wind_direction_40m: Optional[float] = None
#     wind_direction_500hpa: Optional[float] = None
#     wind_direction_50m: Optional[float] = None
#     wind_direction_800hpa: Optional[float] = None
#     wind_direction_80m: Optional[float] = None
#     wind_speed: Optional[float] = None
#     wind_speed_1000hpa: Optional[float] = None
#     wind_speed_100m: Optional[float] = None
#     wind_speed_200hpa: Optional[float] = None
#     wind_speed_20m: Optional[float] = None
#     wind_speed_30m: Optional[float] = None
#     wind_speed_40m: Optional[float] = None
#     wind_speed_500hpa: Optional[float] = None
#     wind_speed_50m: Optional[float] = None
#     wind_speed_800hpa: Optional[float] = None
#     wind_speed_80m: Optional[float] = None
#     wind_wave_direction: Optional[float] = None
#     wind_wave_height: Optional[float] = None
#     wind_wave_period: Optional[float] = None

#     surfspot: Optional[SurfSpot] = Relationship(back_populates="weather_data")
#     source: Optional[Source] = Relationship(back_populates="weather_data")
