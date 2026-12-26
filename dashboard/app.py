# Run from the project folder: streamlit run dashboard/app.py
# Night means orders placed from 00:00 to 04:00 IST. Margins do not take refunds off.
import math

import pandas as pd
import plotly.express as px
import streamlit as st

import night_plan

st.set_page_config(page_title='Zippto Night Owl', layout='wide')
st.title('Zippto Night Owl: do late-night orders make money?')

# smaller text in the number cards
st.html('<style>[data-testid="stMetricValue"] {font-size: 1.4rem}</style>')

COLOURS = {'Night': '#257de0', 'Day': '#f47230', 'Profit': '#00875a', 'Loss': '#d03b3b'}
STORE_COST = 2300  # per night store per night, from the cost sheet


# ---------- how numbers are written ----------
def rupees(value):
    sign = '-' if value < 0 else ''
    return f'{sign}₹{abs(value):,.2f}'


def money(value):
    """Big amounts in lakhs or crores, small ones in rupees."""
    sign = '-' if value < 0 else ''
    if abs(value) >= 10_000_000:
        return f'{sign}₹{abs(value) / 10_000_000:,.2f} Cr'
    if abs(value) >= 100_000:
        return f'{sign}₹{abs(value) / 100_000:,.2f} L'
    return f'{sign}₹{abs(value):,.0f}'


def lakh(value):
    sign = '-' if value < 0 else ''
    return f'{sign}₹{abs(value) / 100_000:,.2f} L'


def percent(value):
    return f'{value:.2f}%'


def whole_percent(value):
    return f'{value:.0f}%'


def count(value):
    return f'{value:,.0f}'


def count_up(value):
    # rounded up: a store needing 46.3 orders only breaks even at 47
    return f'{math.ceil(value):,}'


def average(value):
    return f'{value:.3f}'


def clock(hour):
    return f'{hour:02d}:00'


# for every table column: the heading to show, and how to write its numbers
COLUMNS = {
    'city': ('City', str),
    'store': ('Store', str),
    'hour': ('Hour (IST)', clock),
    'time': ('Time of day', str),
    'group': ('Group', str),
    'Orders': ('Orders', count),
    'GMV': ('GMV (order value)', money),
    'Avg order value': ('Avg order value', rupees),
    'Margin per order': ('Margin per order', rupees),
    'Repeat rate %': ('Repeat customers (%)', percent),
    'On-time %': ('On-time orders (%)', percent),
    'revenue': ('Revenue per order', rupees),
    'rider_cost': ('Rider cost per order', rupees),
    'packaging_cost': ('Packaging per order', rupees),
    'store_cost': ('Night store cost per order', rupees),
    'margin': ('Margin per order', rupees),
    'orders': ('Night orders', count),
    'store_per_order': ('Night store cost per order', rupees),
    'orders_per_store_night': ('Orders per store per night', count),
    'break_even_orders': ('Orders needed per store per night to break even', count_up),
    'extra_orders_needed_%': ('More orders needed (%)', whole_percent),
    'verdict': ('Verdict', str),
    'forecast_orders': ('Forecast: orders per store per night', count),
    'low': ('Lowest of last 4 weeks', count),
    'high': ('Highest of last 4 weeks', count),
    'profit_as_now': ('4-week profit, no change', lakh),
    'profit_if_all_pay_25': ('4-week profit if all pay ₹25', lakh),
    'assigned_customers': ('Customers in group', count),
    'ordered_at_night_%': ('Ordered at night (%)', percent),
    'orders_per_customer': ('Night orders per customer (average)', average),
    'avg_order_value': ('Avg order value', rupees),
    'margin_per_order': ('Margin per order, before store cost', rupees),
    'margin_per_customer': ('Margin per customer, before store cost', rupees),
}

# in the scorecard the same short name means margin after every cost
SCORECARD_HEADINGS = {'margin_per_order': 'Margin per order'}


