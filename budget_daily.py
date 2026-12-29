"""Budget Daily: Role-based CLI expense tracker with auth, approvals, encashment, receipts, reports, and charts."""

import csv
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
from datetime import datetime, timedelta, timezone

APP_NAME = "Budget Daily"
APP_VERSION = "3.0"

BASE_DIR = "."
EXPENSES_FILE = os.path.join(BASE_DIR, "expenses.json")
BUDGET_FILE = os.path.join(BASE_DIR, "budget.json")
CATEGORIES_FILE = os.path.join(BASE_DIR, "categories.json")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
RECEIPTS_DIR = os.path.join(BASE_DIR, "receipts")

IST = timezone(timedelta(hours=5, minutes=30))
TIMESTAMP_FORMAT = "%d-%b-%Y %I:%M %p"

ALLOWED_RECEIPT_EXTS = {".heic", ".jpeg", ".jpg", ".pdf", ".png", ".webp"}
INLINE_IMAGE_EXTS = {".gif", ".jpeg", ".jpg", ".png", ".webp"}

LAST_CATEGORY = "Others"
LEGACY_LAST_ALIASES = {"misc", "miscellaneous", "other", "others"}
DEFAULT_CATEGORIES = ["Food", "Travel", LAST_CATEGORY]

PAYMENT_METHODS = {
    "1": "Card",
    "2": "Cash",
    "3": "UPI",
}

STATUS_PENDING = "Pending"
STATUS_APPROVED = "Approved"
STATUS_ENCASHED = "Encashed"
STATUS_REJECTED = "Rejected"
ALL_STATUSES = [STATUS_APPROVED, STATUS_ENCASHED, STATUS_PENDING, STATUS_REJECTED]

ROLE_ADMIN = "admin"
ROLE_EMPLOYEE = "employee"

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$"
)
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,19}$")

CHART_COLORS = [
    "#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2",
    "#EECA3B", "#B279A2", "#FF9DA6", "#9D755D",
]


# --- Security & Validation ---

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, AttributeError):
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return hmac.compare_digest(digest.hex(), expected_hex)


def validate_email(email):
    cleaned = email.strip().lower()
    if not cleaned:
        return False, "Email ID cannot be empty."
    if ".." in cleaned or " " in cleaned:
        return False, "Enter a valid email ID (for example: name@company.com)."
    if not EMAIL_PATTERN.match(cleaned):
        return False, "Enter a valid email ID (for example: name@company.com)."
    return True, cleaned


def validate_username(username):
    cleaned = username.strip()
    if not USERNAME_PATTERN.match(cleaned):
        return False, "Username must be 3-20 characters using letters, numbers, '.', '_', or '-' (no spaces or '@')."
    return True, cleaned


def validate_password(password):
    issues = []
    if len(password) < 8:
        issues.append("at least 8 characters")
    if not any(ch.isupper() for ch in password):
        issues.append("an uppercase letter")
    if not any(ch.islower() for ch in password):
        issues.append("a lowercase letter")
    if not any(ch.isdigit() for ch in password):
        issues.append("a number")
    if not any(not ch.isalnum() and not ch.isspace() for ch in password):
        issues.append("a special character such as @, #, $, or !")
    if any(ch.isspace() for ch in password):
        issues.append("no spaces")
    return issues


def read_secret(prompt_text):
    try:
        return getpass.getpass(prompt_text)
    except Exception:
        return input(prompt_text)


def prompt_new_password(prompt_text="Password: "):
    while True:
        pwd = read_secret(prompt_text)
        issues = validate_password(pwd)
        if issues:
            print("Password needs: " + ", ".join(issues) + ".")
            if input("Try again? (y/n): ").strip().lower() != "y":
                return None
            continue
        confirm = read_secret("Confirm Password: ")
        if pwd != confirm:
            print("Passwords do not match.")
            if input("Try again? (y/n): ").strip().lower() != "y":
                return None
            continue
        return pwd


# --- Formatting & Sorting ---

def format_category_name(raw_name):
    cleaned = " ".join(str(raw_name).split())
    if not cleaned:
        return ""
    if cleaned.lower() in LEGACY_LAST_ALIASES:
        return LAST_CATEGORY
    return cleaned.title() if cleaned.islower() else cleaned


def sort_categories(categories):
    unique = {}
    for entry in categories:
        name = format_category_name(entry)
        if name and name.lower() not in unique:
            unique[name.lower()] = name
    return sorted(
        unique.values(),
        key=lambda cat: (cat.lower() == LAST_CATEGORY.lower(), cat.lower()),
    )


def normalize_category(item, categories):
    raw = format_category_name(item.get("category", LAST_CATEGORY))
    if not raw:
        return LAST_CATEGORY
    for cat in categories:
        if cat.lower() == raw.lower():
            return cat
    return raw


def normalize_status(item):
    raw = str(item.get("status", STATUS_PENDING)).strip().title()
    return raw if raw in ALL_STATUSES else STATUS_PENDING


def sanitize_filename(text):
    raw = "".join(ch.lower() if ch.isalnum() else "_" for ch in text)
    cleaned = "_".join(part for part in raw.split("_") if part)
    return cleaned or "report"


# --- Storage & Migration ---

def load_json_file(path, expected_type, fallback):
    if not os.path.exists(path):
        return fallback
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, expected_type):
                return data
            print(f"Warning: '{path}' format was unexpected. Resetting data.")
            return fallback
    except (json.JSONDecodeError, OSError):
        print(f"Warning: '{path}' was empty or corrupted. Resetting data.")
        return fallback


