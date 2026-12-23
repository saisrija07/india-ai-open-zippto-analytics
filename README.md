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

## Cleaning, in short

- City spellings mapped to 4 names
- UTC times converted to IST
- Duplicate copies and test orders removed
- Refunds moved onto their original order
- Only delivered orders kept
