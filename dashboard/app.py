# Run from the project folder: streamlit run dashboard/app.py
# Night means orders placed from 00:00 to 04:00 IST. Margins do not take refunds off.
#
# app.py        the page: data, filters, top boxes and tabs
# tab_pages.py  what each tab shows (one function per tab)
# night_plan.py the night delivery calculations
# formats.py    colours, number formats and table headings
import os

import pandas as pd
import streamlit as st

import night_plan
import tab_pages
from formats import CARD_STYLE, TEXT_STYLE, count, money, percent, rupees

DATA_FILE = 'dashboard/dashboard_data.parquet'


@st.cache_data
def load_data(file_changed_at):
    # the file's time is passed in, so that new data is read again and not taken from memory
    orders = pd.read_parquet(DATA_FILE)
    orders['time'] = 'Day'
    orders.loc[orders['hour'] < 4, 'time'] = 'Night'
    users = pd.read_csv('dashboard/assigned_users.csv')
    return orders, users


st.set_page_config(page_title='Zippto Night Owl', layout='wide')
st.title('Zippto Night Owl: do late-night orders make money?')
st.html(TEXT_STYLE)
orders, users = load_data(os.path.getmtime(DATA_FILE))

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
                                format_func=tab_pages.group_name,
                                help='Control paid ₹25 for night delivery. Free delivery paid ₹0.')

# `selected` has the week and city filters, which apply to most tabs
selected = orders[orders['week'].between(first_week, last_week)]
if cities:
    selected = selected[selected['city'].isin(cities)]

# `view` also has time of day, hour band and group: for the top boxes, Overview and Drill down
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

# ---------- top boxes ----------
headings = {'All': 'All orders', 'Night': 'Night orders (00:00 to 04:00 IST)', 'Day': 'Day orders (04:00 to 24:00 IST)'}
st.subheader(headings[time_of_day])
total = tab_pages.measures(view)
st.html(CARD_STYLE)
cards = st.container(key='kpis').columns(6)
cards[0].metric('Delivered orders', count(total['Orders']), border=True, help='Number of orders delivered')
cards[1].metric('GMV', money(total['GMV']), border=True, help='Total value of the orders, before discounts')
cards[2].metric('Avg order value', rupees(total['Avg order value']), border=True, help='GMV divided by orders')
cards[3].metric('Contribution margin', rupees(total['Margin per order']), border=True,
                help='Per order: gross profit + delivery fee - rider - packaging - night store cost. '
                     'A minus means a loss.')
cards[4].metric('Repeat rate', percent(total['Repeat rate %']), border=True,
                help='% of customers in this selection with 2 or more orders')
cards[5].metric('On-time', percent(total['On-time %']), border=True,
                help='% of orders delivered within the promised time')
st.caption('**Gross profit** = the 22% Zippto keeps on the goods, after discount. **Contribution margin** = gross '
           'profit + delivery fee - rider - packaging - night store cost. It is **not net profit**: salaries, '
           'marketing, other overheads and refunds are not taken off. "Profit" or "loss" below means this '
           'contribution margin added up.')

# ---------- tabs ----------
# which tabs show up depends on the time of day picked
names = ['Overview', 'Drill down']
if time_of_day != 'Day':
    names += ['Night economics', 'What to do', 'Our fee idea', 'Forecast']
if time_of_day == 'All':
    names.append('Experiment')
tabs = dict(zip(names, st.tabs(names)))

with tabs['Overview']:
    tab_pages.overview(view)

with tabs['Drill down']:
    tab_pages.drill_down(view)

if 'Night economics' in tabs:
    with tabs['Night economics']:
        tab_pages.night_economics(selected)

if 'Experiment' in tabs:
    with tabs['Experiment']:
        tab_pages.experiment(selected, users, cities)

# these three tabs always use every night order since launch, whatever the filters say
if 'What to do' in tabs:
    all_night = orders[(orders['time'] == 'Night') & (orders['week'] >= 9)]
    city_table = night_plan.city_base(all_night, users)  # one row per city
    scores = night_plan.scorecard(city_table)

    with tabs['What to do']:
        tab_pages.what_to_do(city_table, scores)
    with tabs['Our fee idea']:
        tab_pages.fee_idea(all_night, orders, users)
    with tabs['Forecast']:
        tab_pages.forecast(all_night, city_table, scores)