def save_json_file(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def load_expenses():
    return load_json_file(EXPENSES_FILE, list, [])


def save_expenses(expenses):
    save_json_file(EXPENSES_FILE, expenses)


def load_budgets():
    return load_json_file(BUDGET_FILE, dict, {})


def save_budgets(budgets):
    save_json_file(BUDGET_FILE, budgets)


def load_users():
    return load_json_file(USERS_FILE, list, [])


def save_users(users):
    save_json_file(USERS_FILE, users)


def load_settings():
    return load_json_file(SETTINGS_FILE, dict, {})


def save_settings(settings):
    save_json_file(SETTINGS_FILE, settings)


def save_categories(categories):
    sorted_list = sort_categories(categories)
    categories[:] = sorted_list
    save_json_file(CATEGORIES_FILE, sorted_list)


def load_categories():
    if not os.path.exists(CATEGORIES_FILE):
        defaults = sort_categories(DEFAULT_CATEGORIES)
        save_categories(defaults)
        return defaults
    data = load_json_file(CATEGORIES_FILE, list, None)
    if data is None:
        defaults = sort_categories(DEFAULT_CATEGORIES)
        save_categories(defaults)
        return defaults
    sorted_cats = sort_categories(list(data) + DEFAULT_CATEGORIES)
    if sorted_cats != data:
        save_categories(sorted_cats)
    return sorted_cats


def parse_expense_date(item):
    date_text = item.get("timestamp", "")
    try:
        return datetime.strptime(date_text, TIMESTAMP_FORMAT)
    except (ValueError, TypeError):
        return None


def generate_transaction_id(expenses, dt=None):
    if dt is None:
        dt = datetime.now(IST)
    prefix = f"TXN-{dt.strftime('%Y%m%d')}-"
    max_seq = 0
    for item in expenses:
        existing_id = str(item.get("id", ""))
        if existing_id.startswith(prefix):
            suffix = existing_id[len(prefix):]
            if suffix.isdigit():
                max_seq = max(max_seq, int(suffix))
    return f"{prefix}{max_seq + 1:03d}"


def generate_user_id(users, role):
    tag = "ADM" if role == ROLE_ADMIN else "USR"
    prefix = f"{tag}-{datetime.now(IST).strftime('%Y%m%d')}-"
    max_seq = 0
    for user in users:
        existing_id = str(user.get("user_id", ""))
        if existing_id.startswith(prefix):
            suffix = existing_id[len(prefix):]
            if suffix.isdigit():
                max_seq = max(max_seq, int(suffix))
    return f"{prefix}{max_seq + 1:03d}"


def migrate_legacy_data(expenses, budgets, admin_user):
    expenses_changed = False
    for item in expenses:
        if not item.get("id"):
            dt = parse_expense_date(item) or datetime.now(IST)
            item["id"] = generate_transaction_id(expenses, dt)
            expenses_changed = True
        canonical = format_category_name(item.get("category", LAST_CATEGORY)) or LAST_CATEGORY
        if item.get("category") != canonical:
            item["category"] = canonical
            expenses_changed = True
        if not item.get("status"):
            item["status"] = STATUS_PENDING
            expenses_changed = True
        if not item.get("user_id"):
            item["user_id"] = admin_user["user_id"]
            item["owner_name"] = admin_user["name"]
            item["owner_username"] = admin_user["username"]
            expenses_changed = True
        if "admin_note" not in item:
            item["admin_note"] = ""
            expenses_changed = True
    if expenses_changed:
        save_expenses(expenses)

    budgets_changed = False
    for key in list(budgets.keys()):
        if key == "overall":
            continue
        canonical = format_category_name(key)
        if canonical and canonical != key:
            value = budgets.pop(key)
            if canonical not in budgets:
                budgets[canonical] = value
            budgets_changed = True
    if budgets_changed:
        save_budgets(budgets)


def sync_categories_from_expenses(expenses, categories):
    original = list(categories)
    merged = sort_categories(list(categories) + [item.get("category", "") for item in expenses])
    if merged != original:
        save_categories(merged)
        categories[:] = merged


# --- Authentication & Accounts ---

def email_exists(users, email, exclude_user_id=None):
    target = email.lower()
    return any(
        u.get("email", "").lower() == target and u.get("user_id") != exclude_user_id
        for u in users
    )


def username_exists(users, username, exclude_user_id=None):
    target = username.lower()
    return any(
        u.get("username", "").lower() == target and u.get("user_id") != exclude_user_id
        for u in users
    )


def get_company_name(settings, users):
    if settings.get("company_name"):
        return settings["company_name"]
    for user in users:
        if user.get("role") == ROLE_ADMIN and user.get("company"):
            return user["company"]
    return "My Company"


def setup_admin(users, settings, budgets):
    print(f"\n=== First-Time Setup: {APP_NAME} v{APP_VERSION} ===")
    print("Create the administrator account and company workspace.")

    company_name = ""
    while not company_name:
        company_name = input("Company Name: ").strip()
        if not company_name:
            print("Company name cannot be empty.")

    full_name = ""
    while not full_name:
        full_name = input("Admin Full Name: ").strip()
        if not full_name:
            print("Name cannot be empty.")

    while True:
        valid, result = validate_email(input("Admin Email ID: "))
        if not valid:
            print(result)
            continue
        if email_exists(users, result):
            print("An account with this email already exists.")
            continue
        email = result
        break

    while True:
        valid, result = validate_username(input("Admin Username: "))
        if not valid:
            print(result)
            continue
        if username_exists(users, result):
            print("That username is already taken.")
            continue
        username = result
        break

    print("Password rules: 8+ chars, uppercase, lowercase, number, special char (e.g. @).")
    password = prompt_new_password("Admin Password: ")
    if password is None:
        return None

    budget_raw = input("Company monthly budget in ₹ (press Enter to skip): ").strip()
    if budget_raw:
        try:
            limit = float(budget_raw)
            if limit > 0:
                budgets["overall"] = limit
                save_budgets(budgets)
            else:
                print("Budget must be greater than zero. Skipping.")
        except ValueError:
            print("Invalid budget amount. Skipping.")

    admin = {
        "user_id": generate_user_id(users, ROLE_ADMIN),
        "name": full_name,
        "username": username,
        "email": email,
        "password_hash": hash_password(password),
        "role": ROLE_ADMIN,
        "company": company_name,
        "registered_on": datetime.now(IST).strftime(TIMESTAMP_FORMAT),
    }
    users.append(admin)
    save_users(users)
    settings["company_name"] = company_name
    save_settings(settings)

    print(f"\nAdmin account created for {company_name} ({admin['username']}).")
    return admin


def register_employee(users, settings):
    company_name = get_company_name(settings, users)
    print(f"\n--- Register for {company_name} ---")

    full_name = ""
    while not full_name:
        full_name = input("Full Name (press Enter to cancel): ").strip()
        if not full_name:
            print("Registration cancelled.")
            return None

    while True:
        valid, result = validate_email(input("Email ID: "))
        if not valid:
            print(result)
            continue
        if email_exists(users, result):
            print("An account with this email ID already exists.")
            continue
        email = result
        break

    while True:
        valid, result = validate_username(input("Username: "))
        if not valid:
            print(result)
            continue
        if username_exists(users, result):
            print("That username is already taken.")
            continue
        username = result
        break

    print("Password rules: 8+ chars, uppercase, lowercase, number, special char (e.g. @).")
    password = prompt_new_password("Create Password: ")
    if password is None:
        print("Registration cancelled.")
        return None

    new_user = {
        "user_id": generate_user_id(users, ROLE_EMPLOYEE),
        "name": full_name,
        "username": username,
        "email": email,
        "password_hash": hash_password(password),
        "role": ROLE_EMPLOYEE,
        "company": company_name,
        "registered_on": datetime.now(IST).strftime(TIMESTAMP_FORMAT),
    }
    users.append(new_user)
    save_users(users)
    print(f"\nRegistered successfully! Welcome, {new_user['name']} ({new_user['user_id']}).")
    return new_user


def sign_in_employee(users):
    print("\n--- Employee Sign In ---")
    for attempt in range(3):
        username = input("Username: ").strip()
        email = input("Email ID: ").strip().lower()
        password = read_secret("Password: ")

        matched = None
        for user in users:
            if (
                user.get("username", "").lower() == username.lower()
                and user.get("email", "").lower() == email
                and verify_password(password, user.get("password_hash", ""))
            ):
                matched = user
                break

        if matched:
            if matched.get("role") == ROLE_ADMIN:
                print("Use Admin Sign In to access the administrator portal.")
                return None
            print(f"\nWelcome back, {matched['name']}.")
            return matched

        remaining = 2 - attempt
        if remaining > 0:
            print(f"Invalid credentials. {remaining} attempt(s) left.")
        else:
            print("Too many failed attempts. Returning to main menu.")
    return None


def admin_sign_in(users):
    print("\n--- Admin Sign In ---")
    for attempt in range(3):
        username = input("Admin Username: ").strip()
        password = read_secret("Admin Password: ")

        matched = None
        for user in users:
            if (
                user.get("username", "").lower() == username.lower()
                and verify_password(password, user.get("password_hash", ""))
            ):
                matched = user
                break

        if matched and matched.get("role") == ROLE_ADMIN:
            print(f"\nAdmin access granted. Welcome, {matched['name']}.")
            return matched
        if matched and matched.get("role") != ROLE_ADMIN:
            print("Access denied. Administrator credentials required.")
            return None

        remaining = 2 - attempt
        if remaining > 0:
            print(f"Invalid admin credentials. {remaining} attempt(s) left.")
        else:
            print("Too many failed attempts. Returning to main menu.")
    return None


def show_about():
    print(f"\n=== About {APP_NAME} v{APP_VERSION} ===")
    print("A role-based command-line expense tracker built with Python.")
    print("Employees register securely, submit expenses with bill photos,")
    print("and track Pending, Approved, Encashed, and Rejected statuses.")
    print("Administrators oversee company budgets, registered users,")
    print("approvals, encashment, reports, CSV exports, and charts.")
    print("Timezone: IST (UTC+05:30)")


def view_profile(user):
    print("\n--- My Profile ---")
    print(f"User ID       : {user['user_id']}")
    print(f"Full Name     : {user['name']}")
    print(f"Username      : {user['username']}")
    print(f"Email ID      : {user['email']}")
    print(f"Company       : {user.get('company', 'N/A')}")
    print(f"Role          : {user['role'].title()}")
    print(f"Registered On : {user.get('registered_on', 'N/A')}")


def update_profile(user, users):
    print("\n--- Update Profile ---")
    print("Press Enter to keep the current value.")
    new_name = input(f"Full Name (current '{user['name']}'): ").strip()
    if new_name:
        user["name"] = new_name

    new_email_raw = input(f"Email ID (current '{user['email']}'): ").strip()
    if new_email_raw:
        valid, result = validate_email(new_email_raw)
        if not valid:
            print(result)
        elif email_exists(users, result, exclude_user_id=user["user_id"]):
            print("That email ID is already in use by another account.")
        else:
            user["email"] = result

    save_users(users)
    print("Profile updated.")


def change_password(user, users):
    print("\n--- Change Password ---")
    current_pwd = read_secret("Current Password: ")
    if not verify_password(current_pwd, user.get("password_hash", "")):
        print("Current password is incorrect.")
        return
    print("Password rules: 8+ chars, uppercase, lowercase, number, special char (e.g. @).")
    new_pwd = prompt_new_password("New Password: ")
    if new_pwd is None:
        print("Password change cancelled.")
        return
    user["password_hash"] = hash_password(new_pwd)
    save_users(users)
    print("Password changed successfully.")


# --- Input & Lookup Helpers ---

def choose_option(title, options_dict):
    while True:
        print(f"\n{title}:")
        for key, name in options_dict.items():
            print(f"{key}. {name}")
        choice = input(f"Choose (1-{len(options_dict)}): ").strip()
        if choice in options_dict:
            return options_dict[choice]
        print(f"Invalid choice. Enter a number from 1 to {len(options_dict)}.")


def add_new_category(categories):
    raw_name = input("Enter new category name (press Enter to cancel): ")
    name = format_category_name(raw_name)
    if not name:
        print("Cancelled.")
        return None
    if name.isdigit():
        print("Category name cannot be only numbers.")
        return None
    if len(name) > 30:
        print("Category name must be 30 characters or fewer.")
        return None

    existing_lower = {cat.lower(): cat for cat in categories}
    if name.lower() in existing_lower:
        existing_name = existing_lower[name.lower()]
        print(f"Category '{existing_name}' already exists.")
        return existing_name

    categories.append(name)
    save_categories(categories)
    print(f"Added category '{name}'.")
    return name


def choose_category(categories, title="Select Category", allow_add=True):
    while True:
        categories[:] = sort_categories(categories)
        print(f"\n{title}:")
        for idx, name in enumerate(categories, start=1):
            print(f"{idx}. {name}")
        add_option_num = len(categories) + 1
        max_choice = add_option_num if allow_add else len(categories)
        if allow_add:
            print(f"{add_option_num}. + Add New Category")

        choice = input(f"Choose (1-{max_choice}): ").strip()
        if choice.isdigit():
            num = int(choice)
            if 1 <= num <= len(categories):
                return categories[num - 1]
            if allow_add and num == add_option_num:
                new_cat = add_new_category(categories)
                if new_cat:
                    return new_cat
                continue
        print(f"Invalid choice. Enter a number from 1 to {max_choice}.")


def get_positive_amount(prompt_text):
    try:
        amount = float(input(prompt_text))
    except ValueError:
        print("Invalid amount. Enter numbers only.")
        return None
    if amount <= 0:
        print("Amount must be greater than zero.")
        return None
    return amount


def find_expense_by_query(expense_list, query):
    cleaned = query.strip()
    for item in expense_list:
        if str(item.get("id", "")).upper() == cleaned.upper():
            return item
    if cleaned.isdigit():
        num = int(cleaned)
        if 1 <= num <= len(expense_list):
            return expense_list[num - 1]
    return None


def get_user_expenses(all_expenses, user_id):
    return [item for item in all_expenses if item.get("user_id") == user_id]


def is_current_month(item):
    dt = parse_expense_date(item)
    if dt is None:
        return False
    now = datetime.now(IST)
    return dt.year == now.year and dt.month == now.month


# --- Calculations ---

def get_month_budget_metrics(expenses, year, month, categories):
    all_cats = sort_categories(list(categories) + [normalize_category(item, categories) for item in expenses])
    committed = 0.0
    pending = 0.0
    encashed = 0.0
    rejected = 0.0
    by_cat_committed = {name: 0.0 for name in all_cats}
    by_cat_pending = {name: 0.0 for name in all_cats}

    for item in expenses:
        dt = parse_expense_date(item)
        if dt is None or dt.year != year or dt.month != month:
            continue
        status = normalize_status(item)
        cat = normalize_category(item, categories)
        amt = item["amount"]

        if status in (STATUS_APPROVED, STATUS_ENCASHED):
            committed += amt
            by_cat_committed[cat] = by_cat_committed.get(cat, 0.0) + amt
            if status == STATUS_ENCASHED:
                encashed += amt
        elif status == STATUS_PENDING:
            pending += amt
            by_cat_pending[cat] = by_cat_pending.get(cat, 0.0) + amt
        elif status == STATUS_REJECTED:
            rejected += amt

    return {
        "committed": committed,
        "pending": pending,
        "encashed": encashed,
        "rejected": rejected,
        "total_claimed": committed + pending + rejected,
        "by_cat_committed": by_cat_committed,
        "by_cat_pending": by_cat_pending,
    }


def get_breakdowns(expense_list, categories):
    all_cats = sort_categories(list(categories) + [normalize_category(item, categories) for item in expense_list])
    category_totals = {name: 0.0 for name in all_cats}

    sorted_payments = sorted(PAYMENT_METHODS.values(), key=str.lower)
    payment_totals = {name: 0.0 for name in sorted_payments}
    payment_totals["N/A"] = 0.0

    status_totals = {name: 0.0 for name in ALL_STATUSES}
    grand_total = 0.0

    for item in expense_list:
        cat = normalize_category(item, categories)
        category_totals[cat] = category_totals.get(cat, 0.0) + item["amount"]

        pm = item.get("payment_method", "N/A")
        if pm in payment_totals:
            payment_totals[pm] += item["amount"]
        else:
            payment_totals["N/A"] += item["amount"]

        status = normalize_status(item)
        status_totals[status] = status_totals.get(status, 0.0) + item["amount"]
        grand_total += item["amount"]

    return category_totals, payment_totals, status_totals, grand_total


# --- Receipt Handlers ---

def attach_receipt(txn_id):
    os.makedirs(RECEIPTS_DIR, exist_ok=True)
    try:
        from google.colab import files
        print("\nUpload your bill photo below:")
        uploaded = files.upload()
        if not uploaded:
            print("No file selected.")
            return None

        source_file = list(uploaded.keys())[0]
        if len(uploaded) > 1:
            print("Multiple files selected. Attaching the first file only.")
        _, ext = os.path.splitext(source_file)
        ext = ext.lower()
        if ext not in ALLOWED_RECEIPT_EXTS:
            print(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_RECEIPT_EXTS))}")
            return None

        dest_path = os.path.join(RECEIPTS_DIR, f"{txn_id}{ext}")
        shutil.move(source_file, dest_path)
        print(f"Bill photo saved to '{dest_path}'.")
        return dest_path

    except ImportError:
        raw_path = input("Enter path to bill photo (press Enter to cancel): ").strip()
        source_path = raw_path.strip('"').strip("'")
        if not source_path:
            print("Cancelled.")
            return None
        if not os.path.exists(source_path):
            print("File not found.")
            return None

        _, ext = os.path.splitext(source_path)
        ext = ext.lower()
        if ext not in ALLOWED_RECEIPT_EXTS:
            print(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_RECEIPT_EXTS))}")
            return None

        dest_path = os.path.join(RECEIPTS_DIR, f"{txn_id}{ext}")
        shutil.copy2(source_path, dest_path)
        print(f"Bill photo saved to '{dest_path}'.")
        return dest_path


