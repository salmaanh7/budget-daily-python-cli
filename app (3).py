"""Budget Daily — Dark-Forest Sidebar & Warm Canvas Web UI with Feedback & NPS (imports core logic from budget_daily.py)."""

import csv
import html
import io
import json
import os
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    go = None
    HAS_PLOTLY = False

import budget_daily as bd

st.set_page_config(
    page_title="budgetdaily — Expense workspace",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Demo Admin & Seed Configuration ---

DEMO_COMPANY_NAME = "Demo Corp"
DEMO_ADMIN_NAME = "Priya Nair"
DEMO_ADMIN_USERNAME = "demo_admin"
DEMO_ADMIN_EMAIL = "admin@budgetdaily.demo"
DEMO_ADMIN_PASSWORD = "Admin@1234"
DEMO_EMPLOYEE_PASSWORD = "User@1234"

FEEDBACK_FILE = os.path.join(bd.BASE_DIR, "feedback.json")

# --- Design Tokens (Deep Pine Sidebar + Warm Alabaster Canvas) ---

SIDEBAR_BG = "#062120"
SIDEBAR_CARD = "#0D2F2D"
SIDEBAR_ACTIVE = "#15423F"
SIDEBAR_BORDER = "#163B39"
MINT = "#6EE7B7"
MINT_DARK = "#064E3B"
HERO_START = "#033B34"
HERO_END = "#065C50"
CANVAS_BG = "#F6F3EE"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#E8E3DC"
TEXT_DARK = "#14201E"
TEXT_MUTED = "#6B726F"
TEAL_LINE = "#075E54"
AMBER_BG = "#FDF2E2"
AMBER_INK = "#B45309"
BLUE_BG = "#E8F2FC"
BLUE_INK = "#1D4ED8"
LAVENDER_BG = "#F1ECFC"
LAVENDER_INK = "#6D28D9"
MINT_SOFT = "#E4F6EE"
RED_BG = "#FDEAEA"
RED_INK = "#B91C1C"


def inject_theme_css():
    st.markdown(f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .stApp {{
            background-color: {CANVAS_BG};
            color: {TEXT_DARK};
        }}
        header[data-testid="stHeader"] {{
            background: transparent;
            height: 0.45rem;
        }}
        .block-container {{
            max-width: 1280px;
            padding-top: 1.05rem !important;
            padding-bottom: 4.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }}

        /* --- Sidebar --- */
        section[data-testid="stSidebar"] {{
            background-color: {SIDEBAR_BG} !important;
            border-right: 1px solid {SIDEBAR_BORDER};
        }}
        section[data-testid="stSidebar"] > div:first-child {{
            padding-top: 1.15rem;
            padding-left: 0.9rem;
            padding-right: 0.9rem;
        }}
        section[data-testid="stSidebar"] * {{
            color: #E6EFEC;
        }}
        .sb-brand {{
            display: flex;
            align-items: center;
            gap: 0.7rem;
            padding: 0.25rem 0.2rem 1.05rem 0.2rem;
        }}
        .sb-logo {{
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: {MINT};
            color: {SIDEBAR_BG} !important;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
            font-weight: 800;
            box-shadow: 0 4px 12px rgba(110, 231, 183, 0.2);
            flex-shrink: 0;
        }}
        .sb-title {{
            font-size: 1.08rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            line-height: 1.15;
            color: #FFFFFF !important;
        }}
        .sb-title span {{
            font-weight: 500;
            color: {MINT} !important;
        }}
        .sb-sub {{
            font-size: 0.74rem;
            color: #8CA6A2 !important;
            margin-top: 1px;
        }}
        .sb-workspace {{
            background: {SIDEBAR_CARD};
            border: 1px solid {SIDEBAR_BORDER};
            border-radius: 12px;
            padding: 0.72rem 0.85rem;
            margin-bottom: 1.15rem;
            display: flex;
            align-items: center;
            gap: 0.65rem;
        }}
        .sb-ws-icon {{
            width: 30px;
            height: 30px;
            border-radius: 8px;
            background: #143D3B;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9rem;
            flex-shrink: 0;
        }}
        .sb-ws-label {{
            font-size: 0.62rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #7D9894 !important;
            font-weight: 600;
        }}
        .sb-ws-name {{
            font-size: 0.88rem;
            font-weight: 700;
            color: #FFFFFF !important;
            line-height: 1.2;
        }}
        .sb-section-lbl {{
            font-size: 0.64rem;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #6B8883 !important;
            font-weight: 700;
            padding: 0 0.35rem;
            margin-bottom: 0.45rem;
        }}

        /* Sidebar nav buttons */
        section[data-testid="stSidebar"] .stButton > button {{
            background: transparent !important;
            border: 1px solid transparent !important;
            color: #B4C9C5 !important;
            border-radius: 10px !important;
            justify-content: flex-start !important;
            text-align: left !important;
            font-size: 0.86rem !important;
            font-weight: 500 !important;
            padding: 0.56rem 0.8rem !important;
            margin-bottom: 0.15rem !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background: rgba(255, 255, 255, 0.06) !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
            background: {SIDEBAR_ACTIVE} !important;
            border: 1px solid #235854 !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        .sb-help-card {{
            background: {SIDEBAR_CARD};
            border: 1px solid {SIDEBAR_BORDER};
            border-radius: 14px;
            padding: 0.95rem 0.95rem;
            margin-top: 1.6rem;
        }}
        .sb-help-title {{
            font-size: 0.84rem;
            font-weight: 700;
            color: #FFFFFF !important;
            margin: 0.35rem 0 0.2rem 0;
        }}
        .sb-help-text {{
            font-size: 0.74rem;
            color: #8CA6A2 !important;
            line-height: 1.4;
            margin: 0;
        }}
        .sb-user {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
            border-top: 1px solid {SIDEBAR_BORDER};
            margin-top: 1rem;
            padding-top: 0.85rem;
            margin-bottom: 0.6rem;
        }}
        .sb-avatar {{
            width: 34px;
            height: 34px;
            border-radius: 999px;
            background: #174542;
            border: 1px solid #2A635F;
            color: {MINT} !important;
            font-size: 0.76rem;
            font-weight: 700;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .sb-user-name {{
            font-size: 0.84rem;
            font-weight: 700;
            color: #FFFFFF !important;
            line-height: 1.15;
        }}
        .sb-user-role {{
            font-size: 0.71rem;
            color: #8CA6A2 !important;
        }}

        /* --- Topbar --- */
        .topbar-crumb {{
            font-size: 0.92rem;
            color: {TEXT_MUTED};
            padding-top: 0.48rem;
        }}
        .topbar-crumb strong {{
            color: {TEXT_DARK};
            font-weight: 700;
        }}
        .topbar-date {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            font-size: 0.82rem;
            font-weight: 500;
            color: {TEXT_MUTED};
            padding-top: 0.5rem;
            white-space: nowrap;
        }}
        .topbar-avatar {{
            width: 32px;
            height: 32px;
            border-radius: 999px;
            background: {SIDEBAR_BG};
            color: #FFFFFF;
            font-size: 0.74rem;
            font-weight: 700;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-top: 0.25rem;
        }}
        .topbar-divider {{
            border-top: 1px solid {CARD_BORDER};
            margin: 0.55rem 0 1.05rem 0;
        }}

        /* Status Strip */
        .status-strip {{
            background: #F4F6F4;
            border: 1px solid #DDE5E1;
            border-radius: 12px;
            padding: 0.68rem 1.05rem;
            font-size: 0.84rem;
            color: #1F3D37;
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 1.05rem;
        }}

        /* Hero Banner */
        .hero-box {{
            background: linear-gradient(125deg, {HERO_START} 0%, {HERO_END} 60%, #0A6E60 100%);
            border-radius: 18px;
            padding: 1.85rem 2.1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1.5rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 10px 26px rgba(3, 59, 52, 0.14);
        }}
        .hero-eyebrow {{
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {MINT};
            margin-bottom: 0.45rem;
        }}
        .hero-greeting {{
            font-size: 2.05rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.025em;
            line-height: 1.15;
            margin: 0;
        }}
        .hero-sub {{
            font-size: 0.92rem;
            color: rgba(255, 255, 255, 0.84);
            margin: 0.4rem 0 1.2rem 0;
        }}
        .hero-btn-ghost {{
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            background: #FFFFFF;
            color: {HERO_START};
            font-size: 0.84rem;
            font-weight: 700;
            padding: 0.58rem 1.15rem;
            border-radius: 10px;
            text-decoration: none;
        }}
        .hero-glass {{
            min-width: 265px;
            background: rgba(255, 255, 255, 0.09);
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            backdrop-filter: blur(8px);
        }}
        .hg-label {{
            font-size: 0.66rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: rgba(255, 255, 255, 0.76);
        }}
        .hg-pct {{
            font-size: 2.15rem;
            font-weight: 800;
            color: #FFFFFF;
            line-height: 1.15;
            margin: 0.25rem 0 0.75rem 0;
        }}
        .hg-pct span {{
            font-size: 1.1rem;
            font-weight: 600;
            opacity: 0.82;
            margin-left: 2px;
        }}
        .hg-track {{
            width: 100%;
            height: 6px;
            background: rgba(255, 255, 255, 0.2);
            border-radius: 999px;
            overflow: hidden;
            margin-bottom: 0.65rem;
        }}
        .hg-fill {{
            height: 100%;
            background: {MINT};
            border-radius: 999px;
        }}
        .hg-meta {{
            font-size: 0.75rem;
            color: rgba(255, 255, 255, 0.82);
        }}

        /* KPI Cards */
        .kpi-card {{
            background: {CARD_BG};
            border: 1px solid {CARD_BORDER};
            border-radius: 14px;
            padding: 1.15rem 1.2rem;
            box-shadow: 0 1px 2px rgba(20, 32, 30, 0.03);
            height: 100%;
        }}
        .kpi-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.75rem;
        }}
        .kpi-label {{
            font-size: 0.82rem;
            font-weight: 500;
            color: {TEXT_MUTED};
        }}
        .kpi-icon {{
            width: 30px;
            height: 30px;
            border-radius: 8px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.92rem;
        }}
        .kpi-val {{
            font-size: 1.75rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            color: {TEXT_DARK};
            line-height: 1.15;
            margin-bottom: 0.3rem;
        }}
        .kpi-sub {{
            font-size: 0.75rem;
            color: {TEXT_MUTED};
        }}

        /* Content Panels */
        .panel-card {{
            background: {CARD_BG};
            border: 1px solid {CARD_BORDER};
            border-radius: 16px;
            padding: 1.25rem 1.35rem;
            box-shadow: 0 1px 2px rgba(20, 32, 30, 0.03);
            margin-bottom: 0.85rem;
        }}
        .panel-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {TEXT_DARK};
            margin: 0;
        }}
        .panel-sub {{
            font-size: 0.78rem;
            color: {TEXT_MUTED};
            margin: 0.15rem 0 0 0;
        }}
        .bud-row {{
            margin-top: 0.95rem;
        }}
        .bud-row:first-child {{
            margin-top: 0.55rem;
        }}
        .bud-top {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 0.34rem;
        }}
        .bud-name {{
            font-size: 0.85rem;
            font-weight: 600;
            color: {TEXT_DARK};
        }}
        .bud-amt {{
            font-size: 0.8rem;
            color: {TEXT_MUTED};
            font-family: 'JetBrains Mono', monospace;
        }}
        .bud-amt strong {{
            color: {TEXT_DARK};
            font-weight: 700;
        }}
        .bud-track {{
            width: 100%;
            height: 8px;
            background: #EDEAE4;
            border-radius: 999px;
            overflow: hidden;
        }}
        .bud-fill {{
            height: 100%;
            background: {TEAL_LINE};
            border-radius: 999px;
        }}
        .bud-fill.warn {{
            background: {AMBER_INK};
        }}
        .bud-fill.over {{
            background: {RED_INK};
        }}
        .bud-foot {{
            display: flex;
            justify-content: space-between;
            font-size: 0.72rem;
            color: {TEXT_MUTED};
            margin-top: 0.25rem;
        }}

        /* Clean Ledger Table */
        .tbl-wrap {{
            background: {CARD_BG};
            border: 1px solid {CARD_BORDER};
            border-radius: 14px;
            overflow-x: auto;
        }}
        table.clean-tbl {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.83rem;
        }}
        table.clean-tbl thead tr {{
            background: #F9F7F3;
            border-bottom: 1px solid {CARD_BORDER};
        }}
        table.clean-tbl th {{
            text-align: left;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: {TEXT_MUTED};
            padding: 0.75rem 0.95rem;
            white-space: nowrap;
        }}
        table.clean-tbl th.num, table.clean-tbl td.num {{
            text-align: right;
        }}
        table.clean-tbl td {{
            padding: 0.76rem 0.95rem;
            border-bottom: 1px solid #F1ECE4;
            color: {TEXT_DARK};
            vertical-align: middle;
        }}
        table.clean-tbl tbody tr:last-child td {{
            border-bottom: none;
        }}
        table.clean-tbl tbody tr:hover {{
            background: #FCFBF8;
        }}
        .mono {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
        }}
        .st-pill {{
            display: inline-block;
            font-size: 0.69rem;
            font-weight: 700;
            padding: 0.22rem 0.6rem;
            border-radius: 999px;
            white-space: nowrap;
        }}
        .st-pending {{ background: {AMBER_BG}; color: {AMBER_INK}; }}
        .st-approved {{ background: {MINT_SOFT}; color: {TEAL_LINE}; }}
        .st-encashed {{ background: {BLUE_BG}; color: {BLUE_INK}; }}
        .st-rejected {{ background: {RED_BG}; color: {RED_INK}; }}

        /* Main content buttons */
        .stMain .stButton > button,
        .stMain .stFormSubmitButton > button,
        .stMain .stDownloadButton > button,
        .stMain div[data-testid="stPopover"] > button {{
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 0.83rem !important;
            border: 1px solid {CARD_BORDER} !important;
            background: {CARD_BG} !important;
            color: {TEXT_DARK} !important;
        }}
        .stMain .stButton > button:hover,
        .stMain .stDownloadButton > button:hover,
        .stMain div[data-testid="stPopover"] > button:hover {{
            border-color: #C9C1B6 !important;
            background: #F4F0E9 !important;
        }}
        .stMain .stButton > button[kind="primary"],
        .stMain .stFormSubmitButton > button[kind="primary"] {{
            background: {HERO_END} !important;
            border-color: {HERO_END} !important;
            color: #FFFFFF !important;
        }}
        .stMain .stButton > button[kind="primary"]:hover,
        .stMain .stFormSubmitButton > button[kind="primary"]:hover {{
            background: {HERO_START} !important;
            border-color: {HERO_START} !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stTextInput"] input {{
            border-radius: 10px !important;
            background: {CARD_BG} !important;
            border: 1px solid {CARD_BORDER} !important;
        }}

        /* --- Floating Bottom-Right Feedback & NPS Popover --- */
        div[data-testid="stPopover"] {{
            display: flex;
            justify-content: flex-end;
        }}
        div[data-testid="stPopover"] > button {{
            position: fixed !important;
            bottom: 1.25rem !important;
            right: 1.5rem !important;
            z-index: 999 !important;
            background: {SIDEBAR_BG} !important;
            color: #FFFFFF !important;
            border: 1px solid {SIDEBAR_BORDER} !important;
            border-radius: 999px !important;
            padding: 0.58rem 1.15rem !important;
            box-shadow: 0 10px 24px rgba(6, 33, 32, 0.28) !important;
            font-size: 0.84rem !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stPopover"] > button:hover {{
            background: {HERO_END} !important;
            border-color: {MINT} !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stPopover"] > button * {{
            color: #FFFFFF !important;
        }}
    </style>
    """, unsafe_allow_html=True)


# --- Private Feedback & NPS Storage (Backend-Only — Hidden from App Users) ---

def load_feedback_entries():
    return bd.load_json_file(FEEDBACK_FILE, list, [])


def save_feedback_entry(stars, nps_score, comment, page_name, current_user=None):
    """Save feedback & NPS strictly to backend storage (never rendered in the UI)."""
    entries = load_feedback_entries()
    now = datetime.now(bd.IST)
    entry = {
        "feedback_id": f"FB-{now.strftime('%Y%m%d')}-{len(entries) + 1:03d}",
        "submitted_at": now.strftime(bd.TIMESTAMP_FORMAT),
        "stars": int(stars),
        "nps_score": int(nps_score),
        "nps_category": (
            "Promoter" if nps_score >= 9 else ("Passive" if nps_score >= 7 else "Detractor")
        ),
        "comment": comment.strip(),
        "page": page_name,
        "submitted_by_user_id": current_user["user_id"] if current_user else "anonymous",
        "submitted_by_role": current_user["role"] if current_user else "visitor",
    }
    entries.append(entry)
    bd.save_json_file(FEEDBACK_FILE, entries)
    return entry


def render_feedback_popover(page_name="Auth", current_user=None):
    """Floating bottom-right Feedback & NPS pop-up. Scores are stored privately on the backend only."""
    # Place popover in right-hand bottom column so its trigger anchors cleanly on the right
    _, pop_col = st.columns([4, 1])
    with pop_col:
        with st.popover("⭐ Feedback & NPS", width="content"):
            st.markdown("#### Project Feedback & NPS")
            st.caption(
                "Help improve **Budget Daily**. Your rating, NPS score, and suggestions "
                "are saved privately for the project owner and are not shown to other users."
            )
            with st.form("feedback_nps_form", clear_on_submit=True):
                st.write("**Overall Site Rating**")
                selected_star_idx = st.feedback("stars", key="fb_stars")
                nps_score = st.slider(
                    "How likely are you to recommend this project? (0–10)",
                    min_value=0,
                    max_value=10,
                    value=8,
                    key="fb_nps",
                )
                comment = st.text_area(
                    "Feedback or suggestions for improvement",
                    placeholder="What did you like? What should I improve next?",
                    height=95,
                    key="fb_comment",
                )
                sent = st.form_submit_button("Submit Feedback", type="primary", width="stretch")

            if sent:
                if selected_star_idx is None:
                    st.warning("Please select a star rating before submitting.")
                else:
                    stars_val = int(selected_star_idx) + 1  # st.feedback returns 0..4
                    save_feedback_entry(
                        stars=stars_val,
                        nps_score=nps_score,
                        comment=comment,
                        page_name=page_name,
                        current_user=current_user,
                    )
                    st.success("Thank you for your feedback! It has been recorded privately.")


# --- Data & Auto-Seeded Demo Workspace ---

def seed_demo_workspace(users, settings, budgets, categories, expenses):
    now = datetime.now(bd.IST)
    reg_time = now.strftime(bd.TIMESTAMP_FORMAT)

    demo_admin = {
        "user_id": f"ADM-{now.strftime('%Y%m%d')}-001",
        "name": DEMO_ADMIN_NAME,
        "username": DEMO_ADMIN_USERNAME,
        "email": DEMO_ADMIN_EMAIL,
        "password_hash": bd.hash_password(DEMO_ADMIN_PASSWORD),
        "role": bd.ROLE_ADMIN,
        "company": DEMO_COMPANY_NAME,
        "registered_on": reg_time,
    }

    employee_specs = [
        ("001", "Rohan Verma", "rohan", "rohan@budgetdaily.demo"),
        ("002", "Ananya Sharma", "ananya", "ananya@budgetdaily.demo"),
        ("003", "Kabir Mehta", "kabir", "kabir@budgetdaily.demo"),
        ("004", "Meera Iyer", "meera", "meera@budgetdaily.demo"),
        ("005", "Vikram Rao", "vikram", "vikram@budgetdaily.demo"),
        ("006", "Sneha Desai", "sneha", "sneha@budgetdaily.demo"),
    ]
    employees = []
    emp_pw_hash = bd.hash_password(DEMO_EMPLOYEE_PASSWORD)
    for seq, name, username, email in employee_specs:
        employees.append({
            "user_id": f"USR-{now.strftime('%Y%m%d')}-{seq}",
            "name": name,
            "username": username,
            "email": email,
            "password_hash": emp_pw_hash,
            "role": bd.ROLE_EMPLOYEE,
            "company": DEMO_COMPANY_NAME,
            "registered_on": reg_time,
        })

    users.extend([demo_admin] + employees)
    bd.save_users(users)

    settings["company_name"] = DEMO_COMPANY_NAME
    bd.save_settings(settings)

    budgets.update({"overall": 65000.0, "Food": 15000.0, "Software": 15000.0, "Travel": 25000.0})
    bd.save_budgets(budgets)

    categories[:] = bd.sort_categories(["Food", "Software", "Travel", bd.LAST_CATEGORY])
    bd.save_categories(categories)

    emp_by_user = {u["username"]: u for u in employees}
    sample_entries = [
        (emp_by_user["rohan"], now - timedelta(days=7), 1450.0, "Food", "UPI", "Client team lunch", bd.STATUS_ENCASHED, "UTR-994201"),
        (emp_by_user["rohan"], now - timedelta(days=7), 3200.0, "Travel", "Card", "Airport cab & metro pass", bd.STATUS_APPROVED, "Approved for payout"),
        (emp_by_user["rohan"], now - timedelta(days=1), 890.0, "Food", "Cash", "Late evening snacks", bd.STATUS_PENDING, ""),
        (emp_by_user["ananya"], now - timedelta(days=5), 6500.0, "Software", "Card", "Analytics tool license", bd.STATUS_APPROVED, "Verified invoice"),
        (emp_by_user["ananya"], now - timedelta(days=3), 2100.0, "Travel", "UPI", "Intercity train ticket", bd.STATUS_ENCASHED, "UTR-994388"),
        (emp_by_user["ananya"], now, 750.0, bd.LAST_CATEGORY, "Cash", "Office stationery", bd.STATUS_REJECTED, "Please attach clearer bill"),
        (emp_by_user["kabir"], now - timedelta(days=5), 4800.0, "Travel", "Card", "Client site visit cab", bd.STATUS_ENCASHED, "UTR-994155"),
        (emp_by_user["kabir"], now - timedelta(days=4), 1120.0, "Food", "UPI", "Working dinner", bd.STATUS_PENDING, ""),
        (emp_by_user["meera"], now - timedelta(days=3), 2950.0, "Software", "Card", "Design app subscription", bd.STATUS_ENCASHED, "UTR-994302"),
        (emp_by_user["meera"], now - timedelta(days=1), 1350.0, bd.LAST_CATEGORY, "UPI", "Event printing material", bd.STATUS_PENDING, ""),
        (emp_by_user["vikram"], now - timedelta(days=2), 5400.0, "Travel", "Card", "Regional hotel stay", bd.STATUS_APPROVED, "Within travel cap"),
        (emp_by_user["vikram"], now - timedelta(days=6), 980.0, "Food", "Cash", "Team coffee meetup", bd.STATUS_ENCASHED, "UTR-994410"),
        (emp_by_user["sneha"], now - timedelta(days=4), 1600.0, "Food", "UPI", "Workshop refreshments", bd.STATUS_APPROVED, "Approved"),
        (emp_by_user["sneha"], now, 2400.0, "Software", "Card", "Cloud storage add-on", bd.STATUS_PENDING, ""),
    ]
    for owner, dt, amount, category, payment, desc, status, note in sample_entries:
        ts = dt.strftime(bd.TIMESTAMP_FORMAT)
        txn_id = bd.generate_transaction_id(expenses, dt)
        expenses.append({
            "id": txn_id,
            "user_id": owner["user_id"],
            "owner_name": owner["name"],
            "owner_username": owner["username"],
            "timestamp": ts,
            "amount": amount,
            "category": category,
            "payment_method": payment,
            "description": desc,
            "receipt_path": None,
            "status": status,
            "approved_on": ts if status in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED) else None,
            "encashed_on": ts if status == bd.STATUS_ENCASHED else None,
            "reviewed_by": demo_admin["username"] if status != bd.STATUS_PENDING else None,
            "admin_note": note,
        })
    bd.save_expenses(expenses)


def load_state():
    expenses = bd.load_expenses()
    budgets = bd.load_budgets()
    categories = bd.load_categories()
    users = bd.load_users()
    settings = bd.load_settings()

    admin_user = next((u for u in users if u.get("role") == bd.ROLE_ADMIN), None)
    if admin_user is None:
        seed_demo_workspace(users, settings, budgets, categories, expenses)
        admin_user = next((u for u in users if u.get("role") == bd.ROLE_ADMIN), None)

    if admin_user is not None:
        bd.migrate_legacy_data(expenses, budgets, admin_user)
        bd.sync_categories_from_expenses(expenses, categories)

    return expenses, budgets, categories, users, settings, admin_user


def save_uploaded_receipt(uploaded_file, txn_id):
    if uploaded_file is None:
        return None, None
    _, ext = os.path.splitext(uploaded_file.name)
    ext = ext.lower()
    if ext not in bd.ALLOWED_RECEIPT_EXTS:
        allowed = ", ".join(sorted(bd.ALLOWED_RECEIPT_EXTS))
        return None, f"Unsupported file type '{ext}'. Allowed: {allowed}."
    os.makedirs(bd.RECEIPTS_DIR, exist_ok=True)
    dest_path = os.path.join(bd.RECEIPTS_DIR, f"{txn_id}{ext}")
    with open(dest_path, "wb") as out_file:
        out_file.write(uploaded_file.getvalue())
    return dest_path, None


def remove_file_safely(path):
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def format_inr(amount):
    return f"₹{amount:,.0f}"


def format_inr_exact(amount):
    return f"₹{amount:,.2f}"


def greeting_for_now():
    hour = datetime.now(bd.IST).hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def build_csv_bytes(expense_list, categories, is_admin=False):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    headers = ["Transaction ID", "Date & Time"]
    if is_admin:
        headers.extend(["Employee Name", "Username"])
    headers.extend([
        "Category", "Payment Method", "Status", "Description",
        "Amount (INR)", "Receipt File", "Reviewed By",
        "Approved On", "Encashed On", "Admin Note",
    ])
    writer.writerow(headers)
    for item in expense_list:
        row = [item.get("id", ""), item.get("timestamp", "No date")]
        if is_admin:
            row.extend([item.get("owner_name", ""), item.get("owner_username", "")])
        row.extend([
            bd.normalize_category(item, categories),
            item.get("payment_method", "N/A"),
            bd.normalize_status(item),
            item.get("description", "No description"),
            f"{item['amount']:.2f}",
            item.get("receipt_path") or "",
            item.get("reviewed_by") or "",
            item.get("approved_on") or "",
            item.get("encashed_on") or "",
            item.get("admin_note") or "",
        ])
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8-sig")


def build_daily_spline_figure(expense_list):
    now = datetime.now(bd.IST).date()
    days = [now - timedelta(days=i) for i in range(7, -1, -1)]
    totals_by_day = {d: 0.0 for d in days}
    for item in expense_list:
        dt = bd.parse_expense_date(item)
        if dt is not None and dt.date() in totals_by_day:
            totals_by_day[dt.date()] += float(item["amount"])

    x_labels = [d.strftime("%d %b") for d in days]
    y_vals = [totals_by_day[d] for d in days]
    range_label = f"{days[0].strftime('%d %b')} — {days[-1].strftime('%d %b %Y')}"

    if not HAS_PLOTLY:
        return None, range_label, x_labels, y_vals

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_labels,
            y=y_vals,
            mode="lines",
            line=dict(color=TEAL_LINE, width=2.8, shape="spline", smoothing=1.15),
            fill="tozeroy",
            fillcolor="rgba(7, 94, 84, 0.11)",
            hovertemplate="<b>%{x}</b><br>Claimed: ₹%{y:,.0f}<extra></extra>",
            name="Submitted claims",
        )
    )
    max_y = max(y_vals) if y_vals else 1000
    tick_step = max(3000, int((max_y / 3.0) // 1000) * 1000)
    fig.update_layout(
        margin=dict(t=14, l=6, r=8, b=8),
        height=245,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        hovermode="x unified",
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            tickfont=dict(color=TEXT_MUTED, size=11),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(220, 214, 204, 0.55)",
            zeroline=False,
            dtick=tick_step,
            tickprefix="₹",
            tickformat=",.0f",
            tickfont=dict(color=TEXT_MUTED, size=11),
            range=[0, max(max_y * 1.18, tick_step)],
        ),
    )
    return fig, range_label, x_labels, y_vals


def render_clean_table(expense_list, categories, show_user=False):
    if not expense_list:
        st.info("No matching expense entries found.")
        return

    ordered = sorted(
        expense_list,
        key=lambda x: bd.parse_expense_date(x) or datetime(2000, 1, 1),
        reverse=True,
    )
    th_user = "<th>Employee</th>" if show_user else ""
    rows = []
    for item in ordered:
        txn_id = html.escape(str(item.get("id", "N/A")))
        dt = bd.parse_expense_date(item)
        date_str = dt.strftime("%d %b %Y") if dt else html.escape(str(item.get("timestamp", "")))
        cat = html.escape(bd.normalize_category(item, categories))
        desc = html.escape(str(item.get("description", "No description")))
        pay = html.escape(str(item.get("payment_method", "N/A")))
        amt = format_inr_exact(item["amount"])
        status = bd.normalize_status(item)
        st_cls = {
            bd.STATUS_PENDING: "st-pending",
            bd.STATUS_APPROVED: "st-approved",
            bd.STATUS_ENCASHED: "st-encashed",
            bd.STATUS_REJECTED: "st-rejected",
        }.get(status, "st-pending")
        note_raw = str(item.get("admin_note", "") or "")
        note_html = html.escape(note_raw) if note_raw else "—"
        td_user = f"<td>{html.escape(str(item.get('owner_name', 'N/A')))}</td>" if show_user else ""

        rows.append(
            f"<tr>"
            f'<td class="mono">{txn_id}</td>'
            f'<td class="mono">{date_str}</td>'
            f"{td_user}"
            f"<td>{cat}</td>"
            f"<td>{desc}</td>"
            f"<td>{pay}</td>"
            f'<td class="num mono" style="font-weight:700;">{amt}</td>'
            f'<td><span class="st-pill {st_cls}">{status}</span></td>'
            f'<td style="color:{TEXT_MUTED};font-size:0.77rem;">{note_html}</td>'
            f"</tr>"
        )

    table_html = (
        '<div class="tbl-wrap"><table class="clean-tbl">'
        f"<thead><tr><th>Log ID</th><th>Date</th>{th_user}<th>Category</th><th>Description</th>"
        '<th>Pay</th><th class="num">Amount</th><th>Status</th><th>Admin Note</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


# --- Sidebar & Topbar ---

def render_sidebar(current_user, company_name, is_admin, pending_count):
    initials = "".join(part[0] for part in current_user["name"].split()[:2]).upper() or "U"
    role_text = "Workspace admin" if is_admin else "Team member"

    with st.sidebar:
        st.markdown(
            f'<div class="sb-brand">'
            f'<span class="sb-logo">💼</span>'
            f'<div><div class="sb-title">budget<span>daily</span></div>'
            f'<div class="sb-sub">Expense workspace</div></div></div>'
            f'<div class="sb-workspace">'
            f'<span class="sb-ws-icon">🏢</span>'
            f'<div><div class="sb-ws-label">WORKSPACE</div>'
            f'<div class="sb-ws-name">{html.escape(company_name)}</div></div></div>'
            f'<div class="sb-section-lbl">WORKSPACE</div>',
            unsafe_allow_html=True,
        )

        if is_admin:
            nav_items = [
                ("overview", "⊞   Overview"),
                ("approvals", f"🧾   Approvals   ({pending_count})" if pending_count > 0 else "🧾   Approvals"),
                ("team", "👥   Team"),
                ("budgets", "💼   Budgets"),
                ("reports", "📈   Reports"),
                ("categories", "🏷️   Categories"),
            ]
        else:
            nav_items = [
                ("overview", "⊞   Overview"),
                ("submit", "➕   Submit Claim"),
                ("logs", f"🧾   My Claims   ({pending_count})" if pending_count > 0 else "🧾   My Claims"),
                ("reports", "📈   Reports"),
                ("categories", "🏷️   Categories"),
            ]

        valid_keys = [k for k, _ in nav_items] + ["about"]
        if "nav_page" not in st.session_state or st.session_state["nav_page"] not in valid_keys:
            st.session_state["nav_page"] = "overview"

        for key, label in nav_items:
            if st.button(
                label,
                key=f"sb_nav_{key}",
                type="primary" if st.session_state["nav_page"] == key else "secondary",
                width="stretch",
            ):
                st.session_state["nav_page"] = key
                st.rerun()

        st.markdown(
            '<div class="sb-help-card">'
            '<div style="color:#6EE7B7;font-size:1.05rem;">ⓘ</div>'
            '<div class="sb-help-title">Need a hand?</div>'
            '<p class="sb-help-text">Explore the demo workspace and see how expense reviews flow.</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        if st.button("About Budget Daily →", key="sb_about", width="stretch"):
            st.session_state["nav_page"] = "about"
            st.rerun()

        st.markdown(
            f'<div class="sb-user">'
            f'<span class="sb-avatar">{html.escape(initials)}</span>'
            f'<div><div class="sb-user-name">{html.escape(current_user["name"])}</div>'
            f'<div class="sb-user-role">{role_text}</div></div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Sign out", key="sb_signout", width="stretch"):
            st.session_state.pop("user_id", None)
            st.session_state.pop("nav_page", None)
            st.rerun()

    return st.session_state["nav_page"]


def render_topbar(company_name, page_label, current_user):
    initials = "".join(part[0] for part in current_user["name"].split()[:2]).upper() or "U"
    today_str = datetime.now(bd.IST).strftime("%d %b %Y")

    c_crumb, c_search, c_date, c_av = st.columns([3.2, 2.5, 1.35, 0.45])
    with c_crumb:
        st.markdown(
            f'<div class="topbar-crumb">{html.escape(company_name)}  /  <strong>{html.escape(page_label)}</strong></div>',
            unsafe_allow_html=True,
        )
    with c_search:
        search_q = st.text_input(
            "Search",
            placeholder="Search expenses...",
            label_visibility="collapsed",
            key="topbar_search",
        ).strip().lower()
    with c_date:
        st.markdown(f'<div class="topbar-date">📅 {today_str}</div>', unsafe_allow_html=True)
    with c_av:
        st.markdown(f'<div class="topbar-avatar">{html.escape(initials)}</div>', unsafe_allow_html=True)

    st.markdown('<div class="topbar-divider"></div>', unsafe_allow_html=True)
    return search_q


# --- Main Overview Dashboard ---

def render_overview(visible_expenses, users, budgets, categories, current_user, is_admin, search_q):
    first_name = current_user["name"].split()[0]
    now = datetime.now(bd.IST)
    month_label = now.strftime("%B").upper()

    pending_list = [x for x in visible_expenses if bd.normalize_status(x) == bd.STATUS_PENDING]
    cleared_list = [x for x in visible_expenses if bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)]
    total_claimed = sum(x["amount"] for x in visible_expenses)
    pending_total = sum(x["amount"] for x in pending_list)
    cleared_total = sum(x["amount"] for x in cleared_list)
    employees = [u for u in users if u.get("role") == bd.ROLE_EMPLOYEE]
    submitted_ids = {x.get("user_id") for x in visible_expenses}
    submitted_emp_count = sum(1 for u in employees if u["user_id"] in submitted_ids)

    overall_cap = float(budgets.get("overall", 65000.0))
    budget_used_pct = int(round(min(999.0, (cleared_total / overall_cap * 100.0)))) if overall_cap > 0 else 0
    budget_avail = max(0.0, overall_cap - cleared_total)

    preview_text = "Admin preview is active." if is_admin else "Employee workspace view is active."
    st.markdown(
        f'<div class="status-strip">'
        f'<span>✅ &nbsp;{preview_text}</span>'
        f'<span style="font-size:0.74rem;color:{TEXT_MUTED};">Demo Workspace · Dummy Data</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    cta_text = f"Review {len(pending_list)} pending claims →" if (is_admin and pending_list) else ("View approvals →" if is_admin else "+ Submit new claim →")
    hero_sub = (
        "Here's what's happening across your team's expenses this month."
        if is_admin
        else "Track your submitted claims, pending reviews, and cleared payouts."
    )
    cap_display_label = "MONTHLY BUDGET USED" if is_admin else "MY CLEARED SHARE OF CAP"
    fill_w = min(100, max(0, budget_used_pct))

    st.markdown(
        f'<div class="hero-box">'
        f'<div>'
        f'<div class="hero-eyebrow">✦ YOUR {month_label} PULSE</div>'
        f'<div class="hero-greeting">{greeting_for_now()}, {html.escape(first_name)}</div>'
        f'<div class="hero-sub">{hero_sub}</div>'
        f'<span class="hero-btn-ghost">{cta_text}</span>'
        f'</div>'
        f'<div class="hero-glass">'
        f'<div class="hg-label">{cap_display_label}</div>'
        f'<div class="hg-pct">{budget_used_pct}<span>%</span></div>'
        f'<div class="hg-track"><div class="hg-fill" style="width:{fill_w}%;"></div></div>'
        f'<div class="hg-meta">{format_inr(budget_avail)} available of {format_inr(overall_cap)}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f'<div class="kpi-card">'
            f'<div class="kpi-top"><span class="kpi-label">Total claimed</span>'
            f'<span class="kpi-icon" style="background:{MINT_SOFT};color:{TEAL_LINE};">🧾</span></div>'
            f'<div class="kpi-val">{format_inr(total_claimed)}</div>'
            f'<div class="kpi-sub">{len(visible_expenses)} submissions this month</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f'<div class="kpi-card">'
            f'<div class="kpi-top"><span class="kpi-label">Needs your review</span>'
            f'<span class="kpi-icon" style="background:{AMBER_BG};color:{AMBER_INK};">◷</span></div>'
            f'<div class="kpi-val">{format_inr(pending_total)}</div>'
            f'<div class="kpi-sub">{len(pending_list)} claims awaiting a decision</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f'<div class="kpi-card">'
            f'<div class="kpi-top"><span class="kpi-label">Approved & paid</span>'
            f'<span class="kpi-icon" style="background:{BLUE_BG};color:{BLUE_INK};">✓</span></div>'
            f'<div class="kpi-val">{format_inr(cleared_total)}</div>'
            f'<div class="kpi-sub">{len(cleared_list)} claims cleared</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        if is_admin:
            st.markdown(
                f'<div class="kpi-card">'
                f'<div class="kpi-top"><span class="kpi-label">Team members</span>'
                f'<span class="kpi-icon" style="background:{LAVENDER_BG};color:{LAVENDER_INK};">👥</span></div>'
                f'<div class="kpi-val">{len(employees)}</div>'
                f'<div class="kpi-sub">{submitted_emp_count} of {len(employees)} submitted a claim</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="kpi-card">'
                f'<div class="kpi-top"><span class="kpi-label">Bills attached</span>'
                f'<span class="kpi-icon" style="background:{LAVENDER_BG};color:{LAVENDER_INK};">📎</span></div>'
                f'<div class="kpi-val">{sum(1 for x in visible_expenses if x.get("receipt_path"))}</div>'
                f'<div class="kpi-sub">out of {len(visible_expenses)} total claims</div></div>',
                unsafe_allow_html=True,
            )

    st.markdown('<div style="height:1.1rem;"></div>', unsafe_allow_html=True)

    col_chart, col_bud = st.columns([1.48, 1.0])

    with col_chart:
        with st.container(border=True):
            ch_l, ch_r = st.columns([3, 1.1])
            with ch_l:
                st.markdown(
                    f'<div class="panel-title">Spending activity</div>'
                    f'<div class="panel-sub">Daily claim volume · {now.strftime("%B %Y")}</div>',
                    unsafe_allow_html=True,
                )
            with ch_r:
                if st.button("Full report →", key="ov_full_rep", width="stretch"):
                    st.session_state["nav_page"] = "reports"
                    st.rerun()

            fig, range_label, x_labels, y_vals = build_daily_spline_figure(visible_expenses)
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;font-size:0.78rem;margin:0.55rem 0 0.15rem 0;">'
                f'<span style="color:{TEXT_MUTED};"><span style="color:{TEAL_LINE};font-weight:700;">●</span> Submitted claims</span>'
                f'<span style="font-weight:700;color:{TEXT_DARK};">{format_inr(total_claimed)} total</span></div>',
                unsafe_allow_html=True,
            )
            if fig is not None:
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            else:
                st.line_chart(pd.DataFrame({"Day": x_labels, "Claimed": y_vals}).set_index("Day"), height=220)

            st.markdown(
                f'<div style="display:flex;justify-content:space-between;font-size:0.74rem;color:{TEXT_MUTED};margin-top:0.2rem;">'
                f'<span>📅 {range_label}</span><span>INR · Indian rupee</span></div>',
                unsafe_allow_html=True,
            )

    with col_bud:
        bud_rows_html = []
        ov_pct = min(100.0, (cleared_total / overall_cap * 100.0)) if overall_cap > 0 else 0.0
        ov_cls = "over" if cleared_total > overall_cap else ("warn" if ov_pct >= 80 else "")
        bud_rows_html.append(
            f'<div class="bud-row">'
            f'<div class="bud-top"><span class="bud-name">Company budget</span>'
            f'<span class="bud-amt"><strong>{format_inr(cleared_total)}</strong> of {format_inr(overall_cap)}</span></div>'
            f'<div class="bud-track"><div class="bud-fill {ov_cls}" style="width:{ov_pct:.1f}%;"></div></div>'
            f'<div class="bud-foot"><span>{int(round(ov_pct))}% utilized</span>'
            f'<span>{format_inr(pending_total)} awaiting review</span></div></div>'
        )

        for cat in bd.sort_categories(categories):
            if cat == bd.LAST_CATEGORY and cat not in budgets:
                continue
            c_cleared = sum(
                x["amount"] for x in visible_expenses
                if bd.normalize_category(x, categories) == cat
                and bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)
            )
            c_pending = sum(
                x["amount"] for x in visible_expenses
                if bd.normalize_category(x, categories) == cat
                and bd.normalize_status(x) == bd.STATUS_PENDING
            )
            c_cap = float(budgets.get(cat, max(10000.0, (c_cleared + c_pending) * 1.4)))
            c_pct = min(100.0, (c_cleared / c_cap * 100.0)) if c_cap > 0 else 0.0
            c_cls = "over" if c_cleared > c_cap else ("warn" if c_pct >= 80 else "")
            right_meta = f"{format_inr(c_pending)} pending review" if c_pending > 0 else f"{format_inr(max(0.0, c_cap - c_cleared))} remaining"
            bud_rows_html.append(
                f'<div class="bud-row">'
                f'<div class="bud-top"><span class="bud-name">{html.escape(cat)}</span>'
                f'<span class="bud-amt"><strong>{format_inr(c_cleared)}</strong> / {format_inr(c_cap)}</span></div>'
                f'<div class="bud-track"><div class="bud-fill {c_cls}" style="width:{c_pct:.1f}%;"></div></div>'
                f'<div class="bud-foot"><span>{int(round(c_pct))}% used</span><span>{right_meta}</span></div></div>'
            )

        st.markdown(
            f'<div class="panel-card">'
            f'<div class="panel-title">Budget overview</div>'
            f'<div class="panel-sub">Approved and paid against monthly limits</div>'
            f'<div style="height:0.35rem;"></div>'
            f'{"".join(bud_rows_html)}'
            f'</div>',
            unsafe_allow_html=True,
        )

    if search_q:
        matched = [
            x for x in visible_expenses
            if search_q in str(x.get("id", "")).lower()
            or search_q in str(x.get("description", "")).lower()
            or search_q in bd.normalize_category(x, categories).lower()
            or search_q in str(x.get("owner_name", "")).lower()
        ]
        st.subheader(f"Search results for '{search_q}'")
        render_clean_table(matched, categories, show_user=is_admin)


# --- Secondary Pages ---

def render_submit_page(all_expenses, current_user, categories):
    st.subheader("Submit Expense Claim")
    with st.container(border=True):
        with st.form("submit_claim_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            amount = c1.number_input("Amount (₹)", min_value=0.0, value=0.0, step=50.0)
            sel_cat = c2.selectbox("Category", bd.sort_categories(categories))
            new_cat_raw = st.text_input("Or add a new category (optional)", placeholder="Leave blank to use selected category")
            c3, c4 = st.columns(2)
            pay_method = c3.selectbox("Payment Method", sorted(bd.PAYMENT_METHODS.values(), key=str.lower))
            description = c4.text_input("Description", placeholder="Client dinner, cab ride, software tool...")
            uploaded_bill = st.file_uploader("Attach bill photo (optional)", type=["jpg", "jpeg", "png", "webp", "heic", "pdf"])
            submitted = st.form_submit_button("Submit Claim", type="primary", width="stretch")

        if submitted:
            if amount <= 0:
                st.error("Amount must be greater than zero.")
            else:
                chosen_cat = sel_cat
                cat_err = None
                if new_cat_raw.strip():
                    formatted = bd.format_category_name(new_cat_raw)
                    if not formatted or formatted.isdigit() or len(formatted) > 30:
                        cat_err = "Enter a valid category name (1-30 characters)."
                    else:
                        existing = next((c for c in categories if c.lower() == formatted.lower()), None)
                        if existing:
                            chosen_cat = existing
                        else:
                            categories.append(formatted)
                            bd.save_categories(categories)
                            chosen_cat = formatted
                if cat_err:
                    st.error(cat_err)
                else:
                    now = datetime.now(bd.IST)
                    txn_id = bd.generate_transaction_id(all_expenses, now)
                    receipt_path, receipt_err = save_uploaded_receipt(uploaded_bill, txn_id)
                    if receipt_err:
                        st.error(receipt_err)
                    else:
                        all_expenses.append({
                            "id": txn_id,
                            "user_id": current_user["user_id"],
                            "owner_name": current_user["name"],
                            "owner_username": current_user["username"],
                            "timestamp": now.strftime(bd.TIMESTAMP_FORMAT),
                            "amount": float(amount),
                            "category": chosen_cat,
                            "payment_method": pay_method,
                            "description": description.strip() or "No description",
                            "receipt_path": receipt_path,
                            "status": bd.STATUS_PENDING,
                            "approved_on": None,
                            "encashed_on": None,
                            "reviewed_by": None,
                            "admin_note": "",
                        })
                        bd.save_expenses(all_expenses)
                        st.success(f"Submitted `{txn_id}` — {format_inr_exact(amount)} under {chosen_cat}.")
                        st.session_state["nav_page"] = "overview"
                        st.rerun()


def render_approvals_page(all_expenses, current_user, categories, search_q):
    st.subheader("Approvals & Encashment")
    pending_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING]
    approved_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_APPROVED]

    if search_q:
        pending_list = [x for x in pending_list if search_q in str(x.get("description", "")).lower() or search_q in str(x.get("id", "")).lower() or search_q in str(x.get("owner_name", "")).lower()]
        approved_list = [x for x in approved_list if search_q in str(x.get("description", "")).lower() or search_q in str(x.get("id", "")).lower() or search_q in str(x.get("owner_name", "")).lower()]

    tab_p, tab_e, tab_a = st.tabs([
        f"Pending ({len(pending_list)})",
        f"Approved / Ready to Pay ({len(approved_list)})",
        f"All Claims ({len(all_expenses)})",
    ])
    with tab_p:
        if not pending_list:
            st.success("All caught up — no pending claims awaiting review.")
        else:
            render_clean_table(pending_list, categories, show_user=True)
            st.markdown('<div style="height:0.7rem;"></div>', unsafe_allow_html=True)
            p_map = {f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr_exact(x['amount'])}": x for x in pending_list}
            target = p_map[st.selectbox("Select Pending Claim", list(p_map.keys()))]
            with st.container(border=True):
                admin_note = st.text_input("Admin note / payout ref / reason", key=f"note_{target['id']}")
                b1, b2, b3 = st.columns(3)
                now_str = datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT)
                if b1.button("Approve", type="primary", width="stretch", key=f"ap_{target['id']}"):
                    target["status"] = bd.STATUS_APPROVED
                    target["approved_on"] = now_str
                    target["reviewed_by"] = current_user["username"]
                    target["admin_note"] = admin_note.strip()
                    bd.save_expenses(all_expenses)
                    st.success(f"Approved {target['id']}.")
                    st.rerun()
                if b2.button("Approve & Encash", width="stretch", key=f"ae_{target['id']}"):
                    target["status"] = bd.STATUS_ENCASHED
                    target["approved_on"] = now_str
                    target["encashed_on"] = now_str
                    target["reviewed_by"] = current_user["username"]
                    target["admin_note"] = admin_note.strip()
                    bd.save_expenses(all_expenses)
                    st.success(f"Approved and encashed {target['id']}.")
                    st.rerun()
                if b3.button("Reject", width="stretch", key=f"rj_{target['id']}"):
                    target["status"] = bd.STATUS_REJECTED
                    target["reviewed_by"] = current_user["username"]
                    target["admin_note"] = admin_note.strip()
                    bd.save_expenses(all_expenses)
                    st.warning(f"Rejected {target['id']}.")
                    st.rerun()

    with tab_e:
        if not approved_list:
            st.info("No approved claims waiting for encashment.")
        else:
            render_clean_table(approved_list, categories, show_user=True)
            a_map = {f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr_exact(x['amount'])}": x for x in approved_list}
            target = a_map[st.selectbox("Select Approved Claim", list(a_map.keys()))]
            with st.container(border=True):
                ref = st.text_input("Payout reference / UTR", key=f"utr_{target['id']}")
                if st.button("Mark as Encashed", type="primary", key=f"mk_{target['id']}"):
                    target["status"] = bd.STATUS_ENCASHED
                    target["encashed_on"] = datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT)
                    target["reviewed_by"] = current_user["username"]
                    if ref.strip():
                        existing = target.get("admin_note", "").strip()
                        target["admin_note"] = f"{existing} | {ref.strip()}" if existing else ref.strip()
                    bd.save_expenses(all_expenses)
                    st.success(f"Marked {target['id']} as Encashed.")
                    st.rerun()

    with tab_a:
        render_clean_table(all_expenses, categories, show_user=True)


def render_team_page(users, all_expenses, categories):
    st.subheader("Team Members")
    sorted_users = sorted(users, key=lambda u: (u.get("role") != bd.ROLE_EMPLOYEE, u["name"].lower()))
    rows = []
    for u in sorted_users:
        utxns = bd.get_user_expenses(all_expenses, u["user_id"])
        rows.append({
            "User ID": u["user_id"],
            "Name": u["name"],
            "Email": u["email"],
            "Role": u["role"].title(),
            "Claims": len(utxns),
            "Pending (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) == bd.STATUS_PENDING), 2),
            "Cleared (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)), 2),
        })
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={
            "Pending (₹)": st.column_config.NumberColumn("Pending (₹)", format="₹%.2f"),
            "Cleared (₹)": st.column_config.NumberColumn("Cleared (₹)", format="₹%.2f"),
        },
    )
    u_map = {f"{u['name']} ({u['email']})": u for u in sorted_users}
    sel_u = u_map[st.selectbox("Inspect Member Claims", list(u_map.keys()))]
    render_clean_table(bd.get_user_expenses(all_expenses, sel_u["user_id"]), categories, show_user=False)


def render_budgets_page(budgets, categories):
    st.subheader("Monthly Budgets")
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.write("**Company Monthly Cap**")
        with st.form("ov_cap_form"):
            new_ov = st.number_input("Overall Cap (₹)", min_value=100.0, value=float(budgets.get("overall", 65000.0)), step=1000.0)
            if st.form_submit_button("Save Company Budget", type="primary", width="stretch"):
                budgets["overall"] = float(new_ov)
                bd.save_budgets(budgets)
                st.success(f"Updated company budget to {format_inr(new_ov)}.")
                st.rerun()
    with c2.container(border=True):
        st.write("**Category Monthly Cap**")
        with st.form("cat_cap_form"):
            cat = st.selectbox("Category", bd.sort_categories(categories))
            new_c = st.number_input("Category Cap (₹)", min_value=100.0, value=float(budgets.get(cat, 15000.0)), step=500.0)
            if st.form_submit_button("Save Category Budget", type="primary", width="stretch"):
                budgets[cat] = float(new_c)
                bd.save_budgets(budgets)
                st.success(f"Updated {cat} budget to {format_inr(new_c)}.")
                st.rerun()


def render_reports_page(visible_expenses, categories, is_admin, search_q):
    st.subheader("Reports & Export")
    filtered = list(visible_expenses)
    c1, c2 = st.columns([2, 1])
    status_pick = c1.selectbox("Filter by Status", ["All"] + bd.ALL_STATUSES)
    if status_pick != "All":
        filtered = [x for x in filtered if bd.normalize_status(x) == status_pick]
    if search_q:
        filtered = [x for x in filtered if search_q in str(x.get("description", "")).lower() or search_q in str(x.get("id", "")).lower()]
    with c2:
        st.markdown('<div style="height:1.65rem;"></div>', unsafe_allow_html=True)
        st.download_button(
            "Download CSV Report",
            data=build_csv_bytes(filtered, categories, is_admin=is_admin),
            file_name="budget_daily_report.csv",
            mime="text/csv",
            width="stretch",
        )
    render_clean_table(filtered, categories, show_user=is_admin)


def render_categories_page(visible_expenses, all_expenses, budgets, categories, is_admin):
    st.subheader("Categories")
    sorted_cats = bd.sort_categories(categories)
    rows = []
    for cat in sorted_cats:
        cat_items = [x for x in visible_expenses if bd.normalize_category(x, categories) == cat]
        rows.append({
            "Category": cat,
            "Type": "Default" if cat in bd.DEFAULT_CATEGORIES else "Custom",
            "Claims": len(cat_items),
            "Total (₹)": round(sum(x["amount"] for x in cat_items), 2),
        })
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={"Total (₹)": st.column_config.NumberColumn("Total (₹)", format="₹%.2f")},
    )
    with st.container(border=True):
        with st.form("add_cat_form", clear_on_submit=True):
            raw = st.text_input("New Category Name", placeholder="e.g. Cloud Hosting, Hardware")
            if st.form_submit_button("Add Category", type="primary"):
                name = bd.format_category_name(raw)
                if not name or name.isdigit() or len(name) > 30:
                    st.error("Enter a valid category name (1-30 characters).")
                elif any(c.lower() == name.lower() for c in categories):
                    st.warning(f"'{name}' already exists.")
                else:
                    categories.append(name)
                    bd.save_categories(categories)
                    st.success(f"Added '{name}' (sorted A–Z above Others).")
                    st.rerun()


def render_employee_logs_page(all_expenses, current_user, categories, search_q):
    st.subheader("My Claims")
    my_expenses = bd.get_user_expenses(all_expenses, current_user["user_id"])
    if search_q:
        my_expenses = [x for x in my_expenses if search_q in str(x.get("description", "")).lower() or search_q in str(x.get("id", "")).lower()]
    render_clean_table(my_expenses, categories, show_user=False)
    editable = [x for x in my_expenses if bd.normalize_status(x) in (bd.STATUS_PENDING, bd.STATUS_REJECTED)]
    if editable:
        with st.container(border=True):
            e_map = {f"{x['id']} | {format_inr_exact(x['amount'])} | {bd.normalize_category(x, categories)}": x for x in editable}
            target = e_map[st.selectbox("Delete a Pending / Rejected Claim", list(e_map.keys()))]
            if st.button("Delete Claim", key=f"del_{target['id']}"):
                remove_file_safely(target.get("receipt_path"))
                all_expenses.remove(target)
                bd.save_expenses(all_expenses)
                st.success(f"Deleted {target['id']}.")
                st.rerun()


def render_about_page():
    st.subheader("About Budget Daily")
    with st.container(border=True):
        st.write(
            "Budget Daily is an educational role-based expense tracker built with Python and Streamlit. "
            "It pairs a deep-pine navigation sidebar and warm alabaster dashboard canvas with salted "
            "PBKDF2-SHA256 authentication, approval workflows, receipt storage, dynamic A–Z categories "
            "(`Others` pinned last), and CSV reporting."
        )
        st.markdown(
            "- **Educational Notice:** Please use dummy details only; nothing is verified with your phone number or email ID.\n"
            "- **Currency & Timezone:** INR (`₹`) and IST (`UTC+05:30`)."
        )


# --- Clean Unified Login / Sign Up Screen ---

def render_auth_screen(users, settings):
    company_name = bd.get_company_name(settings, users)
    _, center, _ = st.columns([0.85, 2.2, 0.85])
    with center:
        st.markdown(
            f'<div style="text-align:center;margin:1.3rem 0 0.9rem 0;">'
            f'<div style="display:inline-flex;align-items:center;gap:0.65rem;">'
            f'<span class="sb-logo">💼</span>'
            f'<span style="font-size:1.65rem;font-weight:800;color:{TEXT_DARK};letter-spacing:-0.025em;">'
            f'budget<span style="color:{HERO_END};font-weight:600;">daily</span></span>'
            f'</div>'
            f'<div style="font-size:0.78rem;color:{TEXT_MUTED};margin-top:0.25rem;">{html.escape(company_name)} · Expense workspace</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.warning(
            "**Educational Demo Notice:** This app is built for educational purposes. "
            "Kindly do not enter your personal details, as your employee ID and backend are connected, "
            "and anyone can access the admin view to understand how this app works. "
            "Please use dummy information only—nothing is verified with your phone number or email ID."
        )

        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["Login", "Sign Up"])

            with tab_login:
                with st.form("login_form"):
                    email = st.text_input("Email ID", placeholder="name@budgetdaily.demo")
                    password = st.text_input("Password", type="password")
                    login_clicked = st.form_submit_button("Login", type="primary", width="stretch")
                if login_clicked:
                    cleaned = email.strip().lower()
                    matched = next(
                        (
                            u for u in users
                            if u.get("email", "").lower() == cleaned
                            and bd.verify_password(password, u.get("password_hash", ""))
                        ),
                        None,
                    )
                    if not matched:
                        st.error("Invalid email ID or password.")
                    else:
                        st.session_state["user_id"] = matched["user_id"]
                        st.session_state["nav_page"] = "overview"
                        st.rerun()

            with tab_signup:
                st.caption("Create a dummy employee account to submit expenses and track approvals.")
                with st.form("signup_form"):
                    full_name = st.text_input("Full Name", placeholder="e.g. Aarav Patel")
                    c1, c2 = st.columns(2)
                    email_raw = c1.text_input("Email ID", placeholder="aarav@example.demo")
                    username_raw = c2.text_input("Username", placeholder="3-20 chars, no spaces or '@'")
                    st.caption("Password rules: 8+ chars, uppercase, lowercase, number, special char (e.g. @), no spaces.")
                    p1, p2 = st.columns(2)
                    password = p1.text_input("Create Password", type="password")
                    confirm_pwd = p2.text_input("Confirm Password", type="password")
                    signup_clicked = st.form_submit_button("Sign Up", type="primary", width="stretch")
                if signup_clicked:
                    errors = []
                    if not full_name.strip():
                        errors.append("Full name cannot be empty.")
                    ok_e, email_res = bd.validate_email(email_raw)
                    if not ok_e:
                        errors.append(email_res)
                    elif bd.email_exists(users, email_res):
                        errors.append("An account with this email ID already exists.")
                    ok_u, user_res = bd.validate_username(username_raw)
                    if not ok_u:
                        errors.append(user_res)
                    elif bd.username_exists(users, user_res):
                        errors.append("That username is already taken.")
                    issues = bd.validate_password(password)
                    if issues:
                        errors.append("Password needs: " + ", ".join(issues) + ".")
                    elif password != confirm_pwd:
                        errors.append("Passwords do not match.")
                    if errors:
                        for err in errors:
                            st.error(err)
                    else:
                        new_user = {
                            "user_id": bd.generate_user_id(users, bd.ROLE_EMPLOYEE),
                            "name": full_name.strip(),
                            "username": user_res,
                            "email": email_res,
                            "password_hash": bd.hash_password(password),
                            "role": bd.ROLE_EMPLOYEE,
                            "company": company_name,
                            "registered_on": datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT),
                        }
                        users.append(new_user)
                        bd.save_users(users)
                        st.session_state["user_id"] = new_user["user_id"]
                        st.session_state["nav_page"] = "overview"
                        st.rerun()

        with st.expander("Try Dummy Admin / Demo Logins"):
            st.markdown(
                f"- **Dummy Admin (all 6 profiles & approvals):** `{DEMO_ADMIN_EMAIL}` · `{DEMO_ADMIN_PASSWORD}`\n"
                f"- **Employee (Rohan Verma):** `rohan@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`\n"
                f"- **Employee (Ananya Sharma):** `ananya@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`\n"
                f"- **More dummy profiles:** `kabir@`, `meera@`, `vikram@`, `sneha@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`"
            )


# --- Entry Point ---

def main():
    inject_theme_css()
    expenses, budgets, categories, users, settings, _ = load_state()
    company_name = bd.get_company_name(settings, users)

    active_user_id = st.session_state.get("user_id")
    current_user = next((u for u in users if u.get("user_id") == active_user_id), None)

    if current_user is None:
        st.session_state.pop("user_id", None)
        render_auth_screen(users, settings)
        render_feedback_popover(page_name="Login / Sign Up", current_user=None)
        return

    is_admin = current_user.get("role") == bd.ROLE_ADMIN
    visible_expenses = expenses if is_admin else bd.get_user_expenses(expenses, current_user["user_id"])
    pending_count = sum(1 for x in visible_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)

    page = render_sidebar(current_user, company_name, is_admin, pending_count)
    page_titles = {
        "overview": "Overview",
        "approvals": "Approvals",
        "team": "Team",
        "budgets": "Budgets",
        "reports": "Reports",
        "categories": "Categories",
        "submit": "Submit Claim",
        "logs": "My Claims",
        "about": "About",
    }
    search_q = render_topbar(company_name, page_titles.get(page, "Overview"), current_user)

    if page == "overview":
        render_overview(visible_expenses, users, budgets, categories, current_user, is_admin, search_q)
    elif page == "submit":
        render_submit_page(expenses, current_user, categories)
    elif page == "approvals" and is_admin:
        render_approvals_page(expenses, current_user, categories, search_q)
    elif page == "team" and is_admin:
        render_team_page(users, expenses, categories)
    elif page == "budgets" and is_admin:
        render_budgets_page(budgets, categories)
    elif page == "reports":
        render_reports_page(visible_expenses, categories, is_admin, search_q)
    elif page == "categories":
        render_categories_page(visible_expenses, expenses, budgets, categories, is_admin)
    elif page == "logs" and not is_admin:
        render_employee_logs_page(expenses, current_user, categories, search_q)
    elif page == "about":
        render_about_page()

    render_feedback_popover(page_name=page_titles.get(page, "Overview"), current_user=current_user)


if __name__ == "__main__":
    main()
