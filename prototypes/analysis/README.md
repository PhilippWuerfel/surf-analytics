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

**Production data**: The production database is not reachable from outside its
server. To analyze production data, restore a backup into the local database as
described in the [main README](../../README.md#restoring-local-data).

### Django Model Access

All notebooks use the `utils/django_helper.py` module to access Django models:

```python
# In any notebook
import sys
from pathlib import Path

utils_path = Path.cwd().parent / 'utils'
sys.path.insert(0, str(utils_path))
from django_helper import setup_django

# Connect to the database configured in .env.analysis
setup_django()

# Import and use models
from surf.models import SurfSpot, SurfSession
from weather.models import WeatherData

# Query data
sessions = SurfSession.objects.all()
```

## Analysis Workflow

### 1. Exploratory Data Analysis
Start with `1X_X.ipynb` modules to understand:
- What data is available
- Data quality and completeness
- Weather patterns and distributions
- Spot characteristics

### 2. Pattern Discovery
Use `2X_X.ipynb` to find:
- Which weather conditions correlate with high ratings
- Optimal ranges for swell, wind, tide
- Spot-specific preferences
- Feature importance for ML models

### 3. Recommendation Prototyping
Create your own notebooks `3X_X.ipynb` to:
- Build rule-based recommendation scoring
- Train ML models (sklearn, lightgbm)
- Test recommendation algorithms
- Evaluate prediction accuracy

## Production Integration

Scoring runs in `services/surfhub/surf/services/scoring.py`. Move validated
algorithms there; the [roadmap](../../docs/ROADMAP.md) tracks the remaining
integration work.

## Starter Notebooks

### 10_basic_db_analysis.ipynb
Analyze general db data:
- users
- surfspots
- data sources

**Use case**: Understanding basic stats of db.

### 11_general_spot_analysis.ipynb
Analyze general surf spot forecast patterns:
- Sea level and tide distributions
- Primary and secondary swell characteristics
- Wind patterns and directions
- Temporal patterns (hour of day, day of week)
- Spot-by-spot comparisons

**Use case**: Understanding weather data patterns, identifying data quality issues, exploring spot characteristics.

## Dependencies

All dependencies are managed via `pyproject.toml`:

**Core**:
- `ipykernel` - Notebook kernel
- `django`, `psycopg2-binary` - Django model access
- `python-dotenv` - Environment management

**Data Science**:
- `pandas`, `numpy` - Data manipulation
- `matplotlib`, `seaborn`, `plotly` - Visualization
- `scikit-learn`, `xgboost`, `shap` - ML models and feature importance

**Optional** (add to pyproject.toml as needed):
- `lightgbm` - Gradient boosting
- `statsmodels` - Statistical analysis

## Tips & Best Practices

### Read-Only by Default
When analyzing restored production data, avoid write operations:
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
setup_django()  # Must run BEFORE importing models
from surf.models import SurfSpot
```

### "Cannot connect to database"
- Ensure Docker Compose is running (`docker compose up`)
- Check that `POSTGRES_PORT` in `.env.analysis` matches the published host port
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
- Use descriptive names, e.g.: `30_ml_binary_cls_favourite_model.ipynb`
- Add markdown documentation explaining goals and findings
- Keep cell outputs for review (clear before committing if large)
- Add new dependencies to `pyproject.toml`
