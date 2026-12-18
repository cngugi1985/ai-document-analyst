from wages import get_seniority

cases = {
    # Senior
    "Senior Talent Manager": "senior",
    "Sr. Software Engineer": "senior",
    "Lead Data Analyst": "senior",
    "Principal Engineer": "senior",
    "Director of Marketing": "senior",
    "Head of Product": "senior",
    "VP of Engineering": "senior",
    "Vice President, Finance": "senior",
    "Chief of Staff": "senior",
    "Staff Engineer, QMS": "senior",
    "Staff Software Engineer": "senior",
    "Software Engineer III": "senior",
    "Senior Associate": "senior",
    "Associate Director": "senior",
    # Entry
    "Junior Accountant": "entry",
    "Marketing Intern": "entry",
    "Associate Product Manager": "entry",
    "Software Engineer I": "entry",
    "Graduate Teaching Assistant": "entry",
    # Mid
    "Talent Acquisition Manager": "mid",
    "Staff Accountant": "mid",
    "Software Engineer II": "mid",
    "Registered Nurse": "mid",
    "Business Analyst": "mid",
}

failures = 0

for title, expected in cases.items():
    actual = get_seniority(title)
    status = "ok" if actual == expected else "FAIL"

    if actual != expected:
        failures += 1

    print(f"{status:4}  {title:30} {actual:7} (expected {expected})")

print("-" * 40)
print(f"{len(cases) - failures}/{len(cases)} passed")
