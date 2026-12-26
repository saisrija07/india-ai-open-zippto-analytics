# Zippto Night Owl

Are Zippto's midnight to 4 AM orders making or losing money?

## Run it

1. Download the dataset from the problem statement and put the files in `Datasets/`
2. Set up:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
3. Run `notebooks/01_data_cleaning.ipynb`. It creates `cleaned_data/orders_clean.csv`
4. Run `notebooks/02_questions_and_margin.ipynb` for the 12 questions and margin per order
5. Run `notebooks/03_experiment.ipynb` for the free delivery experiment
6. Run `notebooks/04_forecast.ipynb` for the 4-week night demand forecast (bonus)
7. Run `python dashboard/prepare_data.py` to build the dashboard data
8. Run `streamlit run dashboard/app.py` to open the dashboard

## Cleaning, in short

- City spellings mapped to 4 names
- UTC times converted to IST
- Duplicate copies and test orders removed
- Refunds moved onto their original order
- Only delivered orders kept
- Checked against the customer, store, rider, experiment and cost files
