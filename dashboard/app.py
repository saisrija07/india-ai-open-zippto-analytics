from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title='Zippto Night Owl', layout='wide')

TIME_COLOURS = {'Night': '#257de0', 'Day': '#f47230'}
GROUP_COLOURS = {'Control': '#00b894', 'Free delivery': '#6a4ce2'}
GROUP_NAMES = {'control': 'Control', 'free_delivery': 'Free delivery'}
STORE_COST = 2300  # rupees per night store per night, from the cost sheet
HERE = Path(__file__).parent
NIGHT_BANDS = ['00-01', '01-02', '02-03', '03-04']

# keeps the six number cards compact
CARD_STYLE = """<style>
[data-testid="stMetric"] { padding: 0.5rem 0.75rem; }
[data-testid="stMetricLabel"] p { font-size: 0.8rem; }
[data-testid="stMetricValue"] { font-size: 1.4rem; }
</style>"""

MEASURES = {
    'Orders': 'orders', 'GMV (₹)': 'gmv', 'Average order value (₹)': 'aov',
    'Margin per order (₹)': 'margin_per_order', 'Repeat rate (%)': 'repeat_rate', 'On-time (%)': 'on_time',
}


@st.cache_data
def load():
    data = pd.read_parquet(HERE / 'dashboard_data.parquet')
    data['time'] = (data['hour'] < 4).map({True: 'Night', False: 'Day'})
    data['group'] = data['group'].map(GROUP_NAMES)
    users = pd.read_csv(HERE / 'assigned_users.csv')
    users['group'] = users['group'].map(GROUP_NAMES)
    return data, users


def rupees(value):
    return f'-₹{abs(value):,.2f}' if value < 0 else f'₹{value:,.2f}'


def big_rupees(value):
    return f'₹{value / 1e7:,.2f} Cr' if value >= 1e7 else f'₹{value / 1e5:,.2f} L'


def summarise(df, by):
    """The same six measures for every row of a breakdown."""
    table = df.groupby(by, observed=True).agg(
        orders=('gmv', 'size'), gmv=('gmv', 'sum'), aov=('gmv', 'mean'),
        margin_per_order=(margin_column, 'mean'), on_time=('on_time', 'mean'))
    per_customer = df.groupby(by + ['customer'], observed=True).size()
    table['repeat_rate'] = (per_customer >= 2).groupby(level=list(range(len(by))), observed=True).mean()
    table[['on_time', 'repeat_rate']] *= 100
    return table.reset_index()


def format_rows(table):
    """Each row is one measure: counts without decimals, ratios with three, the rest with two."""
    def text(name, value):
        if name in ('Orders', 'Assigned customers'):
            return f'{value:,.0f}'
        return f'{value:,.3f}' if name == 'Night orders per customer' else f'{value:,.2f}'
    rows = [[text(name, v) for v in values] for name, values in table.iterrows()]
    return pd.DataFrame(rows, index=table.index, columns=table.columns).rename_axis('Measure').reset_index()


def build_up(df, colour, title, y_range):
    """How the average order goes from revenue to margin."""
    steps = [('Revenue', df['revenue'].mean()), ('Rider', -df['rider_cost'].mean()),
             ('Packaging', -df['packaging_cost'].mean()), ('Night store', -df['store_cost'].mean())]
    steps = [(name, value) for name, value in steps if value != 0]  # day orders carry no night store cost
    if margin_column == 'margin_after_refunds':
        steps.append(('Refunds', -(df['margin'] - df['margin_after_refunds']).mean()))
    names = [name for name, _ in steps] + ['Margin']
    values = [value for _, value in steps] + [df[margin_column].mean()]
    figure = go.Figure(go.Waterfall(
        x=names, y=values, measure=['relative'] * len(steps) + ['total'],
        text=[rupees(v) for v in values], textposition='outside',
        increasing=dict(marker_color='#8a8a8a'), decreasing=dict(marker_color='#c9c9c9'),
        totals=dict(marker_color=colour)))
    figure.add_hline(y=0, line_width=1, line_color='#666666')
    figure.update_layout(title=title, height=340, showlegend=False, margin=dict(t=40, b=10),
                         yaxis=dict(title='₹ per order', range=y_range))
    st.plotly_chart(figure, width='stretch', config={'displayModeBar': False})


def show_table(table):
    number = st.column_config.NumberColumn
    st.dataframe(table, hide_index=True, width='stretch', column_config={
        'city': 'City', 'store': 'Store', 'hour': 'Hour (IST)', 'week': 'Week',
        'orders': number('Orders', format='localized'),
        'gmv': number('GMV (₹)', format='localized'),
        'aov': number('AOV (₹)', format='%.2f'),
        'margin_per_order': number('Margin / order (₹)', format='%.2f'),
        'on_time': number('On-time %', format='%.2f'),
        'repeat_rate': number('Repeat rate %', format='%.2f'),
    })


