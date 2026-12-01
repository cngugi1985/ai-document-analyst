import hashlib

from wages import get_compensation_intelligence
from cost_of_living import get_roi_salary
from taxes import get_tax_breakdown
from share_card import format_range, make_share_card
from states import US_STATES

import altair as alt
import pandas as pd
import streamlit as st

import ai_service



from pdf_processor import extract_text_from_pdf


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
st.caption("🔒 Your resume is analyzed by AI and never saved by this app.")


if uploaded_file:
    text, _ = extract_text_from_pdf(uploaded_file)

    # Widgets rerun the whole script; keep this session's analysis so changing
    # a state or share option doesn't call the AI again. Session state lives
    # only as long as the browser session, in line with the privacy note.
    resume_key = hashlib.sha256(text.encode()).hexdigest()

    if st.session_state.get("resume_key") != resume_key:
        with st.spinner("Analyzing resume..."):
            st.session_state["analysis"] = {
                "resume_score": ai_service.generate_resume_score(text),
                "improvements": ai_service.generate_improvements(text),
                "recommended_certifications": (
                    ai_service.generate_recommended_certifications(text)
                ),
                "current_role": ai_service.extract_current_role(text),
            }
            st.session_state["resume_key"] = resume_key

    analysis = st.session_state["analysis"]
    resume_score = analysis["resume_score"]
    improvements = analysis["improvements"]
    recommended_certifications = analysis["recommended_certifications"]
    current_role = analysis["current_role"]

    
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

        if resume_score is not None:
            st.altair_chart(
                resume_score_chart(resume_score["overall"]),
                width="content"
            )

            st.subheader("📋 Score Breakdown")

            for part in resume_score["criteria"]:
                st.markdown(
                    f"**{part['name']}: {part['score']}/10** — "
                    f"{part['reason']}"
                )
        else:
            st.warning("Couldn't score this resume. Please try again.")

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

        tax_breakdowns = [
            get_tax_breakdown(data["state_compensation"], state)
            if data else None
            for state, data in zip(selected_states, market_data)
        ]

        # After-tax pay in national-average dollars. States with no BLS
        # data (or no cost-of-living index) get None.
        roi_values = [
            get_roi_salary(taxes["take_home"], state)
            if taxes else None
            for state, taxes in zip(selected_states, tax_breakdowns)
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
                f"🏆 Best Value: {best_state} delivers the strongest purchasing power at ${best_roi:,} after taxes and cost-of-living adjustment."
            )

            for column, state, data, taxes, roi in zip(
                st.columns(3),
                selected_states,
                market_data,
                tax_breakdowns,
                roi_values
            ):
                with column:
                    st.markdown(
                        f"### {medals.get(state, '')} {state}"
                    )

                    if data and roi is not None:
                        st.metric(
                            f"📊 {data['range_label']}",
                            format_range(data["range_low"], data["range_high"]),
                            help=f"{data['range_description']} ({data['range_percentiles']}). "
                                 f"Source: {data['source']}, {data['occupation']}, {state}."
                        )

                        st.metric(
                            "💰 Real Income",
                            f"${roi:,}",
                            help="Median wage after federal, payroll and state taxes, "
                                 "adjusted for the state's cost of living."
                        )

                        st.caption(
                            f"Median Annual Wage: ${data['state_compensation']:,}  \n"
                            f"Federal Income Tax: −${taxes['federal_income_tax']:,}  \n"
                            f"Social Security & Medicare: −${taxes['payroll_tax']:,}  \n"
                            f"State Income Tax: −${taxes['state_income_tax']:,}  \n"
                            f"Take-Home Pay: ${taxes['take_home']:,}"
                        )
                    else:
                        st.caption("No wage data for this role in this state.")

            st.divider()

        matched = next((data for data in market_data if data), None)

        if matched:
            st.caption(
                f"Role from your resume: **{current_role}** · "
                f"Matched BLS occupation: **{matched['occupation']}**"
            )

        # =========================
        # SHARE CARD
        # =========================

        shareable_states = [
            state for state, data in zip(selected_states, market_data) if data
        ]

        if shareable_states:
            st.subheader("📤 Share Your Market Range")

            share_state = st.selectbox("State", shareable_states)
            include_score = resume_score is not None and st.checkbox(
                "Include my resume score",
                value=False,
                help="Off by default so the card shows only public market data."
            )

            share_data = market_data[selected_states.index(share_state)]

            card = make_share_card(
                role=current_role,
                state=share_state,
                low=share_data["range_low"],
                high=share_data["range_high"],
                occupation=share_data["occupation"],
                source=share_data["source"],
                label=share_data["range_label"],
                description=f"{share_data['range_description']} "
                            f"({share_data['range_percentiles']})",
                resume_score=resume_score["overall"] if include_score else None
            )

            st.image(card)

            st.download_button(
                "Download card (PNG)",
                card,
                file_name=f"market-range-{share_state.lower().replace(' ', '-')}.png",
                mime="image/png"
            )

            st.text_input(
                "Caption to post",
                f"{share_data['range_label'].capitalize()} for {current_role} in {share_state}: "
                f"{format_range(share_data['range_low'], share_data['range_high'])} "
                f"({share_data['range_percentiles']} of pay, {share_data['source']})."
            )

            st.divider()

        st.caption(
            "Data Sources: U.S. Bureau of Labor Statistics (OEWS), U.S. Bureau of Economic Analysis (Regional Price Parities), IRS and Tax Foundation (2026 tax rates)"
        )

        st.caption(
            "Taxes are estimates for a single filer taking the standard deduction. Local income taxes are not included."
        )
