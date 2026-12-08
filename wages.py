"""
Wage data: resume job title -> BLS occupation -> median annual wage by state.

Source: U.S. Bureau of Labor Statistics (OEWS), via wagedex-state-wages.csv.
"""

import re
from difflib import get_close_matches
from functools import lru_cache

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


@lru_cache(maxsize=512)
def find_matching_occupation(role):
    """Match a job title to a BLS occupation name.

    Asks the AI model first, since it understands what a job does
    ("Talent Manager" is HR work, not sales). Returns None when the model
    says the title isn't a recognizable job. Only if the model can't be
    reached or gives an unusable answer does it fall back to spelling
    similarity, so the user still gets pay figures.
    """
    occupations = get_all_occupations()

    try:
        # Imported here so wages.py still loads without an API key.
        from ai_service import match_occupation
        return match_occupation(role, occupations)
    except Exception as error:
        print(f"AI OCCUPATION MATCH FAILED: {error}")

    matches = get_close_matches(
        role,
        occupations,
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
        "pct10_wage": row["pct10_annual_wage"],
        "pct25_wage": row["pct25_annual_wage"],
        "pct75_wage": row["pct75_annual_wage"],
        "pct90_wage": row["pct90_annual_wage"]
    }


# Titles that signal an early-career role. "Associate" counts only when it
# isn't part of a senior title like Associate Director or Associate Professor.
ENTRY_LEVEL_PATTERN = re.compile(
    r"\b(junior|jr\.?|entry[- ]level|intern|internship|trainee|"
    r"apprentice|graduate|new grad)\b"
    r"|\bassociate\b(?!\s+(director|vice president|vp|professor|dean|"
    r"partner|principal|general counsel|chief))"
    r"|\b(i|1)\s*$",
    re.IGNORECASE
)


# Titles that signal a senior role within an occupation. "Staff" counts
# only in technical titles (Staff Engineer), not Staff Accountant. Manager
# isn't here: the occupation match already handles manager roles.
SENIOR_PATTERN = re.compile(
    r"\b(senior|sr\.?|lead|principal|director|head of|"
    r"vice president|vp|svp|evp|chief)\b"
    r"|\bstaff\s+(\w+\s+)?(engineer|scientist|developer|architect|designer)\b"
    r"|\b(iii|iv|3|4)\s*$",
    re.IGNORECASE
)


def is_entry_level(job_title):
    return bool(ENTRY_LEVEL_PATTERN.search(job_title))


def is_senior(job_title):
    return bool(SENIOR_PATTERN.search(job_title))


def get_seniority(job_title):
    """Return "senior", "entry" or "mid" for a job title.

    Senior is checked first so "Senior Associate" isn't read as entry level.
    """
    if is_senior(job_title):
        return "senior"

    if is_entry_level(job_title):
        return "entry"

    return "mid"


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

    # BLS has no pay-by-experience data, so the title's seniority picks
    # which part of the occupation's pay to show: the lower half for
    # early-career titles, the upper half for senior ones, and the middle
    # 50% otherwise.
    seniority = get_seniority(job_title)

    if seniority == "entry" and not pd.isna(result["pct10_wage"]):
        range_low = result["pct10_wage"]
        range_high = result["median_wage"]
        range_label = "Entry-Level Range"
        range_description = "Lower half of annual pay"
        range_percentiles = "10th to 50th percentile"
    elif seniority == "senior" and not pd.isna(result["pct75_wage"]):
        range_low = result["median_wage"]
        range_label = "Senior-Level Range"
        range_description = "Upper half of annual pay"

        # BLS leaves the 90th percentile blank for a few very high-paid
        # occupations; stop at the 75th percentile there.
        if not pd.isna(result["pct90_wage"]):
            range_high = result["pct90_wage"]
            range_percentiles = "50th to 90th percentile"
        else:
            range_high = result["pct75_wage"]
            range_percentiles = "50th to 75th percentile"
    else:
        range_low = result["pct25_wage"]
        range_high = result["pct75_wage"]
        range_label = "Market Range"
        range_description = "Middle 50% of annual pay"
        range_percentiles = "25th to 75th percentile"

    return {
        "job_title": job_title,
        "occupation": occupation,
        "state": state,
        "state_compensation": int(result["median_wage"]),
        "range_low": int(range_low),
        "range_high": int(range_high),
        "range_label": range_label,
        "range_description": range_description,
        "range_percentiles": range_percentiles,
        "source": BLS_SOURCE
    }
