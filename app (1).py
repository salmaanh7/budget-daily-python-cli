"""Enhanced Streamlit web frontend for Budget Daily (imports core logic from budget_daily.py)."""

import csv
import io
import os
from datetime import datetime, timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

try:
    import plotly.express as px
    HAS_PLOTLY = True
except ImportError:
    px = None
    HAS_PLOTLY = False

import budget_daily as bd

st.set_page_config(
    page_title=bd.APP_NAME,
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Demo Admin Configuration (can be overridden via Streamlit Secrets) ---

DEMO_COMPANY_NAME = "Demo Corp"
DEMO_ADMIN_NAME = "Priya Nair"
DEMO_ADMIN_USERNAME = "demo_admin"
DEMO_ADMIN_EMAIL = "admin@budgetdaily.demo"
DEMO_ADMIN_PASSWORD = "Admin@1234"
DEMO_EMPLOYEE_PASSWORD = "User@1234"

# --- Design Tokens & Styling ---

STATUS_BADGES = {
    bd.STATUS_PENDING: "🟡 Pending",
    bd.STATUS_APPROVED: "🟢 Approved",
    bd.STATUS_ENCASHED: "🔵 Encashed",
    bd.STATUS_REJECTED: "🔴 Rejected",
}

UI_PALETTE = [
    "#0F766E", "#0EA5E9", "#F59E0B", "#EF4444", "#8B5CF6",
    "#10B981", "#EC4899", "#6366F1", "#14B8A6",
]
OTHERS_COLOR = "#94A3B8"

BREAKDOWN_COL_CONFIG = {
    "Amount (₹)": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
    "Share (%)": st.column_config.ProgressColumn(
        "Share (%)", min_value=0, max_value=100, format="%.1f%%"
    ),
}

EXPENSE_COL_CONFIG = {
    "Amount (₹)": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
    "Txn ID": st.column_config.TextColumn("Txn ID", width="medium"),
    "Status": st.column_config.TextColumn("Status", width="small"),
}

USER_COL_CONFIG = {
    "Pending (₹)": st.column_config.NumberColumn("Pending (₹)", format="₹%.2f"),
    "Approved (₹)": st.column_config.NumberColumn("Approved (₹)", format="₹%.2f"),
    "Encashed (₹)": st.column_config.NumberColumn("Encashed (₹)", format="₹%.2f"),
}


def inject_custom_css():
    st.markdown("""
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }
        .hero-banner {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%);
            padding: 1.45rem 1.75rem;
            border-radius: 14px;
            margin-bottom: 1.0rem;
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.14);
        }
        .hero-banner.compact {
            padding: 1.15rem 1.5rem;
            margin-bottom: 1rem;
        }
        .hero-banner h1 {
            margin: 0 !important;
            padding: 0 !important;
            font-size: 1.75rem !important;
            font-weight: 700 !important;
            color: #FFFFFF !important;
            line-height: 1.2 !important;
        }
        .hero-banner.compact h1 {
            font-size: 1.45rem !important;
        }
        .hero-banner p {
            margin: 0.35rem 0 0 !important;
            font-size: 0.94rem !important;
            color: rgba(255, 255, 255, 0.88) !important;
            line-height: 1.4 !important;
        }
        .hero-pill {
            display: inline-block;
            background: rgba(255, 255, 255, 0.16);
            color: #FFFFFF !important;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 0.2rem 0.55rem;
            border-radius: 999px;
            margin-bottom: 0.45rem;
        }
        .sidebar-brand {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%);
            padding: 0.95rem 1rem;
            border-radius: 12px;
            margin-bottom: 0.85rem;
        }
        .sidebar-brand .brand-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #FFFFFF !important;
            margin: 0;
        }
        .sidebar-brand .brand-meta {
            font-size: 0.78rem;
            color: rgba(255, 255, 255, 0.82) !important;
            margin: 0.22rem 0 0;
            word-break: break-word;
        }
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
            border-radius: 8px;
            font-weight: 600;
        }
    </style>
    """, unsafe_allow_html=True)


def render_hero_banner(title, subtitle, badge=None, compact=False):
    cls = "hero-banner compact" if compact else "hero-banner"
    badge_html = f'<div class="hero-pill">{badge}</div>' if badge else ""
    st.markdown(
        f'<div class="{cls}">{badge_html}<h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def render_sidebar_brand(role_label, primary_text, secondary_text):
    st.sidebar.markdown(
        f'<div class="sidebar-brand">'
        f'<div class="brand-title">💼 {bd.APP_NAME}</div>'
        f'<div class="brand-meta">{role_label} · {primary_text}<br>{secondary_text}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_metric_card(col, label, value, help_text=None):
    with col.container(border=True):
        st.metric(label, value, help=help_text)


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
        (emp_by_user["rohan"], now - timedelta(days=6), 1450.0, "Food", "UPI", "Client team lunch", bd.STATUS_ENCASHED, "UTR-994201"),
        (emp_by_user["rohan"], now - timedelta(days=3), 3200.0, "Travel", "Card", "Airport cab & metro pass", bd.STATUS_APPROVED, "Approved for payout"),
        (emp_by_user["rohan"], now - timedelta(days=1), 890.0, "Food", "Cash", "Late evening snacks", bd.STATUS_PENDING, ""),
        (emp_by_user["ananya"], now - timedelta(days=5), 6500.0, "Software", "Card", "Analytics tool license", bd.STATUS_APPROVED, "Verified invoice"),
        (emp_by_user["ananya"], now - timedelta(days=2), 2100.0, "Travel", "UPI", "Intercity train ticket", bd.STATUS_ENCASHED, "UTR-994388"),
        (emp_by_user["ananya"], now, 750.0, bd.LAST_CATEGORY, "Cash", "Office stationery", bd.STATUS_REJECTED, "Please attach clearer bill"),
        (emp_by_user["kabir"], now - timedelta(days=7), 4800.0, "Travel", "Card", "Client site visit cab", bd.STATUS_ENCASHED, "UTR-994155"),
        (emp_by_user["kabir"], now - timedelta(days=2), 1120.0, "Food", "UPI", "Working dinner", bd.STATUS_PENDING, ""),
        (emp_by_user["meera"], now - timedelta(days=4), 2950.0, "Software", "Card", "Design app subscription", bd.STATUS_ENCASHED, "UTR-994302"),
        (emp_by_user["meera"], now - timedelta(days=1), 1350.0, bd.LAST_CATEGORY, "UPI", "Event printing material", bd.STATUS_PENDING, ""),
        (emp_by_user["vikram"], now - timedelta(days=5), 5400.0, "Travel", "Card", "Regional hotel stay", bd.STATUS_APPROVED, "Within travel cap"),
        (emp_by_user["vikram"], now - timedelta(days=2), 980.0, "Food", "Cash", "Team coffee meetup", bd.STATUS_ENCASHED, "UTR-994410"),
        (emp_by_user["sneha"], now - timedelta(days=3), 1600.0, "Food", "UPI", "Workshop refreshments", bd.STATUS_APPROVED, "Approved"),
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


def expenses_to_dataframe(expense_list, categories, show_user=False):
    rows = []
    for item in expense_list:
        receipt_path = item.get("receipt_path")
        if not receipt_path:
            bill_status = "No"
        elif os.path.exists(receipt_path):
            bill_status = "Yes"
        else:
            bill_status = "Missing"

        raw_status = bd.normalize_status(item)
        row = {
            "Txn ID": str(item.get("id", "N/A")),
            "Date & Time": str(item.get("timestamp", "No date")),
        }
        if show_user:
            row["Employee"] = str(item.get("owner_name", "N/A"))
            row["Username"] = str(item.get("owner_username", "N/A"))
        row.update({
            "Category": bd.normalize_category(item, categories),
            "Payment": str(item.get("payment_method", "N/A")),
            "Status": STATUS_BADGES.get(raw_status, raw_status),
            "Bill": bill_status,
            "Description": str(item.get("description", "No description")),
            "Amount (₹)": round(float(item["amount"]), 2),
            "Admin Note": str(item.get("admin_note", "") or ""),
        })
        rows.append(row)

    df = pd.DataFrame(rows)
    if not df.empty and df["Admin Note"].eq("").all():
        df = df.drop(columns=["Admin Note"])
    return df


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


def build_category_colors(labels):
    return [
        OTHERS_COLOR if lbl == bd.LAST_CATEGORY else UI_PALETTE[i % len(UI_PALETTE)]
        for i, lbl in enumerate(labels)
    ]


def build_matplotlib_figure_and_bytes(
    expense_list, period_label, categories, title_prefix="Spending Breakdown", transparent=False
):
    category_totals, _, _, grand_total = bd.get_breakdowns(expense_list, categories)
    if grand_total <= 0:
        return None, None

    labels = list(category_totals.keys())
    values = list(category_totals.values())
    colors = build_category_colors(labels)

    fig_width = min(15, max(10.5, 6.5 + len(labels) * 0.6))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(fig_width, 4.5))
    fig.suptitle(f"{title_prefix} - {period_label}", fontsize=13, fontweight="bold", color="#334155")

    if transparent:
        fig.patch.set_alpha(0.0)
        ax1.set_facecolor("none")
        ax2.set_facecolor("none")
    else:
        fig.patch.set_facecolor("#FFFFFF")

    bars = ax1.bar(labels, values, color=colors)
    ax1.set_title("Total by Category", color="#334155")
    ax1.set_ylabel("Amount (Rs.)", color="#475569")
    ax1.tick_params(colors="#475569")
    ax1.grid(axis="y", linestyle="--", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    if len(labels) > 4:
        ax1.tick_params(axis="x", rotation=25)
        for tick in ax1.get_xticklabels():
            tick.set_ha("right")
    for bar, val in zip(bars, values):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val,
            f"Rs. {val:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#334155",
        )
    ax1.set_ylim(0, max(values) * 1.24)

    pie_labels = [lbl for lbl, val in zip(labels, values) if val > 0]
    pie_values = [val for val in values if val > 0]
    pie_colors = [col for col, val in zip(colors, values) if val > 0]
    wedges, texts, autotexts = ax2.pie(
        pie_values,
        labels=pie_labels,
        colors=pie_colors,
        autopct="%1.1f%%",
        startangle=140,
        wedgeprops={"width": 0.48, "edgecolor": "#FFFFFF" if not transparent else "none"},
    )
    for t in texts:
        t.set_color("#334155")
    for t in autotexts:
        t.set_color("#FFFFFF")
        t.set_fontsize(8.5)
        t.set_fontweight("bold")
    ax2.set_title("Share of Spending", color="#334155")

    fig.tight_layout(rect=[0, 0, 1, 0.93])
    img_buf = io.BytesIO()
    fig.savefig(img_buf, format="png", dpi=150, bbox_inches="tight", facecolor="#FFFFFF")
    img_buf.seek(0)
    return fig, img_buf.getvalue()


def build_plotly_charts(expense_list, period_label, categories):
    category_totals, _, _, grand_total = bd.get_breakdowns(expense_list, categories)
    if grand_total <= 0 or not HAS_PLOTLY:
        return None, None

    cat_df = breakdown_dataframe(category_totals, grand_total, "Category")
    color_map = {
        lbl: (OTHERS_COLOR if lbl == bd.LAST_CATEGORY else UI_PALETTE[i % len(UI_PALETTE)])
        for i, lbl in enumerate(cat_df["Category"].tolist())
    }

    fig_bar = px.bar(
        cat_df,
        x="Category",
        y="Amount (₹)",
        color="Category",
        color_discrete_map=color_map,
        text="Amount (₹)",
        title=f"Total by Category ({period_label})",
    )
    fig_bar.update_traces(
        texttemplate="₹%{y:,.0f}",
        textposition="outside",
        hovertemplate="<b>%{x}</b><br>Total: ₹%{y:,.2f}<extra></extra>",
        cliponaxis=False,
    )
    fig_bar.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=48, l=12, r=12, b=16),
        yaxis_title="Amount (₹)",
        xaxis_title=None,
        height=340,
    )
    fig_bar.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.28)")

    pie_df = cat_df[cat_df["Amount (₹)"] > 0]
    fig_pie = px.pie(
        pie_df,
        names="Category",
        values="Amount (₹)",
        color="Category",
        color_discrete_map=color_map,
        hole=0.52,
        title=f"Share of Spending ({period_label})",
    )
    fig_pie.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate="<b>%{label}</b><br>Amount: ₹%{value:,.2f}<br>Share: %{percent}<extra></extra>",
    )
    fig_pie.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=48, l=12, r=12, b=16),
        legend=dict(orientation="h", yanchor="bottom", y=-0.16, xanchor="center", x=0.5),
        height=340,
    )
    return fig_bar, fig_pie


