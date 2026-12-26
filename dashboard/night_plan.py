"""Night delivery: what to do, our fee idea, and what the next 4 weeks look like."""
import pandas as pd

# from the cost sheet and the data
STORE_COST = 2300     # per night store per night
GROSS_MARGIN = 0.22   # we keep 22% of the goods
PAID_FEE = 25         # night delivery fee paid by the control group
STORES = 4            # night stores in each city
NIGHTS = 56           # 8 weeks since launch
RECENT_FROM = 13      # "the last 4 weeks" are weeks 13 to 16
RECENT_NIGHTS = 28

# our fee idea
NIGHT_FEE = 30        # on every night order
FREE_DELIVERY_FROM = 500
SMALL_ORDER = 200     # orders below this pay the small cart fee, day and night
SMALL_CART_FEE = 15

# how many more orders free delivery brought: after the novelty wore off (weeks 5-8), and over all weeks
LIFT_LATER_WEEKS = 0.075
LIFT_ALL_WEEKS = 0.1485


def add_before_store(night):
    """Adds the margin with the night store cost left out, needed to work out break-even."""
    night = night.copy()
    night['before_store'] = night['margin'] + night['store_cost']
    return night


def orders_if_all_paid(paid, users):
    """Night orders per city if every customer ordered like the control group, who paid ₹25."""
    control_users = users[users['group'] == 'control'].groupby('city')['users'].sum()
    all_users = users.groupby('city')['users'].sum()
    return paid.groupby('city').size() / control_users * all_users


def city_base(night, users):
    """One row per city, from the 8 weeks of night orders since launch."""
    night = add_before_store(night)
    city = night.groupby('city').agg(orders=('margin', 'size'), margin=('margin', 'mean'),
                                     before_store=('before_store', 'mean'))

    # control customers paid the fee, so they show what happens if everyone pays it
    paid = night[night['group'] == 'control']
    city['paid_orders'] = orders_if_all_paid(paid, users)
    city['paid_before_store'] = paid.groupby('city')['before_store'].mean()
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


def simulate(city, fee, lift):
    """Orders and profit per city over 8 weeks if everyone paid `fee` for night delivery.

    lift = % more orders when delivery is free instead of ₹25 (from the experiment).
    Other fees are read off the straight line through those two points.
    """
    orders = city['paid_orders'] * (1 + lift / 100 * (PAID_FEE - fee) / PAID_FEE)
    before_store = city['paid_before_store'] - PAID_FEE + fee
    profit = orders * before_store - STORES * NIGHTS * STORE_COST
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


