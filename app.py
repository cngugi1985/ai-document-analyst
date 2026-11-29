from bls_service import get_compensation_intelligence
from roi_service import get_roi_salary
from states import US_STATES

import re

import altair as alt
import pandas as pd
import streamlit as st

import ai_service



from pdf_processor import extract_text_from_pdf


def parse_score(score_text):
    """Turn the AI's score text (e.g. "7/10") into a number from 0 to 10."""
    match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10", score_text or "")

    if not match:
        return None

    return min(max(float(match.group(1)), 0), 10)


def resume_score_chart(score):
    """Donut chart: the filled slice is the score, the rest is the gap to 10."""
    data = pd.DataFrame({
        "part": ["Score", "Room to improve"],
        "value": [score, 10 - score],
    })

    ring = alt.Chart(data).mark_arc(
        innerRadius=70,
        outerRadius=100,
        cornerRadius=4,
        padAngle=0.02
    ).encode(
        theta=alt.Theta("value:Q", stack=True),
        color=alt.Color(
            "part:N",
            scale=alt.Scale(
                domain=["Score", "Room to improve"],
                range=["#257de0", "#c9dcf3"]
            ),
            legend=None
        ),
        order=alt.Order("order:Q"),
        tooltip=[
            alt.Tooltip("part:N", title=""),
            alt.Tooltip("value:Q", title="Points", format=".1f")
        ]
    ).transform_calculate(
        order="datum.part == 'Score' ? 0 : 1"
    )

    label = alt.Chart(
        pd.DataFrame({"text": [f"{score:g}/10"]})
    ).mark_text(
        fontSize=32,
        fontWeight="bold"
    ).encode(text="text:N")

    return (ring + label).properties(
        width=220,
        height=220,
        title="Resume Score"
    )
st.set_page_config(
    page_title="CareerIQ",
    layout="wide"
)

st.title("🚀 CareerIQ")
st.markdown("""
<style>

div[data-testid="metric-container"] {
    background-color: #1e293b;
    border: 1px solid #334155;
    padding: 15px;
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)

uploaded_file = st.file_uploader(
    "Upload Resume (PDF)",
    type=["pdf"]
)


if uploaded_file:
    text, page_count = extract_text_from_pdf(uploaded_file)

    with st.spinner("Analyzing resume..."):
        resume_score = ai_service.generate_resume_score(text)
        summary = ai_service.generate_summary(text)
        improvements = ai_service.generate_improvements(text)
        skills_to_develop = (
            ai_service.generate_skills_to_develop(text)
        )
        recommended_certifications = (
            ai_service.generate_recommended_certifications(text)
        )
        current_role = ai_service.extract_current_role(text)

    
    certifications = [
        cert.strip()
        for cert in recommended_certifications.splitlines()
        if cert.strip()
    ][:2]

    market_tab, dashboard_tab, cert_tab = st.tabs(
    [
        "📈 Market Intelligence",
        "📊 Dashboard",
        "🎓 Certifications"
    ]
)
    # =========================
    # DASHBOARD
    # =========================

    with dashboard_tab:

        score = parse_score(resume_score)

        if score is not None:
            st.altair_chart(
                resume_score_chart(score),
                use_container_width=False
            )
        else:
            st.metric(
                "Resume Score",
                resume_score
            )

    

        # st.subheader("📄 Summary")

        # st.markdown(summary)

        st.divider()

        st.subheader("✅ Resume Improvements")

        st.markdown(improvements)

    # =========================
    # CERTIFICATIONS
    # =========================

    with cert_tab:

        st.subheader("🎓 Recommended Certifications")

        for cert in certifications:
            st.markdown(f"• {cert}")

            # =========================
    # MARKET INTELLIGENCE
    # =========================

    with market_tab:

        st.subheader("📈 Market Intelligence")

        default_state_indexes = [4, 43, 29]

        selected_states = []

        for i, column in enumerate(st.columns(3)):
            with column:
                selected_states.append(
                    st.selectbox(
                        f"State {i + 1}",
                        US_STATES,
                        index=default_state_indexes[i]
                    )
                )

        market_data = [
            get_compensation_intelligence(current_role, state)
            for state in selected_states
        ]

        # States with no BLS data (or no cost-of-living index) get None.
        roi_values = [
            get_roi_salary(data["state_compensation"], state)
            if data else None
            for state, data in zip(selected_states, market_data)
        ]

        roi_ranking = sorted(
            (
                (state, roi)
                for state, roi in zip(selected_states, roi_values)
                if roi is not None
            ),
            key=lambda x: x[1],
            reverse=True
        )

        if len(roi_ranking) >= 2:

            medal_icons = {1: "🥇", 2: "🥈", 3: "🥉"}

            medals = {
                state: medal_icons.get(rank, "")
                for rank, (state, roi) in enumerate(roi_ranking, start=1)
            }

            best_state, best_roi = roi_ranking[0]

            st.success(
                f"🏆 Best Value: {best_state} delivers the strongest purchasing power at ${best_roi:,} after cost-of-living adjustment."
            )

            for column, state, data, roi in zip(
                st.columns(3),
                selected_states,
                market_data,
                roi_values
            ):
                with column:
                    st.markdown(
                        f"### {medals.get(state, '')} {state}"
                    )

                    if data and roi is not None:
                        st.metric(
                            "💰 Real Income",
                            f"${roi:,}"
                        )

                        st.caption(
                            f"Annual Wage: ${data['state_compensation']:,}"
                        )
                    else:
                        st.caption("No wage data for this role in this state.")

            st.divider()

        st.write(current_role)
        
        st.caption(
            "Data Sources: U.S. Bureau of Labor Statistics (OEWS) and U.S. Bureau of Economic Analysis (Regional Price Parities)"
        )


class get(dict):
    """A concrete dictionary-like object with safe, useful access patterns."""

    def __init__(self, *args, **kwargs):
        super().__init__()
        if args or kwargs:
            self.update(*args, **kwargs)

    def __getitem__(self, key):
        if key not in self:
            raise KeyError(key)
        return super().__getitem__(key)

    def get(self, key, default=None):
        return super().get(key, default)

    def setdefault(self, key, default=None):
        return super().setdefault(key, default)

    def update(self, *args, **kwargs):
        for mapping in args:
            if hasattr(mapping, "items"):
                for k, v in mapping.items():
                    super().__setitem__(k, v)
            else:
                for k, v in mapping:
                    super().__setitem__(k, v)

        for key, value in kwargs.items():
            super().__setitem__(key, value)

    def pop(self, key, default=None):
        if key in self:
            return super().pop(key)
        if default is not None:
            return default
        raise KeyError(key)