def render_spending_charts(expense_list, period_label, categories, title_prefix="Spending Breakdown", key_prefix="chart"):
    if HAS_PLOTLY:
        fig_bar, fig_pie = build_plotly_charts(expense_list, period_label, categories)
        if fig_bar is not None and fig_pie is not None:
            c1, c2 = st.columns(2)
            with c1.container(border=True):
                st.plotly_chart(fig_bar, width="stretch", key=f"{key_prefix}_bar")
            with c2.container(border=True):
                st.plotly_chart(fig_pie, width="stretch", key=f"{key_prefix}_pie")
        mpl_fig, png_bytes = build_matplotlib_figure_and_bytes(
            expense_list, period_label, categories, title_prefix=title_prefix, transparent=False
        )
        if mpl_fig is not None:
            plt.close(mpl_fig)
        return png_bytes

    mpl_fig, png_bytes = build_matplotlib_figure_and_bytes(
        expense_list, period_label, categories, title_prefix=title_prefix, transparent=True
    )
    if mpl_fig is not None:
        with st.container(border=True):
            st.pyplot(mpl_fig, width="stretch")
        plt.close(mpl_fig)
        st.caption("Tip: add `plotly` to `requirements.txt` to enable interactive hover charts.")
    return png_bytes


def breakdown_dataframe(totals_dict, grand_total, label_col="Item"):
    rows = []
    for name, val in totals_dict.items():
        if name == "N/A" and val == 0:
            continue
        pct = (val / grand_total * 100) if grand_total > 0 else 0.0
        rows.append({
            label_col: name,
            "Amount (₹)": round(float(val), 2),
            "Share (%)": round(pct, 1),
        })
    return pd.DataFrame(rows)


