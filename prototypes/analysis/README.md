# Surf Analytics - Jupyter Analysis Environment

Data analysis environment for exploring surf session patterns, weather correlations, and prototyping recommendation algorithms.

## Quick Start

```bash
# 1. Navigate to analysis directory
cd prototypes/analysis

# 2. Install dependencies
uv sync

# 3. Configure database connection
cp .env.analysis.example .env.analysis
# Edit .env.analysis with your database credentials

# 4. Open notebooks in VS Code
# - Install "Jupyter" extension in VS Code
# - Open any .ipynb file from notebooks/ directory
# - Select kernel: Click "Select Kernel" → "Python Environments" → prototypes/analysis/.venv/bin/python
```

## Environment Setup

### Database Configuration

The analysis environment connects to your PostgreSQL database through `.env.analysis`.

**Default (Local Development)**:
```bash
# Uses local Docker Compose database
POSTGRES_DB=surfhub_db
POSTGRES_USER=surfhub
POSTGRES_PASSWORD=surfhub
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

**Production Database**:
To analyze real production data, copy credentials from `.envs/.production`:
```bash
POSTGRES_DB=postgres
POSTGRES_USER=postgres.pcqjvfymppoiajyjhhhm
POSTGRES_PASSWORD=<from .envs/.production>
POSTGRES_HOST=aws-0-eu-central-1.pooler.supabase.com
POSTGRES_PORT=6543
```

⚠️ **Warning**: When connected to production, use read-only queries to avoid unintended modifications.

### Django Model Access

All notebooks use the `utils/django_helper.py` module to access Django models:

```python
# In any notebook
import sys
from pathlib import Path

utils_path = Path.cwd().parent / 'utils'
sys.path.insert(0, str(utils_path))
from django_helper import setup_django

# Connect to database
setup_django(db='local')  # or 'production'

# Import and use models
from surf.models import SurfSpot, SurfSession
from weather.models import WeatherData

# Query data
sessions = SurfSession.objects.all()
```

## Available Notebooks

### 01_spot_forecast_analysis.ipynb
Analyze surf spot forecast patterns:
- Sea level and tide distributions
- Primary and secondary swell characteristics
- Wind patterns and directions
- Temporal patterns (hour of day, day of week)
- Spot-by-spot comparisons

**Use case**: Understanding weather data patterns, identifying data quality issues, exploring spot characteristics.

### 02_session_correlation_analysis.ipynb
Correlate session ratings with weather conditions:
- Rating distributions (surf conditions, personal performance, crowd)
- Swell height vs rating analysis
- Wind speed vs rating analysis
- Sea level/tide vs rating analysis
- Correlation matrices for feature selection
- Spot-specific optimal condition ranges
- Performance metrics (speed, wave count) vs conditions

**Use case**: Building recommendation system, identifying optimal conditions, understanding user preferences.

## Analysis Workflow

### 1. Exploratory Data Analysis
Start with `01_spot_forecast_analysis.ipynb` to understand:
- What data is available
- Data quality and completeness
- Weather patterns and distributions
- Spot characteristics

### 2. Pattern Discovery
Use `02_session_correlation_analysis.ipynb` to find:
- Which weather conditions correlate with high ratings
- Optimal ranges for swell, wind, tide
- Spot-specific preferences
- Feature importance for ML models

### 3. Recommendation Prototyping
Create your own notebooks to:
- Build rule-based recommendation scoring
- Train ML models (sklearn, lightgbm)
- Test recommendation algorithms
- Evaluate prediction accuracy

### 4. Production Integration
Once validated:
- Move algorithms to Django `surf/recommendation.py`
- Create Celery tasks for scoring
- Build UI for viewing recommendations
- Add A/B testing framework

## Dependencies

All dependencies are managed via `pyproject.toml`:

**Core**:
- `jupyter`, `jupyterlab`, `ipykernel` - Notebook environment
- `django`, `psycopg2-binary` - Django model access
- `python-dotenv` - Environment management

**Data Science**:
- `pandas`, `numpy` - Data manipulation
- `matplotlib`, `seaborn`, `plotly` - Visualization

**Optional** (add to pyproject.toml as needed):
- `scikit-learn` - ML models
- `lightgbm` - Gradient boosting
- `statsmodels` - Statistical analysis

## Tips & Best Practices

### Read-Only by Default
When analyzing production data, avoid write operations:
```python
# ✅ Safe - Read operations
sessions = SurfSession.objects.filter(surf_condition_rating__gte=4)
avg_rating = sessions.aggregate(Avg('surf_condition_rating'))

# ❌ Avoid - Write operations (unless intentional)
session.surf_condition_rating = 5
session.save()
```

### Efficient Queries
Use Django ORM optimization:
```python
# ✅ Efficient - Select related data
sessions = SurfSession.objects.select_related('surfspot', 'user')

# ✅ Efficient - Load to DataFrame directly
df = pd.DataFrame(SurfSession.objects.values('datetime', 'surf_condition_rating'))

# ❌ Inefficient - N+1 queries
for session in SurfSession.objects.all():
    spot_name = session.surfspot.name  # Separate query each time
```

### Version Control
- **Commit**: Analysis code, utilities, final results
- **Don't commit**: `.env.analysis`, checkpoints, large datasets
- **Export results**: Save findings as CSVs, PNGs for documentation

## Troubleshooting

### "Environment file not found"
```bash
cp .env.analysis.example .env.analysis
# Edit .env.analysis with your credentials
```

### "Failed to import models"
Make sure Django setup runs before imports:
```python
setup_django(db='local')  # Must run BEFORE importing models
from surf.models import SurfSpot
```

### "Cannot connect to database"
- **Local**: Ensure Docker Compose is running (`docker compose up`)
- **Production**: Verify credentials in `.env.analysis` match `.envs/.production`
- Test connection: `psql -h <host> -U <user> -d <database>`

### Jupyter kernel issues
```bash
# Reinstall kernel
uv run python -m ipykernel install --user --name=surf-analysis
```

## Next Steps

1. Run through both starter notebooks with your data
2. Document findings in notebook markdown cells
3. Create custom notebooks for your specific analyses
4. Export insights for discussion or production planning
5. Consider building ML models once patterns are clear

## Contributing

When creating new notebooks:
- Use descriptive names: `03_ml_recommendation_model.ipynb`
- Add markdown documentation explaining goals and findings
- Keep cell outputs for review (clear before committing if large)
- Add new dependencies to `pyproject.toml`
