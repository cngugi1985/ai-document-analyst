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

# Shared voice rules: speak directly to the user, never about them.
VOICE_RULES = """- Use 'you' and 'your'
- Never use the candidate's name
- Never refer to the user in third person"""


def _ask(prompt, max_tokens, temperature=None, use_system_prompt=True):
    """Send one prompt to the model and return the reply text.

    temperature=None leaves it at the API default.
    """
    messages = []

    if use_system_prompt:
        messages.append({"role": "system", "content": SYSTEM_PROMPT})

    messages.append({"role": "user", "content": prompt})

    options = {"max_tokens": max_tokens}

    if temperature is not None:
        options["temperature"] = temperature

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


def generate_summary(text):
    return _ask(
        f"""
Analyse this resume.
Requirements:
{VOICE_RULES}
- Write like a career coach speaking directly to the user
- Highlight strengths, experience, achievements and growth opportunities

Resume:

{text}
""",
        max_tokens=800,
        temperature=0.3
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
{VOICE_RULES}

Resume:

{text}
""",
        max_tokens=800,
        temperature=0.3
    )


def generate_resume_score(text):
    return _ask(
        f"""
Review this resume.

Return ONLY a resume score.

Format:
6/10

No explanation.
No recommendations.
No extra text.

Resume:

{text}
""",
        max_tokens=300
    )


def generate_skills_to_develop(text):
    return _ask(
        f"""
Analyze this resume.

Return ONLY:

Top Skills To Add

Rules:
- Maximum 3 bullet points
- One line per bullet
- No current strengths
- No explanations
- No action steps
- No introductions
- No conclusions
- Maximum 50 words total

Resume:

{text}
""",
        max_tokens=800,
        temperature=0.3
    )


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


def generate_next_career_move(text):
    return _ask(
        f"""
Analyze this resume.

Return ONLY:

Next Best Move:
[role]

Actions:
• action 1
• action 2
• action 3

Rules:
- Recommend only ONE role
- Maximum 3 actions
- No explanations
- No introductions
- No conclusions
- No extra commentary
- Maximum 30 words total

Resume:

{text}
""",
        max_tokens=100,
        temperature=0.3
    )