def view_receipt_photo(visible_expenses, categories, show_user=False):
    if not visible_expenses:
        print("No expenses recorded yet.")
        return

    with_receipts = [item for item in visible_expenses if item.get("receipt_path")]
    if not with_receipts:
        print("No expenses have a bill photo attached.")
        return

    print_expenses_table(with_receipts, categories, "Expenses with Bill Photos", show_user=show_user)
    query = input("\nEnter Transaction ID or row number (0 to cancel): ").strip()
    if query == "0":
        return

    target = find_expense_by_query(with_receipts, query)
    if target is None:
        print("Transaction not found.")
        return

    receipt_path = target.get("receipt_path")
    if not os.path.exists(receipt_path):
        print(f"File missing at '{receipt_path}'.")
        return

    print(
        f"\nBill for {target['id']} | {normalize_status(target)} | "
        f"{target.get('description', 'No description')} | ₹{target['amount']:.2f}"
    )
    _, ext = os.path.splitext(receipt_path)
    if ext.lower() in INLINE_IMAGE_EXTS:
        try:
            from IPython.display import Image, display
            display(Image(filename=receipt_path, width=500))
        except ImportError:
            print(f"Saved at: {os.path.abspath(receipt_path)}")
    else:
        print(f"Saved at: {os.path.abspath(receipt_path)}")


# --- Display & Period Selection ---

