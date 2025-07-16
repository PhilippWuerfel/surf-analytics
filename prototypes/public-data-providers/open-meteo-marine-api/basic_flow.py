import requests
import json
from datetime import datetime
import pandas as pd

class OpenMeteoMarineAPI:
    """
    Simple wrapper for Open-Meteo Marine API
    """
    BASE_URL = "https://marine-api.open-meteo.com/v1/marine"
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_marine_forecast(self, latitude, longitude, params=None):
        """
        Get marine forecast for a specific location
        
        Args:
            latitude (float): Latitude of the location
            longitude (float): Longitude of the location
            params (list): Optional list of parameters to retrieve
        
        Returns:
            dict: JSON response with marine forecast data
        """
        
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
            "timezone": "auto"  # Automatically detect timezone
        }
        
        try:
            response = self.session.get(self.BASE_URL, params=query_params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}")
            return None
    
    def get_forecast_dataframe(self, latitude, longitude, params=None):
        """
        Get marine forecast as a pandas DataFrame
        
        Returns:
            pd.DataFrame: Forecast data in tabular format
        """
        data = self.get_marine_forecast(latitude, longitude, params)
        
        if data and 'hourly' in data:
            df = pd.DataFrame(data['hourly'])
            df['time'] = pd.to_datetime(df['time'])
            df.set_index('time', inplace=True)
            return df
        
        return None


# Example usage for multiple surf spots
def analyze_surf_spots():
    """
    Example: Analyze conditions for multiple European Atlantic surf spots
    """
    
    # Initialize API client
    api = OpenMeteoMarineAPI()
    
    # Define surf spots (European Atlantic coast)
    surf_spots = {
        "Nazaré": {"lat": 39.6011, "lon": -9.0719, "country": "Portugal"},
        "Peniche": {"lat": 39.3558, "lon": -9.3811, "country": "Portugal"},
        "Ericeira": {"lat": 38.9631, "lon": -9.4178, "country": "Portugal"},
        "Hossegor": {"lat": 43.6677, "lon": -1.4421, "country": "France"},
        "Biarritz": {"lat": 43.4832, "lon": -1.5586, "country": "France"},
        "Mundaka": {"lat": 43.4069, "lon": -2.6985, "country": "Spain"},
        "Zurriola": {"lat": 43.3271, "lon": -1.9897, "country": "Spain"},
        "Lahinch": {"lat": 52.9336, "lon": -9.3475, "country": "Ireland"},
        "Bundoran": {"lat": 54.4778, "lon": -8.2847, "country": "Ireland"},
        "Thurso": {"lat": 58.5965, "lon": -3.5220, "country": "Scotland"}
    }
    
    # Collect forecasts for all spots
    all_forecasts = {}
    
    for spot_name, coords in surf_spots.items():
        print(f"\nFetching forecast for {spot_name}, {coords['country']}...")
        
        # Get forecast data
        forecast_data = api.get_marine_forecast(
            latitude=coords['lat'],
            longitude=coords['lon']
        )
        
        if forecast_data:
            all_forecasts[spot_name] = forecast_data
            
            # Extract current conditions (first hourly entry)
            current = forecast_data['hourly']
            current_time = current['time'][0]
            
            print(f"Current conditions at {current_time}:")
            print(f"  Wave Height: {current['wave_height'][0]} m")
            print(f"  Wave Period: {current['wave_period'][0]} s")
            print(f"  Wave Direction: {current['wave_direction'][0]}°")
            print(f"  Swell Height: {current['swell_wave_height'][0]} m")
    
    return all_forecasts


# Advanced example: Find best surf conditions
def find_best_surf_conditions(api, surf_spots, min_wave_height=1.5, max_wave_height=3.0):
    """
    Find spots with ideal surf conditions
    """
    ideal_spots = []
    
    for spot_name, coords in surf_spots.items():
        df = api.get_forecast_dataframe(coords['lat'], coords['lon'])
        
        if df is not None:
            # Find hours with ideal wave height
            ideal_conditions = df[
                (df['wave_height'] >= min_wave_height) & 
                (df['wave_height'] <= max_wave_height)
            ]
            
            if not ideal_conditions.empty:
                # Get the best time in the next 48 hours
                best_time = ideal_conditions.iloc[:48].idxmax()['wave_height']
                best_height = ideal_conditions.loc[best_time, 'wave_height']
                best_period = ideal_conditions.loc[best_time, 'wave_period']
                
                ideal_spots.append({
                    'spot': spot_name,
                    'time': best_time,
                    'wave_height': best_height,
                    'wave_period': best_period
                })
    
    return sorted(ideal_spots, key=lambda x: x['wave_height'], reverse=True)


# Historical data collection example
def collect_historical_data(api, spot_name, lat, lon, days_back=7):
    """
    Note: Open-Meteo free tier doesn't include historical data,
    but you can start collecting and storing data from today
    """
    
    # Get current forecast
    forecast = api.get_forecast_dataframe(lat, lon)
    
    if forecast is not None:
        # Save to CSV (append mode to build historical dataset)
        filename = f"surf_data_{spot_name.lower().replace(' ', '_')}.csv"
        
        # Add metadata columns
        forecast['spot_name'] = spot_name
        forecast['fetch_date'] = datetime.now()
        
        # Append to existing file or create new
        try:
            existing_data = pd.read_csv(filename, parse_dates=['time', 'fetch_date'])
            combined_data = pd.concat([existing_data, forecast.reset_index()])
            combined_data.to_csv(filename, index=False)
        except FileNotFoundError:
            forecast.reset_index().to_csv(filename, index=False)
        
        print(f"Data saved to {filename}")
    
    return forecast


if __name__ == "__main__":
    # Run examples
    print("=== Open-Meteo Marine API Examples ===")
    
    # Simple single spot example
    api = OpenMeteoMarineAPI()
    
    # Get forecast for Nazaré, Portugal
    print("\n1. Single spot example (Nazaré):")
    forecast = api.get_marine_forecast(39.6011, -9.0719)
    
    if forecast:
        current_wave_height = forecast['hourly']['wave_height'][0]
        print(f"Current wave height at Nazaré: {current_wave_height} meters")
    
    # Multiple spots analysis
    print("\n2. Analyzing multiple surf spots:")
    analyze_surf_spots()
    
    # Save data to start building historical dataset
    print("\n3. Starting historical data collection:")
    collect_historical_data(api, "Nazaré", 39.6011, -9.0719)