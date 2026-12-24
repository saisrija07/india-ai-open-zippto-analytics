"""Builds the small file the dashboard reads. Run after 01_data_cleaning.ipynb."""
import json
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parent.parent
orders = pd.read_csv(root / 'cleaned_data/orders_clean.csv', parse_dates=['created_at_ist'])
assigned = pd.read_csv(root / 'Datasets/experiment_assignment.csv')
rider_cost = pd.read_csv(root / 'Datasets/cost_rider_by_hour.csv').set_index('hour')['rider_cost_per_order']
costs = json.loads((root / 'Datasets/cost_sheet.json').read_text())

# margin per order, worked out the same way as in notebook 02
revenue = costs['gross_margin_on_goods'] * (orders['gmv'] - orders['discount']) + orders['delivery_fee']
margin = revenue - orders['hour_ist'].map(rider_cost) - costs['packaging_cost_per_order']

# night store cost is split over the orders of that store on that night
night = orders['is_night'] & orders['since_launch']
per_store_night = orders[night].groupby(['store_id', orders['created_at_ist'].dt.date])['order_id'].transform('size')
store_cost = pd.Series(0.0, index=orders.index)
store_cost.loc[night] = costs['night_store_cost_per_store_per_night_inr'] / per_store_night
margin -= store_cost

data = pd.DataFrame({
    'week': orders['week_no'],
    'city': orders['city'],
    'store': orders['store_id'],
    'hour': orders['hour_ist'],
    'hour_band': orders['hour_band'],
    'group': orders['customer_id'].map(assigned.set_index('customer_id')['experiment_group']),
    # plain numbers instead of customer ids, only needed for the repeat rate
    'customer': pd.factorize(orders['customer_id'])[0],
    'gmv': orders['gmv'],
    'net_gmv': orders['net_gmv'],
    # the parts of the margin, for the build-up chart
    'revenue': revenue.round(4),
    'rider_cost': orders['hour_ist'].map(rider_cost),
    'packaging_cost': float(costs['packaging_cost_per_order']),
    'store_cost': store_cost.round(4),
    'margin': margin.round(4),
    'margin_after_refunds': (margin - orders['refund_amount']).round(4),
    'on_time': orders['on_time'],
})
assert data.notna().all().all()

data.to_parquet(root / 'dashboard/dashboard_data.parquet', index=False)
# how many customers were put in each group, including those who never ordered
customers = pd.read_csv(root / 'Datasets/customers.csv')
users = assigned.merge(customers, on='customer_id').groupby(['experiment_group', 'city']).size()
users.rename('users').reset_index().rename(columns={'experiment_group': 'group'}).to_csv(
    root / 'dashboard/assigned_users.csv', index=False)

print(len(data), 'orders saved')
