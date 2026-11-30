import json
import os
import streamlit as st

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

try:
    api_key = st.secrets["OPENAI_API_KEY"]
except Exception:
    api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(
    api_key=api_key
)

MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """
You are an expert career strategist and career coach.

Focus on helping users identify:
- Career paths
- Skill development opportunities
- Valuable certifications
- Career progression opportunities

Provide concise, actionable recommendations.
"""


def _ask(
    prompt,
    max_tokens,
    temperature=None,
    use_system_prompt=True,
    json_output=False
):
    """Send one prompt to the model and return the reply text.

    temperature=None leaves it at the API default.
    json_output=True makes the model return a JSON object.
    """
    messages = []

    if use_system_prompt:
        messages.append({"role": "system", "content": SYSTEM_PROMPT})

    messages.append({"role": "user", "content": prompt})

    options = {"max_tokens": max_tokens}

    if temperature is not None:
        options["temperature"] = temperature

    if json_output:
        options["response_format"] = {"type": "json_object"}

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        **options
    )

    return response.choices[0].message.content


def extract_current_role(text):
    return _ask(
        f"""Analyze the resume and identify the candidate's most recent or current job title.

Rules:
- Return only one title.
- Use the actual title from the resume.
- Do not rewrite the title.
- Do not infer a higher title.
- Do not suggest an alternative title.
- Return only the exact role title.

Resume:
{text}
""",
        max_tokens=100,
        temperature=0,
        use_system_prompt=False
    )


def generate_improvements(text):
    return _ask(
        f"""
Review this resume.

Provide EXACTLY these sections:

Top 3 Improvement Suggestions

- Exactly 3 items

Top ATS Opportunities

- Exactly 3 items
- Only recommend ATS opportunities that are genuinely absent or underrepresented.

Rules:

- Focus only on high-impact recommendations
- Avoid generic advice
- ATS opportunities must be role-specific
- Do not recommend skills or terms already strongly represented in the resume
- Be concise
- Use 'you' and 'your'
- Never use the candidate's name
- Never refer to the user in third person

Resume:

{text}
""",
        max_tokens=800,
        temperature=0.3
    )


# Each criterion is scored 0-10 on its own; the overall score is their
# average, worked out here rather than by the model.
SCORE_CRITERIA = {
    "impact": (
        "Impact and metrics",
        """- 9-10: Most bullets show concrete results with numbers (%, $, time, scale).
- 6-8: Some quantified results; others describe duties only.
- 3-5: Mostly duties; numbers are rare or vague.
- 0-2: No results or outcomes shown."""
    ),
    "relevance": (
        "Relevance and keywords",
        """- 9-10: Skills, tools and terms clearly match the candidate's target role and are used in context.
- 6-8: Most key terms for the role are present; a few important ones are missing.
- 3-5: Generic wording; many role-specific terms are missing.
- 0-2: Little connection to any clear target role."""
    ),
    "clarity": (
        "Clarity",
        """- 9-10: Concise, specific bullets starting with strong action verbs; easy to scan.
- 6-8: Mostly clear, with some wordy or vague bullets.
- 3-5: Often wordy, vague or hard to follow.
- 0-2: Confusing or very hard to read."""
    ),
    "formatting": (
        "Formatting",
        """- 9-10: Consistent structure, standard section headings, consistent dates, ATS-friendly.
- 6-8: Mostly consistent, with minor issues.
- 3-5: Inconsistent layout, missing standard sections or hard-to-parse structure.
- 0-2: Disorganized; key sections missing."""
    ),
    "leadership": (
        "Leadership signals",
        """- 9-10: Clear ownership: led teams or projects, mentored others, drove decisions.
- 6-8: Some ownership or initiative shown.
- 3-5: Little evidence beyond individual tasks.
- 0-2: No leadership or ownership shown."""
    ),
}


def generate_resume_score(text):
    """Score the resume against a fixed rubric.

    Returns {"overall": float, "criteria": [{"name", "score", "reason"}]},
    or None if the model's reply can't be read.
    """
    rubric = "\n\n".join(
        f'"{key}" - {name}:\n{levels}'
        for key, (name, levels) in SCORE_CRITERIA.items()
    )

    reply = _ask(
        f"""
Score this resume using the rubric below.

Score each criterion separately, from 0 to 10 (whole numbers only).
Judge each criterion only on its own description.
Base every score on evidence in the resume.

Rubric:

{rubric}

Return a JSON object with exactly these keys: {", ".join(SCORE_CRITERIA)}.
Each value is an object with:
- "score": whole number from 0 to 10
- "reason": one short sentence explaining the score, using 'you' and 'your'

Resume:

{text}
""",
        max_tokens=600,
        temperature=0,
        use_system_prompt=False,
        json_output=True
    )

    try:
        data = json.loads(reply)
        criteria = [
            {
                "name": name,
                "score": min(max(int(data[key]["score"]), 0), 10),
                "reason": str(data[key].get("reason", "")).strip(),
            }
            for key, (name, _) in SCORE_CRITERIA.items()
        ]
    except (TypeError, ValueError, KeyError, AttributeError):
        return None

    overall = round(
        sum(c["score"] for c in criteria) / len(criteria),
        1
    )

    return {"overall": overall, "criteria": criteria}


def generate_recommended_certifications(text):
    return _ask(
        f"""
Based on this resume, Return ONLY certification recommendations.

Rules:
- Recommend exactly 2 certifications.
- Choose the 2 certifications with the highest practical value for the candidate's current role and experience.
- Certifications only.
- Do not recommend job titles.
- Do not recommend career paths.
- Do not include explanations.
- Do not include numbering.
- Do not include bullets.
- One certification per line.
Press Enter after each certification.
Return exactly two separate lines.
- Return exactly 2 lines and nothing else.

Example:

Certified Information Systems Security Professional (CISSP)

Certified Information Security Manager (CISM)

Resume:

{text}
""",
        max_tokens=200
    )
