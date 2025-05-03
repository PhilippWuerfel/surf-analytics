# surf-analytics

Goal is to build a service framework that allows features relevant to optimize surfing.

Current idea:
- Use SmartWatch to track your surfing (wave count, distance, ...) -> export on https://connect.garmin.com/modern/activities
- Use public available forecast data relevant for surf conditions (wind, tide, time, swell, ...)
- Consider development of basic machine learning models to predict "good surf probability" or to analyze surf

Components to be developed:
- backend service to allow management of users (django admin)
- basic webapp to send gps coordinates necessary for forecast data and to upload of tracked garmin activities (to be automized)
- worker service (celery) to retrieve data from forecast api's
- database for user accounts and surf data (MySQL or PostgreSQL)
- message broker between services (Redis)

## Planned features

- Session Analysis
- Session Documententation (Session Track, Conditions track)
- Surf conditions documentation
- Surf Recommender
- Surf Alert
- Surf Monitor (Off Shore, Swell, ...)

# Setup
# Testing, Linting, Committing
## First time setup

* pip install -r .\requirements_development.txt
* pre-commit install

## General commands
* <code>
docker exec -it surfhub sh
</code>

* <code>
docker-compose up -d --build
</code>

# TODO's
- User model setup Setup https://testdriven.io/blog/django-custom-user-model/
- Mock views and user flow
- User Login/Logout Flow
- Finalize CSV Upload
- Design and implement weather data retrieval flow
