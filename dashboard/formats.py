"""How things look: colours, styles, number formats and table headings."""
import math

import streamlit as st

COLOURS = {'Night': '#257de0', 'Day': '#f47230',
           'Actual (as in the scorecard)': '#9aa0a6', 'With your settings': '#257de0',
           'Profit': '#00875a', 'Loss': '#d03b3b'}

# smaller text in the number cards
TEXT_STYLE = '<style>[data-testid="stMetricValue"] {font-size: 1.4rem}</style>'

# keeps the six top boxes on one line and equal in size; the text gets smaller on a small window
CARD_STYLE = '''<style>
.st-key-kpis { container-type: inline-size; }
.st-key-kpis [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 0.5rem; }
.st-key-kpis [data-testid="stColumn"] { flex: 1 1 0; min-width: 0; }
.st-key-kpis [data-testid="stMetric"] > div { padding: 0.6rem 0.5rem; height: 100%; }
.st-key-kpis [data-testid="stMetricLabel"] p { font-size: clamp(8px, 1.2cqw, 14px); }
@container (max-width: 700px) {  /* very small window: no ? icon, and a long title may use two lines */
    .st-key-kpis [data-testid="stTooltipIcon"] { display: none; }
    .st-key-kpis [data-testid="stMetricLabel"] * { white-space: normal; }
    .st-key-kpis [data-testid="stMetric"] > div { padding: 0.4rem 0.2rem; }
}
.st-key-kpis [data-testid="stMetricValue"] { font-size: clamp(9px, 2.1cqw, 24px); }
</style>'''


# ---------- how numbers are written ----------
def minus(value):
    return '-' if value < 0 else ''


def rupees(value):
    return f'{minus(value)}₹{abs(value):,.2f}'


def lakh(value):
    return f'{minus(value)}₹{abs(value) / 100_000:,.2f} L'


def money(value):
    """Big amounts in lakhs or crores, small ones in rupees."""
    if abs(value) >= 10_000_000:
        return f'{minus(value)}₹{abs(value) / 10_000_000:,.2f} Cr'
    if abs(value) >= 100_000:
        return lakh(value)
    return f'{minus(value)}₹{abs(value):,.0f}'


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


# ---------- tables ----------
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
    'Margin per order': ('Contribution margin per order', rupees),
    'Repeat rate %': ('Repeat customers (%)', percent),
    'On-time %': ('On-time orders (%)', percent),
    'orders': ('Night orders', count),
    'day_orders': ('Day orders under ₹200', count),
    'margin': ('Contribution margin per order', rupees),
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
    'margin_per_order': ('Contribution margin per order, before store cost', rupees),
    'margin_per_customer': ('Contribution margin per customer, before store cost', rupees),
    'option': ('Option', str),
    'margin_per_night_order': ('Contribution margin per night order', rupees),
    'result': ('4-week night profit or loss', lakh),
    'actual_margin': ('Actual contribution margin per order', rupees),
    'new_margin': ('Contribution margin per order with new fee', rupees),
    'order_size': ('Order value', str),
    'share_%': ('Share of orders (%)', whole_percent),
    'aov': ('Avg order value', rupees),
    'fee_new': ('New fee', rupees),
    'earned_now': ('Earned per order at ₹25', rupees),
    'earned_new': ('Earned per order, new fee', rupees),
    'margin_now': ('Contribution margin per order today', rupees),
    'margin_with_fee': ('Contribution margin per order with the fee', rupees),
    'extra': ('Extra money in 4 weeks', money),
    'aov_needed': ('Order value needed to break even', rupees),
    'aov_rise': ('Rise needed', rupees),
}

# in the scorecard the same short name means the margin after every cost
SCORECARD_HEADINGS = {'margin_per_order': 'Contribution margin per order'}


def show_table(table, headings={}):
    names = {}
    formats = {}
    for column in table.columns:
        heading, write = COLUMNS[column]
        names[column] = headings.get(column, heading)
        formats[names[column]] = write
    # style.format changes only how a number looks, so sorting still works
    st.dataframe(table.rename(columns=names).style.format(formats), hide_index=True)
