"""
Taxes: estimate federal and state income tax and take-home pay on a wage.

Assumes a single filer with no dependents who takes the standard deduction,
for tax year 2026.

Sources:
- Federal brackets and standard deduction: IRS Rev. Proc. 2025-32.
- Social Security wage base: SSA 2026 figure.
- State brackets, deductions and exemptions: Tax Foundation, "State
  Individual Income Tax Rates and Brackets, as of January 1, 2026".

Simplifications: local income taxes (e.g. NYC, Ohio cities, Maryland
counties) are ignored. So are state phase-outs of deductions, exemptions or
low brackets at higher incomes, Missouri's deduction for federal tax, and
Utah's phase-out of its taxpayer credit.
"""

# Brackets are (lower bound, rate) pairs, lowest first.

FEDERAL_STANDARD_DEDUCTION = 16_100

FEDERAL_BRACKETS = [
    (0, 0.10),
    (12_400, 0.12),
    (50_400, 0.22),
    (105_700, 0.24),
    (201_775, 0.32),
    (256_225, 0.35),
    (640_600, 0.37),
]

SOCIAL_SECURITY_RATE = 0.062
SOCIAL_SECURITY_WAGE_BASE = 184_500
MEDICARE_RATE = 0.0145
ADDITIONAL_MEDICARE_RATE = 0.009
ADDITIONAL_MEDICARE_THRESHOLD = 200_000

# States with no tax on wage income. (Washington taxes capital gains only;
# New Hampshire no longer taxes interest and dividends.)
NO_WAGE_TAX_STATES = {
    "Alaska", "Florida", "Nevada", "New Hampshire", "South Dakota",
    "Tennessee", "Texas", "Washington", "Wyoming",
}

# deduction: standard deduction plus personal exemption, subtracted from
#            income before the brackets apply.
# credit:    flat amount subtracted from the computed tax.
STATE_TAX = {
    "Alabama": {"deduction": 3_000 + 1_500, "brackets": [(0, 0.02), (500, 0.04), (3_000, 0.05)],
                "deducts_federal_tax": True},
    "Arizona": {"deduction": 8_350, "brackets": [(0, 0.025)]},
    "Arkansas": {"deduction": 2_470, "credit": 29, "brackets": [(0, 0.02), (4_600, 0.039)]},
    "California": {"deduction": 5_540, "credit": 153,
                   "brackets": [(0, 0.01), (11_079, 0.02), (26_264, 0.04), (41_452, 0.06),
                                (57_542, 0.08), (72_724, 0.093), (371_479, 0.103),
                                (445_771, 0.113), (742_953, 0.123), (1_000_000, 0.133)]},
    "Colorado": {"deduction": 16_100, "brackets": [(0, 0.044)]},
    "Connecticut": {"deduction": 15_000,
                    "brackets": [(0, 0.02), (10_000, 0.045), (50_000, 0.055), (100_000, 0.06),
                                 (200_000, 0.065), (250_000, 0.069), (500_000, 0.0699)]},
    "Delaware": {"deduction": 3_250, "credit": 110,
                 "brackets": [(0, 0.0), (2_000, 0.022), (5_000, 0.039), (10_000, 0.048),
                              (20_000, 0.052), (25_000, 0.0555), (60_000, 0.066)]},
    "Georgia": {"deduction": 12_000, "brackets": [(0, 0.0519)]},
    "Hawaii": {"deduction": 4_400 + 1_144,
               "brackets": [(0, 0.014), (9_600, 0.032), (14_400, 0.055), (19_200, 0.064),
                            (24_000, 0.068), (36_000, 0.072), (48_000, 0.076), (125_000, 0.079),
                            (175_000, 0.0825), (225_000, 0.09), (275_000, 0.10), (325_000, 0.11)]},
    "Idaho": {"deduction": 16_100, "brackets": [(0, 0.0), (4_811, 0.053)]},
    "Illinois": {"deduction": 2_925, "brackets": [(0, 0.0495)]},
    "Indiana": {"deduction": 1_000, "brackets": [(0, 0.0295)]},
    "Iowa": {"deduction": 16_100, "credit": 40, "brackets": [(0, 0.038)]},
    "Kansas": {"deduction": 3_605 + 9_160, "brackets": [(0, 0.052), (23_000, 0.0558)]},
    "Kentucky": {"deduction": 3_360, "brackets": [(0, 0.035)]},
    "Louisiana": {"deduction": 12_875, "brackets": [(0, 0.03)]},
    "Maine": {"deduction": 8_350 + 5_300, "brackets": [(0, 0.058), (27_399, 0.0675), (64_849, 0.0715)]},
    "Maryland": {"deduction": 3_350 + 3_200,
                 "brackets": [(0, 0.02), (1_000, 0.03), (2_000, 0.04), (3_000, 0.0475),
                              (100_000, 0.05), (125_000, 0.0525), (150_000, 0.055),
                              (250_000, 0.0575), (500_000, 0.0625), (1_000_000, 0.065)]},
    "Massachusetts": {"deduction": 4_400, "brackets": [(0, 0.05), (1_083_150, 0.09)]},
    "Michigan": {"deduction": 5_900, "brackets": [(0, 0.0425)]},
    "Minnesota": {"deduction": 15_300,
                  "brackets": [(0, 0.0535), (33_310, 0.068), (109_430, 0.0785), (203_150, 0.0985)]},
    "Mississippi": {"deduction": 2_300 + 6_000, "brackets": [(0, 0.0), (10_000, 0.04)]},
    "Missouri": {"deduction": 16_100,
                 "brackets": [(0, 0.0), (1_348, 0.02), (2_696, 0.025), (4_044, 0.03),
                              (5_392, 0.035), (6_740, 0.04), (8_088, 0.045), (9_436, 0.047)]},
    "Montana": {"deduction": 16_100, "brackets": [(0, 0.047), (47_500, 0.0565)]},
    "Nebraska": {"deduction": 8_850, "credit": 176,
                 "brackets": [(0, 0.0246), (4_130, 0.0351), (24_760, 0.0455)]},
    "New Jersey": {"deduction": 1_000,
                   "brackets": [(0, 0.014), (20_000, 0.0175), (35_000, 0.035), (40_000, 0.0553),
                                (75_000, 0.0637), (500_000, 0.0897), (1_000_000, 0.1075)]},
    "New Mexico": {"deduction": 16_100,
                   "brackets": [(0, 0.015), (5_500, 0.032), (16_500, 0.043), (33_500, 0.047),
                                (66_500, 0.049), (210_000, 0.059)]},
    "New York": {"deduction": 8_000,
                 "brackets": [(0, 0.039), (8_500, 0.044), (11_700, 0.0515), (13_900, 0.054),
                              (80_650, 0.059), (215_400, 0.0685), (1_077_550, 0.0965),
                              (5_000_000, 0.103), (25_000_000, 0.109)]},
    "North Carolina": {"deduction": 12_750, "brackets": [(0, 0.0399)]},
    "North Dakota": {"deduction": 16_100, "brackets": [(0, 0.0), (48_475, 0.0195), (244_825, 0.025)]},
    "Ohio": {"deduction": 2_400, "brackets": [(0, 0.0), (26_050, 0.0275)]},
    "Oklahoma": {"deduction": 6_350 + 1_000,
                 "brackets": [(0, 0.0), (3_750, 0.025), (4_900, 0.035), (7_200, 0.045)]},
    "Oregon": {"deduction": 2_910, "credit": 256,
               "brackets": [(0, 0.0475), (4_550, 0.0675), (11_400, 0.0875), (125_000, 0.099)]},
    "Pennsylvania": {"deduction": 0, "brackets": [(0, 0.0307)]},
    "Rhode Island": {"deduction": 11_200 + 5_250,
                     "brackets": [(0, 0.0375), (82_050, 0.0475), (186_450, 0.0599)]},
    "South Carolina": {"deduction": 8_350, "brackets": [(0, 0.0), (3_640, 0.03), (18_230, 0.06)]},
    "Utah": {"deduction": 0, "credit": 966, "brackets": [(0, 0.045)]},
    "Vermont": {"deduction": 7_650 + 5_300,
                "brackets": [(0, 0.0335), (49_400, 0.066), (119_700, 0.076), (249_700, 0.0875)]},
    "Virginia": {"deduction": 8_750 + 930,
                 "brackets": [(0, 0.02), (3_000, 0.03), (5_000, 0.05), (17_000, 0.0575)]},
    "West Virginia": {"deduction": 2_000,
                      "brackets": [(0, 0.0222), (10_000, 0.0296), (25_000, 0.0333),
                                   (40_000, 0.0444), (60_000, 0.0482)]},
    "Wisconsin": {"deduction": 13_960 + 700,
                  "brackets": [(0, 0.035), (15_110, 0.044), (51_950, 0.053), (332_720, 0.0765)]},
}


