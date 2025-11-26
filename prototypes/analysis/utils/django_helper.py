"""Django helper for Jupyter notebook environment.

This module provides utilities to access Django models from Jupyter notebooks
with proper environment configuration and database connection setup.

Usage:
    from utils.django_helper import setup_django
    setup_django()

    # Now you can import and use Django models
    from surf.models import SurfSpot, SurfSession
    from weather.models import WeatherData
    from users.models import CustomUser
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def setup_django():
    """Set up Django environment for notebook access.

    Database credentials are loaded from .env.analysis file.

    Returns:
        None. Django is configured and ready to use.

    Example:
        >>> setup_django()
        >>> from surf.models import SurfSession
        >>> sessions = SurfSession.objects.all()
    """
    # Get paths
    analysis_dir = Path(__file__).resolve().parent.parent
    surfhub_dir = analysis_dir.parent.parent / "services" / "surfhub"
    env_file = analysis_dir / ".env.analysis"

    # Load environment variables from .env.analysis
    if not env_file.exists():
        raise FileNotFoundError(
            f"Environment file not found: {env_file}\n"
            f"Please copy .env.analysis.example to .env.analysis and configure it."
        )

    load_dotenv(env_file)

    # Add surfhub service to Python path
    if str(surfhub_dir) not in sys.path:
        sys.path.insert(0, str(surfhub_dir))

    # Disable async safety checks for Jupyter notebooks BEFORE importing Django
    # Jupyter runs in an async event loop, but we want to use sync Django ORM queries
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

    # Set Django settings module
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "surfhub.settings.development")

    # Import and setup Django
    import django

    django.setup()

    # Show connection info
    from django.conf import settings

    db_config = settings.DATABASES["default"]
    print(f"✓ Django configured successfully")
    print(f"✓ Database: {db_config['HOST']}:{db_config['PORT']}/{db_config['NAME']}")


def get_available_models():
    """Return a dictionary of commonly used models.

    Returns:
        dict: Dictionary mapping model names to model classes

    Example:
        >>> models = get_available_models()
        >>> sessions = models['SurfSession'].objects.all()
    """
    try:
        from surf.models import SurfSession, SurfSpot
        from users.models import CustomUser
        from weather.models import Source, WeatherData

        return {
            "SurfSpot": SurfSpot,
            "SurfSession": SurfSession,
            "WeatherData": WeatherData,
            "Source": Source,
            "CustomUser": CustomUser,
        }
    except ImportError as e:
        raise ImportError(
            f"Failed to import models. Make sure Django is set up first: {e}"
        )


def quick_stats():
    """Print quick statistics about the database.

    Returns:
        None. Prints statistics to stdout.
    """
    models = get_available_models()

    print("📊 Database Quick Stats:")
    print(f"  • Users: {models['CustomUser'].objects.count()}")
    print(f"  • Surf Spots: {models['SurfSpot'].objects.count()}")
    print(f"  • Surf Sessions: {models['SurfSession'].objects.count()}")
    print(f"  • Weather Data Points: {models['WeatherData'].objects.count()}")
    print(f"  • Data Sources: {models['Source'].objects.count()}")
