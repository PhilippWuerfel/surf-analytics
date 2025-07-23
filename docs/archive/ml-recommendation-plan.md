# ML Surf Recommendation Model Development Plan

## Overview

This document outlines the development plan for the first basic ML surf recommendation model for the surf analytics platform. The model will provide personalized spot recommendations based on user preferences, session history, and real-time conditions.

## Current State Analysis

### Available Data
- **Surf Spots**: 6 spots with coordinates, break types, best conditions
- **User Sessions**: Historical session data with ratings and Garmin metrics
- **Weather Data**: Real-time conditions from Open-Meteo Marine API (cached)
- **User Preferences**: Persona (Basic/Advanced), units preference

### Existing Recommendation System
Location: `services/surfhub/surf/services.py` - `recommendation_service`

**Current Algorithm**:
1. Weather score calculation (0-10 scale)
2. User preference application
3. Simple ranking by combined score

## Phase 1: Data Preparation & Feature Engineering

### 1.1 Data Collection Enhancement
**Target**: Collect training data for ML model

**Implementation**:
```python
# New model: services/surfhub/surf/models.py
class UserSpotRating(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    spot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    implicit_rating = models.FloatField()  # 1-10 based on session frequency/quality
    explicit_rating = models.IntegerField(null=True, blank=True)  # User-provided rating
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['user', 'spot']
```

### 1.2 Feature Engineering
**Features to Extract**:

**User Features**:
- Session frequency per spot
- Average session ratings
- Preferred conditions (tide, swell direction, size)
- Experience level (persona)
- Geographic preferences (regions frequently visited)

**Spot Features**:
- Break type (beach/point/reef)
- Optimal conditions (tide, swell)
- Geographic coordinates
- Session success rate
- User crowd ratings

**Contextual Features**:
- Current weather conditions
- Forecast quality
- Season/month
- Day of week
- User's historical success at similar conditions

## Phase 2: Basic ML Model Implementation

### 2.1 Model Architecture
**Approach**: Content-Based + Collaborative Filtering Hybrid

**Base Model**: Scikit-learn RandomForest or XGBoost
- **Reasons**: Interpretable, handles mixed features well, good baseline performance

**Alternative**: Simple Neural Network (TensorFlow/PyTorch)
- **Reasons**: Better for complex feature interactions

### 2.2 Implementation Structure
```
services/surfhub/ml/
├── __init__.py
├── models.py           # ML model classes
├── features.py         # Feature engineering
├── training.py         # Model training pipeline
├── inference.py        # Real-time predictions
├── evaluation.py       # Model evaluation metrics
└── data/
    ├── raw/           # Raw training data
    ├── processed/     # Feature matrices
    └── models/        # Trained model files
```

### 2.3 Training Pipeline
```python
# services/surfhub/ml/training.py
class SurfRecommendationTrainer:
    def __init__(self):
        self.feature_extractor = FeatureExtractor()
        self.model = RandomForestRegressor(n_estimators=100)
    
    def prepare_training_data(self):
        # Extract user-spot-rating triples
        # Generate features for each interaction
        # Handle cold start problem
    
    def train(self):
        # Fit model on user preferences
        # Validate with train/test split
        # Save model artifacts
```

## Phase 3: Integration & Deployment

### 3.1 Model Serving
**Integration Point**: Enhance existing `recommendation_service.py`

```python
# services/surfhub/surf/services.py
from ml.inference import SurfMLPredictor

class RecommendationService:
    def __init__(self):
        self.weather_service = WeatherServiceManager()
        self.ml_predictor = SurfMLPredictor()
    
    def get_ml_recommendations(self, user, limit=5):
        # Get ML-based recommendations
        # Fallback to rule-based if model unavailable
        # Combine with real-time conditions
```

### 3.2 Model Training Schedule
**Strategy**: Periodic retraining + Online learning

**Implementation**:
- **Daily**: Update user spot ratings based on new sessions
- **Weekly**: Retrain model with new data
- **Monthly**: Model evaluation and hyperparameter tuning

**Django Management Command**:
```bash
python manage.py train_recommendation_model
python manage.py evaluate_recommendation_model
```

## Phase 4: Evaluation & Optimization

### 4.1 Evaluation Metrics
**Offline Metrics**:
- RMSE for rating prediction
- Precision@K for recommendation ranking
- Coverage (% of spots recommended)
- Diversity (variety in recommendations)

**Online Metrics** (Future):
- Click-through rate on recommendations
- Session booking rate
- User engagement time

### 4.2 A/B Testing Framework
**Comparison**: Rule-based vs ML-based recommendations

**Metrics to Track**:
- User engagement with recommended spots
- Session satisfaction ratings
- Time spent on recommendation pages

## Implementation Timeline

### Week 1: Data Preparation
- [ ] Add UserSpotRating model
- [ ] Implement implicit rating calculation
- [ ] Create feature extraction pipeline
- [ ] Generate training dataset

### Week 2: Model Development
- [ ] Implement RandomForest baseline
- [ ] Add cross-validation
- [ ] Feature importance analysis
- [ ] Model serialization/deserialization

### Week 3: Integration
- [ ] Integrate with existing recommendation service
- [ ] Add fallback mechanisms
- [ ] Create management commands
- [ ] Add logging/monitoring

### Week 4: Testing & Optimization
- [ ] Unit tests for ML pipeline
- [ ] Performance optimization
- [ ] Documentation
- [ ] Deploy to staging

## Technical Considerations

### 4.1 Cold Start Problem
**New Users**: Use content-based filtering with spot features
**New Spots**: Use average ratings and similar spot characteristics

### 4.2 Scalability
**Current Scale**: ~6 spots, expected growth to 50-100 spots
**Solution**: In-memory models, periodic retraining sufficient

### 4.3 Model Interpretability
**Requirement**: Users should understand why spots are recommended
**Solution**: Feature importance visualization, rule explanations

## Success Criteria

### MVP Success Metrics
1. **Accuracy**: RMSE < 1.5 for user rating prediction
2. **Relevance**: Top-3 recommendations include user's preferred spots
3. **Performance**: Recommendations generated in <200ms
4. **Coverage**: Model recommends at least 80% of available spots

### Future Enhancements
1. **Deep Learning**: Embedding-based models for complex interactions
2. **Real-time Learning**: Online model updates
3. **Multi-objective**: Optimize for discovery + satisfaction
4. **External Data**: Surf reports, social media sentiment

## Dependencies

### Python Packages
```
# Add to services/surfhub/requirements.txt
scikit-learn==1.3.0
pandas==2.0.0
numpy==1.24.0
joblib==1.3.0  # Model serialization
```

### Infrastructure
- Periodic task scheduler (future: Celery)
- Model storage (local files initially)
- Logging infrastructure (already available)

## Conclusion

This plan provides a pragmatic approach to implementing ML recommendations while building on the existing solid foundation. The focus is on creating a working ML system that improves user experience while maintaining the robust persona-based UI that already exists.

The approach balances sophistication with maintainability, ensuring the system can evolve as more data becomes available.