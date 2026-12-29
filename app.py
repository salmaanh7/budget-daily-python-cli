"""Streamlit web frontend for Budget Daily (imports core logic from budget_daily.py)."""

import csv
import io
import os
from datetime import datetime, timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import budget_daily as bd

st.set_page_config(
    page_title=bd.APP_NAME,
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --- Data & Helper Functions ---

def load_state():
    expenses = bd.load_expenses()
    budgets = bd.load_budgets()
    categories = bd.load_categories()
    users = bd.load_users()
    settings = bd.load_settings()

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
            "Status": bd.normalize_status(item),
            "Bill": bill_status,
            "Description": str(item.get("description", "No description")),
            "Amount (₹)": round(float(item["amount"]), 2),
            "Admin Note": str(item.get("admin_note", "") or ""),
        })
        rows.append(row)
    return pd.DataFrame(rows)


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


def build_chart_figure_and_bytes(expense_list, period_label, categories, title_prefix="Spending Breakdown"):
    category_totals, _, _, grand_total = bd.get_breakdowns(expense_list, categories)
    if grand_total <= 0:
        return None, None

    labels = list(category_totals.keys())
    values = list(category_totals.values())
    colors = [
        "#BAB0AC" if lbl == bd.LAST_CATEGORY else bd.CHART_COLORS[i % len(bd.CHART_COLORS)]
        for i, lbl in enumerate(labels)
    ]

    fig_width = min(15, max(10.5, 6.5 + len(labels) * 0.6))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(fig_width, 4.6))
    fig.suptitle(f"{title_prefix} - {period_label}", fontsize=13, fontweight="bold")

    bars = ax1.bar(labels, values, color=colors)
    ax1.set_title("Total by Category")
    ax1.set_ylabel("Amount (Rs.)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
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
        )
    ax1.set_ylim(0, max(values) * 1.22)

    pie_labels = [lbl for lbl, val in zip(labels, values) if val > 0]
    pie_values = [val for val in values if val > 0]
    pie_colors = [col for col, val in zip(colors, values) if val > 0]
    ax2.pie(
        pie_values,
        labels=pie_labels,
        colors=pie_colors,
        autopct="%1.1f%%",
        startangle=140,
    )
    ax2.set_title("Share of Spending")

    fig.tight_layout(rect=[0, 0, 1, 0.93])
    img_buf = io.BytesIO()
    fig.savefig(img_buf, format="png", dpi=150, bbox_inches="tight")
    img_buf.seek(0)
    return fig, img_buf.getvalue()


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
        st.write(f"**{name}:** {format_inr(committed)} / {format_inr(limit)} ({pct:.1f}% committed)")
        st.progress(min(max(pct / 100.0, 0.0), 1.0))
        if pct >= 100:
            st.error(f"OVER budget by {format_inr(abs(remaining))} (Pending claims: {format_inr(pending)})")
        elif pct >= 80:
            st.warning(f"Warning: {format_inr(remaining)} remaining (Pending claims: {format_inr(pending)})")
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
    c1.metric("Encashed", format_inr(metrics["encashed"]))
    c2.metric("Pending", format_inr(metrics["pending"]))
    c3.metric("Rejected", format_inr(metrics["rejected"]))
    c4.metric("Total Claimed", format_inr(metrics["total_claimed"]))