def draw(figure, x_title, y_title, from_zero=True):
    figure.update_layout(xaxis_title=x_title, yaxis_title=y_title, legend_title_text='', height=340,
                         legend=dict(orientation='h', y=1.12, x=0), margin=dict(t=30, b=10))
    if from_zero:
        figure.update_yaxes(rangemode='tozero')
    st.plotly_chart(figure, width='stretch', config={'displayModeBar': False})


data, users = load()

st.markdown(CARD_STYLE, unsafe_allow_html=True)
st.title('Zippto Night Owl: do late-night orders make money?')

# ---------- filters ----------
st.sidebar.header('Filters')
weeks = st.sidebar.slider('Week (night delivery starts in week 9)', 1, 16, (9, 16))
time_of_day = st.sidebar.radio('Time of day', ['All', 'Night', 'Day'], horizontal=True,
                               help='Night is 00:00 to 04:00 IST')
cities = st.sidebar.multiselect('City', sorted(data['city'].unique()), placeholder='All cities')
band_options = sorted(data['hour_band'].unique())
if time_of_day != 'All':
    band_options = [b for b in band_options if (b in NIGHT_BANDS) == (time_of_day == 'Night')]
bands = st.sidebar.multiselect('Hour band', band_options, placeholder='All hours')
groups = st.sidebar.multiselect('Experiment group', list(GROUP_COLOURS), placeholder='Both groups')
after_refunds = st.sidebar.toggle('Take refunds off the margin')
margin_column = 'margin_after_refunds' if after_refunds else 'margin'

# week and city apply everywhere, the other filters apply to the overview and drill-down
base = data[data['week'].between(*weeks)]
if cities:
    base = base[base['city'].isin(cities)]

view = base
if time_of_day != 'All':
    view = view[view['time'] == time_of_day]
if bands:
    view = view[view['hour_band'].isin(bands)]
if groups:
    view = view[view['group'].isin(groups)]

if view.empty:
    st.info('No orders match these filters.')
    st.stop()

# ---------- headline numbers ----------
CARDS = [
    ('Delivered orders', 'orders', lambda v: f'{v:,.0f}', None),
    ('GMV', 'gmv', big_rupees, None),
    ('Avg order value', 'aov', rupees, None),
    ('Margin/order', 'margin_per_order', rupees,
     '22% of GMV after discount, plus delivery fee, minus rider, packaging and night store cost'),
    ('Repeat rate', 'repeat_rate', lambda v: f'{v:.2f}%', 'Share of customers with 2 or more orders'),
    ('On-time', 'on_time', lambda v: f'{v:.2f}%', None),
]

total = summarise(view.assign(all='all'), ['all']).iloc[0]
st.markdown({'All': '**All orders**', 'Night': '**Night orders** (00:00 to 04:00 IST)',
             'Day': '**Day orders** (04:00 to 24:00 IST)'}[time_of_day])
for place, (label, column, show, note) in zip(st.columns(6), CARDS):
    place.metric(label, show(total[column]), help=note, border=True)

# night economics is about night orders and the experiment spans the whole test, so day view has neither
TABS = {'All': ['Overview', 'Night economics', 'Experiment', 'Drill down'],
        'Night': ['Overview', 'Night economics', 'Drill down'],
        'Day': ['Overview', 'Drill down']}
tabs = dict(zip(TABS[time_of_day], st.tabs(TABS[time_of_day])))

# ---------- overview ----------
with tabs['Overview']:
    label = st.segmented_control('Measure for the weekly trend', list(MEASURES),
                                 default='Margin per order (₹)') or 'Margin per order (₹)'
    weekly = summarise(view, ['week', 'time'])
    left, right = st.columns(2)
    with left:
        st.subheader(f'{label} by week')
        draw(px.line(weekly, x='week', y=MEASURES[label], color='time', color_discrete_map=TIME_COLOURS,
                     markers=True), 'Week', label)
    with right:
        st.subheader('Margin per order (₹) by hour')
        hourly = view.groupby(['hour', 'time'])[margin_column].mean().reset_index()
        hourly['hour'] = hourly['hour'].map('{:02d}'.format)
        figure = px.bar(hourly, x='hour', y=margin_column, color='time', color_discrete_map=TIME_COLOURS,
                        category_orders={'hour': sorted(hourly['hour'])})
        figure.update_xaxes(type='category')
        figure.add_hline(y=0, line_width=1, line_color='#666666')
        draw(figure, 'Hour of day (IST)', '₹ per order')
        if time_of_day != 'Night':
            st.caption('The data has no orders between 04:00 and 06:00, so those hours are not shown.')

    st.subheader('From revenue to margin, per order')
    st.caption('Revenue is 22% of GMV after discount, plus the delivery fee. Grey bars are what gets taken off.')
    times = [t for t in ['Night', 'Day'] if t in set(view['time'])]
    parts = {t: view[view['time'] == t] for t in times}
    # one shared scale, so night and day can be compared by eye
    top = max(df['revenue'].mean() for df in parts.values()) * 1.2
    bottom = min(0, min(df[margin_column].mean() for df in parts.values())) * 1.6
    for place, t in zip(st.columns(len(times)), times):
        with place:
            build_up(parts[t], TIME_COLOURS[t], f'{t} orders', [bottom, top])

