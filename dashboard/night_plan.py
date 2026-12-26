"""Night delivery: what to do, and what the next 4 weeks look like."""
import pandas as pd

STORE_COST = 2300   # per night store per night
PAID_FEE = 25       # night delivery fee paid by the control group
STORES = 4          # night stores in each city
NIGHTS = 56         # 8 weeks since launch


def city_base(night, users):
    """One row per city, from the 8 weeks of night orders since launch."""
    night = night.copy()
    # margin if the store cost is left out, needed to work out break-even
    night['before_store'] = night['margin'] + night['store_cost']
    city = night.groupby('city').agg(orders=('margin', 'size'), margin=('margin', 'mean'),
                                     before_store=('before_store', 'mean'))

    # control customers paid the fee, so they show what happens if everyone pays it
    paid = night[night['group'] == 'control'].groupby('city')
    control_users = users[users['group'] == 'control'].groupby('city')['users'].sum()
    all_users = users.groupby('city')['users'].sum()
    city['paid_orders'] = paid.size() / control_users * all_users
    city['paid_before_store'] = paid['before_store'].mean()
    return city


def scorecard(city):
    """Keep, fix or close night delivery in each city."""
    card = pd.DataFrame(index=city.index)
    card['margin_per_order'] = city['margin']
    card['orders_per_store_night'] = city['orders'] / (STORES * NIGHTS)
    card['break_even_orders'] = STORE_COST / city['before_store']
    card['extra_orders_needed_%'] = (card['break_even_orders'] / card['orders_per_store_night'] - 1) * 100

    # everyone starts as Close, then the better cities are upgraded
    card['verdict'] = 'Close'
    card.loc[card['orders_per_store_night'] >= 0.8 * card['break_even_orders'], 'verdict'] = 'Fix'
    card.loc[card['margin_per_order'] >= 0, 'verdict'] = 'Keep'
    return card.reset_index()


def simulate(city, fee, lift, rider_change, store_cost):
    """Profit per city over 8 weeks if everyone paid `fee` for night delivery.

    lift = % more orders when delivery is free instead of ₹25 (from the experiment).
    Other fees are read off the straight line through those two points.
    """
    orders = city['paid_orders'] * (1 + lift / 100 * (PAID_FEE - fee) / PAID_FEE)
    per_order = city['paid_before_store'] - PAID_FEE + fee - rider_change
    profit = orders * per_order - STORES * NIGHTS * store_cost
    return pd.DataFrame({'orders': orders, 'profit': profit}).reset_index()


def weekly_orders(night):
    """Night orders per store per night, for each week and city."""
    return night.groupby(['week', 'city']).size().unstack() / (STORES * 7)


def forecast(night, city):
    """Next 4 weeks: orders have levelled off, so use the average of the last 4 weeks."""
    recent = weekly_orders(night).tail(4)
    table = pd.DataFrame({'forecast_orders': recent.mean(), 'low': recent.min(), 'high': recent.max()})
    store_nights = STORES * 28  # 4 weeks

    table['profit_as_now'] = store_nights * (table['forecast_orders'] * city['before_store'] - STORE_COST)
    # fewer people order when they have to pay
    paid_orders = table['forecast_orders'] * city['paid_orders'] / city['orders']
    table['profit_if_all_pay_25'] = store_nights * (paid_orders * city['paid_before_store'] - STORE_COST)
    return table.rename_axis('city').reset_index()
