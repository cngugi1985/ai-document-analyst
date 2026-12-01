"""
Wage data: resume job title -> BLS occupation -> median annual wage by state.

Source: U.S. Bureau of Labor Statistics (OEWS), via wagedex-state-wages.csv.
"""

import re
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

# Resume job titles whose BLS occupation has a different name. A title
# matches when it contains the phrase as whole words; longer phrases win.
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
    "Business Intelligence Analyst": "Data Scientists",
    "Supply Chain Manager": "Logisticians",
    "Teaching Assistant": "Teaching Assistants, Postsecondary",
    "Software Engineer": "Software Developers",
    "Backend Developer": "Software Developers",
    "Back-End Developer": "Software Developers",
    "Full Stack Developer": "Software Developers",
    "Full-Stack Developer": "Software Developers",
    "Frontend Developer": "Web Developers",
    "Front-End Developer": "Web Developers",
    "QA Engineer": "Software Quality Assurance Analysts and Testers",
    "Software Tester": "Software Quality Assurance Analysts and Testers",
    "Financial Analyst": "Financial and Investment Analysts",
    "Marketing Coordinator": "Market Research Analysts and Marketing Specialists",
    "HR Generalist": "Human Resources Specialists",
    "HR Specialist": "Human Resources Specialists",
    "Recruiter": "Human Resources Specialists",
    "Cybersecurity Analyst": "Information Security Analysts",
    "Security Analyst": "Information Security Analysts",
    "Network Administrator": "Network and Computer Systems Administrators",
    "Systems Administrator": "Network and Computer Systems Administrators",
    "IT Support Specialist": "Computer User Support Specialists",
    "Help Desk Technician": "Computer User Support Specialists",
    "High School Teacher": "Secondary School Teachers, Except Special and Career/Technical Education",
    "Middle School Teacher": "Middle School Teachers, Except Special and Career/Technical Education",
    "Elementary School Teacher": "Elementary School Teachers, Except Special Education",
    "Elementary Teacher": "Elementary School Teachers, Except Special Education",
    "Truck Driver": "Heavy and Tractor-Trailer Truck Drivers",
    "Barista": "Fast Food and Counter Workers",
    "Administrative Assistant": "Secretaries and Administrative Assistants, Except Legal, Medical, and Executive",
}

# Words that describe level or seniority rather than the occupation.
LEVEL_WORDS = {
    "junior", "jr", "senior", "sr", "lead", "principal", "staff",
    "intern", "trainee", "entry", "level", "associate",
    "i", "ii", "iii", "iv", "1", "2", "3",
}

# Names a BLS occupation yields that are too broad to match on their own
# ("Agents and Business Managers of Artists...", "Securities, Commodities...").
TOO_GENERIC = {"agent", "security"}

# How close a title must be to a BLS name to count as a typo of it.
TYPO_CUTOFF = 0.9


def _singular(word):
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "shes", "sses", "xes")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us")):
        return word[:-1]
    return word


def _normalize(text, drop_level_words=False):
    """'Senior Data Analysts' -> 'data analyst' (lowercase, singular)."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    if drop_level_words:
        words = [w for w in words if w not in LEVEL_WORDS]
    return " ".join(_singular(w) for w in words)


def _name_variants(occupation):
    """
    Plain job names a BLS occupation covers, e.g.
    'Accountants and Auditors' -> accountant, auditor;
    'Financial and Investment Analysts' -> ..., financial analyst.
    """
    main = occupation.split(",")[0]
    parts = [p.strip() for p in main.split(" and ")]

    # A lone word is a job name only when BLS uses it as a plural noun
    # ("Accountants", "Chefs"), not a modifier ("Advertising and ...",
    # "Art, Drama, and Music Teachers").
    variants = {
        _normalize(p) for p in parts
        if " " in p or p.endswith("s")
    }

    # "X and Y Zs": X shares the trailing noun with Y.
    if len(parts) == 2 and " " not in parts[0] and " " in parts[1]:
        rest = parts[1].split()
        variants.add(_normalize(f"{parts[0]} {rest[-1]}"))
        variants.add(_normalize(f"{parts[0]} {' '.join(rest[1:])}"))

    # "W X and Ys": W also modifies Y ("Nursing Instructors and Teachers"
    # is nursing teachers, not all teachers).
    if len(parts) == 2 and " " in parts[0] and " " not in parts[1]:
        modifiers = parts[0].split()[:-1]
        variants.discard(_normalize(parts[1]))
        variants.add(_normalize(" ".join(modifiers + [parts[1]])))

    return variants


def get_bls_occupation(job_title):
    """Return the mapped BLS occupation if a known title appears in job_title."""
    title = f" {_normalize(job_title)} "

    for phrase in sorted(OCCUPATION_MAPPING, key=len, reverse=True):
        if f" {_normalize(phrase)} " in title:
            return OCCUPATION_MAPPING[phrase]

    return None


def get_all_occupations():
    return sorted(
        df["occ_title"]
        .unique()
        .tolist()
    )


def _build_variants():
    """
    Plain job name -> BLS occupation. Skips "All Other" catch-alls, and drops
    names that fit more than one occupation (e.g. "sales representative"),
    since picking one would be a guess.
    """
    owners = {}
    for occupation in get_all_occupations():
        if "all other" in occupation.lower():
            continue
        for variant in _name_variants(occupation) - TOO_GENERIC:
            owners.setdefault(variant, set()).add(occupation)

    return {
        variant: occupations.pop()
        for variant, occupations in owners.items()
        if len(occupations) == 1
    }


_VARIANTS = _build_variants()


def find_matching_occupation(role):
    """
    Match a job title to a BLS occupation only when the title (minus level
    words like Senior or Junior) names that occupation, allowing for small
    typos. Returns None rather than guess.
    """
    title = _normalize(role, drop_level_words=True)

    if not title:
        return None

    if title in _VARIANTS:
        return _VARIANTS[title]

    matches = get_close_matches(title, _VARIANTS, n=1, cutoff=TYPO_CUTOFF)

    if matches:
        return _VARIANTS[matches[0]]

    return None


def match_occupation(job_title):
    """The BLS occupation for a resume job title, or None if not confident."""
    return (
        get_bls_occupation(job_title)
        or find_matching_occupation(job_title)
    )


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
        "pct75_wage": row["pct75_annual_wage"]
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


def is_entry_level(job_title):
    return bool(ENTRY_LEVEL_PATTERN.search(job_title))


def get_compensation_intelligence(job_title, state):
    """Median annual wage for a resume job title in a state, or None."""
    occupation = match_occupation(job_title)

    if not occupation:
        return None

    result = get_real_compensation(occupation, state)

    if not result:
        return None

    # BLS has no pay-by-experience data, so early-career titles get the
    # lower half of the occupation's pay (10th to 50th percentile) instead
    # of the middle 50%.
    if is_entry_level(job_title) and not pd.isna(result["pct10_wage"]):
        range_low = result["pct10_wage"]
        range_high = result["median_wage"]
        range_label = "Entry-Level Range"
        range_description = "Lower half of annual pay"
        range_percentiles = "10th to 50th percentile"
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
