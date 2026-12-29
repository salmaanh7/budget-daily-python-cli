"""Budget Daily — Editorial Ledger UI built with Python & Streamlit (imports core logic from budget_daily.py)."""

import csv
import html
import io
import os
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

import budget_daily as bd

st.set_page_config(
    page_title=f"{bd.APP_NAME} — Ledger & Analytics",
    page_icon="📒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Demo Admin & Seed Configuration ---

DEMO_COMPANY_NAME = "Demo Corp"
DEMO_ADMIN_NAME = "Priya Nair"
DEMO_ADMIN_USERNAME = "demo_admin"
DEMO_ADMIN_EMAIL = "admin@budgetdaily.demo"
DEMO_ADMIN_PASSWORD = "Admin@1234"
DEMO_EMPLOYEE_PASSWORD = "User@1234"

# --- LedgerPy-Inspired Warm Editorial Palette ---

BG_CREAM = "#FAF6F1"
CARD_WHITE = "#FFFFFF"
BORDER_WARM = "#E5DDD4"
BORDER_STRONG = "#D4C7B8"
TEXT_DARK = "#1E1915"
TEXT_MUTED = "#6E6359"
TEAL_PRIMARY = "#0D6E6E"
TEAL_SOFT = "#DFF5F2"
RUST_PRIMARY = "#8A3E0A"
RUST_SOFT = "#FCEEE2"
RED_REJECT = "#B91C1C"
RED_SOFT = "#FDE8E8"
BLUE_ENCASH = "#1D4ED8"
BLUE_SOFT = "#E0EEFF"


def inject_ledger_css():
    st.markdown(f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

        :root {{
            --bg: {BG_CREAM};
            --card: {CARD_WHITE};
            --border: {BORDER_WARM};
            --ink: {TEXT_DARK};
            --muted: {TEXT_MUTED};
            --teal: {TEAL_PRIMARY};
            --rust: {RUST_PRIMARY};
        }}

        /* Global canvas & hide default Streamlit chrome */
        .stApp {{
            background-color: {BG_CREAM};
            color: {TEXT_DARK};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        header[data-testid="stHeader"] {{
            background: transparent;
            height: 0.4rem;
        }}
        section[data-testid="stSidebar"], button[data-testid="stSidebarCollapseButton"] {{
            display: none !important;
        }}
        .block-container {{
            max-width: 1220px;
            padding-top: 1.0rem !important;
            padding-bottom: 3.0rem !important;
        }}

        /* Top navigation bar */
        .ledger-brand {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            padding-top: 0.2rem;
        }}
        .ledger-logo-box {{
            width: 30px;
            height: 30px;
            background: {RUST_PRIMARY};
            color: #FFFFFF;
            border-radius: 7px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 1rem;
            font-weight: 700;
        }}
        .ledger-brand-name {{
            font-size: 1.15rem;
            font-weight: 800;
            color: {TEXT_DARK};
            letter-spacing: -0.02em;
        }}
        .version-pill {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 600;
            color: {TEXT_MUTED};
            background: #F1EBE3;
            border: 1px solid {BORDER_WARM};
            padding: 0.14rem 0.42rem;
            border-radius: 5px;
        }}
        .user-chip {{
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 0.55rem;
            padding-top: 0.08rem;
        }}
        .user-avatar {{
            width: 32px;
            height: 32px;
            border-radius: 999px;
            background: #EFE8DF;
            border: 1px solid {BORDER_STRONG};
            color: {TEXT_DARK};
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
            font-weight: 700;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }}
        .user-meta {{
            line-height: 1.15;
            text-align: left;
        }}
        .user-meta .u-name {{
            font-size: 0.82rem;
            font-weight: 700;
            color: {TEXT_DARK};
        }}
        .user-meta .u-sub {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.66rem;
            color: {TEXT_MUTED};
        }}

        /* Divider line under topbar */
        .topbar-rule {{
            border-top: 1px solid {BORDER_WARM};
            margin: 0.55rem 0 1.25rem 0;
        }}

        /* Page heading */
        .eyebrow {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            color: {TEXT_MUTED};
            margin-bottom: 0.25rem;
        }}
        .page-title {{
            font-size: 2.05rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: {TEXT_DARK};
            margin: 0;
            line-height: 1.15;
        }}

        /* Editorial white card */
        .l-card {{
            background: {CARD_WHITE};
            border: 1px solid {BORDER_WARM};
            border-radius: 10px;
            padding: 1.25rem 1.35rem;
            box-shadow: 0 1px 3px rgba(30, 25, 21, 0.04);
            margin-bottom: 0.8rem;
        }}
        .l-card-head {{
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 0.75rem;
            margin-bottom: 1.05rem;
        }}
        .l-card-title {{
            font-size: 0.96rem;
            font-weight: 700;
            color: {TEXT_DARK};
            margin: 0;
        }}
        .l-card-sub {{
            font-size: 0.76rem;
            color: {TEXT_MUTED};
            margin: 0.15rem 0 0 0;
        }}

        /* Pills & Badges */
        .pace-pill {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 600;
            color: {TEXT_MUTED};
            background: #F6F1EA;
            border: 1px solid {BORDER_WARM};
            padding: 0.25rem 0.55rem;
            border-radius: 5px;
            white-space: nowrap;
        }}
        .legend-inline {{
            display: inline-flex;
            align-items: center;
            gap: 0.65rem;
            font-size: 0.73rem;
            color: {TEXT_MUTED};
            margin-right: 0.5rem;
        }}
        .dot {{
            display: inline-block;
            width: 8px;
            height: 8px;
            border-radius: 2px;
            margin-right: 3px;
        }}
        .dot-teal {{ background: {TEAL_PRIMARY}; }}
        .dot-rust {{ background: {RUST_PRIMARY}; }}
        .left-pill {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            color: {TEAL_PRIMARY};
            background: {TEAL_SOFT};
            padding: 0.22rem 0.52rem;
            border-radius: 5px;
            white-space: nowrap;
        }}
        .left-pill.warn {{
            color: {RUST_PRIMARY};
            background: {RUST_SOFT};
        }}
        .left-pill.over {{
            color: {RED_REJECT};
            background: {RED_SOFT};
        }}
        .count-pill {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            color: {TEXT_MUTED};
            background: #F3EDE5;
            border: 1px solid {BORDER_WARM};
            padding: 0.14rem 0.5rem;
            border-radius: 5px;
            margin-left: 0.45rem;
            vertical-align: middle;
        }}

        /* Allowance Card */
        .allow-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: {TEXT_MUTED};
        }}
        .allow-value {{
            font-size: 2.15rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: {TEXT_DARK};
            font-family: 'JetBrains Mono', monospace;
            line-height: 1.15;
            margin: 0.25rem 0 0.75rem 0;
        }}
        .stacked-track {{
            width: 100%;
            height: 10px;
            background: #F2EAE1;
            border-radius: 999px;
            overflow: hidden;
            display: flex;
        }}
        .stacked-teal {{
            background: {TEAL_PRIMARY};
            height: 100%;
        }}
        .stacked-rust {{
            background: {RUST_PRIMARY};
            height: 100%;
        }}
        .track-scale {{
            display: flex;
            justify-content: space-between;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            color: {TEXT_MUTED};
            margin-top: 0.3rem;
            margin-bottom: 0.9rem;
        }}
        .stat-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.38rem 0;
            border-bottom: 1px solid #F3EDE5;
            font-size: 0.82rem;
        }}
        .stat-row:last-of-type {{
            border-bottom: none;
        }}
        .stat-row .s-lbl {{ color: {TEXT_MUTED}; }}
        .stat-row .s-val {{
            font-family: 'JetBrains Mono', monospace;
            font-weight: 700;
        }}
        .val-teal {{ color: {TEAL_PRIMARY}; }}
        .val-rust {{ color: {RUST_PRIMARY}; }}
        .val-red {{ color: {RED_REJECT}; }}

        /* Monthly Burn Chart (Pure HTML/CSS bars) */
        .burn-grid {{
            display: grid;
            grid-template-columns: 0.95fr 1.35fr;
            gap: 1.4rem;
            align-items: end;
        }}
        .bars-wrap {{
            position: relative;
            padding-top: 1.15rem;
        }}
        .cap-line {{
            position: absolute;
            top: 0.95rem;
            left: 0;
            right: 0;
            border-top: 1px dashed {BORDER_STRONG};
            display: flex;
            justify-content: flex-end;
        }}
        .cap-line span {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.63rem;
            color: {TEXT_MUTED};
            background: {CARD_WHITE};
            padding-left: 4px;
            margin-top: -0.5rem;
        }}
        .bars-row {{
            display: flex;
            justify-content: space-around;
            align-items: flex-end;
            height: 122px;
            padding-top: 0.4rem;
            gap: 0.6rem;
        }}
        .bar-col {{
            display: flex;
            flex-direction: column;
            align-items: center;
            flex: 1;
        }}
        .bar-amt {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.66rem;
            font-weight: 600;
            color: {TEXT_DARK};
            margin-bottom: 0.25rem;
        }}
        .bar-shell {{
            width: 38px;
            height: 92px;
            background: #F4EDE4;
            border-radius: 5px;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            justify-content: flex-end;
        }}
        .bar-seg-rust {{ background: {RUST_PRIMARY}; width: 100%; }}
        .bar-seg-teal {{ background: {TEAL_PRIMARY}; width: 100%; }}
        .bar-lbl {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 600;
            color: {TEXT_MUTED};
            margin-top: 0.35rem;
            letter-spacing: 0.04em;
        }}

        /* Category Cap Progress Rows */
        .cat-row {{
            margin-bottom: 0.72rem;
        }}
        .cat-row:last-child {{
            margin-bottom: 0;
        }}
        .cat-top {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 0.24rem;
        }}
        .cat-name {{
            font-size: 0.81rem;
            font-weight: 600;
            color: {TEXT_DARK};
        }}
        .cat-num {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            color: {TEXT_MUTED};
        }}
        .cat-track {{
            width: 100%;
            height: 7px;
            background: #F1EBE3;
            border-radius: 999px;
            overflow: hidden;
        }}
        .cat-fill-teal {{
            height: 100%;
            background: {TEAL_PRIMARY};
            border-radius: 999px;
        }}
        .cat-fill-rust {{
            height: 100%;
            background: {RUST_PRIMARY};
            border-radius: 999px;
        }}

        /* Styled HTML Ledger Table */
        .ledger-table-wrap {{
            background: {CARD_WHITE};
            border: 1px solid {BORDER_WARM};
            border-radius: 10px;
            overflow-x: auto;
            box-shadow: 0 1px 3px rgba(30, 25, 21, 0.04);
        }}
        table.ledger-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.82rem;
        }}
        table.ledger-table thead tr {{
            background: #F7F2EC;
            border-bottom: 1px solid {BORDER_WARM};
        }}
        table.ledger-table th {{
            text-align: left;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {TEXT_MUTED};
            padding: 0.72rem 0.9rem;
            white-space: nowrap;
        }}
        table.ledger-table th.num, table.ledger-table td.num {{
            text-align: right;
        }}
        table.ledger-table td {{
            padding: 0.74rem 0.9rem;
            border-bottom: 1px solid #F1EAE1;
            color: {TEXT_DARK};
            vertical-align: middle;
        }}
        table.ledger-table tbody tr:last-child td {{
            border-bottom: none;
        }}
        table.ledger-table tbody tr:hover {{
            background: #FCF9F5;
        }}
        .mono {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
        }}
        .status-badge {{
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.65rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 0.22rem 0.5rem;
            border-radius: 4px;
            white-space: nowrap;
        }}
        .st-pending {{ background: {RUST_SOFT}; color: {RUST_PRIMARY}; }}
        .st-approved {{ background: {TEAL_SOFT}; color: {TEAL_PRIMARY}; }}
        .st-encashed {{ background: {BLUE_SOFT}; color: {BLUE_ENCASH}; }}
        .st-rejected {{ background: {RED_SOFT}; color: {RED_REJECT}; }}
        .note-reject {{ color: {RED_REJECT}; font-weight: 500; }}
        .note-muted {{ color: {TEXT_MUTED}; }}

        /* Policy footnote */
        .policy-foot {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            color: {TEXT_MUTED};
            text-align: center;
            margin-top: 0.5rem;
        }}

        /* Streamlit native button restyling to match warm editorial UI */
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
            border-radius: 7px !important;
            font-weight: 600 !important;
            font-size: 0.82rem !important;
            border: 1px solid {BORDER_WARM} !important;
            background: {CARD_WHITE} !important;
            color: {TEXT_DARK} !important;
            transition: all 0.15s ease;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            border-color: {BORDER_STRONG} !important;
            background: #F6F0E8 !important;
        }}
        .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
            background: {RUST_PRIMARY} !important;
            border-color: {RUST_PRIMARY} !important;
            color: #FFFFFF !important;
        }}
        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
            background: #703208 !important;
            border-color: #703208 !important;
            color: #FFFFFF !important;
        }}
    </style>
    """, unsafe_allow_html=True)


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
    # Spread entries across the last 3 months so the Monthly Burn chart has rich bars immediately
    sample_entries = [
        (emp_by_user["rohan"], now - timedelta(days=5), 1450.0, "Food", "UPI", "Client team lunch", bd.STATUS_ENCASHED, "UTR-994201"),
        (emp_by_user["rohan"], now - timedelta(days=2), 3200.0, "Travel", "Card", "Airport cab & metro pass", bd.STATUS_APPROVED, "Approved for payout"),
        (emp_by_user["rohan"], now - timedelta(days=1), 890.0, "Food", "Cash", "Late evening snacks", bd.STATUS_PENDING, ""),
        (emp_by_user["ananya"], now - timedelta(days=14), 6500.0, "Software", "Card", "Analytics tool license", bd.STATUS_APPROVED, "Verified invoice"),
        (emp_by_user["ananya"], now - timedelta(days=4), 2100.0, "Travel", "UPI", "Intercity train ticket", bd.STATUS_ENCASHED, "UTR-994388"),
        (emp_by_user["ananya"], now, 750.0, bd.LAST_CATEGORY, "Cash", "Office stationery", bd.STATUS_REJECTED, "Exceeds policy cap; split receipt"),
        (emp_by_user["kabir"], now - timedelta(days=34), 4800.0, "Travel", "Card", "Client site visit cab", bd.STATUS_ENCASHED, "UTR-994155"),
        (emp_by_user["kabir"], now - timedelta(days=2), 1120.0, "Food", "UPI", "Working dinner", bd.STATUS_PENDING, ""),
        (emp_by_user["meera"], now - timedelta(days=38), 2950.0, "Software", "Card", "Design app subscription", bd.STATUS_ENCASHED, "UTR-994302"),
        (emp_by_user["meera"], now - timedelta(days=1), 1350.0, bd.LAST_CATEGORY, "UPI", "Event printing material", bd.STATUS_PENDING, ""),
        (emp_by_user["vikram"], now - timedelta(days=64), 5400.0, "Travel", "Card", "Regional hotel stay", bd.STATUS_APPROVED, "Within travel cap"),
        (emp_by_user["vikram"], now - timedelta(days=60), 980.0, "Food", "Cash", "Team coffee meetup", bd.STATUS_ENCASHED, "UTR-994410"),
        (emp_by_user["sneha"], now - timedelta(days=32), 1600.0, "Food", "UPI", "Workshop refreshments", bd.STATUS_APPROVED, "Approved"),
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
    return f"₹{amount:,.2f}"


def format_inr_short(amount):
    if amount >= 1000:
        return f"₹{amount / 1000:.1f}k"
    return f"₹{amount:,.0f}"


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


def get_last_3_months():
    now = datetime.now(bd.IST)
    months = []
    y, m = now.year, now.month
    for _ in range(3):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()
    return months


def compute_quarter_label():
    now = datetime.now(bd.IST)
    q = (now.month - 1) // 3 + 1
    start_m = (q - 1) * 3 + 1
    month_abbr = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    end_days = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
    end_m = start_m + 2
    return f"FY{now.year} · Q{q} LEDGER {month_abbr[start_m - 1]} 01 – {month_abbr[end_m - 1]} {end_days[end_m]}", f"Q{q}-{now.year}"


def render_top_nav(current_user, is_admin, pending_count):
    initials = "".join(part[0] for part in current_user["name"].split()[:2]).upper() or "U"
    role_sub = f"Admin · {current_user['username']}" if is_admin else f"Employee · {current_user['user_id']}"

    if is_admin:
        nav_items = [
            ("overview", "Budget Overview"),
            ("approvals", f"Approvals ({pending_count})" if pending_count > 0 else "Approvals"),
            ("users", "Users"),
            ("budgets", "Caps & Cats"),
            ("submit", "Submit Log"),
        ]
    else:
        nav_items = [
            ("overview", "Budget Overview"),
            ("submit", "Submit Log"),
            ("logs", f"My Logs ({pending_count})" if pending_count > 0 else "My Logs"),
            ("policy", "Policy & Profile"),
        ]

    if "nav_page" not in st.session_state or st.session_state["nav_page"] not in [k for k, _ in nav_items]:
        st.session_state["nav_page"] = "overview"

    cols = st.columns([2.2] + [1.15] * len(nav_items) + [2.05, 0.95])
    with cols[0]:
        st.markdown(
            f'<div class="ledger-brand">'
            f'<span class="ledger-logo-box">📒</span>'
            f'<span class="ledger-brand-name">{bd.APP_NAME}</span>'
            f'<span class="version-pill">v{bd.APP_VERSION}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    for idx, (key, label) in enumerate(nav_items):
        is_active = st.session_state["nav_page"] == key
        with cols[idx + 1]:
            if st.button(
                label,
                key=f"nav_{key}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["nav_page"] = key
                st.rerun()

    with cols[-2]:
        st.markdown(
            f'<div class="user-chip">'
            f'<span class="user-avatar">{html.escape(initials)}</span>'
            f'<div class="user-meta">'
            f'<div class="u-name">{html.escape(current_user["name"])}</div>'
            f'<div class="u-sub">{html.escape(role_sub)}</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    with cols[-1]:
        if st.button("Sign Out", key="top_signout", width="stretch"):
            st.session_state.pop("user_id", None)
            st.session_state.pop("nav_page", None)
            st.rerun()

    st.markdown('<div class="topbar-rule"></div>', unsafe_allow_html=True)
    return st.session_state["nav_page"]


def render_ledger_table(expense_list, categories, show_user=False):
    if not expense_list:
        st.info("No matching expense entries found.")
        return

    # Sort newest first
    ordered = sorted(
        expense_list,
        key=lambda x: bd.parse_expense_date(x) or datetime(2000, 1, 1),
        reverse=True,
    )

    th_user = "<th>Employee</th>" if show_user else ""
    rows_html = []
    for item in ordered:
        txn_id = html.escape(str(item.get("id", "N/A")))
        dt = bd.parse_expense_date(item)
        date_str = dt.strftime("%Y-%m-%d") if dt else html.escape(str(item.get("timestamp", "")))
        cat = html.escape(bd.normalize_category(item, categories))
        desc = html.escape(str(item.get("description", "No description")))
        amt = format_inr(item["amount"])
        status = bd.normalize_status(item)
        note_raw = str(item.get("admin_note", "") or "")
        note_html = html.escape(note_raw) if note_raw else "—"

        st_cls = {
            bd.STATUS_PENDING: "st-pending",
            bd.STATUS_APPROVED: "st-approved",
            bd.STATUS_ENCASHED: "st-encashed",
            bd.STATUS_REJECTED: "st-rejected",
        }.get(status, "st-pending")
        badge_text = "DISAPPROVED" if status == bd.STATUS_REJECTED else status.upper()
        note_cls = "note-reject" if status == bd.STATUS_REJECTED and note_raw else "note-muted"
        td_user = f"<td>{html.escape(str(item.get('owner_name', 'N/A')))}</td>" if show_user else ""

        rows_html.append(
            f"<tr>"
            f'<td class="mono">{txn_id}</td>'
            f'<td class="mono">{date_str}</td>'
            f"{td_user}"
            f"<td>{cat}</td>"
            f"<td>{desc}</td>"
            f'<td class="num mono" style="font-weight:700;">{amt}</td>'
            f'<td><span class="status-badge {st_cls}">{badge_text}</span></td>'
            f'<td class="{note_cls}" style="font-size:0.76rem;">{note_html}</td>'
            f"</tr>"
        )

    table_html = (
        '<div class="ledger-table-wrap">'
        '<table class="ledger-table">'
        f"<thead><tr><th>Log ID</th><th>Date</th>{th_user}<th>Category</th><th>Description</th>"
        '<th class="num">Amount</th><th>Status</th><th>Admin Note</th></tr></thead>'
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_overview_bento(visible_expenses, budgets, categories, is_admin, key_prefix="ov"):
    eyebrow, q_pill = compute_quarter_label()
    head_l, head_r1, head_r2 = st.columns([5.8, 1.15, 1.35])
    with head_l:
        st.markdown(
            f'<div class="eyebrow">{eyebrow}</div>'
            f'<h1 class="page-title">Budget Overview & Analytics</h1>',
            unsafe_allow_html=True,
        )
    with head_r1:
        st.markdown(f'<div style="padding-top:1.45rem;text-align:right;"><span class="pace-pill">📅 {q_pill}</span></div>', unsafe_allow_html=True)
    with head_r2:
        st.markdown('<div style="padding-top:1.15rem;"></div>', unsafe_allow_html=True)
        st.download_button(
            "↓ Export CSV",
            data=build_csv_bytes(visible_expenses, categories, is_admin=is_admin),
            file_name=f"budget_daily_{key_prefix}.csv",
            mime="text/csv",
            width="stretch",
            key=f"{key_prefix}_export_csv",
        )

    st.markdown('<div style="height:0.65rem;"></div>', unsafe_allow_html=True)

    # Calculate totals
    approved_total = sum(
        x["amount"] for x in visible_expenses
        if bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)
    )
    pending_list = [x for x in visible_expenses if bd.normalize_status(x) == bd.STATUS_PENDING]
    pending_total = sum(x["amount"] for x in pending_list)
    rejected_list = [x for x in visible_expenses if bd.normalize_status(x) == bd.STATUS_REJECTED]
    rejected_total = sum(x["amount"] for x in rejected_list)

    overall_cap = float(budgets.get("overall", 65000.0)) if is_admin else max(
        25000.0, round((approved_total + pending_total) * 1.45, -3)
    )
    remaining = overall_cap - approved_total - pending_total
    pct_left = max(0.0, (remaining / overall_cap * 100.0)) if overall_cap > 0 else 0.0
    teal_w = min(100.0, (approved_total / overall_cap * 100.0)) if overall_cap > 0 else 0.0
    rust_w = min(max(0.0, 100.0 - teal_w), (pending_total / overall_cap * 100.0)) if overall_cap > 0 else 0.0

    # Last 3 months stacked bar data
    months = get_last_3_months()
    month_abbr = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    monthly_data = []
    for y, m in months:
        m_app = sum(
            x["amount"] for x in visible_expenses
            if (dt := bd.parse_expense_date(x)) and dt.year == y and dt.month == m
            and bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)
        )
        m_pen = sum(
            x["amount"] for x in visible_expenses
            if (dt := bd.parse_expense_date(x)) and dt.year == y and dt.month == m
            and bd.normalize_status(x) == bd.STATUS_PENDING
        )
        monthly_data.append((month_abbr[m - 1], m_app, m_pen))

    monthly_cap_ref = max([overall_cap / 3.0] + [a + p for _, a, p in monthly_data] + [1.0])
    bars_html = []
    for m_lbl, m_app, m_pen in monthly_data:
        tot = m_app + m_pen
        t_h = min(100.0, (m_app / monthly_cap_ref) * 100.0)
        r_h = min(max(0.0, 100.0 - t_h), (m_pen / monthly_cap_ref) * 100.0)
        bars_html.append(
            f'<div class="bar-col">'
            f'<div class="bar-amt">{format_inr_short(tot)}</div>'
            f'<div class="bar-shell">'
            f'<div class="bar-seg-rust" style="height:{r_h:.1f}%;"></div>'
            f'<div class="bar-seg-teal" style="height:{t_h:.1f}%;"></div>'
            f'</div>'
            f'<div class="bar-lbl">{m_lbl}</div>'
            f'</div>'
        )

    # Category cap rows
    sorted_cats = bd.sort_categories(categories)
    cat_rows_html = []
    for cat in sorted_cats[:5]:
        c_app = sum(
            x["amount"] for x in visible_expenses
            if bd.normalize_category(x, categories) == cat
            and bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)
        )
        c_pen = sum(
            x["amount"] for x in visible_expenses
            if bd.normalize_category(x, categories) == cat
            and bd.normalize_status(x) == bd.STATUS_PENDING
        )
        c_tot = c_app + c_pen
        c_cap = float(budgets.get(cat, max(10000.0, c_tot * 1.4))) if is_admin else max(10000.0, c_tot * 1.4)
        fill_pct = min(100.0, (c_tot / c_cap * 100.0)) if c_cap > 0 else 0.0
        fill_cls = "cat-fill-rust" if (c_pen > 0 and c_tot / c_cap > 0.75) else "cat-fill-teal"
        cat_rows_html.append(
            f'<div class="cat-row">'
            f'<div class="cat-top">'
            f'<span class="cat-name">{html.escape(cat)}</span>'
            f'<span class="cat-num">{format_inr(c_tot)} / {format_inr(c_cap)}</span>'
            f'</div>'
            f'<div class="cat-track"><div class="{fill_cls}" style="width:{fill_pct:.1f}%;"></div></div>'
            f'</div>'
        )

    # Burn rate pace
    now = datetime.now(bd.IST)
    day_of_month = max(1, now.day)
    cur_m_spend = sum(
        x["amount"] for x in visible_expenses
        if (dt := bd.parse_expense_date(x)) and dt.year == now.year and dt.month == now.month
        and bd.normalize_status(x) != bd.STATUS_REJECTED
    )
    pace_per_day = cur_m_spend / day_of_month

    col_left, col_right = st.columns([1.65, 1.0])

    with col_left:
        left_card_html = (
            '<div class="l-card">'
            '<div class="l-card-head">'
            '<div>'
            '<div class="l-card-title">Monthly Burn Rate & Category Caps</div>'
            f'<div class="l-card-sub">Approved + pending claims vs. {format_inr(monthly_cap_ref)} monthly reference</div>'
            '</div>'
            '<div style="display:flex;align-items:center;flex-wrap:wrap;justify-content:flex-end;gap:0.3rem;">'
            '<span class="legend-inline"><span><span class="dot dot-teal"></span>Approved</span>'
            '<span><span class="dot dot-rust"></span>Pending</span></span>'
            f'<span class="pace-pill">PACE: {format_inr(pace_per_day)}/DAY</span>'
            '</div></div>'
            '<div class="burn-grid">'
            '<div class="bars-wrap">'
            f'<div class="cap-line"><span>{format_inr_short(monthly_cap_ref)} cap</span></div>'
            f'<div class="bars-row">{"".join(bars_html)}</div>'
            '</div>'
            f'<div>{"".join(cat_rows_html)}</div>'
            '</div></div>'
        )
        st.markdown(left_card_html, unsafe_allow_html=True)

    with col_right:
        if remaining < 0:
            pill_cls = "left-pill over"
            pill_txt = "OVER CAP"
        elif pct_left < 20:
            pill_cls = "left-pill warn"
            pill_txt = f"{pct_left:.1f}% LEFT"
        else:
            pill_cls = "left-pill"
            pill_txt = f"{pct_left:.1f}% LEFT"

        cap_label = "REMAINING COMPANY ALLOWANCE" if is_admin else "REMAINING EST. ALLOWANCE"
        right_card_html = (
            '<div class="l-card" style="padding-bottom:0.95rem;">'
            '<div style="display:flex;justify-content:space-between;align-items:center;">'
            f'<span class="allow-label">{cap_label}</span>'
            f'<span class="{pill_cls}">{pill_txt}</span>'
            '</div>'
            f'<div class="allow-value">{format_inr(remaining)}</div>'
            f'<div class="stacked-track">'
            f'<div class="stacked-teal" style="width:{teal_w:.1f}%;"></div>'
            f'<div class="stacked-rust" style="width:{rust_w:.1f}%;"></div>'
            f'</div>'
            f'<div class="track-scale"><span>₹0.00</span><span>Cap: {format_inr(overall_cap)}</span></div>'
            f'<div class="stat-row"><span class="s-lbl">Approved / Encashed Spend</span>'
            f'<span class="s-val val-teal">{format_inr(approved_total)}</span></div>'
            f'<div class="stat-row"><span class="s-lbl">Pending Admin Review ({len(pending_list)})</span>'
            f'<span class="s-val val-rust">{format_inr(pending_total)}</span></div>'
            f'<div class="stat-row"><span class="s-lbl">Disapproved / Returned ({len(rejected_list)})</span>'
            f'<span class="s-val val-red">{format_inr(rejected_total)}</span></div>'
            '</div>'
        )
        st.markdown(right_card_html, unsafe_allow_html=True)

        if st.button("+ Log Expense", type="primary", width="stretch", key=f"{key_prefix}_cta_log"):
            st.session_state["nav_page"] = "submit"
            st.rerun()
        st.markdown('<div class="policy-foot">Policy BD-01: Demo data only · Attach bills when available</div>', unsafe_allow_html=True)

    # Bottom Ledger Section
    st.markdown('<div style="height:1.1rem;"></div>', unsafe_allow_html=True)
    tbl_h, tbl_s, tbl_f = st.columns([2.2, 1.8, 2.5])
    with tbl_h:
        st.markdown(
            f'<div style="font-size:1.15rem;font-weight:800;color:{TEXT_DARK};padding-top:0.3rem;">'
            f'Recent Expense Logs <span class="count-pill">{len(visible_expenses)} entries</span></div>',
            unsafe_allow_html=True,
        )
    with tbl_s:
        search_q = st.text_input(
            "Filter",
            placeholder="Filter ID, item, category...",
            label_visibility="collapsed",
            key=f"{key_prefix}_search",
        ).strip().lower()
    with tbl_f:
        status_pick = st.radio(
            "Status filter",
            ["All", "Pending", "Approved", "Encashed", "Disapproved"],
            horizontal=True,
            label_visibility="collapsed",
            key=f"{key_prefix}_status",
        )

    filtered = list(visible_expenses)
    if status_pick != "All":
        target_st = bd.STATUS_REJECTED if status_pick == "Disapproved" else status_pick
        filtered = [x for x in filtered if bd.normalize_status(x) == target_st]
    if search_q:
        filtered = [
            x for x in filtered
            if search_q in str(x.get("id", "")).lower()
            or search_q in str(x.get("description", "")).lower()
            or search_q in bd.normalize_category(x, categories).lower()
            or search_q in str(x.get("owner_name", "")).lower()
        ]

    render_ledger_table(filtered, categories, show_user=is_admin)


# --- Submit Expense View ---

def render_submit_view(all_expenses, current_user, categories):
    st.markdown(
        '<div class="eyebrow">NEW ENTRY · IST TIMESTAMP</div>'
        '<h1 class="page-title">Submit Expense Log</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    _, mid, _ = st.columns([0.5, 2.2, 0.5])
    with mid:
        with st.container(border=True):
            with st.form("submit_expense_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                amount = c1.number_input("Amount (₹)", min_value=0.0, value=0.0, step=50.0)
                sorted_cats = bd.sort_categories(categories)
                sel_cat = c2.selectbox("Category", sorted_cats)
                new_cat_raw = st.text_input("Or add a new category (optional)", placeholder="Leave blank to use selected category")
                c3, c4 = st.columns(2)
                pay_method = c3.selectbox("Payment Method", sorted(bd.PAYMENT_METHODS.values(), key=str.lower))
                description = c4.text_input("Description", placeholder="Client dinner, cab ride, SaaS renewal...")
                uploaded_bill = st.file_uploader("Attach bill photo (optional)", type=["jpg", "jpeg", "png", "webp", "heic", "pdf"])
                submitted = st.form_submit_button("Submit Expense Log", type="primary", width="stretch")

            if submitted:
                if amount <= 0:
                    st.error("Amount must be greater than zero.")
                else:
                    chosen_category = sel_cat
                    cat_error = None
                    if new_cat_raw.strip():
                        formatted = bd.format_category_name(new_cat_raw)
                        if not formatted or formatted.isdigit():
                            cat_error = "Custom category name cannot be empty or only numbers."
                        elif len(formatted) > 30:
                            cat_error = "Category name must be 30 characters or fewer."
                        else:
                            existing = next((c for c in categories if c.lower() == formatted.lower()), None)
                            if existing:
                                chosen_category = existing
                            else:
                                categories.append(formatted)
                                bd.save_categories(categories)
                                chosen_category = formatted

                    if cat_error:
                        st.error(cat_error)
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
                                "category": chosen_category,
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
                            st.success(f"Logged `{txn_id}` — {format_inr(amount)} under {chosen_category} (PENDING).")
                            st.session_state["nav_page"] = "overview"
                            st.rerun()


# --- Admin Approvals View ---

def render_approvals_view(all_expenses, current_user, categories):
    st.markdown(
        '<div class="eyebrow">ADMIN REVIEW QUEUE</div>'
        '<h1 class="page-title">Approvals & Encashment</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    pending_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING]
    approved_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_APPROVED]

    tab_p, tab_e, tab_a = st.tabs([
        f"Pending Review ({len(pending_list)})",
        f"Ready for Encashment ({len(approved_list)})",
        f"All Logs ({len(all_expenses)})",
    ])

    with tab_p:
        if not pending_list:
            st.success("Queue is clear — no pending claims awaiting review.")
        else:
            render_ledger_table(pending_list, categories, show_user=True)
            st.markdown('<div style="height:0.7rem;"></div>', unsafe_allow_html=True)
            p_map = {
                f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])} | {bd.normalize_category(x, categories)}": x
                for x in pending_list
            }
            target = p_map[st.selectbox("Select Pending Claim", list(p_map.keys()))]
            with st.container(border=True):
                c_left, c_right = st.columns([1.4, 1])
                with c_left:
                    st.write(f"**{target['id']}** · {target.get('description', 'No description')}")
                    st.caption(f"{target.get('owner_name', 'N/A')} · {target.get('payment_method', 'N/A')} · {target.get('timestamp', 'N/A')}")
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
                    if b3.button("Disapprove", width="stretch", key=f"rj_{target['id']}"):
                        target["status"] = bd.STATUS_REJECTED
                        target["reviewed_by"] = current_user["username"]
                        target["admin_note"] = admin_note.strip()
                        bd.save_expenses(all_expenses)
                        st.warning(f"Disapproved {target['id']}.")
                        st.rerun()
                with c_right:
                    receipt_path = target.get("receipt_path")
                    if receipt_path and os.path.exists(receipt_path):
                        with open(receipt_path, "rb") as f:
                            st.image(f.read(), caption=os.path.basename(receipt_path), width=320)
                    else:
                        st.caption("No receipt attached.")

    with tab_e:
        if not approved_list:
            st.info("No approved claims waiting for encashment.")
        else:
            render_ledger_table(approved_list, categories, show_user=True)
            a_map = {f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])}": x for x in approved_list}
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
        render_ledger_table(all_expenses, categories, show_user=True)


# --- Admin Users Directory ---

def render_users_view(users, all_expenses, categories):
    st.markdown(
        '<div class="eyebrow">TEAM DIRECTORY</div>'
        '<h1 class="page-title">Registered Users</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    sorted_users = sorted(users, key=lambda u: (u.get("role") != bd.ROLE_EMPLOYEE, u["name"].lower()))
    rows = []
    for u in sorted_users:
        utxns = bd.get_user_expenses(all_expenses, u["user_id"])
        rows.append({
            "User ID": u["user_id"],
            "Name": u["name"],
            "Username": u["username"],
            "Email": u["email"],
            "Role": u["role"].title(),
            "Logs": len(utxns),
            "Pending (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) == bd.STATUS_PENDING), 2),
            "Approved/Encashed (₹)": round(
                sum(x["amount"] for x in utxns if bd.normalize_status(x) in (bd.STATUS_APPROVED, bd.STATUS_ENCASHED)), 2
            ),
        })
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={
            "Pending (₹)": st.column_config.NumberColumn("Pending (₹)", format="₹%.2f"),
            "Approved/Encashed (₹)": st.column_config.NumberColumn("Approved/Encashed (₹)", format="₹%.2f"),
        },
    )

    st.subheader("Inspect User Ledger")
    u_map = {f"{u['name']} ({u['email']})": u for u in sorted_users}
    sel_u = u_map[st.selectbox("Select User", list(u_map.keys()))]
    render_ledger_table(bd.get_user_expenses(all_expenses, sel_u["user_id"]), categories, show_user=False)


# --- Admin Caps & Categories ---

def render_caps_and_cats_view(all_expenses, budgets, categories):
    st.markdown(
        '<div class="eyebrow">BUDGET CONFIGURATION</div>'
        '<h1 class="page-title">Caps & Categories</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.subheader("Overall Allowance Cap")
        with st.form("cap_overall"):
            cur = float(budgets.get("overall", 65000.0))
            new_ov = st.number_input("Allowance Cap (₹)", min_value=100.0, value=cur, step=1000.0)
            if st.form_submit_button("Save Overall Cap", type="primary", width="stretch"):
                budgets["overall"] = float(new_ov)
                bd.save_budgets(budgets)
                st.success(f"Saved overall cap: {format_inr(new_ov)}.")
                st.rerun()
    with c2.container(border=True):
        st.subheader("Category Cap")
        with st.form("cap_cat"):
            cat = st.selectbox("Category", bd.sort_categories(categories))
            cur_c = float(budgets.get(cat, 15000.0))
            new_c = st.number_input("Category Cap (₹)", min_value=100.0, value=cur_c, step=500.0)
            if st.form_submit_button("Save Category Cap", type="primary", width="stretch"):
                budgets[cat] = float(new_c)
                bd.save_budgets(budgets)
                st.success(f"Saved {cat} cap: {format_inr(new_c)}.")
                st.rerun()

    with st.container(border=True):
        st.subheader("Add Custom Category")
        with st.form("add_cat_admin", clear_on_submit=True):
            raw_cat = st.text_input("New Category Name", placeholder="e.g. Cloud Hosting, Hardware")
            if st.form_submit_button("Add Category", type="primary"):
                name = bd.format_category_name(raw_cat)
                if not name or name.isdigit() or len(name) > 30:
                    st.error("Enter a valid category name (1-30 letters/words).")
                elif any(c.lower() == name.lower() for c in categories):
                    st.warning(f"'{name}' already exists.")
                else:
                    categories.append(name)
                    bd.save_categories(categories)
                    st.success(f"Added '{name}' (sorted A–Z above Others).")
                    st.rerun()


# --- Employee My Logs & Policy Views ---

def render_employee_logs_view(all_expenses, current_user, categories):
    st.markdown(
        '<div class="eyebrow">PERSONAL LEDGER</div>'
        '<h1 class="page-title">My Expense Logs</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    my_expenses = bd.get_user_expenses(all_expenses, current_user["user_id"])
    render_ledger_table(my_expenses, categories, show_user=False)

    editable = [x for x in my_expenses if bd.normalize_status(x) in (bd.STATUS_PENDING, bd.STATUS_REJECTED)]
    if editable:
        st.markdown('<div style="height:0.9rem;"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.subheader("Edit or Delete Pending / Returned Log")
            e_map = {f"{x['id']} | {format_inr(x['amount'])} | {bd.normalize_category(x, categories)}": x for x in editable}
            target = e_map[st.selectbox("Select Log", list(e_map.keys()))]
            if st.button("Delete Selected Log", key=f"del_{target['id']}"):
                remove_file_safely(target.get("receipt_path"))
                all_expenses.remove(target)
                bd.save_expenses(all_expenses)
                st.success(f"Deleted {target['id']}.")
                st.rerun()


def render_policy_profile_view(current_user):
    st.markdown(
        '<div class="eyebrow">WORKSPACE RULES & ACCOUNT</div>'
        '<h1 class="page-title">Policy Rules & Profile</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.subheader("Account Details")
        st.write(f"**Name:** {current_user['name']}")
        st.write(f"**User ID:** `{current_user['user_id']}`")
        st.write(f"**Username:** `{current_user['username']}`")
        st.write(f"**Email:** {current_user['email']}")
        st.write(f"**Role:** {current_user['role'].title()}")
    with c2.container(border=True):
        st.subheader("Expense Policies")
        st.markdown(
            "- **BD-01:** Attach a clear bill photo whenever available.\n"
            "- **BD-02:** Returned or disapproved logs can be updated and resubmitted.\n"
            "- **BD-03:** Categories sort A–Z with `Others` pinned last.\n"
            "- **Demo Note:** Use dummy details only — nothing is verified."
        )


# --- Clean Unified Login / Sign Up Screen ---

def render_auth_screen(users, settings):
    company_name = bd.get_company_name(settings, users)
    _, center, _ = st.columns([0.85, 2.2, 0.85])
    with center:
        st.markdown(
            f'<div style="text-align:center;margin:1.2rem 0 0.85rem 0;">'
            f'<div class="ledger-brand" style="justify-content:center;">'
            f'<span class="ledger-logo-box">📒</span>'
            f'<span class="ledger-brand-name" style="font-size:1.55rem;">{bd.APP_NAME}</span>'
            f'<span class="version-pill">v{bd.APP_VERSION}</span>'
            f'</div>'
            f'<div class="eyebrow" style="margin-top:0.35rem;">{company_name} · EXPENSE & BUDGET LEDGER</div>'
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
                    cleaned_email = email.strip().lower()
                    matched = next(
                        (
                            u for u in users
                            if u.get("email", "").lower() == cleaned_email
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
                st.caption("Create a dummy user account to submit expenses and track statuses.")
                with st.form("signup_form"):
                    full_name = st.text_input("Full Name", placeholder="e.g. Aarav Patel")
                    col_r1, col_r2 = st.columns(2)
                    email_raw = col_r1.text_input("Email ID", placeholder="aarav@example.demo")
                    username_raw = col_r2.text_input("Username", placeholder="3-20 chars, no spaces or '@'")
                    st.caption("Password rules: 8+ chars, uppercase, lowercase, number, special char (e.g. @), no spaces.")
                    col_p1, col_p2 = st.columns(2)
                    password = col_p1.text_input("Create Password", type="password")
                    confirm_pwd = col_p2.text_input("Confirm Password", type="password")
                    signup_clicked = st.form_submit_button("Sign Up", type="primary", width="stretch")

                if signup_clicked:
                    errors = []
                    if not full_name.strip():
                        errors.append("Full name cannot be empty.")
                    ok_email, email_res = bd.validate_email(email_raw)
                    if not ok_email:
                        errors.append(email_res)
                    elif bd.email_exists(users, email_res):
                        errors.append("An account with this email ID already exists.")
                    ok_user, user_res = bd.validate_username(username_raw)
                    if not ok_user:
                        errors.append(user_res)
                    elif bd.username_exists(users, user_res):
                        errors.append("That username is already taken.")
                    pwd_issues = bd.validate_password(password)
                    if pwd_issues:
                        errors.append("Password needs: " + ", ".join(pwd_issues) + ".")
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
    inject_ledger_css()
    expenses, budgets, categories, users, settings, _ = load_state()

    active_user_id = st.session_state.get("user_id")
    current_user = next((u for u in users if u.get("user_id") == active_user_id), None)

    if current_user is None:
        st.session_state.pop("user_id", None)
        render_auth_screen(users, settings)
        return

    is_admin = current_user.get("role") == bd.ROLE_ADMIN
    visible_expenses = expenses if is_admin else bd.get_user_expenses(expenses, current_user["user_id"])
    pending_count = sum(1 for x in visible_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)

    page = render_top_nav(current_user, is_admin, pending_count)

    if page == "overview":
        render_overview_bento(visible_expenses, budgets, categories, is_admin, key_prefix="adm" if is_admin else "emp")
    elif page == "submit":
        render_submit_view(expenses, current_user, categories)
    elif is_admin and page == "approvals":
        render_approvals_view(expenses, current_user, categories)
    elif is_admin and page == "users":
        render_users_view(users, expenses, categories)
    elif is_admin and page == "budgets":
        render_caps_and_cats_view(expenses, budgets, categories)
    elif not is_admin and page == "logs":
        render_employee_logs_view(expenses, current_user, categories)
    elif not is_admin and page == "policy":
        render_policy_profile_view(current_user)


if __name__ == "__main__":
    main()
