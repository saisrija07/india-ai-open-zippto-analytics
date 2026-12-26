"""What each tab of the dashboard shows: one function per tab, in the order of the tabs."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import night_plan
from formats import COLOURS, SCORECARD_HEADINGS, count, count_up, lakh, rupees, show_table


# ---------- the six numbers ----------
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
    """The same six numbers, one row for each city, store or hour."""
    rows = []
    for value, part in df.groupby(column):
        row = {column: value}
        row.update(measures(part))
        rows.append(row)
    return pd.DataFrame(rows)


def group_name(group):
    """free_delivery -> Free delivery"""
    return group.replace('_', ' ').capitalize()


# ---------- Overview ----------
def overview(view):
    value_against_margin(view)

    st.subheader('Where the money from one order goes')
    st.caption('Each circle is the average order value. One slice is cut at a time: green is what is left, yellow '
               'is the slice being cut, blue is money added, grey is already gone. A red slice pulled out of the '
               'circle is money lost.')
    for time, part in view.groupby('time'):
        st.markdown(f'#### {time} order')
        st.plotly_chart(order_circles(part.mean(numeric_only=True)), key=f'circles_{time}')


def value_against_margin(view):
    """Scatter plot with one dot per order, and the break-even order value."""
    st.subheader('Does a bigger order earn more? Order value against contribution margin')
    st.caption('Each dot is one order. Below the dashed line, an order loses money. '
               'Drag on the chart to zoom in, double click to zoom out.')

    # small, see-through dots, because there are so many of them
    chart = px.scatter(view[['gmv', 'margin', 'time']], x='gmv', y='margin', color='time',
                       color_discrete_map=COLOURS, category_orders={'time': ['Day', 'Night']},
                       labels={'gmv': 'Order value (₹)', 'margin': 'Contribution margin per order (₹)', 'time': 'Time'})
    chart.update_traces(marker={'size': 3, 'opacity': 0.25},
                        hovertemplate='Order value ₹%{x:,.2f}<br>Contribution margin ₹%{y:,.2f}')
    chart.add_hline(y=0, line_dash='dash', line_color='grey')
    chart.update_layout(legend={'itemsizing': 'constant'})
    st.plotly_chart(chart)

    for time, part in view.groupby('time'):
        if len(part) < 100:
            continue  # too few orders to say anything
        correlation = part['gmv'].corr(part['margin'])
        slope, start = np.polyfit(part['gmv'], part['margin'], 1)  # best straight line
        break_even = -start / slope  # order value where the line crosses zero
        st.markdown(f'**{time} orders:** correlation **{correlation:.2f}** · an order breaks even at about '
                    f'**₹{break_even:,.0f}** · the average order is ₹{part["gmv"].mean():,.0f}')
    st.caption('Correlation goes from -1 to 1, and close to 1 means the two rise together. A link is expected '
               'here, because contribution margin is worked out from order value (22% of it).')


def order_circles(order):
    """One circle for each step from the average order value down to the contribution margin.

    `order` holds the average of every column. A whole circle is the order value.
    """
    aov = order['gmv']
    gross_profit = order['revenue'] - order['delivery_fee']  # our 22% of the goods
    goods_cost = aov - order['discount'] - gross_profit
    after_rider = order['revenue'] - order['rider_cost']
    after_packaging = after_rider - order['packaging_cost']
    margin = after_packaging - order['store_cost']

    store_words = 'No night store cost'
    if order['store_cost'] > 0:
        store_words = f'− Night store {rupees(order["store_cost"])}'

    # each circle: title, words under it, money left after this step
    steps = [
        ('Order value', 'What the customer buys', aov),
        ('Gross profit', f'− Goods {rupees(goods_cost)}<br>− Discount {rupees(order["discount"])}', gross_profit),
        ('Delivery fee', f'+ Delivery fee {rupees(order["delivery_fee"])}', order['revenue']),
        ('Rider', f'− Rider {rupees(order["rider_cost"])}', after_rider),
        ('Packaging', f'− Packaging {rupees(order["packaging_cost"])}', after_packaging),
        ('Contribution margin', store_words, margin),
    ]

    figure = go.Figure()
    before = aov
    for number, (title, words, left) in enumerate(steps):
        # the five slices of this circle, in rupees
        green = max(min(before, left), 0)  # still there after this step
        yellow = max(max(before, 0) - max(left, 0), 0)  # being cut now
        added = max(left - before, 0)
        red = max(-left, 0)  # more has been spent than the order brought in
        grey = max(aov - green - yellow - added - red, 0)
        before = left

        # slices run clockwise from the top: the cut ones first, so the cutting moves clockwise
        slices = [grey, added, yellow, green, red]
        start = number / len(steps)
        end = start + 1 / len(steps)
        figure.add_pie(values=slices, labels=['Already cut', 'Added', 'Cut now', 'Left', 'Loss'],
                       marker={'colors': ['#e4e4e2', '#2a78d6', '#eda100', '#008300', COLOURS['Loss']],
                               'line': {'color': 'white', 'width': 1}},
                       pull=[0, 0, 0, 0, 0.18], sort=False, direction='clockwise', textinfo='none',
                       customdata=[rupees(value) for value in slices],
                       hovertemplate='%{label}: %{customdata}<extra></extra>',
                       domain={'x': [start + 0.012, end - 0.012], 'y': [0.28, 0.82]})

        colour = '#222222'
        if title == 'Contribution margin':
            colour = '#008300'
        if left < 0:
            colour = COLOURS['Loss']

        # title above the circle, words and amount below it
        text_place = {'x': (start + end) / 2, 'xref': 'paper', 'yref': 'paper', 'xanchor': 'center',
                      'showarrow': False}
        figure.add_annotation(y=1.0, text=f'<b>{title}</b>', **text_place)
        figure.add_annotation(y=0.14, text=words, font={'size': 12, 'color': '#555555'}, **text_place)
        figure.add_annotation(y=-0.04, text=f'<b>{rupees(left)}</b>', font={'size': 17, 'color': colour},
                              **text_place)

    figure.update_layout(showlegend=False, height=290, margin={'l': 0, 'r': 0, 't': 25, 'b': 25})
    return figure


# ---------- Drill down ----------
def drill_down(view):
    st.caption('Pick a city to see its stores, then a store to see its hours. Click a column heading to sort.')
    city = st.selectbox('City', ['All cities'] + sorted(view['city'].unique()))
    if city == 'All cities':
        show_table(breakdown(view, 'city'))
        return

    in_city = view[view['city'] == city]
    store = st.selectbox('Store', ['All stores'] + sorted(in_city['store'].unique()))
    if store == 'All stores':
        show_table(breakdown(in_city, 'store'))
    else:
        show_table(breakdown(in_city[in_city['store'] == store], 'hour'))


# ---------- Night economics ----------
def night_economics(selected):
    st.caption('Night orders only. Uses the week and city filters.')
    night = selected[selected['time'] == 'Night']
    if night.empty:
        st.info('No night orders in these weeks.')
        return

    table = night.groupby('city').agg(orders=('margin', 'size'), margin=('margin', 'mean'),
                                      store_per_order=('store_cost', 'mean'), store_total=('store_cost', 'sum'))
    store_nights = (table['store_total'] / night_plan.STORE_COST).round()
    table['orders_per_store_night'] = table['orders'] / store_nights
    # a store breaks even when its orders cover its cost for the night
    table['break_even_orders'] = night_plan.STORE_COST / (table['margin'] + table['store_per_order'])
    show_table(table.drop(columns='store_total').reset_index())


# ---------- Experiment ----------
def experiment(selected, users, cities):
    st.caption('Night orders only. Control paid ₹25 for delivery, the free delivery group paid ₹0. '
               'Uses the week and city filters, not hour band or group. Significance tests are in notebook 03.')
    night = selected[selected['time'] == 'Night']
    if night.empty:
        st.info('No night orders in these weeks.')
        return

    if cities:
        users = users[users['city'].isin(cities)]
    # everyone put in a group, including people who never ordered
    assigned = users.groupby('group')['users'].sum()

    # margin before store cost, because the store is paid for anyway
    night = night_plan.add_before_store(night)
    by_group = night.groupby('group')
    results = pd.DataFrame({
        'assigned_customers': assigned,
        'ordered_at_night_%': by_group['customer'].nunique() / assigned * 100,
        'orders_per_customer': by_group.size() / assigned,
        'avg_order_value': by_group['gmv'].mean(),
        'margin_per_order': by_group['before_store'].mean(),
        'margin_per_customer': by_group['before_store'].sum() / assigned,
    })
    results = results.rename(index=group_name).reset_index()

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


# ---------- What to do ----------
def what_to_do(city_table, scores):
    st.caption('All night orders since launch (weeks 9 to 16). The sidebar filters do not apply here.')

    st.subheader('City scorecard')
    st.caption('**Keep:** makes money. **Fix:** has at least 80% of the orders needed to break even. '
               '**Close:** below that. Break even = no profit and no loss.')
    show_table(scores, SCORECARD_HEADINGS)
    st.caption('Verdicts are based on current fees. Our plan gives the Close cities 4 weeks under a new '
               'fee first: see the **Our fee idea** page.')

    simulator(city_table)


def simulator(city_table):
    st.subheader('What-if simulator')
    st.caption('Try a delivery fee and close cities. Results are per order, like the scorecard above.')
    left, right = st.columns(2)
    fee = left.slider('Night delivery fee for everyone (₹)', 0, 50, 25, format='₹%d')
    lift = right.slider('Extra orders when delivery is free instead of ₹25 (%)', 0, 30, 15, format='%d%%')
    all_cities = list(city_table.index)
    open_cities = st.multiselect('Cities open at night', all_cities, default=all_cities)

    result = night_plan.simulate(city_table, fee, lift)
    result = result[result['city'].isin(open_cities)].copy()

    if result.empty:
        st.info('No city is open at night, so there are no night orders.')
    else:
        actual_total = (city_table['orders'] * city_table['margin']).sum()
        actual_per_order = actual_total / city_table['orders'].sum()
        new_total = result['profit'].sum()
        new_per_order = new_total / result['orders'].sum()

        a, b = st.columns(2)
        a.metric('Actual contribution margin per night order', rupees(actual_per_order), border=True)
        change = new_per_order - actual_per_order
        sign = '-' if change < 0 else '+'
        b.metric('Contribution margin per night order with your settings', rupees(new_per_order),
                 delta=f'{sign}₹{abs(change):,.2f} compared with actual', border=True)

        # for each city: the scorecard's figure next to the figure with your settings
        result['margin'] = result['profit'] / result['orders']
        actual = city_table.loc[result['city'], ['margin']].reset_index()
        actual['Which'] = 'Actual (as in the scorecard)'
        new = result[['city', 'margin']].copy()
        new['Which'] = 'With your settings'
        both = pd.concat([actual, new])
        both['Value'] = both['margin'].apply(rupees)

        st.subheader('Contribution margin per order by city (₹)')
        chart = px.bar(both, x='city', y='margin', color='Which', barmode='group', text='Value',
                       color_discrete_map=COLOURS, hover_data={'margin': False},
                       labels={'city': 'City', 'margin': 'Contribution margin per order (₹)', 'Which': ''})
        chart.update_traces(textposition='outside')
        chart.update_layout(legend={'orientation': 'h', 'y': -0.2})
        st.plotly_chart(chart)
        st.caption('Above zero = each night order makes money. Below zero = it loses money. '
                   f'All open cities over 8 weeks: {lakh(new_total)} with your settings, '
                   f'{lakh(actual_total)} actually (all cities).')
    st.caption('Estimates. Assumes a closed city loses its night orders and nothing else. The experiment only '
               'tested ₹0 and ₹25, so other fees are less certain, above ₹25 most of all.')


# ---------- Our fee idea ----------
def fee_idea(all_night, orders, users):
    options, idea_cities, sizes = night_plan.fee_idea(all_night, users)

    st.subheader('Our idea: a night fee, a small cart fee, and free night delivery on big orders')
    st.markdown(
        '| Order value | Day | Night |\n'
        '|---|---|---|\n'
        '| Under ₹200 | ₹15 delivery + ₹15 small cart | ₹25 delivery + ₹30 night + ₹15 small cart = ₹70 |\n'
        '| ₹200 to ₹499 | ₹15 delivery | ₹25 delivery + ₹30 night = ₹55 |\n'
        '| ₹500 or more | ₹15 delivery | ₹30 night |')
    st.caption('Tried on the night orders of the last 4 weeks (13 to 16). This is an estimate, not a real test: '
               'no customer has been offered this fee. The sidebar filters do not apply here.')

    st.subheader('Why order value matters')
    st.caption('Rider and packaging cost ₹65 on every night order, whatever its size, so small orders earn '
               'little or lose money. "Earned" is what one order brings in after rider and packaging, '
               'before the night store cost. Based on customers who paid the ₹25 delivery fee.')
    show_table(sizes)

    st.subheader('4-week night profit or loss under each option (₹ lakh)')
    bars = options.copy()
    bars['lakh'] = bars['result'] / 100_000
    bars['Value'] = bars['result'].apply(lakh)
    bars['Result'] = 'Profit'
    bars.loc[bars['result'] < 0, 'Result'] = 'Loss'
    chart = px.bar(bars, x='lakh', y='option', orientation='h', text='Value', color='Result',
                   color_discrete_map=COLOURS, hover_data={'lakh': False},
                   category_orders={'option': list(options['option'])},
                   labels={'lakh': 'Profit or loss (₹ lakh)', 'option': '', 'Result': ''})
    st.plotly_chart(chart)
    st.caption('"Two cities" are Gurugram and Hyderabad. "Fewer orders" is our estimate of how many people '
               'would stop because of the higher fee, based on the free delivery experiment.')
    show_table(options)

    st.subheader('By city, with the new fee and about 6% fewer orders')
    show_table(idea_cities)

    st.subheader('In the day: the ₹15 small cart fee')
    st.caption('Day orders under ₹200 in the last 4 weeks, if people keep ordering the same way. '
               'This is separate from the night figures above.')
    show_table(night_plan.small_cart_day(orders[orders['time'] == 'Day']))

    left, right = st.columns(2)
    left.subheader('How we would test it')
    left.markdown(
        '1. Stop free night delivery.\n'
        '2. For 4 weeks, give a random half of customers the new fees. The other half pays ₹15 by day '
        'and ₹25 by night.\n'
        '3. Track orders, order value and contribution margin every week.\n'
        '4. Keep all four cities open. If night delivery as a whole would not break even, close '
        'Gurugram and Hyderabad.')
    right.subheader('What could go wrong')
    right.markdown(
        '- ₹55 to ₹70 on most night orders may drive away far more customers than estimated.\n'
        '- The small cart fee may put people off ordering small baskets at all.\n'
        '- Someone who adds less than about ₹114 to reach ₹500 earns Zippto less than before.\n'
        '- Gurugram and Hyderabad still lose money in this estimate.\n'
        '- Only ₹0 and ₹25 delivery fees have ever been tried.')


# ---------- Forecast ----------
def forecast(all_night, city_table, scores):
    st.caption('All cities, next 4 weeks. The sidebar filters do not apply here.')
    ahead = night_plan.forecast(all_night, city_table)
    past = night_plan.weekly_orders(all_night)

    st.subheader('Night orders per store per night (count)')
    st.caption('Red line = orders needed to break even. Below the line, the store loses money.')
    # one small chart for each city
    columns = st.columns(len(scores))
    for i in range(len(scores)):
        name = scores['city'][i]
        chart = city_forecast_chart(name, past[name], ahead['forecast_orders'][i], scores['break_even_orders'][i])
        columns[i].plotly_chart(chart)

    st.subheader('Expected profit or loss, weeks 17 to 20')
    show_table(ahead)

    order_value_outlook(all_night)

    st.subheader('How to keep night delivery going')
    st.markdown(
        '1. **Stop free night delivery.**\n'
        '2. **Test new fees for 4 weeks** on half of customers: ₹30 night fee on every night order, '
        '₹25 night delivery waived at ₹500 or more, and a ₹15 small cart fee under ₹200, day and night.\n'
        '3. **Keep all four cities open during the test.** If night delivery as a whole would not break even, '
        'close the cities marked Close in the scorecard.\n'
        '4. **The new fee has never been tried**, so watch order numbers every week.')
    st.caption('The forecast is rough: only 8 weeks of history, and it assumes nothing changes. '
               'Notebook 04 shows how it was tested.')


def city_forecast_chart(name, past, forecast_value, needed):
    """Weeks so far as a solid line, weeks 17 to 20 as a dotted line."""
    actual = pd.DataFrame({'week': past.index, 'orders': past, 'type': 'Actual'})
    # the dotted line starts at week 16's real value, so there is no gap between the two lines
    coming = pd.DataFrame({'week': [16, 17, 18, 19, 20],
                           'orders': [past.iloc[-1]] + [forecast_value] * 4,
                           'type': 'Forecast'})
    both = pd.concat([actual, coming])
    both['Orders'] = both['orders'].apply(count)

    chart = px.line(both, x='week', y='orders', line_dash='type', title=name,
                    hover_data={'Orders': True, 'orders': False},
                    labels={'week': 'Week', 'orders': 'Orders', 'type': ''})
    chart.add_hline(y=needed, line_color='red', line_width=1, annotation_text=f'Break even: {count_up(needed)}')
    chart.update_yaxes(range=[0, 60])  # same scale, so cities can be compared
    chart.update_layout(legend={'orientation': 'h', 'y': -0.3})
    return chart


def order_value_outlook(all_night):
    """If the night order value goes up, what happens to the contribution margin?"""
    st.subheader('If the night order value goes up, where does the contribution margin go?')
    outlook = night_plan.aov_outlook(all_night)
    place = st.selectbox('Show for', list(outlook['city']), key='aov_city')
    now = outlook[outlook['city'] == place].iloc[0]

    # the points on the line: today, break even, and round order values that are not too close to those
    points = [(now['aov'], 'Today'), (now['aov_needed'], 'Break even')]
    for value in range(500, int(max(now['aov_needed'], 600)) + 101, 50):
        if abs(value - now['aov']) > 25 and abs(value - now['aov_needed']) > 25:
            points.append((value, ''))
    line = pd.DataFrame(sorted(points), columns=['aov', 'name'])

    line['margin'] = now['margin_now'] + night_plan.GROSS_MARGIN * (line['aov'] - now['aov'])
    line.loc[line['name'] == 'Break even', 'margin'] = 0
    line['Contribution margin per order'] = line['margin'].apply(rupees)
    line['4-week result'] = (line['margin'] * now['orders']).apply(lakh)

    labels = []
    for aov, name, amount in zip(line['aov'], line['name'], line['Contribution margin per order']):
        if name == 'Break even':
            labels.append(f'<b>Break even<br>at ₹{aov:,.0f}</b>')
        elif name == 'Today':
            labels.append(f'<b>Today ₹{aov:,.0f}<br>{amount}</b>')
        else:
            labels.append(amount)
    colours = [COLOURS['Profit'] if value >= -0.005 else COLOURS['Loss'] for value in line['margin']]

    chart = px.line(line, x='aov', y='margin',
                    hover_data={'Contribution margin per order': True, '4-week result': True,
                                'aov': ':,.0f', 'margin': False},
                    labels={'aov': 'Average night order value (₹)',
                            'margin': 'Contribution margin per night order (₹)'})
    chart.update_traces(mode='lines+markers+text', text=labels, textposition='top left',
                        line={'color': COLOURS['Night']}, marker={'size': 11, 'color': colours},
                        cliponaxis=False)
    chart.add_hline(y=0, line_dash='dash', line_color='grey')
    chart.update_layout(height=430)
    chart.update_xaxes(range=[line['aov'].min() - 60, line['aov'].max() + 20])
    chart.update_yaxes(range=[line['margin'].min() - 8, line['margin'].max() + 12])
    st.plotly_chart(chart)
    st.caption('Assumes the next 4 weeks look like the last 4: same number of orders, fees and costs. '
               'Each extra ₹100 of order value adds ₹22 of contribution margin. This shows what is needed, not that '
               'order values will rise.')
    show_table(outlook.drop(columns='orders'))