# ---------- night economics ----------
if 'Night economics' in tabs:
    with tabs['Night economics']:
        st.caption('Uses the week and city filters. Only weeks 9 to 16 have night orders.')
        night = base[base['time'] == 'Night']
        if night.empty:
            st.info('No night orders in this selection.')
        else:
            table = night.groupby('city').agg(
                orders=('gmv', 'size'), store_total=('store_cost', 'sum'),
                store_per_order=('store_cost', 'mean'), margin=(margin_column, 'mean'))
            table['before_store'] = table['margin'] + table['store_per_order']
            table['per_store_night'] = table['orders'] / (table['store_total'] / STORE_COST).round()
            table['break_even'] = STORE_COST / table['before_store']
            table = table.sort_values('margin').reset_index()

            left, right = st.columns(2)
            with left:
                st.subheader('Night margin per order by city')
                figure = px.bar(table, x='city', y='margin', text_auto='.2f', color_discrete_sequence=['#257de0'])
                figure.add_hline(y=0, line_width=1, line_color='#666666')
                draw(figure, '', '₹ per order')
            with right:
                st.subheader('Orders per store per night')
                compare = table.rename(columns={'per_store_night': 'Actual', 'break_even': 'Needed to break even'})
                figure = px.bar(compare, x='city', y=['Actual', 'Needed to break even'], barmode='group',
                                text_auto='.0f', color_discrete_sequence=['#257de0', '#f47230'])
                draw(figure, '', 'Orders')

            number = st.column_config.NumberColumn
            st.dataframe(table[['city', 'orders', 'before_store', 'store_per_order', 'margin',
                                'per_store_night', 'break_even']], hide_index=True, width='stretch', column_config={
                'city': 'City', 'orders': number('Night orders', format='localized'),
                'before_store': number('Margin before store cost (₹)', format='%.2f'),
                'store_per_order': number('Store cost per order (₹)', format='%.2f'),
                'margin': number('Margin per order (₹)', format='%.2f'),
                'per_store_night': number('Orders per store-night', format='%.1f'),
                'break_even': number('Break-even orders', format='%.1f')})

# ---------- experiment ----------
if 'Experiment' in tabs:
    with tabs['Experiment']:
        st.caption('Uses the week and city filters. Night orders only, counted over every assigned customer. '
                   'Significance tests are in notebook 03.')
        night = base[(base['time'] == 'Night') & (base['week'] >= 9)]
        assigned = users[users['city'].isin(cities)] if cities else users
        assigned = assigned.groupby('group')['users'].sum()

        if night.empty:
            st.info('No night orders in this selection.')
        else:
            grouped = night.groupby('group')
            before_store = night.assign(value=night[margin_column] + night['store_cost']).groupby('group')['value']
            results = pd.DataFrame({
                'Assigned customers': assigned,
                'Ordered at night (%)': grouped['customer'].nunique() / assigned * 100,
                'Night orders per customer': grouped.size() / assigned,
                'Average order value (₹)': grouped['gmv'].mean(),
                'Margin per order before store cost (₹)': before_store.mean(),
                'Margin per customer before store cost (₹)': before_store.sum() / assigned,
            }).T
            st.dataframe(format_rows(results), hide_index=True, width='stretch')

            per_customer = (night.groupby(['week', 'group']).size() / assigned).rename('value').reset_index()
            wide = per_customer.pivot(index='week', columns='group', values='value')
            lift = ((wide['Free delivery'] / wide['Control'] - 1) * 100).rename('lift').reset_index()

            left, right = st.columns(2)
            with left:
                st.subheader('Night orders per customer')
                draw(px.line(per_customer, x='week', y='value', color='group', color_discrete_map=GROUP_COLOURS,
                             markers=True), 'Week', 'Orders per customer')
            with right:
                st.subheader('Lift from free delivery')
                figure = px.line(lift, x='week', y='lift', markers=True, color_discrete_sequence=['#6a4ce2'])
                draw(figure, 'Week', 'Lift over control (%)')
                st.caption('A lift that shrinks every week points to novelty.')

# ---------- drill-down ----------
with tabs['Drill down']:
    st.caption('Pick a city to see its stores, then a store to see its hours.')
    left, right = st.columns(2)
    city = left.selectbox('City to open', ['All cities'] + sorted(view['city'].unique()))

    if city == 'All cities':
        show_table(summarise(view, ['city']))
    else:
        inside = view[view['city'] == city]
        store = right.selectbox('Store to open', ['All stores'] + sorted(inside['store'].unique()))
        if store == 'All stores':
            show_table(summarise(inside, ['store']))
        else:
            show_table(summarise(inside[inside['store'] == store], ['hour']))

    with st.expander('Weekly numbers as a table'):
        show_table(summarise(view, ['week']))
