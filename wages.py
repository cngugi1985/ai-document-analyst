"""
Wage data: resume job title -> BLS occupation -> median annual wage by state.

Source: U.S. Bureau of Labor Statistics (OEWS), via wagedex-state-wages.csv.
"""

from difflib import get_close_matches

import pandas as pd

BLS_SOURCE = "U.S. Bureau of Labor Statistics, OEWS May 2025"

# Load and normalize the wage data once.
df = pd.read_csv(
    "wagedex-state-wages.csv",
    comment="#"
)
df = df.dropna(subset=["occ_title", "state"])
df["occ_title"] = df["occ_title"].astype(str).str.strip()
df["state"] = df["state"].astype(str).str.strip()

# Resume job titles -> BLS occupation names, checked before fuzzy matching.
OCCUPATION_MAPPING = {
    "Quality Engineer": "Industrial Engineers",
    "Manufacturing Engineer": "Industrial Engineers",
    "Mechanical Engineer": "Mechanical Engineers",
    "Staff Engineer": "Industrial Engineers",
    "Project Manager": "Project Management Specialists",
    "Quality Manager": "Industrial Production Managers",
    "QMS Manager": "Industrial Production Managers",
    "Operations Manager": "General and Operations Managers",
    "Business Analyst": "Management Analysts",
    # O*NET classifies data and BI analysts under SOC 15-2051.
    "Data Analyst": "Data Scientists",
    "Supply Chain Manager": "Logisticians",
    "Teaching Assistant": "Teaching Assistants, Postsecondary",
}


def get_bls_occupation(job_title):
    """Return the mapped BLS occupation if a known title appears in job_title."""
    for title, occupation in OCCUPATION_MAPPING.items():
        if title.lower() in job_title.lower():
            return occupation

    return None


def get_all_occupations():
    return sorted(
        df["occ_title"]
        .unique()
        .tolist()
    )


def find_matching_occupation(role):
    """Fuzzy-match a job title to the closest BLS occupation name."""
    matches = get_close_matches(
        role,
        get_all_occupations(),
        n=1,
        cutoff=0.3
    )

    if matches:
        return matches[0]

    return None


def get_real_compensation(occupation, state):
    print(f"LOOKUP OCCUPATION: {occupation}")
    print(f"LOOKUP STATE: {state}")

    result = df[
        (df["occ_title"].str.lower() == occupation.lower())
        &
        (df["state"].str.lower() == state.lower())
    ]

    print(f"MATCHES FOUND: {len(result)}")

    if result.empty:
        return None

    row = result.iloc[0]

    # Some rows have no published median wage; treat them as no data.
    if pd.isna(row["median_annual_wage"]):
        return None

    return {
        "occupation": row["occ_title"],
        "state": row["state"],
        "median_wage": row["median_annual_wage"],
        "pct25_wage": row["pct25_annual_wage"],
        "pct75_wage": row["pct75_annual_wage"]
    }


def get_compensation_intelligence(job_title, state):
    """Median annual wage for a resume job title in a state, or None."""
    occupation = (
        get_bls_occupation(job_title)
        or find_matching_occupation(job_title)
    )

    if not occupation:
        return None

    result = get_real_compensation(occupation, state)

    if not result:
        return None

    return {
        "job_title": job_title,
        "occupation": occupation,
        "state": state,
        "state_compensation": int(result["median_wage"]),
        # Middle 50% of pay: 25th to 75th percentile.
        "range_low": int(result["pct25_wage"]),
        "range_high": int(result["pct75_wage"]),
        "source": BLS_SOURCE
    }