def show_table(table, headings={}):
    names = {}
    formats = {}
    for column in table.columns:
        heading, write = COLUMNS[column]
        names[column] = headings.get(column, heading)
        formats[names[column]] = write
    # style.format changes only how a number looks, so sorting still works
    st.dataframe(table.rename(columns=names).style.format(formats), hide_index=True)


@st.cache_data
def load_data():
    orders = pd.read_parquet('dashboard/dashboard_data.parquet')
    orders['time'] = 'Day'
    orders.loc[orders['hour'] < 4, 'time'] = 'Night'
    users = pd.read_csv('dashboard/assigned_users.csv')
    return orders, users


def measures(df):
    """The six numbers used all over the dashboard."""
    orders_per_customer = df.groupby('customer').size()
    return {
        'Orders': len(df),
        'GMV': df['gmv'].sum(),
        'Avg order value': df['gmv'].mean(),
        'Margin per order': df['margin'].mean(),
        'Repeat rate %': (orders_per_customer >= 2).mean() * 100,
        'On-time %': df['on_time'].mean() * 100,
    }


def breakdown(df, column):
    """The same six numbers, one row for each city, store, hour or week."""
    rows = []
    for value, part in df.groupby(column):
        row = {column: value}
        row.update(measures(part))
        rows.append(row)
    return pd.DataFrame(rows)


def group_name(group):
    """free_delivery -> Free delivery"""
    return group.replace('_', ' ').capitalize()


orders, users = load_data()

# ---------- filters ----------
st.sidebar.header('Filters')
first_week, last_week = st.sidebar.slider('Week (night delivery starts in week 9)', 1, 16, (9, 16))
time_of_day = st.sidebar.radio('Time of day', ['All', 'Night', 'Day'], horizontal=True,
                               help='Night = 00:00 to 04:00 IST. Day = the rest.')
cities = st.sidebar.multiselect('City', sorted(orders['city'].unique()), placeholder='All cities')

# only offer the hour bands that belong to the chosen time of day
in_time = orders if time_of_day == 'All' else orders[orders['time'] == time_of_day]
bands = st.sidebar.multiselect('Hour band', sorted(in_time['hour_band'].unique()), placeholder='All hours',
                               help='00-01 means from 00:00 up to 01:00 IST.')
groups = st.sidebar.multiselect('Experiment group', ['control', 'free_delivery'], placeholder='Both groups',
                                format_func=group_name,
                                help='Control paid ₹25 for night delivery. Free delivery paid ₹0.')

# week and city apply to every tab
selected = orders[orders['week'].between(first_week, last_week)]
if cities:
    selected = selected[selected['city'].isin(cities)]

# time of day, hour band and group apply to the overview and drill down
view = selected
if time_of_day != 'All':
    view = view[view['time'] == time_of_day]
if bands:
    view = view[view['hour_band'].isin(bands)]
if groups:
    view = view[view['group'].isin(groups)]

if view.empty:
    st.info('No orders match these filters.')
    st.stop()

# ---------- number cards ----------
headings = {'All': 'All orders', 'Night': 'Night orders (00:00 to 04:00 IST)', 'Day': 'Day orders (04:00 to 24:00 IST)'}
st.subheader(headings[time_of_day])
total = measures(view)
cards = st.columns(6)
cards[0].metric('Delivered orders', count(total['Orders']), border=True, help='Number of orders delivered')
cards[1].metric('GMV', money(total['GMV']), border=True, help='Total value of the orders, before discounts')
cards[2].metric('Avg order value', rupees(total['Avg order value']), border=True, help='GMV divided by orders')
cards[3].metric('Margin/order', rupees(total['Margin per order']), border=True,
                help='What Zippto keeps from one order after costs, before refunds. A minus means a loss.')
cards[4].metric('Repeat rate', percent(total['Repeat rate %']), border=True,
                help='% of customers in this selection with 2 or more orders')
cards[5].metric('On-time', percent(total['On-time %']), border=True,
                help='% of orders delivered within the promised time')

