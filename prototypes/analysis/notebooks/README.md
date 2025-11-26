
# Brainstorming
- We should differentiate between general analysis and tracked session based analysis

## General Analysis
- Understand surf related parameters such as swell and wind over the year to come up with saisonality patterns. E.g. you could get a basic overview of certain spots helping you in upcoming holidays plans
## Session based analysis
- Include tracked session data on specific datetime for specific spot
- More specific data which could be the first starting point for recommendation system
- helps understanding user related trends which we could than apply on spots without yet existing session data


## Discussion
- small model for each surf spot vs. user model for all related surfspots
- Regression Problem vs Classification Problem?
- could start with simple linear regression even if it is just trying to understand 

- could try tree models (shap values, to see how variables affect?)
- recommendation system
- knearest neighbor?
- amazon recommendation system? / content based filtering (Systems what other people might like you like, or System which product might fit to x?)

Let's continue working on the notebooks.
These are my current thoughts:
Potential target could be if we can build some classes based on SurfSesion favorite, session_time, longest_wave, total_waves) in addition to relation between forcast WeatherData and SurfSpot preferences entered by the user (best_seal_level_min, best_sea_level_max or any, best_swell_direction_min & max, best_swell_size_min & max, combinations of best_wind_direction_min & max, with best_wind_speed_min & max)

Goal is to build a recommendation system to predict if a surfspot has good surf based on forcast data.

# Notebooks
## Done
- 01_basic_db_analysis
- 02_general_spot_analysis

## Active
- 03_session_spot_analysis (analyse session data of a user for specific spot)
- 04_session_user_analysis (analyse entire session data of the user)


## Planned
- analyse general patterns of favourite sessions to understand if there are user related trends in forecast data (e.g. swell size) or session data (e.g. total_waves, elapsed_time)

## Inactive