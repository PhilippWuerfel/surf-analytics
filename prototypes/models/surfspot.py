from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SurfSpot(BaseModel):
    """Pydantic model to describe surf spot details."""

    id: Optional[str] = None
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class WeatherForecast(BaseModel):
    id: Optional[str] = None  # (Primary Key)
    spot_id: Optional[str] = None  # (Foreign Key)
    forecast_datetime: datetime
    # go through forcast attributes