def print_expenses_table(expense_list, categories, title="Expenses", show_user=False):
    print(f"\n--- {title} ---")
    if show_user:
        header = (
            f"{'No.':<3} | {'Txn ID':<16} | {'User':<12} | {'Date & Time':<20} | "
            f"{'Category':<13} | {'Pay':<4} | {'Status':<8} | {'Bill':<4} | "
            f"{'Description':<15} | {'Amount':>12}"
        )
    else:
        header = (
            f"{'No.':<3} | {'Txn ID':<16} | {'Date & Time':<20} | "
            f"{'Category':<14} | {'Pay':<4} | {'Status':<8} | {'Bill':<4} | "
            f"{'Description':<18} | {'Amount':>12}"
        )
    divider = "-" * len(header)
    label_width = len(header) - 3 - 12
    print(header)
    print(divider)

    total = 0.0
    for idx, item in enumerate(expense_list, start=1):
        txn_id = str(item.get("id", "N/A"))[:16]
        date_text = str(item.get("timestamp", "No date"))[:20]

        cat_limit = 13 if show_user else 14
        category = normalize_category(item, categories)
        if len(category) > cat_limit:
            category = category[:cat_limit - 3] + "..."

        payment = str(item.get("payment_method", "N/A"))[:4]
        status = normalize_status(item)[:8]

        receipt_path = item.get("receipt_path")
        if not receipt_path:
            bill_status = "No"
        elif os.path.exists(receipt_path):
            bill_status = "Yes"
        else:
            bill_status = "Miss"

        desc_limit = 15 if show_user else 18
        desc = str(item.get("description", "No description"))
        if len(desc) > desc_limit:
            desc = desc[:desc_limit - 3] + "..."
        amount_str = f"₹{item['amount']:.2f}"

        if show_user:
            owner = str(item.get("owner_username", "N/A"))[:12]
            print(
                f"{idx:<3} | {txn_id:<16} | {owner:<12} | {date_text:<20} | "
                f"{category:<13} | {payment:<4} | {status:<8} | {bill_status:<4} | "
                f"{desc:<15} | {amount_str:>12}"
            )
        else:
            print(
                f"{idx:<3} | {txn_id:<16} | {date_text:<20} | "
                f"{category:<14} | {payment:<4} | {status:<8} | {bill_status:<4} | "
                f"{desc:<18} | {amount_str:>12}"
            )
        total += item["amount"]

    print(divider)
    total_str = f"₹{total:.2f}"
    print(f"{'Total':<{label_width}} | {total_str:>12}")

    notes = [item for item in expense_list if item.get("admin_note")]
    if notes:
        print("\nAdmin Notes:")
        for item in notes:
            print(f"- {item['id']} ({normalize_status(item)}): {item['admin_note']}")


def print_breakdown(title, totals_dict, grand_total):
    print(f"\n--- {title} ---")
    label_width = max([15] + [len(str(name)) for name in totals_dict])
    for name, val in totals_dict.items():
        if name == "N/A" and val == 0:
            continue
        pct = (val / grand_total * 100) if grand_total > 0 else 0.0
        print(f"{name:<{label_width}}: ₹{val:>11.2f}  ({pct:5.1f}%)")
    print("-" * (label_width + 24))
    total_pct = 100.0 if grand_total > 0 else 0.0
    print(f"{'Total':<{label_width}}: ₹{grand_total:>11.2f}  ({total_pct:5.1f}%)")


def print_budget_line(label, committed, limit, pending=0.0, label_width=15):
    remaining = limit - committed
    percent = (committed / limit) * 100
    if percent >= 100:
        status = f"OVER by ₹{abs(remaining):.2f}"
    elif percent >= 80:
        status = f"WARNING - {percent:.1f}% used, ₹{remaining:.2f} left"
    else:
        status = f"On track - {percent:.1f}% used, ₹{remaining:.2f} left"
    pending_note = f" | Pending: ₹{pending:.2f}" if pending > 0 else ""
    print(f"{label:<{label_width}}: ₹{committed:.2f} / ₹{limit:.2f}  |  {status}{pending_note}")


def print_budget_section(all_expenses, budgets, categories, year, month, label):
    metrics = get_month_budget_metrics(all_expenses, year, month, categories)
    ordered_cats = [cat for cat in sort_categories(categories) if cat in budgets]
    budget_labels = (["Overall"] if "overall" in budgets else []) + ordered_cats
    b_width = max([15] + [len(lbl) for lbl in budget_labels])

    print(f"\n--- Company Budget vs Actual: {label} ---")
    if "overall" in budgets:
        print_budget_line("Overall", metrics["committed"], budgets["overall"], metrics["pending"], b_width)
    for cat in ordered_cats:
        print_budget_line(
            cat,
            metrics["by_cat_committed"].get(cat, 0.0),
            budgets[cat],
            metrics["by_cat_pending"].get(cat, 0.0),
            b_width,
        )
    print(
        f"Encashed: ₹{metrics['encashed']:.2f} | "
        f"Pending: ₹{metrics['pending']:.2f} | "
        f"Rejected: ₹{metrics['rejected']:.2f} | "
        f"Total Claimed: ₹{metrics['total_claimed']:.2f}"
    )


def check_company_budget_alert(all_expenses, budgets, categories, category, year, month):
    if not budgets:
        return
    metrics = get_month_budget_metrics(all_expenses, year, month, categories)

    overall_limit = budgets.get("overall")
    if overall_limit and overall_limit > 0:
        pct = (metrics["committed"] / overall_limit) * 100
        if pct >= 100:
            print(f"ALERT: Company monthly budget exceeded (₹{metrics['committed']:.2f} / ₹{overall_limit:.2f}).")
        elif pct >= 80:
            print(f"WARNING: {pct:.1f}% of company monthly budget committed (₹{overall_limit - metrics['committed']:.2f} left).")

    if category and category in budgets and budgets[category] > 0:
        cat_used = metrics["by_cat_committed"].get(category, 0.0)
        cat_limit = budgets[category]
        pct = (cat_used / cat_limit) * 100
        if pct >= 100:
            print(f"ALERT: {category} monthly budget exceeded (₹{cat_used:.2f} / ₹{cat_limit:.2f}).")
        elif pct >= 80:
            print(f"WARNING: {pct:.1f}% of {category} budget committed (₹{cat_limit - cat_used:.2f} left).")


def select_date_range(expense_list, title="Select Period"):
    now = datetime.now(IST)
    print(f"\n--- {title} ---")
    print("1. Today")
    print("2. Current Month")
    print("3. Specific Month and Year")
    print("4. Custom Date Range")
    print("5. All Time")

    choice = input("Choose period (1-5): ").strip()

    if choice == "1":
        today = now.date()
        filtered = [
            item for item in expense_list
            if (dt := parse_expense_date(item)) is not None and dt.date() == today
        ]
        return filtered, f"Today - {today.strftime('%d-%b-%Y')}", None

    if choice == "2":
        filtered = [
            item for item in expense_list
            if (dt := parse_expense_date(item)) is not None
            and dt.year == now.year and dt.month == now.month
        ]
        return filtered, now.strftime("%B %Y"), (now.year, now.month)

    if choice == "3":
        raw = input("Enter month and year (MM-YYYY): ").strip()
        try:
            target = datetime.strptime(raw, "%m-%Y")
        except ValueError:
            print("Invalid format. Use MM-YYYY.")
            return None, None, None
        filtered = [
            item for item in expense_list
            if (dt := parse_expense_date(item)) is not None
            and dt.year == target.year and dt.month == target.month
        ]
        return filtered, target.strftime("%B %Y"), (target.year, target.month)

    if choice == "4":
        start_raw = input("Start date (DD-MM-YYYY): ").strip()
        end_raw = input("End date (DD-MM-YYYY): ").strip()
        try:
            start_date = datetime.strptime(start_raw, "%d-%m-%Y").date()
            end_date = datetime.strptime(end_raw, "%d-%m-%Y").date()
        except ValueError:
            print("Invalid format. Use DD-MM-YYYY.")
            return None, None, None
        if start_date > end_date:
            print("Start date cannot be after end date.")
            return None, None, None
        filtered = [
            item for item in expense_list
            if (dt := parse_expense_date(item)) is not None
            and start_date <= dt.date() <= end_date
        ]
        label = f"{start_date.strftime('%d-%b-%Y')} to {end_date.strftime('%d-%b-%Y')}"
        return filtered, label, None

    if choice == "5":
        return list(expense_list), "All Time", None

    print("Invalid choice.")
    return None, None, None


# --- Export & Visualization ---

def export_expenses_csv(expense_list, output_file, categories, is_admin=False):
    with open(output_file, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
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
                normalize_category(item, categories),
                item.get("payment_method", "N/A"),
                normalize_status(item),
                item.get("description", "No description"),
                f"{item['amount']:.2f}",
                item.get("receipt_path") or "",
                item.get("reviewed_by") or "",
                item.get("approved_on") or "",
                item.get("encashed_on") or "",
                item.get("admin_note") or "",
            ])
            writer.writerow(row)
    print(f"Exported {len(expense_list)} expenses to '{output_file}'.")


def plot_expenses_chart(expense_list, period_label, output_file, categories, title_prefix="Spending Breakdown"):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed. Install it with: pip install matplotlib")
        return

    category_totals, _, _, grand_total = get_breakdowns(expense_list, categories)
    if grand_total <= 0:
        print("No spending amounts to plot for this period.")
        return

    labels = list(category_totals.keys())
    values = list(category_totals.values())
    colors = [
        "#BAB0AC" if lbl == LAST_CATEGORY else CHART_COLORS[i % len(CHART_COLORS)]
        for i, lbl in enumerate(labels)
    ]

    fig_width = min(16, max(11, 7 + len(labels) * 0.6))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(fig_width, 4.8))
    fig.suptitle(f"{title_prefix} - {period_label}", fontsize=14, fontweight="bold")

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
            f"Rs. {val:.0f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax1.set_ylim(0, max(values) * 1.2)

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

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(output_file, dpi=150, bbox_inches="tight")
    plt.show()
    plt.close()
    print(f"Chart saved to '{output_file}'.")


