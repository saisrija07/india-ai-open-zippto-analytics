# Zippto Night Owl

**Are Zippto's late-night (midnight to 4 AM) orders making or losing money?**

**[Live dashboard](https://india-ai-open-zippto-analytics.streamlit.app/)** · [Full report](report/Zippto_Night_Owl_report.md)

Built for AccioJob's India AI Open, Round 2 (Data Analyst, Build track).

## The answer

- A night order **loses ₹21.52**, while a day order earns ₹97.17 (contribution margin per order).
- Free night delivery raised orders by about 15% but lowered contribution margin, and the extra orders faded to zero by week 8.
- Gurugram and Hyderabad get too few night orders to cover the cost of keeping stores open.

**Suggestion:** stop free night delivery and test new fees in all four cities for 4 weeks: a ₹30 night fee (with ₹25 delivery waived at ₹500 or more) and a ₹15 small cart fee on orders under ₹200, day and night. Close Gurugram and Hyderabad if night delivery as a whole still does not break even.

## What was done

- **Cleaned** 340,249 raw rows down to 316,981 delivered orders: city spellings, timezones, duplicates, test orders and refunds.
- **Answered** the 12 business questions, with the query for each.
- **Worked out contribution margin** per order by night and day, city and hour band. It takes off rider, packaging and night store costs, so it is not net profit.
- **Tested the experiment:** whether the groups were random, the effect on orders, order value and margin, and whether it lasted.
- **Built a dashboard** with filters, drill-down, an order value chart, a step-by-step view of where one order's money goes, a city scorecard and a what-if simulator.
- **Forecast** night demand for the next 4 weeks, and the order value needed to break even (₹580 at night, against ₹476 today).
- **Proposed new fees** (₹30 night fee, free night delivery from ₹500, ₹15 small cart fee under ₹200) and estimated their effect.

## Dataset

[Download the dataset (zip)](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) from the contest. About 340,000 order rows over 16 weeks, with customer, store, rider, experiment and cost files. It is not stored in this repo.

## How to run

1. Unzip the dataset and put the files in `Datasets/`
2. Set up:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
3. Run the notebooks in order (01 to 04)
4. Build the dashboard data and open it:
   ```
   python dashboard/prepare_data.py
   streamlit run dashboard/app.py
   ```

## What is where

| Path | What it does |
|---|---|
| `notebooks/01_data_cleaning.ipynb` | Finds and fixes data problems |
| `notebooks/02_questions_and_margin.ipynb` | The 12 questions and contribution margin per order |
| `notebooks/03_experiment.ipynb` | The free delivery experiment |
| `notebooks/04_forecast.ipynb` | 4-week forecast, the new fee idea and the order value needed |
| `dashboard/app.py` | The dashboard page: filters, top numbers and tabs |
| `dashboard/tab_pages.py` | What each tab shows |
| `dashboard/night_plan.py` | Night delivery calculations |
| `dashboard/formats.py` | Colours, number formats and table headings |
| `dashboard/prepare_data.py` | Builds the data file the dashboard reads |
| `report/` | CFO memo and report |

## Cleaning, in short

City spellings mapped to 4 names, UTC times converted to IST, duplicate copies and test orders removed, refunds moved onto their original order, and only delivered orders kept.

Tools: Python, pandas, SciPy, statsmodels, Plotly, Streamlit, Claude code.
