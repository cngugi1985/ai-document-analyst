import hashlib
import math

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


GAUGE_TRACK = "#94a3b8"


def md_dollars(text):
    """Escape $ so Streamlit's markdown shows it instead of starting math."""
    return text.replace("$", "\\$")


def gauge_color(score):
    """Red, amber or green, like the zones on a dial."""
    if score < 5:
        return "#e5484d"
    if score < 7:
        return "#f5a524"
    return "#30a46c"


def score_gauge(score, label, size=220, tooltip=None):
    """Speedometer-style half dial for a 0-10 score."""
    radius = size / 2 - 6
    thickness = radius * 0.22
    center = {"x": alt.value(size / 2), "y": alt.value(radius + 6)}
    arc = {"outerRadius": radius, "innerRadius": radius - thickness,
           "cornerRadius": thickness / 2}

    # Angles in radians: -pi/2 is the dial's left end, pi/2 its right end.
    end = -math.pi / 2 + math.pi * score / 10
    data = pd.DataFrame({
        "start": [-math.pi / 2, -math.pi / 2],
        "end": [math.pi / 2, end],
        "layer": ["track", "value"],
        "Score": [f"{score:g}/10"] * 2,
        "Detail": [tooltip or ""] * 2,
    })

    base = alt.Chart(data)
    tooltips = ["Score:N"] + (["Detail:N"] if tooltip else [])

    track = base.transform_filter("datum.layer == 'track'").mark_arc(
        color=GAUGE_TRACK, opacity=0.25, **arc
    ).encode(
        theta=alt.Theta("start:Q", scale=None),
        theta2="end:Q",
        tooltip=tooltips,
        **center
    )

    fill = base.transform_filter("datum.layer == 'value'").mark_arc(
        color=gauge_color(score), **arc
    ).encode(
        theta=alt.Theta("start:Q", scale=None),
        theta2="end:Q",
        tooltip=tooltips,
        **center
    )

    number = alt.Chart(pd.DataFrame({"t": [f"{score:g}"]})).mark_text(
        fontSize=size * 0.2, fontWeight="bold", baseline="bottom"
    ).encode(text="t:N", **center)

    caption = alt.Chart(pd.DataFrame({"t": [label]})).mark_text(
        fontSize=max(size * 0.07, 12), baseline="top", dy=6, opacity=0.7
    ).encode(text="t:N", **center)

    return (track + fill + number + caption).properties(
        width=size,
        height=radius + 6 + size * 0.14
    ).configure_view(strokeWidth=0)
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

    market_tab, dashboard_tab, improvements_tab, cert_tab = st.tabs(
    [
        "📈 Market Intelligence",
        "📊 Dashboard",
        "✅ Improvements",
        "🎓 Certifications"
    ]
)
    # =========================
    # DASHBOARD
    # =========================

    with dashboard_tab:

        if resume_score is not None:
            _, center, _ = st.columns([1, 1, 1])
            with center:
                st.altair_chart(
                    score_gauge(resume_score["overall"], "OVERALL", size=300),
                    width="content"
                )

            for column, part in zip(
                st.columns(len(resume_score["criteria"])),
                resume_score["criteria"]
            ):
                with column:
                    st.altair_chart(
                        score_gauge(
                            part["score"],
                            # "Impact and metrics" -> "IMPACT"
                            part["name"].split()[0].upper(),
                            size=170,
                            tooltip=part["reason"]
                        ),
                        width="content"
                    )
        else:
            st.warning("Couldn't score this resume. Please try again.")

    # =========================
    # IMPROVEMENTS
    # =========================

    with improvements_tab:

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

        def real_income(wage, state):
            """After-tax wage in national-average dollars, or None."""
            taxes = get_tax_breakdown(wage, state)
            return get_roi_salary(taxes["take_home"], state) if taxes else None

        # The pay range, run through the same taxes and cost of living.
        # The median-based figure above still decides the ranking.
        real_ranges = []
        for state, data in zip(selected_states, market_data):
            low = real_income(data["range_low"], state) if data else None
            high = real_income(data["range_high"], state) if data else None
            real_ranges.append(
                (low, high) if low is not None and high is not None else None
            )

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
            best_range = real_ranges[selected_states.index(best_state)]
            best_value = (
                f"{format_range(*best_range)} (median ${best_roi:,})"
                if best_range else f"${best_roi:,}"
            )

            st.success(
                md_dollars(
                    f"🏆 Best Value: {best_state} delivers the strongest purchasing "
                    f"power of the states you selected, at {best_value} after taxes "
                    f"and cost-of-living adjustment."
                )
            )

            for column, state, data, taxes, roi, real_range in zip(
                st.columns(3),
                selected_states,
                market_data,
                tax_breakdowns,
                roi_values,
                real_ranges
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
                                 f"Source: {data['source']}."
                        )

                        st.metric(
                            "💰 Real Income",
                            format_range(*real_range) if real_range else f"${roi:,}",
                            help=f"The {data['range_label'].lower()} after federal, "
                                 f"payroll and state taxes, adjusted for the state's "
                                 f"cost of living. Median: ${roi:,} (used for ranking)."
                        )

                        st.caption(md_dollars(
                            f"Median Annual Wage: ${data['state_compensation']:,}  \n"
                            f"Federal Income Tax: −${taxes['federal_income_tax']:,}  \n"
                            f"Social Security & Medicare: −${taxes['payroll_tax']:,}  \n"
                            f"State Income Tax: −${taxes['state_income_tax']:,}  \n"
                            f"Take-Home Pay: ${taxes['take_home']:,}"
                        ))
                    else:
                        st.caption("No wage data for this role in this state.")

            st.divider()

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