# --- Shared Expense, Report & Category Actions ---

def add_expense(all_expenses, current_user, categories):
    amount = get_positive_amount("Amount in ₹: ")
    if amount is None:
        return

    category = choose_category(categories)
    payment_method = choose_option("Select Payment Method", PAYMENT_METHODS)

    description = input("Description (press Enter to skip): ").strip()
    if not description:
        description = "No description"

    now = datetime.now(IST)
    timestamp = now.strftime(TIMESTAMP_FORMAT)
    txn_id = generate_transaction_id(all_expenses, now)

    receipt_path = None
    if input("Attach bill photo? (y/n): ").strip().lower() == "y":
        receipt_path = attach_receipt(txn_id)

    expense = {
        "id": txn_id,
        "user_id": current_user["user_id"],
        "owner_name": current_user["name"],
        "owner_username": current_user["username"],
        "timestamp": timestamp,
        "amount": amount,
        "category": category,
        "payment_method": payment_method,
        "description": description,
        "receipt_path": receipt_path,
        "status": STATUS_PENDING,
        "approved_on": None,
        "encashed_on": None,
        "reviewed_by": None,
        "admin_note": "",
    }

    all_expenses.append(expense)
    save_expenses(all_expenses)
    bill_note = " | Bill attached" if receipt_path else ""
    print(f"Submitted [{txn_id}]: ₹{amount:.2f} | {category} | {payment_method} | Status: {STATUS_PENDING}{bill_note}")


def edit_or_delete_own_expense(all_expenses, current_user, categories):
    editable = [
        item for item in get_user_expenses(all_expenses, current_user["user_id"])
        if normalize_status(item) in (STATUS_PENDING, STATUS_REJECTED)
    ]
    if not editable:
        print("No pending or rejected expenses available to edit or delete.")
        return

    print_expenses_table(editable, categories, "Editable Expenses", show_user=False)
    query = input("\nEnter Transaction ID or row number (0 to cancel): ").strip()
    if query == "0":
        return

    target = find_expense_by_query(editable, query)
    if target is None:
        print("Transaction not found.")
        return

    action = input(f"Selected {target['id']} | ₹{target['amount']:.2f}. Enter E to edit or D to delete: ").strip().upper()
    if action == "D":
        if input(f"Delete {target['id']}? (y/n): ").strip().lower() == "y":
            old_receipt = target.get("receipt_path")
            if old_receipt and os.path.exists(old_receipt):
                try:
                    os.remove(old_receipt)
                except OSError:
                    pass
            all_expenses.remove(target)
            save_expenses(all_expenses)
            print("Expense deleted.")
        else:
            print("Delete cancelled.")

    elif action == "E":
        print("\nPress Enter to keep the current value.")
        new_amt_raw = input(f"New amount (current ₹{target['amount']:.2f}): ").strip()
        if new_amt_raw:
            try:
                new_amt = float(new_amt_raw)
                if new_amt > 0:
                    target["amount"] = new_amt
                else:
                    print("Amount must be greater than zero. Keeping current amount.")
            except ValueError:
                print("Invalid amount. Keeping current amount.")

        current_cat = normalize_category(target, categories)
        if input(f"Change category '{current_cat}'? (y/n): ").strip().lower() == "y":
            target["category"] = choose_category(categories, "Select New Category")

        current_pm = target.get("payment_method", "N/A")
        if input(f"Change payment method '{current_pm}'? (y/n): ").strip().lower() == "y":
            target["payment_method"] = choose_option("Select New Payment Method", PAYMENT_METHODS)

        new_desc = input(f"New description (current '{target.get('description', 'No description')}'): ").strip()
        if new_desc:
            target["description"] = new_desc

        if input("Add or replace bill photo? (y/n): ").strip().lower() == "y":
            old_receipt = target.get("receipt_path")
            new_receipt = attach_receipt(target["id"])
            if new_receipt:
                if old_receipt and old_receipt != new_receipt and os.path.exists(old_receipt):
                    try:
                        os.remove(old_receipt)
                    except OSError:
                        pass
                target["receipt_path"] = new_receipt

        if normalize_status(target) == STATUS_REJECTED:
            target["status"] = STATUS_PENDING
            target["admin_note"] = ""
            print("Resubmitted with status Pending for admin review.")

        save_expenses(all_expenses)
        print(f"Updated {target['id']}.")
    else:
        print("Action cancelled.")


def generate_report(visible_expenses, all_expenses, budgets, categories, is_admin=False):
    if not visible_expenses:
        print("No expenses recorded yet.")
        return

    filtered, period_label, month_info = select_date_range(visible_expenses, "Select Report Period")
    if filtered is None:
        return

    print("\n--- Select Report Type ---")
    print("1. Complete Report")
    print("2. Category Summary")
    print("3. Payment Method Summary")
    print("4. Status Summary")
    if is_admin:
        print("5. Employee Summary")
        print("6. Transaction Table")
        print("7. Budget vs Actual")
        valid_choices = {"1", "2", "3", "4", "5", "6", "7"}
        report_type = input("Choose report type (1-7): ").strip()
    else:
        print("5. Transaction Table")
        valid_choices = {"1", "2", "3", "4", "5"}
        report_type = input("Choose report type (1-5): ").strip()

    if report_type not in valid_choices:
        print("Invalid report type.")
        return

    if not filtered and not (is_admin and report_type == "7"):
        print(f"No expenses found for: {period_label}.")
        return

    category_totals, payment_totals, status_totals, grand_total = get_breakdowns(filtered, categories)

    if report_type == "1":
        count = len(filtered)
        avg_spend = grand_total / count
        highest = max(filtered, key=lambda x: x["amount"])
        lowest = min(filtered, key=lambda x: x["amount"])
        bills_attached = sum(1 for x in filtered if x.get("receipt_path"))

        header_title = "COMPANY EXPENSE REPORT" if is_admin else "MY EXPENSE REPORT"
        print("\n==========================================")
        print(f"  {header_title}: {period_label}")
        print("==========================================")
        print(f"Transactions   : {count}")
        print(f"Total Claimed  : ₹{grand_total:.2f}")
        print(f"Average Expense: ₹{avg_spend:.2f}")
        print(f"Highest        : ₹{highest['amount']:.2f} | {highest['id']} | {highest.get('description', 'No description')}")
        print(f"Lowest         : ₹{lowest['amount']:.2f} | {lowest['id']} | {lowest.get('description', 'No description')}")
        print(f"Bills Attached : {bills_attached} / {count}")

        print_breakdown("Summary by Category", category_totals, grand_total)
        print_breakdown("Summary by Payment Method", payment_totals, grand_total)
        print_breakdown("Summary by Status", status_totals, grand_total)
        if is_admin and month_info and budgets:
            print_budget_section(all_expenses, budgets, categories, month_info[0], month_info[1], period_label)
        print_expenses_table(filtered, categories, f"Transactions - {period_label}", show_user=is_admin)

    elif report_type == "2":
        print_breakdown(f"Category Summary - {period_label}", category_totals, grand_total)

    elif report_type == "3":
        print_breakdown(f"Payment Method Summary - {period_label}", payment_totals, grand_total)

    elif report_type == "4":
        print_breakdown(f"Status Summary - {period_label}", status_totals, grand_total)

    elif is_admin and report_type == "5":
        by_employee = {}
        for item in filtered:
            key = item.get("owner_username", "Unknown")
            by_employee[key] = by_employee.get(key, 0.0) + item["amount"]
        sorted_emp = dict(sorted(by_employee.items(), key=lambda pair: pair[0].lower()))
        print_breakdown(f"Employee Summary - {period_label}", sorted_emp, grand_total)

    elif (not is_admin and report_type == "5") or (is_admin and report_type == "6"):
        print_expenses_table(filtered, categories, f"Transactions - {period_label}", show_user=is_admin)

    elif is_admin and report_type == "7":
        if not budgets:
            print("No company budgets set yet.")
            return
        if month_info:
            y, m = month_info
            target_label = period_label
        else:
            now = datetime.now(IST)
            y, m = now.year, now.month
            target_label = now.strftime("%B %Y")
            print(f"\nShowing {target_label} against saved monthly limits.")
        print_budget_section(all_expenses, budgets, categories, y, m, target_label)

    if filtered:
        slug = sanitize_filename(period_label)
        prefix = "company" if is_admin else "my"
        if input("\nExport this report to CSV? (y/n): ").strip().lower() == "y":
            export_expenses_csv(
                filtered,
                os.path.join(BASE_DIR, f"{prefix}_report_{slug}.csv"),
                categories,
                is_admin=is_admin,
            )
        if input("Show and save spending chart? (y/n): ").strip().lower() == "y":
            chart_title = "Company Spending" if is_admin else "My Spending"
            plot_expenses_chart(
                filtered,
                period_label,
                os.path.join(BASE_DIR, f"{prefix}_chart_{slug}.png"),
                categories,
                title_prefix=chart_title,
            )