def seed_demo_workspace(users, settings, budgets, categories, expenses):
    now = datetime.now(bd.IST)
    company = "Demo Corp"
    reg_time = now.strftime(bd.TIMESTAMP_FORMAT)

    demo_admin = {
        "user_id": f"ADM-{now.strftime('%Y%m%d')}-001",
        "name": "Priya Nair",
        "username": "demo_admin",
        "email": "admin@democorp.example",
        "password_hash": bd.hash_password("Demo@1234"),
        "role": bd.ROLE_ADMIN,
        "company": company,
        "registered_on": reg_time,
    }
    emp1 = {
        "user_id": f"USR-{now.strftime('%Y%m%d')}-001",
        "name": "Rohan Verma",
        "username": "rohan",
        "email": "rohan@democorp.example",
        "password_hash": bd.hash_password("Emp@1234"),
        "role": bd.ROLE_EMPLOYEE,
        "company": company,
        "registered_on": reg_time,
    }
    emp2 = {
        "user_id": f"USR-{now.strftime('%Y%m%d')}-002",
        "name": "Ananya Sharma",
        "username": "ananya",
        "email": "ananya@democorp.example",
        "password_hash": bd.hash_password("Emp@1234"),
        "role": bd.ROLE_EMPLOYEE,
        "company": company,
        "registered_on": reg_time,
    }
    users.extend([demo_admin, emp1, emp2])
    bd.save_users(users)

    settings["company_name"] = company
    bd.save_settings(settings)

    budgets.update({"overall": 50000.0, "Food": 12000.0, "Travel": 20000.0})
    bd.save_budgets(budgets)

    categories[:] = bd.sort_categories(["Food", "Software", "Travel", bd.LAST_CATEGORY])
    bd.save_categories(categories)

    sample_entries = [
        (emp1, now - timedelta(days=5), 1450.0, "Food", "UPI", "Client team lunch", bd.STATUS_ENCASHED, "UTR-994201"),
        (emp1, now - timedelta(days=3), 3200.0, "Travel", "Card", "Airport cab & metro pass", bd.STATUS_APPROVED, "Approved for payout"),
        (emp1, now - timedelta(days=1), 890.0, "Food", "Cash", "Late evening snacks", bd.STATUS_PENDING, ""),
        (emp2, now - timedelta(days=4), 6500.0, "Software", "Card", "Annual analytics tool license", bd.STATUS_APPROVED, "Verified invoice"),
        (emp2, now - timedelta(days=2), 2100.0, "Travel", "UPI", "Intercity train ticket", bd.STATUS_ENCASHED, "UTR-994388"),
        (emp2, now, 750.0, bd.LAST_CATEGORY, "Cash", "Office stationery", bd.STATUS_REJECTED, "Please attach clearer bill"),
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


# --- Unauthenticated Entry Screens ---

def render_setup_screen(users, settings, budgets, categories, expenses):
    st.title(f"💼 {bd.APP_NAME}")
    st.caption(f"v{bd.APP_VERSION} · Role-based expense tracker with approvals, budgets, receipts, and charts")

    tab_setup, tab_demo = st.tabs(["Set Up Company Workspace", "Try Demo Workspace"])

    with tab_setup:
        st.subheader("First-Time Admin Setup")
        st.write("Create your company workspace and administrator account. Passwords are stored as salted PBKDF2-SHA256 hashes.")
        with st.form("admin_setup_form"):
            company_name = st.text_input("Company Name", placeholder="Acme Technologies")
            full_name = st.text_input("Admin Full Name", placeholder="Your full name")
            email_raw = st.text_input("Admin Email ID", placeholder="admin@company.com")
            username_raw = st.text_input("Admin Username", placeholder="admin_user")
            st.caption("Password rules: 8+ chars, uppercase, lowercase, number, special character (e.g. @), no spaces.")
            col_p1, col_p2 = st.columns(2)
            password = col_p1.text_input("Admin Password", type="password")
            confirm_pwd = col_p2.text_input("Confirm Password", type="password")
            monthly_budget = st.number_input("Company Monthly Budget in ₹ (0 to skip)", min_value=0.0, value=0.0, step=1000.0)
            submitted = st.form_submit_button("Create Admin Account", type="primary", width="stretch")

        if submitted:
            errors = []
            if not company_name.strip():
                errors.append("Company name cannot be empty.")
            if not full_name.strip():
                errors.append("Admin full name cannot be empty.")
            ok_email, email_res = bd.validate_email(email_raw)
            if not ok_email:
                errors.append(email_res)
            ok_user, user_res = bd.validate_username(username_raw)
            if not ok_user:
                errors.append(user_res)
            pwd_issues = bd.validate_password(password)
            if pwd_issues:
                errors.append("Password needs: " + ", ".join(pwd_issues) + ".")
            elif password != confirm_pwd:
                errors.append("Passwords do not match.")

            if errors:
                for err in errors:
                    st.error(err)
            else:
                admin = {
                    "user_id": bd.generate_user_id(users, bd.ROLE_ADMIN),
                    "name": full_name.strip(),
                    "username": user_res,
                    "email": email_res,
                    "password_hash": bd.hash_password(password),
                    "role": bd.ROLE_ADMIN,
                    "company": company_name.strip(),
                    "registered_on": datetime.now(bd.IST).strftime(bd.TIMESTAMP_FORMAT),
                }
                users.append(admin)
                bd.save_users(users)
                settings["company_name"] = company_name.strip()
                bd.save_settings(settings)
                if monthly_budget > 0:
                    budgets["overall"] = float(monthly_budget)
                    bd.save_budgets(budgets)
                st.session_state["user_id"] = admin["user_id"]
                st.success("Admin workspace created!")
                st.rerun()

    with tab_demo:
        st.subheader("Explore with Sample Data")
        st.write(
            "Load a fictional company (**Demo Corp**) with sample employees, expenses, "
            "approval statuses, and budgets so you can explore both portals immediately."
        )
        st.info(
            "**Sample credentials after loading:**\n\n"
            "- **Admin Sign In:** username `demo_admin` · password `Demo@1234`\n"
            "- **Employee Sign In:** username `rohan` · email `rohan@democorp.example` · password `Emp@1234`\n"
            "- **Employee Sign In:** username `ananya` · email `ananya@democorp.example` · password `Emp@1234`"
        )
        if st.button("Load Demo Workspace", type="primary", width="content"):
            seed_demo_workspace(users, settings, budgets, categories, expenses)
            st.success("Demo workspace loaded! Sign in from the entry tabs.")
            st.rerun()


def render_auth_screen(users, settings):
    company_name = bd.get_company_name(settings, users)
    st.title(f"💼 {bd.APP_NAME}")
    st.caption(f"Workspace: **{company_name}** · v{bd.APP_VERSION} · IST (UTC+05:30)")

    tab_login, tab_reg, tab_admin, tab_about = st.tabs(
        ["Employee Sign In", "Register", "Admin Sign In", "About App"]
    )

    with tab_login:
        with st.form("emp_login_form"):
            username = st.text_input("Username")
            email = st.text_input("Email ID")
            password = st.text_input("Password", type="password")
            login_clicked = st.form_submit_button("Sign In", type="primary", width="stretch")

        if login_clicked:
            matched = next(
                (
                    u for u in users
                    if u.get("username", "").lower() == username.strip().lower()
                    and u.get("email", "").lower() == email.strip().lower()
                    and bd.verify_password(password, u.get("password_hash", ""))
                ),
                None,
            )
            if not matched:
                st.error("Invalid credentials. Check your username, email ID, and password.")
            elif matched.get("role") == bd.ROLE_ADMIN:
                st.warning("Use the Admin Sign In tab to access the administrator portal.")
            else:
                st.session_state["user_id"] = matched["user_id"]
                st.rerun()

    with tab_reg:
        st.write(f"Create an employee account under **{company_name}**.")
        with st.form("emp_register_form"):
            full_name = st.text_input("Full Name")
            email_raw = st.text_input("Email ID", placeholder="name@company.com")
            username_raw = st.text_input("Username", placeholder="3-20 chars, no spaces or '@'")
            st.caption("Password rules: 8+ chars, uppercase, lowercase, number, special character (e.g. @), no spaces.")
            col_p1, col_p2 = st.columns(2)
            password = col_p1.text_input("Create Password", type="password")
            confirm_pwd = col_p2.text_input("Confirm Password", type="password")
            reg_clicked = st.form_submit_button("Register Account", type="primary", width="stretch")

        if reg_clicked:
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
                st.success(f"Registered! Welcome, {new_user['name']}.")
                st.rerun()

    with tab_admin:
        with st.form("admin_login_form"):
            adm_user = st.text_input("Admin Username")
            adm_pwd = st.text_input("Admin Password", type="password")
            adm_clicked = st.form_submit_button("Admin Sign In", type="primary", width="stretch")

        if adm_clicked:
            matched = next(
                (
                    u for u in users
                    if u.get("username", "").lower() == adm_user.strip().lower()
                    and bd.verify_password(adm_pwd, u.get("password_hash", ""))
                ),
                None,
            )
            if matched and matched.get("role") == bd.ROLE_ADMIN:
                st.session_state["user_id"] = matched["user_id"]
                st.rerun()
            elif matched:
                st.error("Access denied. Administrator credentials required.")
            else:
                st.error("Invalid admin credentials.")

    with tab_about:
        render_about_content()

    if company_name == "Demo Corp":
        st.caption(
            "Demo tip · Admin: `demo_admin` / `Demo@1234` · "
            "Employee: `rohan` / `rohan@democorp.example` / `Emp@1234`"
        )


# --- Shared Pages ---

def render_about_content():
    st.subheader(f"About {bd.APP_NAME} v{bd.APP_VERSION}")
    st.write(
        "A role-based expense tracker built in Python and deployed with Streamlit. "
        "Employees can register securely, submit expenses in INR with bill photo attachments, "
        "and track Pending, Approved, Encashed, and Rejected statuses. "
        "Administrators oversee company budgets, registered employees, approvals, encashment payouts, "
        "reports, CSV exports, and spending charts."
    )
    st.markdown(
        "- **Authentication:** Salted `PBKDF2-SHA256` hashing (100,000 iterations), strict email/username/password checks\n"
        "- **Categories:** Dynamic custom categories sorted A–Z with `Others` pinned last\n"
        "- **Timezone & Currency:** IST (`UTC+05:30`) timestamps and INR (`₹`)\n"
        "- **Data storage note:** Files are stored locally on the host container, so free cloud instances reset saved runtime data after sleeping or restarting."
    )


def render_profile_page(current_user, users):
    st.header("Profile and About")
    tab_prof, tab_pwd, tab_about = st.tabs(["My Profile", "Change Password", "About App"])

    with tab_prof:
        c1, c2 = st.columns(2)
        c1.write(f"**User ID:** `{current_user['user_id']}`")
        c1.write(f"**Full Name:** {current_user['name']}")
        c1.write(f"**Username:** `{current_user['username']}`")
        c2.write(f"**Email ID:** {current_user['email']}")
        c2.write(f"**Company:** {current_user.get('company', 'N/A')}")
        c2.write(f"**Role:** {current_user['role'].title()}")
        st.caption(f"Registered On: {current_user.get('registered_on', 'N/A')}")

        st.divider()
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

    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    col_add, col_del = st.columns(2)
    with col_add:
        with st.form("add_category_form", clear_on_submit=True):
            raw_cat = st.text_input("New Category Name", placeholder="e.g. Software, Subscriptions")
            add_btn = st.form_submit_button("Add Category", type="primary")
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
        with col_del:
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
                    del_btn = st.form_submit_button("Delete Selected Category")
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
    k1.metric("Transactions", len(filtered))
    k2.metric("Total Claimed", format_inr(grand_total))
    k3.metric("Average", format_inr(avg_spend))
    k4.metric("Bills Attached", f"{bills_attached} / {len(filtered)}")
    st.caption(f"Highest entry: **{format_inr(highest['amount'])}** (`{highest['id']}` — {highest.get('description', 'No description')})")

    title_prefix = "Company Spending" if is_admin else "My Spending"
    fig, png_bytes = build_chart_figure_and_bytes(filtered, period_label, categories, title_prefix=title_prefix)
    if fig is not None:
        st.pyplot(fig, width="stretch")
        plt.close(fig)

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
    )
    if png_bytes:
        dl_col2.download_button(
            "Download Chart PNG",
            data=png_bytes,
            file_name=f"{prefix}_chart_{slug}.png",
            mime="image/png",
            key=f"{key_prefix}_png",
            width="stretch",
        )

    tab_names = ["Category", "Payment", "Status", "Transactions"]
    if is_admin:
        tab_names.insert(3, "Employees")
        tab_names.append("Budget vs Actual")
    tabs = st.tabs(tab_names)

    idx = 0
    with tabs[idx]:
        st.dataframe(breakdown_dataframe(category_totals, grand_total, "Category"), hide_index=True, width="stretch")
    idx += 1
    with tabs[idx]:
        st.dataframe(breakdown_dataframe(payment_totals, grand_total, "Payment Method"), hide_index=True, width="stretch")
    idx += 1
    with tabs[idx]:
        st.dataframe(breakdown_dataframe(status_totals, grand_total, "Status"), hide_index=True, width="stretch")
    idx += 1
    if is_admin:
        with tabs[idx]:
            by_emp = {}
            for item in filtered:
                key = item.get("owner_username", "Unknown")
                by_emp[key] = by_emp.get(key, 0.0) + item["amount"]
            sorted_emp = dict(sorted(by_emp.items(), key=lambda pair: pair[0].lower()))
            st.dataframe(breakdown_dataframe(sorted_emp, grand_total, "Employee"), hide_index=True, width="stretch")
        idx += 1
    with tabs[idx]:
        st.dataframe(expenses_to_dataframe(filtered, categories, show_user=is_admin), hide_index=True, width="stretch")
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
    st.sidebar.title(f"💼 {bd.APP_NAME}")
    st.sidebar.caption(f"Employee · **{current_user['name']}**\n`{current_user['user_id']}`")
    page = st.sidebar.radio(
        "Navigate",
        ["My Expenses", "Status & History", "Reports & Charts", "Manage Categories", "Profile & About"],
    )
    if st.sidebar.button("Sign Out", width="stretch"):
        st.session_state.pop("user_id", None)
        st.rerun()

    my_expenses = bd.get_user_expenses(all_expenses, current_user["user_id"])

    if page == "My Expenses":
        st.header("My Expenses")
        tab_add, tab_edit, tab_bill = st.tabs(["Add Expense", "Edit / Delete Pending", "View Bill Photos"])

        with tab_add:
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

                if st.button("Delete Selected Expense", key=f"del_{target['id']}"):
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
                render_receipt_preview(bill_map[sel], key_prefix="emp_bill")

    elif page == "Status & History":
        st.header("Status and History")
        status_sums = {s: sum(x["amount"] for x in my_expenses if bd.normalize_status(x) == s) for s in bd.ALL_STATUSES}
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Pending", format_inr(status_sums[bd.STATUS_PENDING]))
        k2.metric("Approved", format_inr(status_sums[bd.STATUS_APPROVED]))
        k3.metric("Encashed", format_inr(status_sums[bd.STATUS_ENCASHED]))
        k4.metric("Rejected", format_inr(status_sums[bd.STATUS_REJECTED]))

        status_tabs = st.tabs(["All History", "Pending", "Approved", "Encashed", "Rejected"])
        filter_values = [None, bd.STATUS_PENDING, bd.STATUS_APPROVED, bd.STATUS_ENCASHED, bd.STATUS_REJECTED]
        for tab, st_val in zip(status_tabs, filter_values):
            with tab:
                subset = my_expenses if st_val is None else [x for x in my_expenses if bd.normalize_status(x) == st_val]
                if not subset:
                    st.info("No entries in this view.")
                else:
                    st.dataframe(expenses_to_dataframe(subset, categories, show_user=False), hide_index=True, width="stretch")

    elif page == "Reports & Charts":
        st.header("My Reports and Charts")
        render_reports_section(my_expenses, all_expenses, {}, categories, is_admin=False, key_prefix="emp_rep")

    elif page == "Manage Categories":
        st.header("Manage Categories")
        render_manage_categories(my_expenses, all_expenses, {}, categories, is_admin=False)

    elif page == "Profile & About":
        render_profile_page(current_user, users)