def fee_idea(night, users):
    """Our fee idea, tried on the last 4 weeks of night orders.

    A night order pays ₹55 below ₹500 (₹25 delivery + ₹30 night fee), ₹30 from ₹500 (night fee only),
    and ₹70 below ₹200 (with the small cart fee).
    Returns three tables: every option, each city, and each order size.
    """
    recent = add_before_store(night[night['week'] >= RECENT_FROM])
    store = STORES * RECENT_NIGHTS * STORE_COST  # one city, 4 weeks

    # start from the people who paid ₹25, and give each of their orders the new fee
    paid = recent[recent['group'] == 'control'].copy()
    paid['new_fee'] = PAID_FEE + NIGHT_FEE
    paid.loc[paid['gmv'] >= FREE_DELIVERY_FROM, 'new_fee'] = NIGHT_FEE
    paid.loc[paid['gmv'] < SMALL_ORDER, 'new_fee'] = PAID_FEE + NIGHT_FEE + SMALL_CART_FEE
    paid['new_before_store'] = paid['before_store'] - PAID_FEE + paid['new_fee']

    # per city: what happened, everyone paying ₹25, and the new fee
    actual_orders = recent.groupby('city').size()
    actual_profit = recent.groupby('city')['margin'].sum()
    paid_orders = orders_if_all_paid(paid, users)
    paid_profit = paid_orders * paid.groupby('city')['before_store'].mean() - store

    # a higher fee may mean fewer orders: none, or in line with the experiment
    extra_fee = paid.groupby('city')['new_fee'].mean() - PAID_FEE
    new_margin = paid.groupby('city')['new_before_store'].mean()
    same_orders = paid_orders
    some_orders = paid_orders * (1 - LIFT_LATER_WEEKS * extra_fee / PAID_FEE)
    fewest_orders = paid_orders * (1 - LIFT_ALL_WEEKS * extra_fee / PAID_FEE)
    same_profit = same_orders * new_margin - store
    some_profit = some_orders * new_margin - store
    fewest_profit = fewest_orders * new_margin - store

    strong = ['Bengaluru', 'Mumbai']  # the cities left if the other two close
    rows = []
    for option, orders, profit in [
            ('What happened', actual_orders, actual_profit),
            ('Everyone pays ₹25', paid_orders, paid_profit),
            ('Everyone pays ₹25, two cities closed', paid_orders[strong], paid_profit[strong]),
            ('New fee, same number of orders', same_orders, same_profit),
            ('New fee, about 6% fewer orders', some_orders, some_profit),
            ('New fee, about 13% fewer orders', fewest_orders, fewest_profit),
            ('New fee (6% fewer), two cities closed', some_orders[strong], some_profit[strong])]:
        rows.append({'option': option, 'orders': orders.sum(),
                     'margin_per_night_order': profit.sum() / orders.sum(), 'result': profit.sum()})

    cities = pd.DataFrame({'actual_margin': actual_profit / actual_orders,
                           'new_margin': some_profit / some_orders,
                           'result': some_profit}).rename_axis('city').reset_index()

    return pd.DataFrame(rows), cities, order_sizes(paid)


def order_sizes(paid):
    """Small, middle and big orders: what each pays and earns now and with the new fee."""
    names = ['Under ₹200', '₹200 to ₹499', '₹500 or more']
    paid = paid.copy()
    paid['order_size'] = names[0]
    paid.loc[paid['gmv'] >= SMALL_ORDER, 'order_size'] = names[1]
    paid.loc[paid['gmv'] >= FREE_DELIVERY_FROM, 'order_size'] = names[2]

    by_size = paid.groupby('order_size')
    sizes = pd.DataFrame({
        'share_%': by_size.size() / len(paid) * 100,
        'aov': by_size['gmv'].mean(),
        'fee_new': by_size['new_fee'].mean(),
        'earned_now': by_size['before_store'].mean(),
        'earned_new': by_size['new_before_store'].mean(),
    })
    return sizes.loc[names].rename_axis('order_size').reset_index()


def small_cart_day(day):
    """The small cart fee on day orders, last 4 weeks, if people keep ordering the same way."""
    recent = day[day['week'] >= RECENT_FROM]
    small = recent[recent['gmv'] < SMALL_ORDER]
    return pd.DataFrame([{
        'day_orders': len(small),
        'share_%': len(small) / len(recent) * 100,
        'aov': small['gmv'].mean(),
        'margin_now': small['margin'].mean(),
        'margin_with_fee': small['margin'].mean() + SMALL_CART_FEE,
        'extra': len(small) * SMALL_CART_FEE,
    }])


def aov_outlook(night):
    """What night orders look like now (last 4 weeks) and the order value needed to break even."""
    recent = night[night['week'] >= RECENT_FROM]
    rows = []
    for city, part in [('All cities', recent)] + list(recent.groupby('city')):
        aov = part['gmv'].mean()
        margin = part['margin'].mean()
        # each extra ₹1 of order value adds 22 paise of margin
        needed = aov - margin / GROSS_MARGIN
        rows.append({'city': city, 'orders': len(part), 'aov': aov, 'margin_now': margin,
                     'aov_needed': needed, 'aov_rise': needed - aov})
    return pd.DataFrame(rows)
