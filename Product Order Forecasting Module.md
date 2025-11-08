# **Design Doc: Product Order Forecasting Module**

## **1\. Core Objective**

To design a function or module that provides a suggested order quantity for any given product (SKU) over a specified future time horizon (week, month, quarter, etc.).

The core goal is to **balance** inventory by forecasting demand based on historical sales data, accounting for trend and seasonality.

## **2\. The Core Forecasting Model: "Seasonal-Adjusted Velocity"**

We will design a model that is more intelligent than a simple average but less complex than a full-on machine-learning model. It's based on a simple, powerful concept:

**Forecast \= (Recent Trend) x (Historical Seasonality) x (Time Horizon)**

This breaks down into three key components:

1. **Recent Trend (or "Velocity"):** How has this product been selling *recently*? This tells us its current popularity.  
2. **Historical Seasonality:** How do sales for the *upcoming* period (e.g., December) *typically* compare to the "recent" period (e.g., Sep-Nov)? This adjusts for holidays, seasons, etc.  
3. **Time Horizon:** How many days are we forecasting for?

## **3\. Data Prerequisites (The "Input")**

Before any forecasting can happen, the module needs access to clean, historical data.

* **Required Data:** A historical ledger. This can be one of two types:  
  1. **Sales Ledger (Default):** (product\_id, date, quantity\_sold). This is the most common data but is capped by inventory.  
  2. **Demand Ledger (Ideal):** (product\_id, date, quantity\_demanded). This represents "true demand" and is not capped by inventory. Using this data solves the "Stockout Problem."  
* **Granularity:** Must be at the transaction level or at least aggregated by day.  
* **Format:** (product\_id, date, quantity)  
* **Historical Depth:** **At least 2-3 years** of data is required to accurately detect annual seasonality (e.g., to know what Christmas looks like).  
* Data Cleaning (CRITICAL):  
  Clean data must be complete, consistent, and representative of true demand. This is the "pre-processing" step required before the forecast can run.  
  * **1\. Requirement: Completeness (No Gaps)**  
    * **Problem:** The dataset is missing days. For example, if a product doesn't sell on Tuesday, no record is saved, instead of (Product\_A, Tuesday, 0).  
    * **Solution (Replacement): Imputation.** A pre-processing script MUST be run to "fill in the gaps." It must find all products, generate a full list of dates for their history, and for any missing date, insert a record with quantity \= 0\.  
  * **2\. Requirement: Correctness (No Outliers)**  
    * **Problem:** Data entry errors or non-repeatable events (e.g., a single customer buys 1000 units, but normal daily sales are \~10).  
    * **Solution (Replacement): Smoothing / Removal.** These outliers must be "smoothed." A simple method is to replace the outlier value (e.g., 1000\) with the 7-day average for that period.  
  * **3\. Requirement: Consistency (No Skew)**  
    * **Problem:** Data is skewed by known, non-repeating events like promotions (e.g., a "50% Off" sale causes a huge, artificial spike).  
    * **Solution (Replacement): Normalization.** This is advanced, but the data should be "normalized." For example, if the spike is known to be from a promotion, it could be smoothed like an outlier, or even "de-trended" (e.g., manually edited from 300 units down to 50 "normal" units). This is related to Caveat \#3.  
  * **4\. Requirement: Accuracy (Handling Stockouts)**  
    * **Problem:** The data shows sales, not demand. sales \= 0 could mean "no demand" or "no stock." The model can't tell the difference.  
    * **Solution (Replacement): Estimation.** This is the ideal "clean data" step, as described in Caveat \#1. The replacement is to use another data source (like inventory logs) to *estimate* true demand.  
      * **Rule:** If sales \== 0 AND inventory\_on\_hand \> 0, this is a true 0\.  
      * **Rule:** If sales \== 0 AND inventory\_on\_hand \== 0, this is a stockout. This 0 value MUST be replaced with an *estimated* value (e.g., the 30-day moving average) to re-create the "lost sales" demand.

## **4\. The Forecasting Function (The "Module")**

Here is the step-by-step logic for the function.

Function Signature (Conceptual):  
suggest\_order\_quantity(product\_id, forecast\_horizon, calculation\_mode)

