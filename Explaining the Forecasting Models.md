# **Explaining the Forecasting Models**

The forecasting module uses two main automated models. The one it chooses depends *entirely* on how much historical data your product has.

1. **"Simple Moving Average"** (For newer products)  
2. **"Full Seasonal"** (For mature products)

## **1\. Simple Moving Average (The "Newer Product" Forecast)**

This model is used when a product has some history (e.g., \> 90 days) but **less than one year** of history.

Because the system can't see what happened "last year," it can't know about seasonality. Its only option is to assume the future will look just like the recent past.

* **Logic:** Forecast \= Recent Trend \* Time Horizon  
* **Best Use:** Stable products with no seasonality, or for any product that is less than a year old.  
* **Weakness:** It will be very wrong during a high or low season.

## **2\. Full Seasonal (The "Mature Product" Forecast)**

This is the "smart" model, used when a product has **at least 1 year \+ 90 days** of history.

It can compare the upcoming season to the recent past, using *last year's data* as a guide. It "learns" the rhythm of your business.

* **Logic:** Forecast \= (Recent Trend \* Time Horizon) \* Seasonal Multiplier  
* **Best Use:** Any product with a sales history over one year. It automatically adjusts for holidays, seasons, and lulls.

## **3\. Example 1: Forecasting for a HIGH-DEMAND Month (December)**

Let's assume today is **December 1st** and we want a **monthly** forecast.

* **Recent Trend (Period B):** We look at Sep, Oct, Nov. We find we sold **2.0 units/day**.  
* **Forecast Window (Period A):** The month of December.

### **Simple Moving Average**

(The system has no "last year" data.)

1. **Recent Trend:** 2.0 units/day  
2. **Seasonal Multiplier:** (Doesn't exist) \= **1.0**  
3. Calculation:  
   (2.0 units/day \* 30 days) \* 1.0  
4. **Final Forecast: 60 units**

### **Full Seasonal**

(The system has 3+ years of data.)

1. **Recent Trend:** 2.0 units/day  
2. **Historical Seasonality:**  
   * Last Year's Trend (Sep-Nov): 1.5 units/day  
   * Last Year's Sales (December): 3.0 units/day  
   * Seasonal Multiplier \= 3.0 / 1.5 \= **2.0**  
3. Calculation:  
   (2.0 units/day \* 30 days) \* 2.0  
4. **Final Forecast: 120 units**

**Conclusion:** The "Simple" model would have caused you to be under-stocked by 60 units. The "Full Seasonal" model correctly saw the holiday rush coming and doubled the forecast.

## **4\. Example 2: Forecasting for a LOW-DEMAND Month (February)**

Now, let's assume today is **February 1st** and we want a **monthly** forecast.

* **Recent Trend (Period B):** We look at Nov, Dec, Jan. Because of the holiday rush, our recent trend is very high. Let's say we sold **4.0 units/day**.  
* **Forecast Window (Period A):** The month of February (28 days).

### **Simple Moving Average**

(The system has no "last year" data.)

1. **Recent Trend:** 4.0 units/day  
2. **Seasonal Multiplier:** (Doesn't exist) \= **1.0**  
3. Calculation:  
   (4.0 units/day \* 28 days) \* 1.0  
4. **Final Forecast: 112 units**

### **Full Seasonal**

(The system has 3+ years of data.)

1. **Recent Trend:** 4.0 units/day  
2. **Historical Seasonality:**  
   * Last Year's Trend (Nov-Jan): 3.8 units/day (High holiday sales)  
   * Last Year's Sales (February): 1.9 units/day (Post-holiday lull)  
   * Seasonal Multiplier \= 1.9 / 3.8 \= **0.5**  
3. Calculation:  
   (4.0 units/day \* 28 days) \* 0.5  
4. **Final Forecast: 56 units**

**Conclusion:** This is the opposite problem. The "Simple" model was tricked by the high holiday sales and would have caused you to *over-stock* by 56 units. The "Full Seasonal" model correctly knew that February is a slow month (multiplier \= 0.5) and cut the forecast in half, saving you from buying inventory that won't sell.

