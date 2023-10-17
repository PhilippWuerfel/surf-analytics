import json
import os

import arrow
import requests

START = arrow.get("2023-09-28")
START_DATETIME = START.to("UTC").datetime.strftime("%Y-%d-%m")

# SALINAS
# LATITUDE = 43.589
# LONGITUDE = -5.948

# VALDOVINHO LAGO
LATITUDE = 43.615
LONGITUDE = -8.166

DATA_PATH = "data/stormglass/"

EXPORT_FILENAME = (
    f"stormglass_historical_{START_DATETIME}_{LATITUDE:.0f}{LONGITUDE:.0f}.json"
)

# EXPORT_FILENAME = "stormglass_historical_{}_{}.json".format(
#     START.to("UTC").datetime.strftime("%Y-%d-%m"),
#     str(LATITUDE)+"-"+str(LONGITUDE)
# )

response = requests.get(
    "https://api.stormglass.io/v2/weather/point",
    params={
        "lat": LATITUDE,
        "lng": LONGITUDE,
        # https://docs.stormglass.io/#/weather?id=point-request
        "params": ",".join(
            [
                "waterTemperature",
                "wavePeriod",
                "waveDirection",
                "waveHeight",
                "windWaveDirection",
                "windWaveHeight",
                "windWavePeriod",
                "swellPeriod",
                "secondarySwellPeriod",
                "swellDirection",
                "secondarySwellDirection",
                "swellHeight",
                "secondarySwellHeight",
                "windSpeed",
                "windSpeed20m",
                "windSpeed30m",
                "windSpeed40m",
                "windSpeed50m",
                "windSpeed80m",
                "windSpeed100m",
                "windSpeed1000hpa",
                "windSpeed800hpa",
                "windSpeed500hpa",
                "windSpeed200hpa",
                "windDirection",
                "windDirection20m",
                "windDirection30m",
                "windDirection40m",
                "windDirection50m",
                "windDirection80m",
                "windDirection100m",
                "windDirection1000hpa",
                "windDirection800hpa",
                "windDirection500hpa",
                "windDirection200hpa",
                "airTemperature",
                "airTemperature80m",
                "airTemperature100m",
                "airTemperature1000hpa",
                "airTemperature800hpa",
                "airTemperature500hpa",
                "airTemperature200hpa",
                "precipitation",
                "gust",
                "cloudCover",
                "humidity",
                "pressure",
                "visibility",
                "currentSpeed",
                "currentDirection",
                "iceCover",
                "snowDepth",
                "seaLevel",
            ]
        ),
        "start": START.to("UTC").timestamp(),  # Convert to UTC timestamp
        "end": START.shift(days=14).to("UTC").timestamp(),
    },
    headers={"Authorization": os.getenv("STORMGLASS_API_KEY")},
    timeout=10,
)

# Do something with response data.
json_data = response.json()

# export
with open(f"{DATA_PATH}{EXPORT_FILENAME}", mode="w", encoding="utf-8") as file:
    json.dump(json_data, file)

print("Done")