# ---------- tabs ----------
# which tabs show up depends on the time of day picked
names = ['Overview', 'Drill down']
if time_of_day != 'Day':
    names += ['Night economics', 'What to do', 'Forecast']
if time_of_day == 'All':
    names.append('Experiment')
tabs = dict(zip(names, st.tabs(names)))

with tabs['Overview']:
    # name in the list -> (axis title, how to write one value)
    trend = {
        'Orders': ('Orders (count)', count),
        'GMV': ('GMV (₹)', money),
        'Avg order value': ('Average order value (₹)', rupees),
        'Margin per order': ('Margin per order (₹)', rupees),
        'Repeat rate %': ('Repeat customers (%)', percent),
        'On-time %': ('On-time orders (%)', percent),
    }
    measure = st.selectbox('Weekly trend of', list(trend), index=3)
    title, write = trend[measure]

    # night and day are worked out separately so each gets its own line
    weekly_parts = []
    for time, part in view.groupby('time'):
        table = breakdown(part, 'week')
        table['time'] = time
        weekly_parts.append(table)
    weekly = pd.concat(weekly_parts)
    weekly['Value'] = weekly[measure].apply(write)  # shown when you point at the chart

    st.subheader(f'{title} by week')
    chart = px.line(weekly, x='week', y=measure, color='time', color_discrete_map=COLOURS, markers=True,
                    hover_data={'Value': True, measure: False}, labels={'week': 'Week', 'time': 'Time', measure: title})
    if '%' in measure:
        chart.update_yaxes(ticksuffix='%')
    st.plotly_chart(chart)

    st.subheader('Margin per order by hour (₹)')
    hourly = view.groupby(['hour', 'time'], as_index=False)['margin'].mean()
    hourly['Value'] = hourly['margin'].apply(rupees)
    chart = px.bar(hourly, x='hour', y='margin', color='time', color_discrete_map=COLOURS, text='Value',
                   hover_data={'margin': False},
                   labels={'hour': 'Hour of day (IST, 24-hour clock)', 'margin': 'Margin per order (₹)',
                           'time': 'Time'})
    chart.update_traces(textposition='outside')
    chart.update_xaxes(dtick=1)  # whole hours only
    st.plotly_chart(chart)
    st.caption('Above zero = money made on each order, below zero = money lost. No orders from 04:00 to 06:00.')

    st.subheader('From revenue to margin, per order (₹)')
    st.caption('Revenue - rider cost - packaging - night store cost = margin')
    parts = view.groupby('time')[['revenue', 'rider_cost', 'packaging_cost', 'store_cost', 'margin']].mean()
    show_table(parts.reset_index())

with tabs['Drill down']:
    st.caption('Pick a city to see its stores, then a store to see its hours. Click a column heading to sort.')
    city = st.selectbox('City', ['All cities'] + sorted(view['city'].unique()))
    if city == 'All cities':
        show_table(breakdown(view, 'city'))
    else:
        in_city = view[view['city'] == city]
        store = st.selectbox('Store', ['All stores'] + sorted(in_city['store'].unique()))
        if store == 'All stores':
            show_table(breakdown(in_city, 'store'))
        else:
            show_table(breakdown(in_city[in_city['store'] == store], 'hour'))

if 'Night economics' in tabs:
    with tabs['Night economics']:
        st.caption('Night orders only. Uses the week and city filters.')
        night = selected[selected['time'] == 'Night']
        if night.empty:
            st.info('No night orders in these weeks.')
        else:
            table = night.groupby('city').agg(orders=('margin', 'size'), margin=('margin', 'mean'),
                                              store_per_order=('store_cost', 'mean'),
                                              store_total=('store_cost', 'sum'))
            store_nights = (table['store_total'] / STORE_COST).round()
            table['orders_per_store_night'] = table['orders'] / store_nights
            # a store breaks even when its orders cover its cost for the night
            table['break_even_orders'] = STORE_COST / (table['margin'] + table['store_per_order'])
            table = table.drop(columns='store_total').reset_index()

            st.subheader('Night margin per order by city (₹)')
            table_chart = table.copy()
            table_chart['Value'] = table_chart['margin'].apply(rupees)
            table_chart['Result'] = 'Profit'
            table_chart.loc[table_chart['margin'] < 0, 'Result'] = 'Loss'
            chart = px.bar(table_chart, x='city', y='margin', text='Value', hover_data={'margin': False},
                           color='Result', color_discrete_map=COLOURS,
                           labels={'city': 'City', 'margin': 'Margin per order (₹)'})
            st.plotly_chart(chart)
            st.caption('A bar below zero means each night order in that city loses that much.')
            show_table(table)

