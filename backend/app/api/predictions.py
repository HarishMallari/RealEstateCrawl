"""
Prediction API endpoints — price forecasts with confidence intervals.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_async_session
from app.models.prediction import PricePrediction, ModelMetadata
from app.models.locality import Locality
from app.api.schemas import PredictionRequest, PredictionResponse, PredictionListResponse
from app.pipeline.locality_normalizer import get_normalizer

router = APIRouter(prefix="/predictions")


@router.get("", response_model=PredictionListResponse)
async def list_predictions(
    locality: Optional[str] = None,
    horizon_months: Optional[int] = None,
    property_type: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
):
    """List available price predictions."""
    query = select(PricePrediction).join(Locality).order_by(PricePrediction.prediction_date.desc())

    if locality:
        normalizer = get_normalizer()
        canonical, _, _ = normalizer.normalize(locality)
        if canonical:
            query = query.where(Locality.canonical_name == canonical)

    if horizon_months:
        query = query.where(PricePrediction.horizon_months == horizon_months)

    if property_type:
        query = query.where(PricePrediction.property_type == property_type)

    result = await session.execute(query.limit(limit))
    predictions = result.scalars().all()

    responses = []
    for p in predictions:
        loc = await session.get(Locality, p.locality_id)
        responses.append(PredictionResponse(
            locality=loc.canonical_name if loc else "Unknown",
            property_type=p.property_type.value if p.property_type else None,
            bhk_type=p.bhk_type,
            horizon_months=p.horizon_months,
            current_price_per_sqft=p.current_price_per_sqft,
            predicted_price_per_sqft=p.predicted_price_per_sqft,
            appreciation_pct=p.appreciation_pct,
            confidence_lower=p.confidence_lower,
            confidence_upper=p.confidence_upper,
            confidence_level=p.confidence_level,
            metro_impact_score=p.metro_impact_score,
            it_corridor_score=p.it_corridor_score,
            infra_pipeline_score=p.infra_pipeline_score,
            prediction_date=p.prediction_date,
            model_name=None,
        ))

    return PredictionListResponse(predictions=responses)


@router.post("/forecast", response_model=PredictionResponse)
async def forecast_price(
    request: PredictionRequest,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Generate a price forecast for a specific locality.
    Returns predicted price with confidence intervals.
    """
    normalizer = get_normalizer()
    canonical, zone, confidence = normalizer.normalize(request.locality)

    if not canonical:
        raise HTTPException(status_code=404, detail=f"Locality '{request.locality}' not found")

    # Find existing prediction
    loc_result = await session.execute(
        select(Locality).where(Locality.canonical_name == canonical)
    )
    locality = loc_result.scalar_one_or_none()
    if not locality:
        raise HTTPException(status_code=404, detail="Locality not found in database")

    pred_query = (
        select(PricePrediction)
        .where(PricePrediction.locality_id == locality.id)
        .where(PricePrediction.horizon_months == request.horizon_months)
    )

    if request.property_type:
        pred_query = pred_query.where(PricePrediction.property_type == request.property_type)
    if request.bhk_type:
        pred_query = pred_query.where(PricePrediction.bhk_type == request.bhk_type)

    pred_query = pred_query.order_by(PricePrediction.prediction_date.desc()).limit(1)

    result = await session.execute(pred_query)
    prediction = result.scalar_one_or_none()

    if not prediction:
        # Trigger on-demand prediction
        from app.ml.predictor import PricePredictor
        predictor = PricePredictor()
        prediction_data = await predictor.predict(
            locality_name=canonical,
            property_type=request.property_type,
            bhk_type=request.bhk_type,
            horizon_months=request.horizon_months,
            session=session,
        )
        if prediction_data:
            return PredictionResponse(**prediction_data)
        raise HTTPException(status_code=404, detail="Insufficient data for prediction")

    return PredictionResponse(
        locality=canonical,
        property_type=prediction.property_type.value if prediction.property_type else None,
        bhk_type=prediction.bhk_type,
        horizon_months=prediction.horizon_months,
        current_price_per_sqft=prediction.current_price_per_sqft,
        predicted_price_per_sqft=prediction.predicted_price_per_sqft,
        appreciation_pct=prediction.appreciation_pct,
        confidence_lower=prediction.confidence_lower,
        confidence_upper=prediction.confidence_upper,
        confidence_level=prediction.confidence_level,
        metro_impact_score=prediction.metro_impact_score,
        it_corridor_score=prediction.it_corridor_score,
        infra_pipeline_score=prediction.infra_pipeline_score,
        prediction_date=prediction.prediction_date,
    )


@router.get("/models")
async def list_models(
    session: AsyncSession = Depends(get_async_session),
):
    """List all trained ML models with their performance metrics."""
    result = await session.execute(
        select(ModelMetadata).order_by(ModelMetadata.trained_at.desc())
    )
    models = result.scalars().all()
    return {
        "models": [
            {
                "id": str(m.id),
                "name": m.model_name,
                "type": m.model_type,
                "version": m.version,
                "mae": m.mae,
                "rmse": m.rmse,
                "mape": m.mape,
                "r2_score": m.r2_score,
                "training_samples": m.training_samples,
                "trained_at": m.trained_at.isoformat(),
                "is_active": m.is_active,
            }
            for m in models
        ]
    }