def filter_and_search(visible_expenses, categories, is_admin=False, users=None):
    if not visible_expenses:
        print("No expenses recorded yet.")
        return

    print("\n--- Filter and Search ---")
    print("1. Current Month")
    print("2. By Category")
    print("3. By Payment Method")
    print("4. By Status")
    print("5. Search by Keyword")
    print("6. Search by Transaction ID")
    if is_admin:
        print("7. By Employee")
        choice = input("Choose (1-7): ").strip()
    else:
        choice = input("Choose (1-6): ").strip()

    if choice == "1":
        filtered = [item for item in visible_expenses if is_current_month(item)]
        label = datetime.now(IST).strftime("%B %Y")
    elif choice == "2":
        selected_cat = choose_category(categories, "Select Category", allow_add=False)
        filtered = [item for item in visible_expenses if normalize_category(item, categories) == selected_cat]
        label = f"Category: {selected_cat}"
    elif choice == "3":
        selected_pm = choose_option("Select Payment Method", PAYMENT_METHODS)
        filtered = [item for item in visible_expenses if item.get("payment_method", "N/A") == selected_pm]
        label = f"Payment Method: {selected_pm}"
    elif choice == "4":
        status_opts = {str(i): s for i, s in enumerate(ALL_STATUSES, start=1)}
        selected_status = choose_option("Select Status", status_opts)
        filtered = [item for item in visible_expenses if normalize_status(item) == selected_status]
        label = f"Status: {selected_status}"
    elif choice == "5":
        keyword = input("Enter keyword: ").strip().lower()
        if not keyword:
            print("Keyword cannot be empty.")
            return
        filtered = [
            item for item in visible_expenses
            if keyword in str(item.get("description", "")).lower()
        ]
        label = f"Keyword: {keyword}"
    elif choice == "6":
        txn_query = input("Enter Transaction ID: ").strip().upper()
        if not txn_query:
            print("Transaction ID cannot be empty.")
            return
        filtered = [
            item for item in visible_expenses
            if txn_query in str(item.get("id", "")).upper()
        ]
        label = f"Transaction ID: {txn_query}"
    elif is_admin and choice == "7":
        emp_query = input("Enter employee username or User ID: ").strip().lower()
        if not emp_query:
            print("Input cannot be empty.")
            return
        filtered = [
            item for item in visible_expenses
            if emp_query in str(item.get("owner_username", "")).lower()
            or emp_query in str(item.get("user_id", "")).lower()
        ]
        label = f"Employee: {emp_query}"
    else:
        print("Invalid choice.")
        return

    if filtered:
        print_expenses_table(filtered, categories, label, show_user=is_admin)
    else:
        print(f"No matching expenses found for: {label}.")


def manage_categories(visible_expenses, all_expenses, budgets, categories, is_admin=False):
    default_lower = {c.lower() for c in DEFAULT_CATEGORIES}

    while True:
        print("\n--- Manage Categories ---")
        print("1. View Categories")
        print("2. Add Category")
        if is_admin:
            print("3. Delete Custom Category")
            print("4. Back")
            choice = input("Choose (1-4): ").strip()
        else:
            print("3. Back")
            choice = input("Choose (1-3): ").strip()

        if choice == "1":
            display_cats = sort_categories(
                list(categories) + [normalize_category(item, categories) for item in visible_expenses]
            )
            counts = {cat: 0 for cat in display_cats}
            totals = {cat: 0.0 for cat in display_cats}
            for item in visible_expenses:
                cat = normalize_category(item, categories)
                counts[cat] = counts.get(cat, 0) + 1
                totals[cat] = totals.get(cat, 0.0) + item["amount"]

            c_width = max([15] + [len(cat) for cat in display_cats])
            if is_admin:
                header = f"{'Category':<{c_width}} | {'Type':<7} | {'Txns':<6} | {'All-Time Total':>14} | {'Monthly Budget'}"
            else:
                header = f"{'Category':<{c_width}} | {'Type':<7} | {'My Txns':<7} | {'My Total':>12}"
            print("\n" + header)
            print("-" * len(header))
            for cat in display_cats:
                cat_type = "Default" if cat.lower() in default_lower else "Custom"
                if is_admin:
                    budget_val = budgets.get(cat)
                    budget_str = f"₹{budget_val:.2f}" if budget_val else "Not set"
                    print(
                        f"{cat:<{c_width}} | {cat_type:<7} | {counts.get(cat, 0):<6} | "
                        f"₹{totals.get(cat, 0.0):>13.2f} | {budget_str}"
                    )
                else:
                    print(
                        f"{cat:<{c_width}} | {cat_type:<7} | {counts.get(cat, 0):<7} | "
                        f"₹{totals.get(cat, 0.0):>11.2f}"
                    )

        elif choice == "2":
            add_new_category(categories)

        elif is_admin and choice == "3":
            custom_cats = [cat for cat in sort_categories(categories) if cat.lower() not in default_lower]
            if not custom_cats:
                print("No custom categories to delete.")
                continue

            print("\nCustom Categories:")
            for idx, cat in enumerate(custom_cats, start=1):
                print(f"{idx}. {cat}")
            raw = input(f"Choose (1-{len(custom_cats)}, 0 to cancel): ").strip()
            if raw == "0":
                continue
            if not raw.isdigit() or not (1 <= int(raw) <= len(custom_cats)):
                print("Invalid choice.")
                continue

            target_cat = custom_cats[int(raw) - 1]
            affected = [
                item for item in all_expenses
                if normalize_category(item, categories).lower() == target_cat.lower()
            ]
            if affected:
                confirm = input(
                    f"{len(affected)} expense(s) use '{target_cat}'. "
                    f"Move to '{LAST_CATEGORY}' and delete? (y/n): "
                ).strip().lower()
                if confirm != "y":
                    print("Delete cancelled.")
                    continue
                for item in affected:
                    item["category"] = LAST_CATEGORY
                save_expenses(all_expenses)
            else:
                if input(f"Delete '{target_cat}'? (y/n): ").strip().lower() != "y":
                    print("Delete cancelled.")
                    continue

            remaining = [c for c in categories if c.lower() != target_cat.lower()]
            save_categories(remaining)
            categories[:] = remaining

            removed_budgets = [k for k in list(budgets.keys()) if k.lower() == target_cat.lower()]
            for key in removed_budgets:
                budgets.pop(key, None)
            if removed_budgets:
                save_budgets(budgets)
            print(f"Deleted category '{target_cat}'.")

        elif (is_admin and choice == "4") or (not is_admin and choice == "3"):
            break
        else:
            print("Invalid choice.")


# --- Admin-Only Actions ---

def company_dashboard(users, all_expenses, budgets, categories, settings):
    company_name = get_company_name(settings, users)
    employees = [u for u in users if u.get("role") == ROLE_EMPLOYEE]
    submitter_ids = {item.get("user_id") for item in all_expenses}
    employees_submitted = [u for u in employees if u["user_id"] in submitter_ids]
    employees_not_submitted = [u for u in employees if u["user_id"] not in submitter_ids]

    status_counts = {s: 0 for s in ALL_STATUSES}
    status_sums = {s: 0.0 for s in ALL_STATUSES}
    for item in all_expenses:
        st = normalize_status(item)
        status_counts[st] += 1
        status_sums[st] += item["amount"]

    total_claimed = sum(status_sums.values())
    now = datetime.now(IST)

    print("\n==========================================")
    print(f"  COMPANY DASHBOARD: {company_name}")
    print("==========================================")
    print(f"Total Registered Accounts : {len(users)}")
    print(f"Registered Employees      : {len(employees)}")
    print(f"Employees Submitted       : {len(employees_submitted)} / {len(employees)}")
    if employees_not_submitted:
        pending_names = ", ".join(sorted(u["name"] for u in employees_not_submitted))
        print(f"No Expenses Yet           : {pending_names}")

    print("\n--- All-Time Transaction Status ---")
    print(f"Total Transactions : {len(all_expenses)}")
    print(f"Pending            : {status_counts[STATUS_PENDING]} (₹{status_sums[STATUS_PENDING]:.2f})")
    print(f"Approved           : {status_counts[STATUS_APPROVED]} (₹{status_sums[STATUS_APPROVED]:.2f})")
    print(f"Encashed           : {status_counts[STATUS_ENCASHED]} (₹{status_sums[STATUS_ENCASHED]:.2f})")
    print(f"Rejected           : {status_counts[STATUS_REJECTED]} (₹{status_sums[STATUS_REJECTED]:.2f})")
    print(f"Total Claimed      : ₹{total_claimed:.2f}")

    if budgets:
        print_budget_section(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))
    else:
        print("\nCompany Monthly Budget: Not set yet.")