* product\_id: The specific item to forecast (e.g., "SKU-12345").  
* forecast\_horizon: A string or value ("weekly", "monthly", "quarterly", "bi-annual", "annual").  
* calculation\_mode: A string, either "demand" or "sales". This tells the function which data source to use and ensures the logic is transparent.

### **Step 4.1: Forecasting Model Selection Logic (The "Gate")**

Before attempting to run the main forecast, the function MUST check the age and depth of the historical data for the given product\_id. This determines which forecasting model is appropriate.

The function will check for data in this specific order:

1. **Check for "Full Seasonal Data" (Ideal):**  
   * **Question:** Does this product have at least enough data to cover Period A\_LastYear and Period B\_LastYear? (e.g., at least 1 year \+ 90 days of history).  
   * **If YES:** Proceed with the **full "Seasonal-Adjusted Velocity" model** (Steps 1-4 as written).  
   * **If NO:** Proceed to Check 2\.  
2. **Check for "Recent Trend Data" (Fallback):**  
   * **Question:** Does this product have at least enough data to cover Period B? (e.g., at least 90 days of history).  
   * **If YES:** The system *can* take over, but only with a partial forecast. Proceed as follows:  
     * Execute **Step 1** (Define Time Periods).  
     * Execute **Step 2** (Calculate Recent Trend).  
     * **SKIP Step 3** (Seasonal Multiplier) entirely.  
     * Execute **Step 4**, but set the seasonal\_multiplier \= 1 (or just use demand\_forecast \= base\_forecast).  
     * This provides a **"Simple Moving Average"** forecast. It's not seasonally adjusted, but it's automated.  
   * **If NO:** Proceed to Check 3\.  
3. **Check for "Insufficient Data" (Manual Mode):**  
   * **Question:** Does the product have less than 90 days of data (or no data at all)?  
   * **If YES:** The module cannot produce a statistically reliable forecast.  
   * **Action:** The function must return a specific status, e.g., (forecast \= 0, status \= "INSUFFICIENT\_DATA").

This "gate" is the answer. The "take over" happens automatically:

* The day a product has 90 days of sales, it will **automatically switch** from "INSUFFICIENT\_DATA" to the "Simple Moving Average" forecast (Check 2).  
* The day a product has 1 year \+ 90 days of sales, it will **automatically switch** from "Simple Moving Average" to the "Full Seasonal" forecast (Check 1).

The calling application (e.g., your purchasing UI) should be built to check the status. If the status is "INSUFFICIENT\_DATA", it should show the "manual forecast" input box. Otherwise, it should show the forecast value returned by the function.

### **Step-by-Step Logic Breakdown:**

#### **Step 1: Define Time Periods**

First, the function translates the forecast\_horizon string into concrete dates.

* horizon\_days: (e.g., "monthly" \-\> 30 days, "quarterly" \-\> 91 days)  
* **Period A (The Forecast Window):**  
  * Start\_Date: Today  
  * End\_Date: Today \+ horizon\_days  
* **Period B (The Recent Trend Window):**  
  * Start\_Date: Today \- 90 days  
  * End\_Date: Today \- 1 day  
  * *(Note: 90 days is a good default, but this could be configurable).*

#### **Step 2: Calculate Recent Trend (Velocity)**

The function looks at Period B to see how the product is selling *right now*.

1. Fetch all data (using calculation\_mode to select either *demand* or *sales* records) for product\_id during **Period B**.  
2. Calculate total\_quantity\_period\_B \= Sum of all quantity (either sold or demanded).  
3. Calculate **recent\_daily\_velocity** \= total\_quantity\_period\_B / 90 (days in Period B).

*Example: If we sold 180 units in the last 90 days, our recent\_daily\_velocity is 2.0 units/day.*

#### **Step 3: Calculate Historical Seasonality (The "Magic")**

This is the most important step. We compare the *forecast window* to the *recent trend window*, but using **last year's data** to find the relationship.

1. **Define Last Year's Periods:**  
   * **Period A\_LastYear** (The forecast window, one year ago)  
   * **Period B\_LastYear** (The recent trend window, one year ago)  
