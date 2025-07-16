# Surfhub Service

Main Django web application for surf analytics platform.

## Features

- User management and authentication
- Surf session tracking with GPS coordinates
- Weather/forecast data integration
- Garmin CSV activity import
- Adaptive UI with persona system (Basic vs Advanced users)
- Real-time weather updates via HTMX

## Setup

See the main project README for setup instructions.

## Brainstorming
- It should be easy to upload surfsession tracked with garmin (csv), but it is tricky to map a tracked surf session to the proper surfspot in our system. For this we use the spot_name (title column in csv activities file)
We need a logic that flags surfession in which no map to a surfspot was possible. In that case we need user interaction: enter coordinates of the surfspot through openstreetmap pin or coordinates as text, then search for surfspots that we already have in that area in our dbs. If successfull map we can create reference to that surfspot, add the tracked and are done. If not we need to create a new surfspot with such coordinates and title value surfspot (don't forget to run extract_spot_name_from_title).
- other thought: Update ux flow in a way that you can have your spots and inside detailed spotview you are allowed to upload or remove your tracked sessions. This way we don't need to take care of proper mapping and let the user do that.
- add very basic unit test for every endpoint
- attach_weather_to_surf_sessions