def render_receipt_preview(item, key_prefix="rcpt"):
    receipt_path = item.get("receipt_path")
    if not receipt_path:
        st.caption("No bill photo attached.")
        return
    if not os.path.exists(receipt_path):
        st.warning(f"Bill file is missing at '{receipt_path}'. (Cloud storage resets when the app restarts.)")
        return

    _, ext = os.path.splitext(receipt_path)
    ext = ext.lower()
    with open(receipt_path, "rb") as file:
        file_bytes = file.read()

    if ext in bd.INLINE_IMAGE_EXTS:
        st.image(file_bytes, caption=f"{item['id']} ({os.path.basename(receipt_path)})", width=460)
    st.download_button(
        label=f"Download {os.path.basename(receipt_path)}",
        data=file_bytes,
        file_name=os.path.basename(receipt_path),
        key=f"{key_prefix}_dl_receipt_{item['id']}_{os.path.basename(receipt_path)}",
        width="content",
        icon=":material/download:",
    )


def render_budget_status(all_expenses, budgets, categories, year, month, label):
    if not budgets:
        st.info("No company budgets configured yet.")
        return

    metrics = bd.get_month_budget_metrics(all_expenses, year, month, categories)
    st.subheader(f"Company Budget vs Actual — {label}")

    def show_row(name, committed, limit, pending):
        pct = (committed / limit) * 100 if limit > 0 else 0.0
        remaining = limit - committed
        with st.container(border=True):
            top_l, top_r = st.columns([3, 1.4])
            top_l.markdown(f"**{name}**")
            top_r.markdown(
                f"<div style='text-align:right;font-weight:600;'>{format_inr(committed)} / {format_inr(limit)} ({pct:.1f}%)</div>",
                unsafe_allow_html=True,
            )
            st.progress(min(max(pct / 100.0, 0.0), 1.0))
            if pct >= 100:
                st.error(f"OVER budget by {format_inr(abs(remaining))} · Pending claims: {format_inr(pending)}")
            elif pct >= 80:
                st.warning(f"Warning: {format_inr(remaining)} remaining · Pending claims: {format_inr(pending)}")
            else:
                st.caption(f"{format_inr(remaining)} remaining · Pending claims: {format_inr(pending)}")

    if "overall" in budgets and budgets["overall"] > 0:
        show_row("Overall Company Budget", metrics["committed"], budgets["overall"], metrics["pending"])

    for cat in bd.sort_categories(categories):
        if cat in budgets and budgets[cat] > 0:
            show_row(
                cat,
                metrics["by_cat_committed"].get(cat, 0.0),
                budgets[cat],
                metrics["by_cat_pending"].get(cat, 0.0),
            )

    c1, c2, c3, c4 = st.columns(4)
    render_metric_card(c1, "Encashed", format_inr(metrics["encashed"]))
    render_metric_card(c2, "Pending", format_inr(metrics["pending"]))
    render_metric_card(c3, "Rejected", format_inr(metrics["rejected"]))
    render_metric_card(c4, "Total Claimed", format_inr(metrics["total_claimed"]))


def select_period_widget(expense_list, key_prefix):
    now = datetime.now(bd.IST)
    period_choice = st.selectbox(
        "Report Period",
        ["Current Month", "Today", "Specific Month & Year", "Custom Date Range", "All Time"],
        key=f"{key_prefix}_period",
    )

    if period_choice == "Today":
        today = now.date()
        filtered = [
            item for item in expense_list
            if (dt := bd.parse_expense_date(item)) is not None and dt.date() == today
        ]
        return filtered, f"Today - {today.strftime('%d-%b-%Y')}", None

    if period_choice == "Current Month":
        filtered = [
            item for item in expense_list
            if (dt := bd.parse_expense_date(item)) is not None
            and dt.year == now.year and dt.month == now.month
        ]
        return filtered, now.strftime("%B %Y"), (now.year, now.month)

    if period_choice == "Specific Month & Year":
        col_m, col_y = st.columns(2)
        month_names = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ]
        sel_month = col_m.selectbox(
            "Month",
            list(range(1, 13)),
            index=now.month - 1,
            format_func=lambda m: month_names[m - 1],
            key=f"{key_prefix}_m",
        )
        sel_year = col_y.number_input(
            "Year",
            min_value=2020,
            max_value=2035,
            value=now.year,
            step=1,
            key=f"{key_prefix}_y",
        )
        filtered = [
            item for item in expense_list
            if (dt := bd.parse_expense_date(item)) is not None
            and dt.year == int(sel_year) and dt.month == int(sel_month)
        ]
        label = f"{month_names[sel_month - 1]} {int(sel_year)}"
        return filtered, label, (int(sel_year), int(sel_month))

    if period_choice == "Custom Date Range":
        col_s, col_e = st.columns(2)
        start_date = col_s.date_input("Start Date", value=now.date() - timedelta(days=30), key=f"{key_prefix}_start")
        end_date = col_e.date_input("End Date", value=now.date(), key=f"{key_prefix}_end")
        if start_date > end_date:
            st.error("Start date cannot be after end date.")
            return [], "Invalid Range", None
        filtered = [
            item for item in expense_list
            if (dt := bd.parse_expense_date(item)) is not None
            and start_date <= dt.date() <= end_date
        ]
        label = f"{start_date.strftime('%d-%b-%Y')} to {end_date.strftime('%d-%b-%Y')}"
        return filtered, label, None

    return list(expense_list), "All Time", None


# --- Unified Login / Sign Up Entry Screen ---

