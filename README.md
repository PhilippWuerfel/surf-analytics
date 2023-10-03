# surf-analytics

Goal is to build a service framework that allows analyzing your surf.

Current idea:
- Use SmartWatch to track your surfing (wave count, distance, ...) -> export on https://connect.garmin.com/modern/activities
- Use public available forecast data relevant for surf conditions (wind, tide, time, swell, ...)
- Consider development of basic machine learning models to predict "good surf probability"

Components to be developed:
- backend service to allow management of users (django admin)
- basic webapp to send gps coordinates necessary for forecast data and to upload of tracked garmin activities (to be automized)
- worker service (celery) to retrieve data from forecast api's
- database for user accounts and surf data (MySQL or PostgreSQL)
- message broker between services (Redis)

# Setup
# Testing, Linting, Committing
## First time setup

* pip install -r .\requirements_development.txt
* pre-commit install

## General commands