if 'Experiment' in tabs:
    with tabs['Experiment']:
        st.caption('Night orders only. Control paid ₹25 for delivery, the free delivery group paid ₹0. '
                   'Uses the week and city filters, not hour band or group. Significance tests are in notebook 03.')
        night = selected[selected['time'] == 'Night']
        if night.empty:
            st.info('No night orders in these weeks.')
        else:
            group_users = users
            if cities:
                group_users = users[users['city'].isin(cities)]
            # everyone put in a group, including people who never ordered
            assigned = group_users.groupby('group')['users'].sum()

            # margin before store cost, because the store is paid for anyway
            night = night.copy()
            night['before_store'] = night['margin'] + night['store_cost']
            by_group = night.groupby('group')
            results = pd.DataFrame({
                'assigned_customers': assigned,
                'ordered_at_night_%': by_group['customer'].nunique() / assigned * 100,
                'orders_per_customer': by_group.size() / assigned,
                'avg_order_value': by_group['gmv'].mean(),
                'margin_per_order': by_group['before_store'].mean(),
                'margin_per_customer': by_group['before_store'].sum() / assigned,
            })
            results = results.rename(index=group_name)
            results = results.reset_index()
            st.subheader('Did free delivery bring more orders?')
            show_table(results[['group', 'assigned_customers', 'ordered_at_night_%', 'orders_per_customer']])
            st.subheader('What did each group earn?')
            show_table(results[['group', 'avg_order_value', 'margin_per_order', 'margin_per_customer']])

            # lift = how many more night orders per customer the free delivery group placed
            weekly = night.groupby(['week', 'group']).size().unstack() / assigned
            lift = (weekly['free_delivery'] / weekly['control'] - 1) * 100
            lift = lift.reset_index(name='lift')
            lift['Value'] = lift['lift'].apply(lambda value: f'{round(value, 1) + 0:.1f}%')  # + 0 turns -0.0 into 0.0

            st.subheader('Extra night orders from free delivery, week by week (%)')
            chart = px.line(lift, x='week', y='lift', markers=True, text='Value', hover_data={'lift': False},
                            labels={'week': 'Week', 'lift': 'More orders than control (%)'})
            chart.update_traces(textposition='top center')
            chart.update_yaxes(ticksuffix='%')
            st.plotly_chart(chart)