def render_auth_screen(users, settings):
    company_name = bd.get_company_name(settings, users)
    _, center, _ = st.columns([0.8, 2.4, 0.8])
    with center:
        with st.container(border=True):
            render_hero_banner(
                f"💼 {bd.APP_NAME}",
                "Track team expenses, bills, approvals, encashment payouts, and budgets in one workspace.",
                badge=f"v{bd.APP_VERSION} · {company_name}",
            )

            st.warning(
                "**Educational Demo Notice:** This app is built for educational purposes. "
                "Kindly do not enter your personal details, as your employee ID and backend are connected, "
                "and anyone can access the admin view to understand how this app works. "
                "Please use dummy information only—nothing is verified with your phone number or email ID."
            )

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
                        st.rerun()

            with tab_signup:
                st.caption("Create a dummy user account to submit expenses and track approval statuses.")
                with st.form("signup_form"):
                    full_name = st.text_input("Full Name", placeholder="e.g. Aarav Patel")
                    col_r1, col_r2 = st.columns(2)
                    email_raw = col_r1.text_input("Email ID", placeholder="aarav@example.demo")
                    username_raw = col_r2.text_input("Username", placeholder="3-20 chars, no spaces or '@'")
                    st.caption("Password rules: 8+ chars, uppercase, lowercase, number, special character (e.g. @), no spaces.")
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
                        st.success(f"Account created! Welcome, {new_user['name']}.")
                        st.rerun()

            with st.expander("Try Dummy Admin / Demo Logins"):
                st.markdown(
                    "Use the **Login** tab above with any of these preloaded dummy accounts:\n\n"
                    f"- **Dummy Admin (all 6 profiles & approvals):** `{DEMO_ADMIN_EMAIL}` · `{DEMO_ADMIN_PASSWORD}`\n"
                    f"- **Employee (Rohan Verma):** `rohan@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`\n"
                    f"- **Employee (Ananya Sharma):** `ananya@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`\n"
                    f"- **Other dummy profiles:** `kabir@`, `meera@`, `vikram@`, `sneha@budgetdaily.demo` · `{DEMO_EMPLOYEE_PASSWORD}`"
                )

            with st.expander("About This App"):
                render_about_content()


# --- Shared Pages ---

def render_about_content():
    st.subheader(f"About {bd.APP_NAME} v{bd.APP_VERSION}")
    st.write(
        "A role-based expense tracker built in Python and deployed with Streamlit. "
        "Users can sign up with dummy details, submit expenses in INR with bill photo attachments, "
        "and track Pending, Approved, Encashed, and Rejected statuses. "
        "The single Admin account oversees company budgets, registered users, approvals, encashment payouts, "
        "reports, CSV exports, and spending charts."
    )
    st.markdown(
        "- **Authentication:** Single-tab Login with automatic role routing; salted `PBKDF2-SHA256` hashing (100,000 iterations)\n"
        "- **Categories:** Dynamic custom categories sorted A–Z with `Others` pinned last\n"
        "- **Timezone & Currency:** IST (`UTC+05:30`) timestamps and INR (`₹`)\n"
        "- **Data storage note:** Files are stored locally on the host container, so free cloud instances typically reset saved runtime data after sleeping or restarting."
    )


def render_profile_page(current_user, users):
    render_hero_banner("Profile & About", "Manage your account details, password, and workspace overview.", compact=True)
    tab_prof, tab_pwd, tab_about = st.tabs(["My Profile", "Change Password", "About App"])

    with tab_prof:
        with st.container(border=True):
            c1, c2 = st.columns(2)
            c1.write(f"**User ID:** `{current_user['user_id']}`")
            c1.write(f"**Full Name:** {current_user['name']}")
            c1.write(f"**Username:** `{current_user['username']}`")
            c2.write(f"**Email ID:** {current_user['email']}")
            c2.write(f"**Company:** {current_user.get('company', 'N/A')}")
            c2.write(f"**Role:** {current_user['role'].title()}")
            st.caption(f"Registered On: {current_user.get('registered_on', 'N/A')}")

        with st.container(border=True):
            st.subheader("Update Profile")
            with st.form("update_profile_form"):
                new_name = st.text_input("Full Name", value=current_user["name"])
                new_email = st.text_input("Email ID", value=current_user["email"])
                save_clicked = st.form_submit_button("Update Profile", type="primary")
            if save_clicked:
                ok_email, email_res = bd.validate_email(new_email)
                if not new_name.strip():
                    st.error("Name cannot be empty.")
                elif not ok_email:
                    st.error(email_res)
                elif bd.email_exists(users, email_res, exclude_user_id=current_user["user_id"]):
                    st.error("That email ID is already in use by another account.")
                else:
                    current_user["name"] = new_name.strip()
                    current_user["email"] = email_res
                    bd.save_users(users)
                    st.success("Profile updated.")
                    st.rerun()

    with tab_pwd:
        with st.container(border=True):
            with st.form("change_password_form"):
                cur_pwd = st.text_input("Current Password", type="password")
                new_pwd = st.text_input("New Password", type="password")
                confirm_pwd = st.text_input("Confirm New Password", type="password")
                change_clicked = st.form_submit_button("Change Password", type="primary")
            if change_clicked:
                if not bd.verify_password(cur_pwd, current_user.get("password_hash", "")):
                    st.error("Current password is incorrect.")
                else:
                    issues = bd.validate_password(new_pwd)
                    if issues:
                        st.error("Password needs: " + ", ".join(issues) + ".")
                    elif new_pwd != confirm_pwd:
                        st.error("Passwords do not match.")
                    else:
                        current_user["password_hash"] = bd.hash_password(new_pwd)
                        bd.save_users(users)
                        st.success("Password changed successfully.")

    with tab_about:
        with st.container(border=True):
            render_about_content()


def render_manage_categories(visible_expenses, all_expenses, budgets, categories, is_admin=False):
    default_lower = {c.lower() for c in bd.DEFAULT_CATEGORIES}
    display_cats = bd.sort_categories(
        list(categories) + [bd.normalize_category(item, categories) for item in visible_expenses]
    )
    counts = {cat: 0 for cat in display_cats}
    totals = {cat: 0.0 for cat in display_cats}
    for item in visible_expenses:
        cat = bd.normalize_category(item, categories)
        counts[cat] = counts.get(cat, 0) + 1
        totals[cat] = totals.get(cat, 0.0) + item["amount"]

    rows = []
    for cat in display_cats:
        row = {
            "Category": cat,
            "Type": "Default" if cat.lower() in default_lower else "Custom",
            "Txns": counts.get(cat, 0),
            "Total (₹)": round(totals.get(cat, 0.0), 2),
        }
        if is_admin:
            b_val = budgets.get(cat)
            row["Monthly Budget"] = format_inr(b_val) if b_val else "Not set"
        rows.append(row)

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={"Total (₹)": st.column_config.NumberColumn("Total (₹)", format="₹%.2f")},
    )

    col_add, col_del = st.columns(2)
    with col_add.container(border=True):
        st.subheader("Add Category")
        with st.form("add_category_form", clear_on_submit=True):
            raw_cat = st.text_input("New Category Name", placeholder="e.g. Software, Subscriptions")
            add_btn = st.form_submit_button("Add Category", type="primary", width="stretch")
        if add_btn:
            name = bd.format_category_name(raw_cat)
            if not name:
                st.error("Category name cannot be empty.")
            elif name.isdigit():
                st.error("Category name cannot be only numbers.")
            elif len(name) > 30:
                st.error("Category name must be 30 characters or fewer.")
            elif any(c.lower() == name.lower() for c in categories):
                st.warning(f"Category '{name}' already exists.")
            else:
                categories.append(name)
                bd.save_categories(categories)
                st.success(f"Added category '{name}'.")
                st.rerun()

    if is_admin:
        with col_del.container(border=True):
            st.subheader("Remove Custom Category")
            custom_cats = [c for c in bd.sort_categories(categories) if c.lower() not in default_lower]
            if not custom_cats:
                st.caption("No custom categories available to delete. Default categories remain protected.")
            else:
                with st.form("delete_category_form"):
                    target_cat = st.selectbox("Delete Custom Category", custom_cats)
                    affected_count = sum(
                        1 for item in all_expenses
                        if bd.normalize_category(item, categories).lower() == target_cat.lower()
                    )
                    if affected_count > 0:
                        st.caption(f"{affected_count} expense(s) will be reassigned to '{bd.LAST_CATEGORY}'.")
                    del_btn = st.form_submit_button("Delete Selected Category", width="stretch")
                if del_btn:
                    changed = False
                    for item in all_expenses:
                        if bd.normalize_category(item, categories).lower() == target_cat.lower():
                            item["category"] = bd.LAST_CATEGORY
                            changed = True
                    if changed:
                        bd.save_expenses(all_expenses)
                    remaining = [c for c in categories if c.lower() != target_cat.lower()]
                    bd.save_categories(remaining)
                    categories[:] = remaining
                    for k in [k for k in list(budgets.keys()) if k.lower() == target_cat.lower()]:
                        budgets.pop(k, None)
                    bd.save_budgets(budgets)
                    st.success(f"Deleted custom category '{target_cat}'.")
                    st.rerun()