2. **Calculate Last Year's Velocities:**  
   * Fetch all data (using calculation\_mode) for product\_id during **Period A\_LastYear**.  
   * Calculate total\_quantity\_A\_last\_year.  
   * Calculate velocity\_A\_last\_year \= total\_quantity\_A\_last\_year / horizon\_days.  
   * Fetch all data (using calculation\_mode) for product\_id during **Period B\_LastYear**.  
   * Calculate total\_quantity\_B\_last\_year.  
   * Calculate velocity\_B\_last\_year \= total\_quantity\_B\_last\_year / 90 (days in Period B).  
3. **Find the Multiplier:**  
   * **seasonal\_multiplier** \= velocity\_A\_last\_year / velocity\_B\_last\_year

\*Example: We want to forecast for December (a "monthly" 30-day forecast).

* Period A \= Dec 1 \- Dec 30\. Period B \= Sep 1 \- Nov 29 (90 days).  
* Last year, we sold 1.5 units/day in Sep-Nov (velocity\_B\_last\_year).  
* But in December (velocity\_A\_last\_year), we sold 3.0 units/day.  
* Our **seasonal\_multiplier** \= 3.0 / 1.5 \= 2.0.  
* This tells the model: "December is typically twice as busy as the fall."

#### **Step 4: Calculate the Final Forecast**

Now we combine everything.

1. base\_forecast \= recent\_daily\_velocity \* horizon\_days  
   (e.g., 2.0 units/day \* 30 days \= 60 units)  
2. demand\_forecast \= base\_forecast \* seasonal\_multiplier  
   (e.g., 60 units \* 2.0 \= 120 units)

This demand\_forecast (120 units) is the module's core output. It's the "best guess" at how many units will be sold.

## **5\. From Forecast to Suggestion: Adding Safety Stock**

A forecast is just an average. You will be wrong 50% of the time (either too high or too low). To prevent "under-stocking" (lost sales), you **must** add a buffer.

**Suggested Order \= Demand Forecast \+ Safety Stock**

* **Simple Method:** Safety Stock \= Demand Forecast \* 0.25 (i.e., add 25%). This is simple but arbitrary.  
* **Better Method (Recommended):**  
  1. Calculate the **volatility** of the product (e.g., standard deviation of daily sales).  
  2. Safety Stock \= Volatility \* Z-Score (A Z-Score of 1.65 gives you a 95% "service level," meaning you'll only stock out 5% of the time).  
  3. This is more complex but far more accurate.

For your module, you could start with a simple percentage (e.g., 20%) and make it configurable.

## **6\. Handling the Different Time Horizons**

The beauty of this model is that it works for all your requested horizons without changing the logic. The function just calculates horizon\_days and the logic for Period A and Period B (and their last-year counterparts) automatically scales.

* **Weekly:** horizon\_days \= 7  
* **Monthly:** horizon\_days \= 30  
* **Quarterly:** horizon\_days \= 91  
* **Bi-Annual:** horizon\_days \= 182  
* **Annual:** horizon\_days \= 365

## **7\. Critical Limitations & Caveats (The "Gotchas")**

This module is powerful, but you must be aware of its weaknesses.

1. **The "Stockout" Problem:** This is the \#1 enemy of forecasting. If you ran out of stock last December, your sales data shows 0\. The model will interpret this as "zero demand" and will forecast 0 for this December. This is wrong.  
   * **Solution:** The ideal solution is to use calculation\_mode \= "demand" and provide the "true demand" data (as we discussed). If "true demand" data is not available, the "clean data" **Requirement \#4 (Handling Stockouts)** must be used as a replacement.  
2. **New Products:** If a product is less than 1-2 years old, this model won't work. You have no seasonal\_multiplier to calculate.  
   * **Solution:** This is now handled explicitly by the **"Step 4.1: Forecasting Model Selection Logic"**. The system will automatically fall back to a simpler "moving average" forecast until enough seasonal data is available. For brand-new products with no data, the function will return an "INSUFFICIENT\_DATA" status, signaling the need for a manual forecast.  
3. **Promotions & Events:** If you had a massive "50% Off" sale last November, the recent\_daily\_velocity will be artificially high, and your forecast will be too optimistic.  
   * **Solution:** The sales data needs to be "cleaned" to remove promotional spikes (see **Requirement \#3** in the "Data Cleaning" section), or the module needs an additional input like planned\_promotions to adjust its forecast up or down.