def _bracket_tax(taxable_income, brackets):
    tax = 0.0
    for i, (lower, rate) in enumerate(brackets):
        if taxable_income <= lower:
            break
        upper = brackets[i + 1][0] if i + 1 < len(brackets) else taxable_income
        tax += (min(taxable_income, upper) - lower) * rate
    return tax


def get_federal_income_tax(wage):
    taxable = max(wage - FEDERAL_STANDARD_DEDUCTION, 0)
    return _bracket_tax(taxable, FEDERAL_BRACKETS)


def get_payroll_tax(wage):
    """Employee share of Social Security and Medicare (FICA)."""
    social_security = min(wage, SOCIAL_SECURITY_WAGE_BASE) * SOCIAL_SECURITY_RATE
    medicare = wage * MEDICARE_RATE
    medicare += max(wage - ADDITIONAL_MEDICARE_THRESHOLD, 0) * ADDITIONAL_MEDICARE_RATE
    return social_security + medicare


def get_state_income_tax(wage, state):
    """State income tax on a wage, 0 for states without one, None if unknown."""
    if state in NO_WAGE_TAX_STATES:
        return 0.0

    rules = STATE_TAX.get(state)
    if rules is None:
        return None

    taxable = wage - rules["deduction"]
    if rules.get("deducts_federal_tax"):
        taxable -= get_federal_income_tax(wage)

    tax = _bracket_tax(max(taxable, 0), rules["brackets"])
    return max(tax - rules.get("credit", 0), 0.0)


def get_tax_breakdown(wage, state):
    """Rounded taxes and take-home pay for a wage in a state, or None."""
    state_tax = get_state_income_tax(wage, state)
    if state_tax is None:
        return None

    federal = get_federal_income_tax(wage)
    payroll = get_payroll_tax(wage)

    return {
        "federal_income_tax": round(federal),
        "payroll_tax": round(payroll),
        "state_income_tax": round(state_tax),
        "take_home": round(wage - federal - payroll - state_tax),
    }