def render_reports_section(visible_expenses, all_expenses, budgets, categories, is_admin=False, key_prefix="rep"):
    if not visible_expenses:
        st.info("No expenses recorded yet.")
        return

    filtered, period_label, month_info = select_period_widget(visible_expenses, key_prefix)

    with st.expander("Additional Filters", expanded=False):
        col1, col2, col3 = st.columns(3)
        cat_opts = ["All"] + bd.sort_categories(categories)
        sel_cat = col1.selectbox("Category", cat_opts, key=f"{key_prefix}_cat")
        pay_opts = ["All"] + sorted(bd.PAYMENT_METHODS.values(), key=str.lower)
        sel_pay = col2.selectbox("Payment Method", pay_opts, key=f"{key_prefix}_pay")
        sel_status = col3.selectbox("Status", ["All"] + bd.ALL_STATUSES, key=f"{key_prefix}_stat")

        col4, col5 = st.columns(2)
        keyword = col4.text_input("Search Description Keyword", key=f"{key_prefix}_kw").strip().lower()
        txn_q = col5.text_input("Search Transaction ID", key=f"{key_prefix}_txn").strip().upper()
        emp_q = ""
        if is_admin:
            emp_q = st.text_input("Filter by Employee Username or User ID", key=f"{key_prefix}_emp").strip().lower()

    if sel_cat != "All":
        filtered = [x for x in filtered if bd.normalize_category(x, categories) == sel_cat]
    if sel_pay != "All":
        filtered = [x for x in filtered if x.get("payment_method", "N/A") == sel_pay]
    if sel_status != "All":
        filtered = [x for x in filtered if bd.normalize_status(x) == sel_status]
    if keyword:
        filtered = [x for x in filtered if keyword in str(x.get("description", "")).lower()]
    if txn_q:
        filtered = [x for x in filtered if txn_q in str(x.get("id", "")).upper()]
    if is_admin and emp_q:
        filtered = [
            x for x in filtered
            if emp_q in str(x.get("owner_username", "")).lower()
            or emp_q in str(x.get("user_id", "")).lower()
        ]

    if not filtered:
        st.info(f"No matching expenses found for: {period_label}.")
        if is_admin and month_info and budgets:
            render_budget_status(all_expenses, budgets, categories, month_info[0], month_info[1], period_label)
        return

    category_totals, payment_totals, status_totals, grand_total = bd.get_breakdowns(filtered, categories)
    avg_spend = grand_total / len(filtered)
    highest = max(filtered, key=lambda x: x["amount"])
    bills_attached = sum(1 for x in filtered if x.get("receipt_path"))

    k1, k2, k3, k4 = st.columns(4)
    render_metric_card(k1, "Transactions", len(filtered))
    render_metric_card(k2, "Total Claimed", format_inr(grand_total))
    render_metric_card(k3, "Average", format_inr(avg_spend))
    render_metric_card(k4, "Bills Attached", f"{bills_attached} / {len(filtered)}")
    st.caption(f"Highest entry: **{format_inr(highest['amount'])}** (`{highest['id']}` — {highest.get('description', 'No description')})")

    title_prefix = "Company Spending" if is_admin else "My Spending"
    png_bytes = render_spending_charts(
        filtered, period_label, categories, title_prefix=title_prefix, key_prefix=key_prefix
    )

    slug = bd.sanitize_filename(period_label)
    prefix = "company" if is_admin else "my"
    dl_col1, dl_col2 = st.columns(2)
    dl_col1.download_button(
        "Download CSV Report",
        data=build_csv_bytes(filtered, categories, is_admin=is_admin),
        file_name=f"{prefix}_report_{slug}.csv",
        mime="text/csv",
        key=f"{key_prefix}_csv",
        width="stretch",
        icon=":material/table_view:",
    )
    if png_bytes:
        dl_col2.download_button(
            "Download Chart PNG",
            data=png_bytes,
            file_name=f"{prefix}_chart_{slug}.png",
            mime="image/png",
            key=f"{key_prefix}_png",
            width="stretch",
            icon=":material/image:",
        )

    tab_names = ["Category", "Payment", "Status", "Transactions"]
    if is_admin:
        tab_names.insert(3, "Employees")
        tab_names.append("Budget vs Actual")
    tabs = st.tabs(tab_names)

    idx = 0
    with tabs[idx]:
        st.dataframe(
            breakdown_dataframe(category_totals, grand_total, "Category"),
            hide_index=True,
            width="stretch",
            column_config=BREAKDOWN_COL_CONFIG,
        )
    idx += 1
    with tabs[idx]:
        st.dataframe(
            breakdown_dataframe(payment_totals, grand_total, "Payment Method"),
            hide_index=True,
            width="stretch",
            column_config=BREAKDOWN_COL_CONFIG,
        )
    idx += 1
    with tabs[idx]:
        st.dataframe(
            breakdown_dataframe(status_totals, grand_total, "Status"),
            hide_index=True,
            width="stretch",
            column_config=BREAKDOWN_COL_CONFIG,
        )
    idx += 1
    if is_admin:
        with tabs[idx]:
            by_emp = {}
            for item in filtered:
                key = item.get("owner_username", "Unknown")
                by_emp[key] = by_emp.get(key, 0.0) + item["amount"]
            sorted_emp = dict(sorted(by_emp.items(), key=lambda pair: pair[0].lower()))
            st.dataframe(
                breakdown_dataframe(sorted_emp, grand_total, "Employee"),
                hide_index=True,
                width="stretch",
                column_config=BREAKDOWN_COL_CONFIG,
            )
        idx += 1
    with tabs[idx]:
        st.dataframe(
            expenses_to_dataframe(filtered, categories, show_user=is_admin),
            hide_index=True,
            width="stretch",
            column_config=EXPENSE_COL_CONFIG,
        )
    idx += 1
    if is_admin:
        with tabs[idx]:
            if month_info:
                y, m = month_info
                target_lbl = period_label
            else:
                now = datetime.now(bd.IST)
                y, m = now.year, now.month
                target_lbl = now.strftime("%B %Y")
                st.caption(f"Budgets are monthly limits. Showing {target_lbl} against saved limits.")
            render_budget_status(all_expenses, budgets, categories, y, m, target_lbl)