# these two tabs always use every night order since launch, whatever the filters say
if 'What to do' in tabs:
    all_night = orders[(orders['time'] == 'Night') & (orders['week'] >= 9)]
    city_table = night_plan.city_base(all_night, users)  # one row per city
    scores = night_plan.scorecard(city_table)

    with tabs['What to do']:
        st.caption('All night orders since launch (weeks 9 to 16). The sidebar filters do not apply here.')

        st.subheader('City scorecard')
        st.caption('**Keep:** makes money. **Fix:** has at least 80% of the orders needed to break even. '
                   '**Close:** below that. Break even = no profit and no loss.')
        show_table(scores, SCORECARD_HEADINGS)

        st.subheader('What-if simulator')
        left, right = st.columns(2)
        fee = left.slider('Night delivery fee for everyone (₹)', 0, 50, 25, format='₹%d')
        lift = left.slider('Extra orders when delivery is free instead of ₹25 (%)', 0, 30, 15, format='%d%%')
        rider_change = right.slider('Change in night rider cost per order (₹, minus = cheaper)', -20, 20, 0)
        store_cost = right.slider('Night store cost per store per night (₹)', 1500, 3000, 2300, step=100,
                                  format='₹%d')
        all_cities = list(city_table.index)
        open_cities = st.multiselect('Cities open at night', all_cities, default=all_cities)

        result = night_plan.simulate(city_table, fee, lift, rider_change, store_cost)
        result = result[result['city'].isin(open_cities)].copy()
        actual_profit = (city_table['orders'] * city_table['margin']).sum()
        new_profit = result['profit'].sum()
        change = new_profit - actual_profit

        a, b = st.columns(2)
        a.metric('Actual night profit or loss, 8 weeks', lakh(actual_profit), border=True)
        sign = '-' if change < 0 else '+'
        b.metric('With your settings, 8 weeks', lakh(new_profit),
                 delta=f'{sign}₹{abs(change) / 100_000:,.2f} L compared with actual', border=True)

        if not result.empty:
            st.subheader('Profit or loss by city with your settings, 8 weeks (₹ lakh)')
            result['Result'] = 'Profit'
            result.loc[result['profit'] < 0, 'Result'] = 'Loss'
            result['Value'] = result['profit'].apply(lakh)
            result['profit_lakh'] = result['profit'] / 100_000
            chart = px.bar(result, x='city', y='profit_lakh', color='Result', color_discrete_map=COLOURS, text='Value',
                           hover_data={'profit_lakh': False}, labels={'city': 'City', 'profit_lakh': 'Profit (₹ lakh)'})
            chart.update_traces(textposition='outside')
            st.plotly_chart(chart)
        st.caption('Estimates. Assumes a closed city loses its night orders and nothing else. The experiment only '
                   'tested ₹0 and ₹25, so other fees are less certain, above ₹25 most of all.')

    with tabs['Forecast']:
        st.caption('All cities, next 4 weeks. The sidebar filters do not apply here.')
        ahead = night_plan.forecast(all_night, city_table)
        past = night_plan.weekly_orders(all_night)

        st.subheader('Night orders per store per night (count)')
        st.caption('Red line = orders needed to break even. Below the line, the store loses money.')
        # one small chart for each city: past weeks, then weeks 17 to 20
        columns = st.columns(len(scores))
        for i in range(len(scores)):
            name = scores['city'][i]
            needed = scores['break_even_orders'][i]
            actual = pd.DataFrame({'week': past.index, 'orders': past[name], 'type': 'Actual'})
            coming = pd.DataFrame({'week': [17, 18, 19, 20], 'orders': ahead['forecast_orders'][i],
                                   'type': 'Forecast'})
            both = pd.concat([actual, coming])
            both['Orders'] = both['orders'].apply(count)
            chart = px.line(both, x='week', y='orders', line_dash='type', title=name,
                            hover_data={'Orders': True, 'orders': False},
                            labels={'week': 'Week', 'orders': 'Orders', 'type': ''})
            chart.add_hline(y=needed, line_color='red', line_width=1,
                            annotation_text=f'Break even: {count_up(needed)}')
            chart.update_yaxes(range=[0, 60])  # same scale, so cities can be compared
            chart.update_layout(legend={'orientation': 'h', 'y': -0.3})
            columns[i].plotly_chart(chart)

        st.subheader('Expected profit or loss, weeks 17 to 20')
        show_table(ahead)

        st.subheader('How to keep night delivery going')
        st.markdown(
            '1. **Stop free night delivery** and charge everyone ₹25.\n'
            '2. **Close night delivery in cities marked Close** in the scorecard, unless orders nearly double.\n'
            '3. **Review Fix cities every 4 weeks** against the break-even line.\n'
            '4. **Renegotiate night costs**: test rider and store savings in the simulator.')
        st.caption('The forecast is rough: only 8 weeks of history, and it assumes nothing changes. '
                   'Notebook 04 shows how it was tested.')
