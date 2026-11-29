"""
Cost of living: adjust a salary for each state's price level.

Source: U.S. Bureau of Economic Analysis Regional Price Parities, via
COLI_CLEAN.csv (100 = national average).
"""

import pandas as pd

df = pd.read_csv("COLI_CLEAN.csv")


def get_cost_of_living(state):
    result = df[
        df["GeoName"] == state
    ]

    if result.empty:
        return None

    row = result.iloc[0]

    return float(row["2024"])


def get_adjusted_salary(salary, cost_of_living):
    return round(
        salary / (cost_of_living / 100)
    )


def get_roi_salary(salary, state):
    """Salary in national-average dollars for the given state, or None."""
    coli = get_cost_of_living(state)

    if not coli:
        return None

    return get_adjusted_salary(salary, coli)
