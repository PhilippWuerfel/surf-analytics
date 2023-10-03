import os

import arrow
import requests

START = arrow.get("2023-09-25")

response = requests.get(
    "https://api.stormglass.io/v2/tide/extremes/point",
    params={
        "lat": 43.589,
        "lng": -5.948,
        "start": START.to("UTC").timestamp(),  # Convert to UTC timestamp
        "end": START.shift(days=7).to("UTC").timestamp(),
    },
    headers={"Authorization": os.getenv("STORMGLASS_API_KEY")},
)

# Do something with response data.
json_data = response.json()

print("Done")
