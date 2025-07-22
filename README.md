# surf-analytics

Goal is to build a service framework that allows features relevant to optimize surfing.

Current idea:
- instead of showing user "all" surfspots in a region, only show the most famous ones and let users build their own forcasting (don't share everything and instead build your own knowledge with the right tools)
- Use SmartWatch to track your surfing (wave count, distance, ...) -> export on https://connect.garmin.com/modern/activities
- Use public available forecast data relevant for surf conditions (wind, tide, time, swell, ...)
- Consider development of basic machine learning models to predict "good surf probability" or to analyze surf

Components to be developed:
- backend service to allow management of users (django admin)
- basic webapp to send gps coordinates necessary for forecast data and to upload of tracked garmin activities (to be automized)
- worker service (celery) to retrieve data from forecast api's
- database for user accounts and surf data (MySQL or PostgreSQL)
- message broker between services (Redis)
- logging and monitoring stack
- machine learning lifecycle stack
    * Data Processing: for now basic scripts & packages
    * Data Storage for processed data relevant for training (tracked surf, forcast data)
    * MLFlow for tracking, reproducibility, management and deployment of models (depl. at least experimental stage)
    * Future: hosting of model (e.g. FastAPI or other)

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

## Docker Compose
- Prod enviroment including test pipeline:<code>docker compose --env-file .envs/.compose up -d --build</code>
  * -d to run in detached mode
  * --build to make sure it repeats building file after code changes
  * --env-file .envs/.compose to use env file loaded into compose
- Execute pytest on container<code>docker compose exec surfhub pytest .</code>
- Connect to container <code>docker compose exec -it surfhub sh</code>
- Run single services:
  * <code>docker-compose up -d surfhub\<choice: dev, test, prod, <version_number>></code>
- Shutdown:
  * <code>docker compose down</code>

## Docker
* <code>
docker exec -it surfhub sh
</code>

# TODO's

## Next
- Add New Spot
- Data display in Map View
- docker setup
- add region field to surf spot

## Future Future
- Celery + Redis stack for background tasks (get fresh forecast data for surf spots (now + upcoming), automatically get forecast data for added user sessions)
- Proper logic to remove outdated data (e.g. for history days delete all prediction datapoints and only store last "history" request)
- start first basic ml surf recommendation model development
- Proper recommendation logic for spot conditions

## Bug's
- DetailView should change view based on experience level setting

## Observability
- Logging Package for json format logs: https://pypi.org/project/python-json-logger/
- Prometheus for monitoring
  - https://github.com/korfuri/django-prometheus
  - TODO setup retention period
- Loki to collect logs (accessed by Grafana)
- Grafana for visualization
  - https://grafana.com/grafana/dashboards/?search=django
- log shipping with grafana alloy
  - https://grafana.com/docs/alloy/latest/set-up/install/docker/
  - https://grafana.com/docs/alloy/latest/get-started/configuration-syntax/
  - https://grafana.com/docs/alloy/latest/tutorials/send-logs-to-loki/
  - TODO setup retention period
### ToDo's
- Monitoring:
  * Latency (Response time)
  * Traffic (request volume)
  * Errors (failure/error rate)
  * Ressource Utilization Levels (CPU, RAM, connection nearing limits)

## Tools to checkout
- https://github.com/cyberjunky/python-garminconnect
- https://github.com/tcgoetz/GarminDB