# --- Employee Portal ---

def render_employee_portal(current_user, users, all_expenses, categories):
    render_sidebar_brand("Employee", current_user["name"], current_user["user_id"])

    emp_nav = {
        ":material/receipt_long: My Expenses": "expenses",
        ":material/history: Status & History": "history",
        ":material/bar_chart: Reports & Charts": "reports",
        ":material/category: Manage Categories": "categories",
        ":material/person: Profile & About": "profile",
    }
    choice = st.sidebar.radio("Navigate", list(emp_nav.keys()))
    page = emp_nav[choice]

    my_expenses = bd.get_user_expenses(all_expenses, current_user["user_id"])
    my_pending = sum(1 for x in my_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)
    if my_pending > 0:
        st.sidebar.info(f"{my_pending} claim(s) awaiting approval")

    st.sidebar.divider()
    if st.sidebar.button("Sign Out", width="stretch", icon=":material/logout:"):
        st.session_state.pop("user_id", None)
        st.rerun()

    if page == "expenses":
        render_hero_banner(
            "My Expenses",
            f"Welcome back, {current_user['name']} — submit claims, edit pending entries, and manage bill photos.",
            badge="Employee Portal",
            compact=True,
        )
        tab_add, tab_edit, tab_bill = st.tabs(["Add Expense", "Edit / Delete Pending", "View Bill Photos"])

        with tab_add:
            with st.container(border=True):
                with st.form("add_expense_form", clear_on_submit=True):
                    c1, c2 = st.columns(2)
                    amount = c1.number_input("Amount (₹)", min_value=0.0, value=0.0, step=50.0)
                    sorted_cats = bd.sort_categories(categories)
                    sel_cat = c2.selectbox("Category", sorted_cats)
                    new_cat_raw = st.text_input(
                        "Or add a new category (optional)",
                        placeholder="Leave blank to use selected category",
                    )
                    c3, c4 = st.columns(2)
                    pay_method = c3.selectbox("Payment Method", sorted(bd.PAYMENT_METHODS.values(), key=str.lower))
                    description = c4.text_input("Description", placeholder="Lunch, cab, supplies...")
                    uploaded_bill = st.file_uploader(
                        "Attach bill photo (optional)",
                        type=["jpg", "jpeg", "png", "webp", "heic", "pdf"],
                    )
                    submit_btn = st.form_submit_button("Submit Expense", type="primary", width="stretch")

                if submit_btn:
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
                                st.success(f"Submitted `{txn_id}` — {format_inr(amount)} under {chosen_category} (Pending).")
                                st.rerun()

        with tab_edit:
            editable = [
                x for x in my_expenses
                if bd.normalize_status(x) in (bd.STATUS_PENDING, bd.STATUS_REJECTED)
            ]
            if not editable:
                st.info("No pending or rejected expenses available to edit or delete.")
            else:
                txn_map = {
                    f"{x['id']} | {format_inr(x['amount'])} | {bd.normalize_category(x, categories)} | {bd.normalize_status(x)}": x
                    for x in editable
                }
                chosen_label = st.selectbox("Select Expense", list(txn_map.keys()))
                target = txn_map[chosen_label]

                if bd.normalize_status(target) == bd.STATUS_REJECTED and target.get("admin_note"):
                    st.warning(f"Rejection reason: {target['admin_note']} (Saving edits will resubmit as Pending.)")

                with st.container(border=True):
                    with st.form(f"edit_form_{target['id']}"):
                        c1, c2 = st.columns(2)
                        new_amt = c1.number_input("Amount (₹)", min_value=0.01, value=float(target["amount"]), step=50.0)
                        sorted_cats = bd.sort_categories(categories)
                        cur_cat = bd.normalize_category(target, categories)
                        cat_idx = sorted_cats.index(cur_cat) if cur_cat in sorted_cats else 0
                        new_cat = c2.selectbox("Category", sorted_cats, index=cat_idx)

                        pay_list = sorted(bd.PAYMENT_METHODS.values(), key=str.lower)
                        cur_pay = target.get("payment_method", "Card")
                        pay_idx = pay_list.index(cur_pay) if cur_pay in pay_list else 0
                        c3, c4 = st.columns(2)
                        new_pay = c3.selectbox("Payment Method", pay_list, index=pay_idx)
                        new_desc = c4.text_input("Description", value=target.get("description", ""))

                        replacement = st.file_uploader(
                            "Replace bill photo (optional)",
                            type=["jpg", "jpeg", "png", "webp", "heic", "pdf"],
                        )
                        remove_bill = st.checkbox("Remove existing bill photo") if target.get("receipt_path") else False
                        save_edit = st.form_submit_button("Save Changes", type="primary")

                    if save_edit:
                        old_receipt = target.get("receipt_path")
                        upload_ok = True
                        if replacement is not None:
                            new_path, err = save_uploaded_receipt(replacement, target["id"])
                            if err:
                                st.error(err)
                                upload_ok = False
                            else:
                                if old_receipt and old_receipt != new_path:
                                    remove_file_safely(old_receipt)
                                target["receipt_path"] = new_path
                        elif remove_bill and old_receipt:
                            remove_file_safely(old_receipt)
                            target["receipt_path"] = None

                        if upload_ok:
                            target["amount"] = float(new_amt)
                            target["category"] = new_cat
                            target["payment_method"] = new_pay
                            target["description"] = new_desc.strip() or "No description"
                            if bd.normalize_status(target) == bd.STATUS_REJECTED:
                                target["status"] = bd.STATUS_PENDING
                                target["admin_note"] = ""
                            bd.save_expenses(all_expenses)
                            st.success(f"Updated `{target['id']}`.")
                            st.rerun()

                if st.button("Delete Selected Expense", key=f"del_{target['id']}", icon=":material/delete:"):
                    remove_file_safely(target.get("receipt_path"))
                    all_expenses.remove(target)
                    bd.save_expenses(all_expenses)
                    st.success(f"Deleted `{target['id']}`.")
                    st.rerun()

        with tab_bill:
            with_bills = [x for x in my_expenses if x.get("receipt_path")]
            if not with_bills:
                st.info("No expenses have a bill photo attached yet.")
            else:
                bill_map = {f"{x['id']} | {format_inr(x['amount'])} | {x.get('description', '')}": x for x in with_bills}
                sel = st.selectbox("Select Transaction", list(bill_map.keys()))
                with st.container(border=True):
                    render_receipt_preview(bill_map[sel], key_prefix="emp_bill")

    elif page == "history":
        render_hero_banner("Status & History", "Track every submitted claim across Pending, Approved, Encashed, and Rejected stages.", compact=True)
        status_sums = {s: sum(x["amount"] for x in my_expenses if bd.normalize_status(x) == s) for s in bd.ALL_STATUSES}
        k1, k2, k3, k4 = st.columns(4)
        render_metric_card(k1, "🟡 Pending", format_inr(status_sums[bd.STATUS_PENDING]))
        render_metric_card(k2, "🟢 Approved", format_inr(status_sums[bd.STATUS_APPROVED]))
        render_metric_card(k3, "🔵 Encashed", format_inr(status_sums[bd.STATUS_ENCASHED]))
        render_metric_card(k4, "🔴 Rejected", format_inr(status_sums[bd.STATUS_REJECTED]))

        status_tabs = st.tabs(["All History", "Pending", "Approved", "Encashed", "Rejected"])
        filter_values = [None, bd.STATUS_PENDING, bd.STATUS_APPROVED, bd.STATUS_ENCASHED, bd.STATUS_REJECTED]
        for tab, st_val in zip(status_tabs, filter_values):
            with tab:
                subset = my_expenses if st_val is None else [x for x in my_expenses if bd.normalize_status(x) == st_val]
                if not subset:
                    st.info("No entries in this view.")
                else:
                    st.dataframe(
                        expenses_to_dataframe(subset, categories, show_user=False),
                        hide_index=True,
                        width="stretch",
                        column_config=EXPENSE_COL_CONFIG,
                    )

    elif page == "reports":
        render_hero_banner("My Reports & Charts", "Filter your expenses, explore spending breakdowns, and export CSV or PNG snapshots.", compact=True)
        render_reports_section(my_expenses, all_expenses, {}, categories, is_admin=False, key_prefix="emp_rep")

    elif page == "categories":
        render_hero_banner("Manage Categories", "View spending across categories and add custom options sorted A–Z above Others.", compact=True)
        render_manage_categories(my_expenses, all_expenses, {}, categories, is_admin=False)

    elif page == "profile":
        render_profile_page(current_user, users)


