import uvicorn
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Literal, Dict, Optional
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# --- 1. FastAPI App Setup ---
app = FastAPI(
    title="Demand Forecasting API",
    description="An API to forecast product demand based on historical sales.",
    version="1.0.0"
)

# --- 2. Mock Data Generation ---
# In a real app, this data would come from your database.
# We create mock data to make this file runnable and testable.

def generate_mock_data() -> pd.DataFrame:
    """Generates a realistic mock sales/demand dataset as a pandas DataFrame."""
    print("Generating mock data...")
    today = datetime.now()
    
    # Helper to create seasonal sales
    def create_sales_history(start_date, days, base_sales, seasonality_factor):
        dates = pd.date_range(start_date, periods=days, freq='D')
        # Simulate weekday/weekend and seasonality
        sales = np.random.randint(base_sales, base_sales + 5, size=days)
        sales = sales + (np.sin(np.arange(days) * (np.pi / 182.5)) * seasonality_factor).astype(int) # 6-month cycle
        sales = sales + (dates.month == 12) * base_sales * 1.5 # December spike
        sales[dates.dayofweek >= 5] = sales[dates.dayofweek >= 5] * 0.8 # Lower weekend sales
        sales = np.clip(sales, 0, None).astype(int)
        
        # Intentionally create gaps (missing days)
        df = pd.DataFrame({'date': dates, 'quantity': sales})
        df = df.sample(frac=0.9) # Drop 10% of records to test imputation
        return df

    # Product 1: 3+ years of data (for full seasonal model)
    df_full = create_sales_history(today - timedelta(days=3*365), 3*365, 50, 20)
    df_full['product_id'] = 'SKU-FULL-123'
    
    # Product 2: 6 months of data (for simple moving average)
    df_partial = create_sales_history(today - timedelta(days=180), 180, 20, 5)
    df_partial['product_id'] = 'SKU-PARTIAL-456'

    # Product 3: 1 week of data (for insufficient data)
    df_new = create_sales_history(today - timedelta(days=7), 7, 10, 1)
    df_new['product_id'] = 'SKU-NEW-789'
    
    # Product 4: Outlier data
    df_outlier = create_sales_history(today - timedelta(days=3*365), 3*365, 30, 10)
    df_outlier['product_id'] = 'SKU-OUTLIER-001'
    # Add a "fat finger" outlier
    if not df_outlier.empty:
        outlier_index = df_outlier.index[len(df_outlier) // 2]
        df_outlier.loc[outlier_index, 'quantity'] = 5000 
    
    # Combine all data
    final_df = pd.concat([df_full, df_partial, df_new, df_outlier], ignore_index=True)
    final_df['date'] = pd.to_datetime(final_df['date'])
    
    print(f"Mock data generated with {len(final_df)} records.")
    return final_df

# Load mock data into memory
# In a real app, you would query your DB inside the endpoint
RAW_DATA = generate_mock_data()

# --- 3. Data Cleaning Module (Epic 1) ---

def clean_data(product_id: str) -> Optional[pd.DataFrame]:
    """
    Implements data cleaning steps from Project_Forecast.md, Section 3.
    """
    
    # 1. Filter data for the specific product
    df = RAW_DATA[RAW_DATA['product_id'] == product_id].copy()
    if df.empty:
        return None
        
    df = df.set_index('date').sort_index()
    
    # --- Req 3.1: Completeness (No Gaps) ---
    # Resample to daily frequency ('D'), filling missing days with 0.
    # This is Task 1.1 from our backlog.
    min_date = df.index.min()
    max_date = datetime.now()
    full_date_range = pd.date_range(start=min_date, end=max_date, freq='D')
    
    df = df.reindex(full_date_range, fill_value=0)
    df['quantity'] = df['quantity'].astype(int)
    
    # --- Req 3.2: Correctness (No Outliers) ---
    # This is Task 1.2. We use a 7-day rolling average to find and cap outliers.
    # We replace any value > 3 standard deviations above the 30-day rolling mean.
    rolling_mean = df['quantity'].rolling(window=30, center=True, min_periods=1).mean()
    rolling_std = df['quantity'].rolling(window=30, center=True, min_periods=1).std()
    
    # Define outlier threshold
    outlier_threshold = rolling_mean + (3 * rolling_std)
    
    # Find outliers
    is_outlier = df['quantity'] > outlier_threshold
    
    # Replace outliers with the rolling mean
    df.loc[is_outlier, 'quantity'] = rolling_mean[is_outlier].astype(int)
    
    # --- Req 3.3 & 3.4 (Promotions & Stockouts) ---
    # This is a placeholder. In a real app, this logic would be much more complex,
    # requiring joins with inventory or promotion tables.
    # For now, our "imputation" and "smoothing" are the main cleaning steps.
    
    return df

# --- 4. Forecasting Module (Epic 2) ---

# Define time horizons
HORIZON_DAYS_MAP = {
    "weekly": 7,
    "monthly": 30,
    "quarterly": 91,
    "bi-annual": 182,
    "annual": 365
}

class ForecastResponse(BaseModel):
    product_id: str
    status: str
    forecast_horizon: str
    calculation_mode: str
    demand_forecast: float
    safety_stock: float
    suggested_order: float
    message: Optional[str] = None

@app.get("/api/v1/forecast/{product_id}", response_model=ForecastResponse)
def suggest_order_quantity(
    product_id: str,
    forecast_horizon: Literal["weekly", "monthly", "quarterly", "bi-annual", "annual"] = "monthly",
    calculation_mode: Literal["demand", "sales"] = "demand"
):
    """
    Main forecasting endpoint. Implements logic from Project_Forecast.md.
    """
    
    # --- 0. Data Cleaning ---
    df = clean_data(product_id)
    today = datetime.now().normalize()
    
    # --- 1. Step 4.1: Forecasting Model Selection Logic (The "Gate") ---
    
    # 1.1. Check for "Insufficient Data" (Manual Mode)
    if df is None or df.empty:
        return ForecastResponse(
            product_id=product_id, status="INSUFFICIENT_DATA",
            forecast_horizon=forecast_horizon, calculation_mode=calculation_mode,
            demand_forecast=0, safety_stock=0, suggested_order=0,
            message=f"No data found for product {product_id}."
        )
    
    # Check data history depth
    first_sale_date = df.index.min()
    days_of_history = (today - first_sale_date).days
    
    # 90 days required for "Recent Trend"
    min_days_for_simple = 90
    # 1 year + 90 days required for "Seasonal"
    min_days_for_seasonal = 365 + 90 
    
    model_status = ""
    
    if days_of_history < min_days_for_simple:
        return ForecastResponse(
            product_id=product_id, status="INSUFFICIENT_DATA",
            forecast_horizon=forecast_horizon, calculation_mode=calculation_mode,
            demand_forecast=0, safety_stock=0, suggested_order=0,
            message=f"Product requires at least {min_days_for_simple} days of history. Has {days_of_history}."
        )
    
    # --- 2. Step 1: Define Time Periods ---
    try:
        horizon_days = HORIZON_DAYS_MAP[forecast_horizon]
    except KeyError:
        raise HTTPException(status_code=400, detail="Invalid forecast_horizon.")
        
    # Period A (The Forecast Window)
    period_A_start = today
    period_A_end = today + timedelta(days=horizon_days - 1)
    
    # Period B (The Recent Trend Window)
    period_B_days = 90
    period_B_start = today - timedelta(days=period_B_days)
    period_B_end = today - timedelta(days=1)
    
    # --- 3. Step 2: Calculate Recent Trend (Velocity) ---
    period_B_data = df.loc[period_B_start:period_B_end]
    total_quantity_period_B = period_B_data['quantity'].sum()
    recent_daily_velocity = total_quantity_period_B / period_B_days
    
    # --- 4. Step 3: Calculate Historical Seasonality ---
    
    # Default to 1 (no seasonal adjustment)
    seasonal_multiplier = 1.0
    
    # Check if we have enough data for a seasonal forecast
    if days_of_history >= min_days_for_seasonal:
        model_status = "Full Seasonal"
        
        # Define Last Year's Periods
        period_A_start_last_year = period_A_start - timedelta(days=365)
        period_A_end_last_year = period_A_end - timedelta(days=365)
        
        period_B_start_last_year = period_B_start - timedelta(days=365)
        period_B_end_last_year = period_B_end - timedelta(days=365)
        
        # Calculate Last Year's Velocities
        period_A_last_year_data = df.loc[period_A_start_last_year:period_A_end_last_year]
        total_quantity_A_last_year = period_A_last_year_data['quantity'].sum()
        velocity_A_last_year = total_quantity_A_last_year / horizon_days
        
        period_B_last_year_data = df.loc[period_B_start_last_year:period_B_end_last_year]
        total_quantity_B_last_year = period_B_last_year_data['quantity'].sum()
        velocity_B_last_year = total_quantity_B_last_year / period_B_days
        
        # Find the Multiplier
        if velocity_B_last_year > 0:
            seasonal_multiplier = velocity_A_last_year / velocity_B_last_year
        else:
            # Avoid division by zero if last year's trend window was 0
            seasonal_multiplier = 1.0 
            
    else:
        # Fallback to "Simple Moving Average"
        model_status = "Simple Moving Average"
        seasonal_multiplier = 1.0

    # --- 5. Step 4: Calculate the Final Forecast ---
    base_forecast = recent_daily_velocity * horizon_days
    demand_forecast = base_forecast * seasonal_multiplier
    
    # --- 6. Step 5: From Forecast to Suggestion (Safety Stock) ---
    # Using "Simple Method" (Task 3.1) - 20% buffer
    # In a real app, you'd use the "Better Method" (Std. Dev * Z-Score)
    safety_stock_multiplier = 0.20 
    safety_stock = demand_forecast * safety_stock_multiplier
    
    # Final Suggestion
    suggested_order = demand_forecast + safety_stock
    
    return ForecastResponse(
        product_id=product_id,
        status=model_status,
        forecast_horizon=forecast_horizon,
        calculation_mode=calculation_mode,
        demand_forecast=round(demand_forecast, 2),
        safety_stock=round(safety_stock, 2),
        suggested_order=round(suggested_order, 2),
        message=f"Forecast based on {days_of_history} days of history."
    )

# --- 5. Run the API ---
if __name__ == "__main__":
    print("--- Starting FastAPI Forecasting Server ---")
    print("To test, open your browser to:")
    print("http://127.0.0.1:8000/docs")
    print("\nExample Test URLs:")
    print("1. Full Seasonal: http://127.0.0.1:8000/api/v1/forecast/SKU-FULL-123?forecast_horizon=monthly")
    print("2. Simple Average: http://127.0.0.1:8000/api/v1/forecast/SKU-PARTIAL-456?forecast_horizon=monthly")
    print("3. Insufficient Data: http://127.0.0.1:8000/api/v1/forecast/SKU-NEW-789?forecast_horizon=monthly")
    print("4. Outlier Test: http://127.0.0.1:8000/api/v1/forecast/SKU-OUTLIER-001?forecast_horizon=monthly")
    
    uvicorn.run("forecasting_api:app", host="127.0.0.1", port=8000, reload=True)