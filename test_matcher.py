from wages import (
    match_occupation
)

roles = [
    "Staff Engineer, QMS",
    "Quality Manager",
    "Supply Chain Manager",
    "Manufacturing Engineer",
    "Business Analyst"
]

for role in roles:

    print(role)

    print(
        match_occupation(role)
    )

    print("-" * 40)