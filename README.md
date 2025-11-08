# **Demand Forecasting API**

This project is a complete, self-contained Python API for forecasting product demand. It implements a "Seasonal-Adjusted Velocity" model to provide intelligent, automated order suggestions.

The backend is built with **FastAPI** and **Pandas**, making it both high-performance and excellent at time-series analysis.

This repository includes not only the running application but also the complete design and planning documentation.

## **Core Features**

* **Seasonal Forecasting:** Automatically adjusts for seasonality (e.g., high-demand holidays, low-demand lulls) for mature products.  
* **Automatic Model Selection:** The API automatically selects the right model:  
  * **Full Seasonal:** For products with \> 1 year of history.  
  * **Simple Moving Average:** For products with 90 days to 1 year of history.  
  * **Insufficient Data:** For brand-new products.  
* **Data Cleaning:** The API automatically cleans the data on-the-fly, handling missing days (imputation) and "fat-finger" data entry errors (outlier smoothing).  
* **Configurable Horizons:** Get forecasts for a week, month, quarter, bi-annual, or full year.  
* **Safety Stock:** Includes a simple safety stock calculation to turn a "forecast" into a "suggested order."

## **Project Documents**

This repository contains all the design-phase documents that led to the final script:

1. **Project\_Forecast.md**: The complete technical design document for the forecasting module. It details the core logic, data requirements, and "gotchas."  
2. **forecasting\_models\_explained.md**: A high-level explanation of the different forecasting models ("Full Seasonal" vs. "Simple Moving Average") with clear, side-by-side examples.

## **Technology Stack**

* **Python 3.x**  
* **FastAPI:** For creating the high-performance web server.  
* **Pandas:** For all time-series data manipulation and analysis.  
* **Numpy:** For numerical operations.  
* **Uvicorn:** As the ASGI server to run FastAPI.

## **How to Run the Project**

This project is fully self-contained and uses mock data, so you can run it immediately.

### **1\. Installation**

You will need the following Python libraries. You can install them via pip:

pip install fastapi "uvicorn\[standard\]" pandas numpy

### **2\. Run the Server**

From your terminal, simply run the main Python script:

python forecasting\_api.py

The server will start, and you will see a message in your console:

\--- Starting FastAPI Forecasting Server \---  
To test, open your browser to:  
\[http://127.0.0.1:8000/docs\](http://127.0.0.1:8000/docs)  
...

## **How to Use the API**

Once the server is running, the easiest way to use it is with the built-in documentation.

1. Open **http://127.0.0.1:8000/docs** in your browser.  
2. You will see the FastAPI interactive documentation. Click the /api/v1/forecast/{product\_id} endpoint to expand it.  
3. Click "Try it out" and use one of the mock product\_ids to get a live forecast.

### **Example Test URLs**

You can also paste these URLs directly into your browser to test all the scenarios:

* Full Seasonal Model:  
  http://127.0.0.1:8000/api/v1/forecast/SKU-FULL-123?forecast\_horizon=monthly  
* Simple Moving Average Model:  
  http://127.0.0.1:8000/api/v1/forecast/SKU-PARTIAL-456?forecast\_horizon=monthly  
* Insufficient Data Test:  
  http://127.0.0.1:8000/api/v1/forecast/SKU-NEW-789?forecast\_horizon=monthly  
* Outlier Cleaning Test:  
  http://127.0.0.1:8000/api/v1/forecast/SKU-OUTLIER-001?forecast\_horizon=monthly