def review_pending_expenses(all_expenses, admin_user, budgets, categories):
    pending_list = [item for item in all_expenses if normalize_status(item) == STATUS_PENDING]
    if not pending_list:
        print("No pending expenses waiting for approval.")
        return

    print_expenses_table(pending_list, categories, "Pending Approvals", show_user=True)
    query = input("\nEnter Transaction ID or row number (0 to cancel): ").strip()
    if query == "0":
        return

    target = find_expense_by_query(pending_list, query)
    if target is None:
        print("Transaction not found.")
        return

    print(
        f"\nSelected: {target['id']} | {target.get('owner_name', 'N/A')} "
        f"({target.get('owner_username', 'N/A')}) | ₹{target['amount']:.2f} | "
        f"{normalize_category(target, categories)}"
    )
    print("1. Approve")
    print("2. Approve and Encash")
    print("3. Reject")
    print("4. Cancel")
    action = input("Choose action (1-4): ").strip()
    now_str = datetime.now(IST).strftime(TIMESTAMP_FORMAT)

    if action == "1":
        note = input("Admin note (press Enter to skip): ").strip()
        target["status"] = STATUS_APPROVED
        target["approved_on"] = now_str
        target["reviewed_by"] = admin_user["username"]
        target["admin_note"] = note
        save_expenses(all_expenses)
        print(f"Approved {target['id']}.")
        dt = parse_expense_date(target) or datetime.now(IST)
        check_company_budget_alert(
            all_expenses, budgets, categories, normalize_category(target, categories), dt.year, dt.month
        )

    elif action == "2":
        note = input("Payout reference or note (press Enter to skip): ").strip()
        target["status"] = STATUS_ENCASHED
        target["approved_on"] = now_str
        target["encashed_on"] = now_str
        target["reviewed_by"] = admin_user["username"]
        target["admin_note"] = note
        save_expenses(all_expenses)
        print(f"Approved and encashed {target['id']}.")
        dt = parse_expense_date(target) or datetime.now(IST)
        check_company_budget_alert(
            all_expenses, budgets, categories, normalize_category(target, categories), dt.year, dt.month
        )

    elif action == "3":
        reason = input("Reason for rejection (press Enter to skip): ").strip()
        target["status"] = STATUS_REJECTED
        target["reviewed_by"] = admin_user["username"]
        target["admin_note"] = reason
        save_expenses(all_expenses)
        print(f"Rejected {target['id']}.")

    else:
        print("Action cancelled.")


def encash_approved_expenses(all_expenses, admin_user, categories):
    approved_list = [item for item in all_expenses if normalize_status(item) == STATUS_APPROVED]
    if not approved_list:
        print("No approved expenses waiting for encashment.")
        return

    print_expenses_table(approved_list, categories, "Approved - Ready for Encashment", show_user=True)
    query = input("\nEnter Transaction ID or row number (0 to cancel): ").strip()
    if query == "0":
        return

    target = find_expense_by_query(approved_list, query)
    if target is None:
        print("Transaction not found.")
        return

    ref_note = input("Payout reference or note (press Enter to skip): ").strip()
    target["status"] = STATUS_ENCASHED
    target["encashed_on"] = datetime.now(IST).strftime(TIMESTAMP_FORMAT)
    target["reviewed_by"] = admin_user["username"]
    if ref_note:
        existing_note = target.get("admin_note", "").strip()
        target["admin_note"] = f"{existing_note} | {ref_note}" if existing_note else ref_note

    save_expenses(all_expenses)
    print(f"Marked {target['id']} as Encashed.")


def approvals_menu(all_expenses, admin_user, budgets, categories):
    while True:
        pending_count = sum(1 for e in all_expenses if normalize_status(e) == STATUS_PENDING)
        approved_count = sum(1 for e in all_expenses if normalize_status(e) == STATUS_APPROVED)
        print("\n--- Approvals and Encashment ---")
        print(f"1. Review Pending Approvals ({pending_count})")
        print(f"2. Mark Approved as Encashed ({approved_count})")
        print("3. View All Expenses")
        print("4. View Expenses by Status")
        print("5. View Bill Photo")
        print("6. Back")

        choice = input("Choose an option (1-6): ").strip()
        if choice == "1":
            review_pending_expenses(all_expenses, admin_user, budgets, categories)
        elif choice == "2":
            encash_approved_expenses(all_expenses, admin_user, categories)
        elif choice == "3":
            if all_expenses:
                print_expenses_table(all_expenses, categories, "All Company Expenses", show_user=True)
            else:
                print("No expenses recorded yet.")
        elif choice == "4":
            status_opts = {str(i): s for i, s in enumerate(ALL_STATUSES, start=1)}
            selected = choose_option("Select Status", status_opts)
            matched = [e for e in all_expenses if normalize_status(e) == selected]
            if matched:
                print_expenses_table(matched, categories, f"{selected} Expenses", show_user=True)
            else:
                print(f"No expenses with status '{selected}'.")
        elif choice == "5":
            view_receipt_photo(all_expenses, categories, show_user=True)
        elif choice == "6":
            break
        else:
            print("Invalid choice. Enter a number from 1 to 6.")


def view_registered_users(users, all_expenses, categories):
    sorted_users = sorted(users, key=lambda u: (u.get("role") != ROLE_EMPLOYEE, u["name"].lower()))
    print("\n--- Registered Users ---")
    header = (
        f"{'User ID':<16} | {'Name':<18} | {'Username':<14} | {'Email':<24} | "
        f"{'Role':<8} | {'Txns':<4} | {'Pending':>10} | {'Approved':>10} | {'Encashed':>10}"
    )
    print(header)
    print("-" * len(header))

    for user in sorted_users:
        user_txns = get_user_expenses(all_expenses, user["user_id"])
        p_sum = sum(x["amount"] for x in user_txns if normalize_status(x) == STATUS_PENDING)
        a_sum = sum(x["amount"] for x in user_txns if normalize_status(x) == STATUS_APPROVED)
        e_sum = sum(x["amount"] for x in user_txns if normalize_status(x) == STATUS_ENCASHED)
        print(
            f"{user['user_id']:<16} | {user['name'][:18]:<18} | {user['username'][:14]:<14} | "
            f"{user['email'][:24]:<24} | {user['role'].title():<8} | {len(user_txns):<4} | "
            f"₹{p_sum:>9.2f} | ₹{a_sum:>9.2f} | ₹{e_sum:>9.2f}"
        )

    query = input("\nEnter Username or User ID to inspect history (press Enter to go back): ").strip().lower()
    if not query:
        return
    target_user = next(
        (u for u in users if u["username"].lower() == query or u["user_id"].lower() == query),
        None,
    )
    if not target_user:
        print("User not found.")
        return

    user_txns = get_user_expenses(all_expenses, target_user["user_id"])
    if not user_txns:
        print(f"{target_user['name']} has not submitted any expenses yet.")
        return
    print_expenses_table(user_txns, categories, f"History - {target_user['name']}", show_user=False)


def manage_company_budgets(all_expenses, budgets, categories):
    while True:
        print("\n--- Company Budgets ---")
        print("1. View Budget Status")
        print("2. Set Overall Company Budget")
        print("3. Set Category Budget")
        print("4. Back")

        choice = input("Choose (1-4): ").strip()
        if choice == "1":
            if not budgets:
                print("No company budgets set yet.")
                continue
            now = datetime.now(IST)
            print_budget_section(all_expenses, budgets, categories, now.year, now.month, now.strftime("%B %Y"))
        elif choice == "2":
            limit = get_positive_amount("Overall company monthly budget in ₹: ")
            if limit is not None:
                budgets["overall"] = limit
                save_budgets(budgets)
                print(f"Overall company monthly budget set to ₹{limit:.2f}.")
        elif choice == "3":
            cat = choose_category(categories, "Select Category")
            limit = get_positive_amount(f"{cat} monthly budget in ₹: ")
            if limit is not None:
                budgets[cat] = limit
                save_budgets(budgets)
                print(f"{cat} monthly budget set to ₹{limit:.2f}.")
        elif choice == "4":
            break
        else:
            print("Invalid choice.")


# --- Shared Submenus ---

