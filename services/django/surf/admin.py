from django.contrib import admin
from surf.models import Source, SurfRide, SurfSession, SurfSpot, WeatherData

# Register models
admin.site.register(SurfSpot)
admin.site.register(SurfSession)
admin.site.register(SurfRide)
admin.site.register(WeatherData)
admin.site.register(Source)