# --- Admin Portal ---

def render_admin_portal(current_user, users, all_expenses, budgets, categories, settings):
    company_name = bd.get_company_name(settings, users)
    render_sidebar_brand("Admin", company_name, f"@{current_user['username']}")

    admin_nav = {
        ":material/dashboard: Company Dashboard": "dashboard",
        ":material/fact_check: Approvals & Encashment": "approvals",
        ":material/group: Registered Users": "users",
        ":material/account_balance_wallet: Company Budgets": "budgets",
        ":material/bar_chart: Reports & Insights": "reports",
        ":material/category: Manage Categories": "categories",
        ":material/person: Profile & About": "profile",
    }
    choice = st.sidebar.radio("Navigate", list(admin_nav.keys()))
    page = admin_nav[choice]

    pending_cnt = sum(1 for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)
    if pending_cnt > 0:
        st.sidebar.warning(f"{pending_cnt} pending approval(s)")
    elif all_expenses:
        st.sidebar.success("All claims reviewed")

    st.sidebar.divider()
    if st.sidebar.button("Sign Out", width="stretch", icon=":material/logout:"):
        st.session_state.pop("user_id", None)
        st.rerun()

    if page == "dashboard":
        render_hero_banner(
            f"Company Dashboard — {company_name}",
            "Monitor team submissions, pending approvals, payouts, and monthly budget utilization.",
            badge="Admin Overview",
            compact=True,
        )
        employees = [u for u in users if u.get("role") == bd.ROLE_EMPLOYEE]
        submitter_ids = {item.get("user_id") for item in all_expenses}
        submitted_count = sum(1 for u in employees if u["user_id"] in submitter_ids)
        not_submitted = sorted(u["name"] for u in employees if u["user_id"] not in submitter_ids)

        pending_sum = sum(x["amount"] for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)
        encashed_sum = sum(x["amount"] for x in all_expenses if bd.normalize_status(x) == bd.STATUS_ENCASHED)

        k1, k2, k3, k4 = st.columns(4)
        render_metric_card(k1, "Registered Employees", len(employees))
        render_metric_card(k2, "Submitted Expenses", f"{submitted_count} / {len(employees)}")
        render_metric_card(k3, "Pending Approvals", f"{pending_cnt} · {format_inr(pending_sum)}")
        render_metric_card(k4, "Total Encashed", format_inr(encashed_sum))

        if not_submitted:
            st.caption(f"Employees with no expenses submitted yet: {', '.join(not_submitted)}")

        st.divider()
        now = datetime.now(bd.IST)
        render_budget_status(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))

        if all_expenses:
            st.divider()
            st.subheader("Spending Snapshot — All Time")
            render_spending_charts(
                all_expenses, "All Time", categories, title_prefix="Company Spending", key_prefix="dash"
            )

    elif page == "approvals":
        render_hero_banner(
            "Approvals & Encashment",
            "Review pending claims, inspect attached bills, reject with feedback, or mark payouts encashed.",
            compact=True,
        )
        pending_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING]
        approved_list = [x for x in all_expenses if bd.normalize_status(x) == bd.STATUS_APPROVED]

        tab_pend, tab_enc, tab_all, tab_bills = st.tabs([
            f"Pending ({len(pending_list)})",
            f"Ready for Encashment ({len(approved_list)})",
            "All Expenses",
            "Bill Viewer",
        ])

        with tab_pend:
            if not pending_list:
                st.success("No pending expenses waiting for approval.")
            else:
                st.dataframe(
                    expenses_to_dataframe(pending_list, categories, show_user=True),
                    hide_index=True,
                    width="stretch",
                    column_config=EXPENSE_COL_CONFIG,
                )
                p_map = {
                    f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])} | {bd.normalize_category(x, categories)}": x
                    for x in pending_list
                }
                target = p_map[st.selectbox("Select Pending Claim", list(p_map.keys()))]
                col_info, col_bill = st.columns([1.2, 1])
                with col_info.container(border=True):
                    st.write(f"**Description:** {target.get('description', 'No description')}")
                    st.write(f"**Payment:** {target.get('payment_method', 'N/A')} · **Submitted:** {target.get('timestamp', 'N/A')}")
                    admin_note = st.text_input("Admin note / payout reference / rejection reason", key=f"note_{target['id']}")
                    b1, b2, b3 = st.columns(3)
                    now_str = datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT)
                    if b1.button("Approve", type="primary", width="stretch", key=f"app_{target['id']}"):
                        target["status"] = bd.STATUS_APPROVED
                        target["approved_on"] = now_str
                        target["reviewed_by"] = current_user["username"]
                        target["admin_note"] = admin_note.strip()
                        bd.save_expenses(all_expenses)
                        st.success(f"Approved {target['id']}.")
                        st.rerun()
                    if b2.button("Approve & Encash", width="stretch", key=f"app_enc_{target['id']}"):
                        target["status"] = bd.STATUS_ENCASHED
                        target["approved_on"] = now_str
                        target["encashed_on"] = now_str
                        target["reviewed_by"] = current_user["username"]
                        target["admin_note"] = admin_note.strip()
                        bd.save_expenses(all_expenses)
                        st.success(f"Approved and encashed {target['id']}.")
                        st.rerun()
                    if b3.button("Reject", width="stretch", key=f"rej_{target['id']}"):
                        target["status"] = bd.STATUS_REJECTED
                        target["reviewed_by"] = current_user["username"]
                        target["admin_note"] = admin_note.strip()
                        bd.save_expenses(all_expenses)
                        st.warning(f"Rejected {target['id']}.")
                        st.rerun()
                with col_bill.container(border=True):
                    st.write("**Attached Bill**")
                    render_receipt_preview(target, key_prefix="adm_pend")

        with tab_enc:
            if not approved_list:
                st.info("No approved expenses waiting for encashment.")
            else:
                st.dataframe(
                    expenses_to_dataframe(approved_list, categories, show_user=True),
                    hide_index=True,
                    width="stretch",
                    column_config=EXPENSE_COL_CONFIG,
                )
                a_map = {
                    f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])}": x
                    for x in approved_list
                }
                target = a_map[st.selectbox("Select Approved Claim", list(a_map.keys()))]
                with st.container(border=True):
                    ref_note = st.text_input("Payout reference / note", key=f"ref_{target['id']}")
                    if st.button("Mark as Encashed", type="primary", key=f"enc_btn_{target['id']}"):
                        target["status"] = bd.STATUS_ENCASHED
                        target["encashed_on"] = datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT)
                        target["reviewed_by"] = current_user["username"]
                        if ref_note.strip():
                            existing_note = target.get("admin_note", "").strip()
                            target["admin_note"] = f"{existing_note} | {ref_note.strip()}" if existing_note else ref_note.strip()
                        bd.save_expenses(all_expenses)
                        st.success(f"Marked {target['id']} as Encashed.")
                        st.rerun()

        with tab_all:
            if not all_expenses:
                st.info("No expenses recorded yet.")
            else:
                st.dataframe(
                    expenses_to_dataframe(all_expenses, categories, show_user=True),
                    hide_index=True,
                    width="stretch",
                    column_config=EXPENSE_COL_CONFIG,
                )

        with tab_bills:
            with_bills = [x for x in all_expenses if x.get("receipt_path")]
            if not with_bills:
                st.info("No expenses have a bill photo attached yet.")
            else:
                b_map = {f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])}": x for x in with_bills}
                with st.container(border=True):
                    render_receipt_preview(
                        b_map[st.selectbox("Select Transaction", list(b_map.keys()), key="adm_bill_sel")],
                        key_prefix="adm_bill",
                    )

    elif page == "users":
        render_hero_banner("Registered Users", "Inspect everyone in the company workspace and review individual claim histories.", compact=True)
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
                "Txns": len(utxns),
                "Pending (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) == bd.STATUS_PENDING), 2),
                "Approved (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) == bd.STATUS_APPROVED), 2),
                "Encashed (₹)": round(sum(x["amount"] for x in utxns if bd.normalize_status(x) == bd.STATUS_ENCASHED), 2),
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config=USER_COL_CONFIG)

        st.subheader("Inspect User History")
        u_map = {f"{u['name']} ({u['username']} · {u['user_id']})": u for u in sorted_users}
        sel_u = u_map[st.selectbox("Choose User", list(u_map.keys()))]
        u_txns = bd.get_user_expenses(all_expenses, sel_u["user_id"])
        if not u_txns:
            st.info(f"{sel_u['name']} has not submitted any expenses yet.")
        else:
            st.dataframe(
                expenses_to_dataframe(u_txns, categories, show_user=False),
                hide_index=True,
                width="stretch",
                column_config=EXPENSE_COL_CONFIG,
            )

    elif page == "budgets":
        render_hero_banner("Company Budgets", "Set monthly caps overall or per category with automatic 80% and overrun alerts.", compact=True)
        now = datetime.now(bd.IST)
        render_budget_status(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))
        st.divider()
        c1, c2 = st.columns(2)
        with c1.container(border=True):
            st.subheader("Overall Monthly Budget")
            with st.form("overall_budget_form"):
                cur_ov = float(budgets.get("overall", 0.0))
                new_ov = st.number_input("Overall Monthly Budget (₹)", min_value=0.01, value=cur_ov if cur_ov > 0 else 50000.0, step=1000.0)
                if st.form_submit_button("Save Overall Budget", type="primary", width="stretch"):
                    budgets["overall"] = float(new_ov)
                    bd.save_budgets(budgets)
                    st.success(f"Overall monthly budget set to {format_inr(new_ov)}.")
                    st.rerun()
        with c2.container(border=True):
            st.subheader("Category Monthly Budget")
            with st.form("category_budget_form"):
                cat = st.selectbox("Category", bd.sort_categories(categories))
                cur_cat_b = float(budgets.get(cat, 0.0))
                new_cat_b = st.number_input("Category Monthly Budget (₹)", min_value=0.01, value=cur_cat_b if cur_cat_b > 0 else 10000.0, step=500.0)
                if st.form_submit_button("Save Category Budget", type="primary", width="stretch"):
                    budgets[cat] = float(new_cat_b)
                    bd.save_budgets(budgets)
                    st.success(f"{cat} monthly budget set to {format_inr(new_cat_b)}.")
                    st.rerun()

    elif page == "reports":
        render_hero_banner("Company Reports & Insights", "Analyze team spending by period, category, employee, or status and export clean reports.", compact=True)
        render_reports_section(all_expenses, all_expenses, budgets, categories, is_admin=True, key_prefix="adm_rep")

    elif page == "categories":
        render_hero_banner("Manage Categories", "Add custom categories or safely reassign and remove unused ones.", compact=True)
        render_manage_categories(all_expenses, all_expenses, budgets, categories, is_admin=True)

    elif page == "profile":
        render_profile_page(current_user, users)


# --- App Entry Point ---

def main():
    inject_custom_css()
    expenses, budgets, categories, users, settings, admin_user = load_state()

    active_user_id = st.session_state.get("user_id")
    current_user = next((u for u in users if u.get("user_id") == active_user_id), None)

    if current_user is None:
        st.session_state.pop("user_id", None)
        render_auth_screen(users, settings)
        return

    if current_user.get("role") == bd.ROLE_ADMIN:
        render_admin_portal(current_user, users, expenses, budgets, categories, settings)
    else:
        render_employee_portal(current_user, users, expenses, categories)


if __name__ == "__main__":
    main()