def profile_menu(current_user, users):
    while True:
        print("\n--- Profile and About ---")
        print("1. About App")
        print("2. View Profile")
        print("3. Update Profile")
        print("4. Change Password")
        print("5. Back")

        choice = input("Choose an option (1-5): ").strip()
        if choice == "1":
            show_about()
        elif choice == "2":
            view_profile(current_user)
        elif choice == "3":
            update_profile(current_user, users)
        elif choice == "4":
            change_password(current_user, users)
        elif choice == "5":
            break
        else:
            print("Invalid choice. Enter a number from 1 to 5.")


def employee_expenses_menu(all_expenses, current_user, categories):
    while True:
        print("\n--- My Expenses ---")
        print("1. Add Expense")
        print("2. Edit or Delete Pending Expense")
        print("3. View Bill Photo")
        print("4. Manage Categories")
        print("5. Back")

        choice = input("Choose an option (1-5): ").strip()
        my_expenses = get_user_expenses(all_expenses, current_user["user_id"])

        if choice == "1":
            add_expense(all_expenses, current_user, categories)
        elif choice == "2":
            edit_or_delete_own_expense(all_expenses, current_user, categories)
        elif choice == "3":
            view_receipt_photo(my_expenses, categories, show_user=False)
        elif choice == "4":
            manage_categories(my_expenses, all_expenses, {}, categories, is_admin=False)
        elif choice == "5":
            break
        else:
            print("Invalid choice. Enter a number from 1 to 5.")


def employee_history_menu(all_expenses, current_user, categories):
    while True:
        print("\n--- Status and History ---")
        print("1. All My History")
        print("2. Pending Approval")
        print("3. Approved")
        print("4. Encashed")
        print("5. Rejected")
        print("6. Generate Report")
        print("7. Filter and Search")
        print("8. Export to CSV")
        print("9. Spending Chart")
        print("10. Back")

        choice = input("Choose an option (1-10): ").strip()
        my_expenses = get_user_expenses(all_expenses, current_user["user_id"])

        if choice == "1":
            if my_expenses:
                print_expenses_table(my_expenses, categories, "My Expense History", show_user=False)
            else:
                print("No expenses recorded yet.")
        elif choice in {"2", "3", "4", "5"}:
            status_map = {
                "2": STATUS_PENDING,
                "3": STATUS_APPROVED,
                "4": STATUS_ENCASHED,
                "5": STATUS_REJECTED,
            }
            target_status = status_map[choice]
            matched = [item for item in my_expenses if normalize_status(item) == target_status]
            if matched:
                print_expenses_table(matched, categories, f"My {target_status} Expenses", show_user=False)
            else:
                print(f"No expenses with status '{target_status}'.")
        elif choice == "6":
            generate_report(my_expenses, all_expenses, {}, categories, is_admin=False)
        elif choice == "7":
            filter_and_search(my_expenses, categories, is_admin=False)
        elif choice == "8":
            if not my_expenses:
                print("No expenses to export.")
                continue
            filtered, period_label, _ = select_date_range(my_expenses, "Select Export Period")
            if filtered:
                filename = os.path.join(BASE_DIR, f"my_expenses_{sanitize_filename(period_label)}.csv")
                export_expenses_csv(filtered, filename, categories, is_admin=False)
            elif filtered is not None:
                print(f"No expenses found for: {period_label}.")
        elif choice == "9":
            if not my_expenses:
                print("No expenses recorded yet.")
                continue
            filtered, period_label, _ = select_date_range(my_expenses, "Select Chart Period")
            if filtered:
                chart_path = os.path.join(BASE_DIR, f"my_chart_{sanitize_filename(period_label)}.png")
                plot_expenses_chart(filtered, period_label, chart_path, categories, title_prefix="My Spending")
            elif filtered is not None:
                print(f"No expenses found for: {period_label}.")
        elif choice == "10":
            break
        else:
            print("Invalid choice. Enter a number from 1 to 10.")


def admin_reports_menu(all_expenses, budgets, categories, users):
    while True:
        print("\n--- Company Reports and Insights ---")
        print("1. Generate Report")
        print("2. Filter and Search")
        print("3. Export to CSV")
        print("4. Spending Chart")
        print("5. Back")

        choice = input("Choose an option (1-5): ").strip()
        if choice == "1":
            generate_report(all_expenses, all_expenses, budgets, categories, is_admin=True)
        elif choice == "2":
            filter_and_search(all_expenses, categories, is_admin=True, users=users)
        elif choice == "3":
            if not all_expenses:
                print("No expenses to export.")
                continue
            filtered, period_label, _ = select_date_range(all_expenses, "Select Export Period")
            if filtered:
                filename = os.path.join(BASE_DIR, f"company_expenses_{sanitize_filename(period_label)}.csv")
                export_expenses_csv(filtered, filename, categories, is_admin=True)
            elif filtered is not None:
                print(f"No expenses found for: {period_label}.")
        elif choice == "4":
            if not all_expenses:
                print("No expenses recorded yet.")
                continue
            filtered, period_label, _ = select_date_range(all_expenses, "Select Chart Period")
            if filtered:
                chart_path = os.path.join(BASE_DIR, f"company_chart_{sanitize_filename(period_label)}.png")
                plot_expenses_chart(filtered, period_label, chart_path, categories, title_prefix="Company Spending")
            elif filtered is not None:
                print(f"No expenses found for: {period_label}.")
        elif choice == "5":
            break
        else:
            print("Invalid choice. Enter a number from 1 to 5.")


# --- Role Portals ---

def employee_menu(current_user, users, all_expenses, categories):
    while True:
        print(f"\n=== {APP_NAME} | Employee ===")
        print(f"Signed in as: {current_user['name']} | {current_user['user_id']}")
        print("1. My Expenses")
        print("2. Status and History")
        print("3. Profile and About")
        print("4. Sign Out")

        choice = input("Choose an option (1-4): ").strip()
        if choice == "1":
            employee_expenses_menu(all_expenses, current_user, categories)
        elif choice == "2":
            employee_history_menu(all_expenses, current_user, categories)
        elif choice == "3":
            profile_menu(current_user, users)
        elif choice == "4":
            print("Signed out.")
            break
        else:
            print("Invalid choice. Enter a number from 1 to 4.")


def admin_menu(current_user, users, all_expenses, budgets, categories, settings):
    while True:
        print(f"\n=== {APP_NAME} | Admin ===")
        print(f"Company: {get_company_name(settings, users)} | Admin: {current_user['username']}")
        print("1. Company Dashboard")
        print("2. Approvals and Encashment")
        print("3. Registered Users")
        print("4. Company Budgets")
        print("5. Company Reports and Insights")
        print("6. Manage Categories")
        print("7. Profile and About")
        print("8. Sign Out")

        choice = input("Choose an option (1-8): ").strip()
        if choice == "1":
            company_dashboard(users, all_expenses, budgets, categories, settings)
        elif choice == "2":
            approvals_menu(all_expenses, current_user, budgets, categories)
        elif choice == "3":
            view_registered_users(users, all_expenses, categories)
        elif choice == "4":
            manage_company_budgets(all_expenses, budgets, categories)
        elif choice == "5":
            admin_reports_menu(all_expenses, budgets, categories, users)
        elif choice == "6":
            manage_categories(all_expenses, all_expenses, budgets, categories, is_admin=True)
        elif choice == "7":
            profile_menu(current_user, users)
        elif choice == "8":
            print("Signed out.")
            break
        else:
            print("Invalid choice. Enter a number from 1 to 8.")


# --- Entry Point ---

def main():
    expenses = load_expenses()
    budgets = load_budgets()
    categories = load_categories()
    users = load_users()
    settings = load_settings()

    admin_user = next((u for u in users if u.get("role") == ROLE_ADMIN), None)
    if admin_user is None:
        admin_user = setup_admin(users, settings, budgets)
        if admin_user is None:
            print("Setup cancelled. Exiting Budget Daily.")
            return

    migrate_legacy_data(expenses, budgets, admin_user)
    sync_categories_from_expenses(expenses, categories)

    while True:
        print(f"\n=== {APP_NAME} ===")
        print("1. Sign In")
        print("2. Register")
        print("3. Admin Sign In")
        print("4. About App")
        print("5. Exit")

        choice = input("Choose an option (1-5): ").strip()
        if choice == "1":
            user = sign_in_employee(users)
            if user:
                employee_menu(user, users, expenses, categories)
        elif choice == "2":
            user = register_employee(users, settings)
            if user:
                employee_menu(user, users, expenses, categories)
        elif choice == "3":
            admin = admin_sign_in(users)
            if admin:
                admin_menu(admin, users, expenses, budgets, categories, settings)
        elif choice == "4":
            show_about()
        elif choice == "5":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Enter a number from 1 to 5.")


if __name__ == "__main__":
    main()