# --- Admin Portal ---

def render_admin_portal(current_user, users, all_expenses, budgets, categories, settings):
    company_name = bd.get_company_name(settings, users)
    st.sidebar.title(f"💼 {bd.APP_NAME}")
    st.sidebar.caption(f"Admin · **{company_name}**\n`{current_user['username']}`")
    page = st.sidebar.radio(
        "Navigate",
        [
            "Company Dashboard",
            "Approvals & Encashment",
            "Registered Users",
            "Company Budgets",
            "Reports & Insights",
            "Manage Categories",
            "Profile & About",
        ],
    )
    if st.sidebar.button("Sign Out", width="stretch"):
        st.session_state.pop("user_id", None)
        st.rerun()

    if page == "Company Dashboard":
        st.header(f"Company Dashboard — {company_name}")
        employees = [u for u in users if u.get("role") == bd.ROLE_EMPLOYEE]
        submitter_ids = {item.get("user_id") for item in all_expenses}
        submitted_count = sum(1 for u in employees if u["user_id"] in submitter_ids)
        not_submitted = sorted(u["name"] for u in employees if u["user_id"] not in submitter_ids)

        pending_cnt = sum(1 for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)
        pending_sum = sum(x["amount"] for x in all_expenses if bd.normalize_status(x) == bd.STATUS_PENDING)
        encashed_sum = sum(x["amount"] for x in all_expenses if bd.normalize_status(x) == bd.STATUS_ENCASHED)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Registered Employees", len(employees))
        k2.metric("Submitted Expenses", f"{submitted_count} / {len(employees)}")
        k3.metric("Pending Approvals", f"{pending_cnt} ({format_inr(pending_sum)})")
        k4.metric("Total Encashed", format_inr(encashed_sum))

        if not_submitted:
            st.caption(f"Employees with no expenses submitted yet: {', '.join(not_submitted)}")

        st.divider()
        now = datetime.now(bd.IST)
        render_budget_status(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))

        if all_expenses:
            st.divider()
            fig, _ = build_chart_figure_and_bytes(all_expenses, "All Time", categories, title_prefix="Company Spending")
            if fig is not None:
                st.pyplot(fig, width="stretch")
                plt.close(fig)

    elif page == "Approvals & Encashment":
        st.header("Approvals and Encashment")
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
                st.dataframe(expenses_to_dataframe(pending_list, categories, show_user=True), hide_index=True, width="stretch")
                p_map = {
                    f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])} | {bd.normalize_category(x, categories)}": x
                    for x in pending_list
                }
                target = p_map[st.selectbox("Select Pending Claim", list(p_map.keys()))]
                col_info, col_bill = st.columns([1.2, 1])
                with col_info:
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
                with col_bill:
                    render_receipt_preview(target, key_prefix="adm_pend")

        with tab_enc:
            if not approved_list:
                st.info("No approved expenses waiting for encashment.")
            else:
                st.dataframe(expenses_to_dataframe(approved_list, categories, show_user=True), hide_index=True, width="stretch")
                a_map = {
                    f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])}": x
                    for x in approved_list
                }
                target = a_map[st.selectbox("Select Approved Claim", list(a_map.keys()))]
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
                st.dataframe(expenses_to_dataframe(all_expenses, categories, show_user=True), hide_index=True, width="stretch")

        with tab_bills:
            with_bills = [x for x in all_expenses if x.get("receipt_path")]
            if not with_bills:
                st.info("No expenses have a bill photo attached yet.")
            else:
                b_map = {f"{x['id']} | {x.get('owner_name', 'N/A')} | {format_inr(x['amount'])}": x for x in with_bills}
                render_receipt_preview(b_map[st.selectbox("Select Transaction", list(b_map.keys()), key="adm_bill_sel")], key_prefix="adm_bill")

    elif page == "Registered Users":
        st.header("Registered Users")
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
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

        st.subheader("Inspect User History")
        u_map = {f"{u['name']} ({u['username']} · {u['user_id']})": u for u in sorted_users}
        sel_u = u_map[st.selectbox("Choose User", list(u_map.keys()))]
        u_txns = bd.get_user_expenses(all_expenses, sel_u["user_id"])
        if not u_txns:
            st.info(f"{sel_u['name']} has not submitted any expenses yet.")
        else:
            st.dataframe(expenses_to_dataframe(u_txns, categories, show_user=False), hide_index=True, width="stretch")

    elif page == "Company Budgets":
        st.header("Company Budgets")
        now = datetime.now(bd.IST)
        render_budget_status(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))
        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            with st.form("overall_budget_form"):
                cur_ov = float(budgets.get("overall", 0.0))
                new_ov = st.number_input("Overall Monthly Budget (₹)", min_value=0.01, value=cur_ov if cur_ov > 0 else 50000.0, step=1000.0)
                if st.form_submit_button("Save Overall Budget", type="primary"):
                    budgets["overall"] = float(new_ov)
                    bd.save_budgets(budgets)
                    st.success(f"Overall monthly budget set to {format_inr(new_ov)}.")
                    st.rerun()
        with c2:
            with st.form("category_budget_form"):
                cat = st.selectbox("Category", bd.sort_categories(categories))
                cur_cat_b = float(budgets.get(cat, 0.0))
                new_cat_b = st.number_input("Category Monthly Budget (₹)", min_value=0.01, value=cur_cat_b if cur_cat_b > 0 else 10000.0, step=500.0)
                if st.form_submit_button("Save Category Budget", type="primary"):
                    budgets[cat] = float(new_cat_b)
                    bd.save_budgets(budgets)
                    st.success(f"{cat} monthly budget set to {format_inr(new_cat_b)}.")
                    st.rerun()

    elif page == "Reports & Insights":
        st.header("Company Reports and Insights")
        render_reports_section(all_expenses, all_expenses, budgets, categories, is_admin=True, key_prefix="adm_rep")

    elif page == "Manage Categories":
        st.header("Manage Categories")
        render_manage_categories(all_expenses, all_expenses, budgets, categories, is_admin=True)

    elif page == "Profile & About":
        render_profile_page(current_user, users)


# --- App Entry Point ---

def main():
    expenses, budgets, categories, users, settings, admin_user = load_state()

    if admin_user is None:
        render_setup_screen(users, settings, budgets, categories, expenses)
        return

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
