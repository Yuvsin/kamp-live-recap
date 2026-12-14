# KAMP Live Recap

A Streamlit dashboard for the KAMP challenge CSV. It shows GMV for all 18 ten-minute blocks, the top three products, and an interactive next-stream planner with a downloadable host cue card.

The sample totals **$42,124.45 GMV** across **1,800 valid orders**, with an **average order value of $23.40**.

## Run locally

Use Python 3.11 or newer. In Windows PowerShell, run these commands from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS or Linux, use `.venv/bin/python` in the last two commands.

## Calculation and cleaning

- GMV is quantity × unit price − discount, computed in cents. The discount is assumed to apply once per order. Average order value is GMV divided by valid orders.
- Keep completed orders with usable data. Drop duplicate rows and exclude test orders, cancellations, refunds, conflicting order IDs, and rows with missing or invalid required values. Recover recognizable price, status, and timestamp formats.
- Use the 7–10 p.m. Eastern stream window. Orders on a 10-minute boundary enter the new block, and empty blocks stay visible. The cleaning report shows how many rows were excluded and why.


I laid out the calculation rules by grouping sales into 10-minute blocks, counting completed orders, excluding cancellations from GMV, and ranking products by sales after discounts.  
AI wrote most of the Python, Pandas, and Streamlit code that applied those rules, handled messy rows, and turned the results into a dashboard with an interactive host planner.  
I reviewed the dashboard in my browser, caught a scrolling issue, and directed a layout change so reviewers could reach all 18 intervals by scrolling the page.
