import streamlit as st
import pandas as pd
import database
import ai_engin
import alerts
import charts
import payment_import
from datetime import date
from io import BytesIO
from html import escape

# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="SpendWise - Expense Analyzer",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

database.create_database()

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = None


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(135deg,#f7f5ff,#f1efff 52%,#fbfaff);
    color: #302b45;
}

.block-container {
    padding-top: 1.5rem;
    max-width: 1450px;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#fff,#f0edff);
    border-right: 1px solid #e4defc;
}

[data-testid="stSidebar"] * {
    color: #40385f;
}

h1,h2,h3,h4,p,label,.stMarkdown {
    color: #302b45;
}

[data-testid="stMetric"] {
    background: #fff;
    border: 1px solid #ece8fb;
    padding: 18px;
    border-radius: 18px;
    box-shadow: 0 7px 22px #57449112;
}

[data-testid="stMetricLabel"] {
    color: #756d91 !important;
}

[data-testid="stMetricValue"] {
    color: #392f61 !important;
}

.stButton>button,
.stDownloadButton>button,
[data-testid="stFormSubmitButton"]>button {
    background: linear-gradient(135deg,#8b72e8,#7055cf);
    color: white;
    border: 1px solid #8069dc;
    border-radius: 12px;
    font-weight: 700;
    min-height: 42px;
}

.stButton>button:hover,
.stDownloadButton>button:hover {
    background: #5f45bd;
    color: white;
}

div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextArea"] textarea,
[data-baseweb="select"]>div {
    background: white !important;
    color: #302b45 !important;
    border-radius: 11px !important;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: white;
    border-color: #e9e4fa !important;
    border-radius: 18px;
}

.dashboard-hero {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
    background: linear-gradient(110deg,#fff,#f1edff);
    border: 1px solid #e8e1fb;
    border-radius: 22px;
    padding: 22px 26px;
    margin-bottom: 15px;
    box-shadow: 0 7px 22px #57449112;
}

.dashboard-hero h2 {
    color: #3e326d;
    margin: 7px 0;
    font-size: 27px;
}

.dashboard-hero p {
    color: #71678f;
    margin: 0;
    font-size: 14px;
}

.eyebrow {
    color: #8069d6;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.5px;
}

.hero-art {
    min-width: 105px;
    height: 90px;
    border-radius: 22px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 46px;
    background: radial-gradient(circle at 30% 25%,#fff,#e4dcff 75%);
    box-shadow: inset 0 0 0 1px #ded5fb;
}

.login-card {
    background: linear-gradient(145deg,#fff,#f0edff);
    padding: 28px 24px;
    border: 1px solid #e9e3fb;
    border-radius: 25px;
    text-align: center;
    margin: 18px 0 22px;
    box-shadow: 0 9px 26px #57449117;
}

.login-logo {
    width: 78px;
    height: 78px;
    line-height: 78px;
    margin: auto;
    border-radius: 24px;
    font-size: 42px;
    color: white;
    background: linear-gradient(135deg,#9a83ee,#7055cf);
}

.login-title {
    color: #3e326d;
    font-size: 29px;
    font-weight: 800;
    margin-top: 16px;
}

.login-subtitle {
    color: #887da8;
    font-size: 12px;
    letter-spacing: 3px;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def month_now():
    return date.today().strftime("%Y-%m")


def money(value):
    return f"₹{float(value):,.2f}"


def report_excel(df):
    out = BytesIO()

    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name="Transactions"
        )

    return out.getvalue()


def report_pdf(df, name):

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle
    )
    from reportlab.lib.styles import getSampleStyleSheet

    out = BytesIO()

    doc = SimpleDocTemplate(
        out,
        pagesize=landscape(A4)
    )

    styles = getSampleStyleSheet()

    data = [list(df.columns)] + [
        [str(v) for v in row]
        for row in df.fillna("").itertuples(
            index=False,
            name=None
        )
    ]

    table = Table(data, repeatRows=1)

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7055cf")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), .4, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 6)
    ]))

    doc.build([
        Paragraph("SpendWise Financial Report", styles["Title"]),
        Paragraph("Account: " + escape(str(name)), styles["Normal"]),
        Paragraph("Generated: " + str(date.today()), styles["Normal"]),
        Spacer(1, 14),
        table
    ])

    return out.getvalue()


# =========================================================
# LOGIN / REGISTER / FORGOT PASSWORD
# =========================================================

if not st.session_state.logged_in:

    _, center, _ = st.columns([1, 2, 1])

    with center:

        st.markdown(
            '<div class="login-card">'
            '<div class="login-logo">S</div>'
            '<div class="login-title">Welcome to SpendWise</div>'
            '<div class="login-subtitle">AI BASED PERSONAL EXPENSE ANALYZER AND BUDGET ASSISTANT</div>'
            '<p>Manage your money. Build your future.</p>'
            '</div>',
            unsafe_allow_html=True
        )

        tab1, tab2, tab3 = st.tabs([
            "🔐 Login",
            "📝 Create Account",
            "🔑 Forgot Password"
        ])

        # LOGIN

        with tab1:

            with st.form("login_form"):

                email = st.text_input(
                    "Email",
                    key="login_email"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    key="login_password"
                )

                submit = st.form_submit_button(
                    "Login",
                    use_container_width=True
                )

            if submit:

                u = database.login_user(
                    email.strip().lower(),
                    password
                )

                if u:

                    st.session_state.user = u
                    st.session_state.logged_in = True

                    st.rerun()

                else:
                    st.error("Invalid email or password.")

        # CREATE ACCOUNT

        with tab2:

            with st.form("register_form"):

                name = st.text_input(
                    "Full Name",
                    key="register_name"
                )

                email = st.text_input(
                    "Email",
                    key="register_email"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    key="register_password"
                )

                confirm = st.text_input(
                    "Confirm Password",
                    type="password",
                    key="register_confirm"
                )

                submit = st.form_submit_button(
                    "Create Account",
                    use_container_width=True
                )

            if submit:

                if not name.strip():
                    st.warning("Enter your name.")

                elif "@" not in email:
                    st.warning("Enter a valid email.")

                elif len(password) < 6:
                    st.warning(
                        "Password must contain at least 6 characters."
                    )

                elif password != confirm:
                    st.error("Passwords do not match.")

                elif database.add_user(
                    name.strip(),
                    email.strip().lower(),
                    password
                ):
                    st.success("Account created. Please login.")

                else:
                    st.error("Email already registered.")

        # FORGOT PASSWORD

        with tab3:

            with st.form("reset_form"):

                email = st.text_input(
                    "Registered Email",
                    key="forgot_email"
                )

                password = st.text_input(
                    "New Password",
                    type="password",
                    key="forgot_new_password"
                )

                confirm = st.text_input(
                    "Confirm New Password",
                    type="password",
                    key="forgot_confirm_password"
                )

                submit = st.form_submit_button(
                    "Reset Password",
                    use_container_width=True
                )

            if submit:

                if len(password) < 6:
                    st.warning(
                        "Password must contain at least 6 characters."
                    )

                elif password != confirm:
                    st.error("Passwords do not match.")

                elif database.reset_password(
                    email.strip().lower(),
                    password
                ):
                    st.success("Password reset successfully.")

                else:
                    st.error("Email not found.")

    st.stop()


# =========================================================
# USER DATA
# =========================================================

user = st.session_state.user

if not user:

    st.session_state.logged_in = False
    st.rerun()

uid, name, email, _ = user

month = month_now()

income = database.get_total_income(uid)
expense = database.get_total_expense(uid)

balance = income - expense

transactions = database.get_transactions(uid)

# Smart notifications: checked again whenever the data changes.
auto_key = f"auto_checked_{uid}_{len(transactions)}"

if auto_key not in st.session_state:
    alerts.run_auto_checks(uid, email)
    st.session_state[auto_key] = True

last_seen = int(
    database.get_user_setting(uid, "last_seen_notification_id", 0)
)

unread = sum(
    1 for n in database.get_notifications(uid) if n[0] > last_seen
)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.title("💰 SpendWise")

    st.write(f"Welcome, **{name}** 👋")

    st.caption(email)

    page = st.radio(
        "MENU",
        [
            "🏠 Dashboard",
            "➕ Add Transaction",
            "📤 Upload Payments",
            "🧾 History",
            "📊 Analytics",
            "📅 Monthly Analysis",
            "🤖 Smart Insights",
            "💰 Savings Tracker",
            "🎯 Monthly Budget",
            "🔔 Notifications",
            "📁 Reports",
            "👤 Profile & Settings"
        ],
        format_func=lambda p: (
            f"{p}  ({unread} new)"
            if p == "🔔 Notifications" and unread
            else p
        )
    )

    # =====================================================
    # KAGGLE DATASET IMPORT
    # =====================================================

    st.divider()

    st.subheader("📥 Dataset Import")

    st.caption(
        "Import sample transactions from Kaggle dataset."
    )

    st.warning(
        "Use a separate demo account for sample dataset. "
        "Do not mix sample transactions with your personal transactions."
    )

    confirm_import = st.checkbox(
        "I want to import the sample dataset.",
        key="confirm_kaggle_import"
    )

    if st.button(
        "📥 Import Kaggle Dataset",
        use_container_width=True,
        disabled=not confirm_import
    ):

        with st.spinner("Importing dataset..."):

            try:
                result = database.import_kaggle_transactions(uid)

                if result["success"]:

                    st.success(result["message"])

                    st.write(
                        "Imported transactions:",
                        result["imported"]
                    )

                    st.write(
                        "Skipped transactions:",
                        result["skipped"]
                    )

                    st.rerun()

                else:
                    st.error(result["message"])

            except AttributeError:

                st.error(
                    "Dataset import function not found in database.py. "
                    "Please check database.py."
                )

            except Exception as error:

                st.error(
                    "Dataset import failed: " + str(error)
                )

    if st.button("🚪 Logout", use_container_width=True):

        st.session_state.logged_in = False
        st.session_state.user = None

        st.rerun()


# =========================================================
# DASHBOARD
# =========================================================

if page == "🏠 Dashboard":

    st.markdown(
        f'<div class="dashboard-hero">'
        f'<div>'
        f'<div class="eyebrow">AI BASED PERSONAL EXPENSE ANALYZER AND BUDGET ASSISTANT</div>'
        f'<h2>Welcome back, {escape(name)}! 👋</h2>'
        f'<p>Track your money, understand your spending<br>'
        f'</div>'
        f'<div class="hero-art">💜📊</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "📅 Today: " + date.today().strftime("%d %B %Y")
    )

    if unread:
        st.info(
            f"🔔 You have {unread} new notification(s). "
            "Open **Notifications** from the menu to read them."
        )

    st.subheader("💎 Financial Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("💰 Total Income", money(income))
    c2.metric("💸 Total Expense", money(expense))
    c3.metric("👛 Available Balance", money(balance))
    c4.metric("🧾 Transactions", len(transactions))

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.subheader("🎯 Spending Health")

            if income > 0:

                pct = expense / income * 100

                st.markdown(f"### {pct:.1f}%")

                st.caption("Percentage of total income spent")

                st.progress(min(pct, 100) / 100)

                if pct < 50:
                    st.success(
                        "Excellent! Your spending is under control."
                    )

                elif pct < 80:
                    st.warning(
                        "Be careful! Your expenses are increasing."
                    )

                else:
                    st.error(
                        "Your spending is high. Review your expenses."
                    )

            else:
                st.info("Add income to see spending health.")

    with right:

        with st.container(border=True):

            st.subheader("📅 Monthly Budget")

            budget = database.get_monthly_budget(uid, month)

            spent = database.get_monthly_total_expense(uid, month)

            if budget > 0:

                pct = spent / budget * 100

                st.markdown(f"### {pct:.1f}% Used")

                st.progress(min(pct, 100) / 100)

                st.write(f"Budget: **{money(budget)}**")
                st.write(f"Spent: **{money(spent)}**")

                st.write(
                    f"Remaining: **{money(max(budget-spent, 0))}**"
                )

                if spent > budget:
                    st.error("Monthly budget exceeded.")

            else:
                st.info(
                    "No monthly budget set. Use Monthly Budget section."
                )

    st.subheader("📈 Financial Charts")

    charts.render_dashboard_charts(transactions)

    st.subheader("🕒 Recent Transactions")

    if transactions:

        for t in transactions[:5]:

            with st.container(border=True):

                a, b = st.columns([3, 1])

                a.markdown(f"**{t[4]}**")

                a.caption(
                    (t[5] or "No description") + " · " + str(t[6])
                )

                b.markdown(
                    ("🟢 +" if t[2] == "Income" else "🔴 -")
                    + money(t[3])
                )

    else:
        st.info("No transactions yet. Add your first transaction.")

    st.markdown(
        "<div style='background:linear-gradient(90deg,#7055cf,#9a83ee);"
        "padding:17px;border-radius:14px;text-align:center;color:white'>"
        "<b>✨ Spend Smart. Save More.</b><br>"
        "SpendWise - Your Personal AI Finance Assistant</div>",
        unsafe_allow_html=True
    )


# =========================================================
# ADD TRANSACTION
# =========================================================

elif page == "➕ Add Transaction":

    st.title("➕ Add Transaction")

    typ = st.radio(
        "Transaction Type",
        ["Expense", "Income"],
        horizontal=True
    )

    a, b = st.columns(2)

    amount = a.number_input(
        "Amount (₹)",
        min_value=0.0,
        step=100.0
    )

    trans_date = b.date_input(
        "Date",
        date.today()
    )

    cats = (
        [
            "Food", "Travel", "Shopping", "Bills",
            "Entertainment", "Health", "Education",
            "Rent", "Subscriptions", "Other"
        ]
        if typ == "Expense"
        else [
            "Salary", "Business", "Freelance",
            "Investment", "Bonus", "Other"
        ]
    )

    category = st.selectbox("Category", cats)

    desc = st.text_area(
        "Description",
        placeholder="Example: Grocery shopping"
    )

    if st.button("💾 Save Transaction", use_container_width=True):

        if amount <= 0:

            st.warning("Enter an amount greater than zero.")

        else:

            database.add_transaction(
                uid,
                typ,
                amount,
                category,
                desc,
                trans_date
            )

            if typ == "Expense":

                latest = database.get_transactions(uid)

                if latest:

                    msg = alerts.check_high_expense(
                        uid,
                        email,
                        latest[0][0],
                        amount,
                        limit=float(
                            database.get_user_setting(
                                uid, "high_expense_limit", 5000
                            )
                        )
                    )

                    if msg:
                        st.warning(msg)

            st.success("Transaction added successfully!")

            st.rerun()


# =========================================================
# UPLOAD PAYMENTS (BANK / UPI STATEMENT)
# =========================================================

elif page == "📤 Upload Payments":

    st.title("📤 Upload Payments")

    st.caption(
        "Upload your bank or UPI statement (CSV, Excel or PDF), or a "
        "receipt / payment screenshot (image). "
        "SpendWise guesses the category of every payment. "
        "Check them, correct if needed, then save. "
        "Saved payments appear in all charts automatically."
    )

    if "import_msg" in st.session_state:
        st.success(st.session_state.pop("import_msg"))

    uploaded = st.file_uploader(
        "Statement, receipt or payment screenshot",
        type=["csv", "xlsx", "xls", "pdf", "png", "jpg", "jpeg", "webp"]
    )

    unsigned_type = st.radio(
        "If the file shows only amounts (no debit / credit), treat them as",
        ["Expense", "Income"],
        horizontal=True
    )

    if uploaded is None:

        st.info(
            "How to get a statement: in your bank app / PhonePe / "
            "Google Pay open the transaction history and download the "
            "statement as CSV, Excel or PDF, then upload it here."
        )

        st.caption(
            "Image upload: one receipt or payment screenshot at a time. "
            "The amount, date and shop name are read from the image."
        )

    else:

        try:
            parsed = payment_import.parse_statement(
                uploaded,
                unsigned_type
            )

        except Exception as error:

            parsed = None

            st.error("Could not read this file: " + str(error))

        if parsed is not None:

            ocr_text = parsed.attrs.get("ocr_text")

            amount_missing = parsed.attrs.get("amount_missing", False)

            if ocr_text is not None:

                st.info(
                    "Details were read from the image. "
                    "Please check the amount and date below, "
                    "because reading text from images can make mistakes."
                )

                with st.expander("🖼️ Image and the text read from it"):

                    st.image(uploaded, use_container_width=True)

                    st.text(ocr_text)

            if amount_missing:

                st.warning(
                    "Amount could not be found in the image. "
                    "Type the amount in the table and tick 'Save?'."
                )

            parsed = payment_import.mark_duplicates(parsed, transactions)

            duplicates = int(parsed["Duplicate"].sum())

            parsed["Date"] = pd.to_datetime(parsed["Date"])

            st.success(f"Found {len(parsed)} payment(s) in the file.")

            if duplicates:

                st.warning(
                    f"{duplicates} payment(s) are already saved in your "
                    "account, so they are unticked."
                )

            st.subheader("✏️ Check categories")

            st.caption(
                "Change a Category or Type if the guess is wrong. "
                "Untick 'Save?' for payments you do not want."
            )

            edited = st.data_editor(
                parsed.drop(columns=["Duplicate"]),
                column_config={
                    "Import": st.column_config.CheckboxColumn("Save?"),
                    "Date": st.column_config.DateColumn(
                        "Date",
                        format="YYYY-MM-DD"
                    ),
                    "Description": st.column_config.TextColumn(
                        "Description"
                    ),
                    "Type": st.column_config.SelectboxColumn(
                        "Type",
                        options=["Expense", "Income"],
                        required=True
                    ),
                    "Amount": st.column_config.NumberColumn(
                        "Amount (₹)",
                        min_value=0.01,
                        format="%.2f"
                    ),
                    "Category": st.column_config.SelectboxColumn(
                        "Category",
                        options=payment_import.ALL_CATEGORIES,
                        required=True
                    )
                },
                hide_index=True,
                use_container_width=True,
                num_rows="fixed",
                key=(
                    f"pay_editor_{uploaded.name}_{uploaded.size}_"
                    f"{len(transactions)}"
                )
            )

            selected = edited[edited["Import"]]

            sel_exp = selected[selected["Type"] == "Expense"]
            sel_inc = selected[selected["Type"] == "Income"]

            a, b, c = st.columns(3)

            a.metric("Payments to save", len(selected))
            b.metric("Expense", money(sel_exp["Amount"].sum()))
            c.metric("Income", money(sel_inc["Amount"].sum()))

            if not sel_exp.empty:

                st.subheader("📊 Where this money went")

                preview = pd.DataFrame({
                    "type": "Expense",
                    "category": sel_exp["Category"].values,
                    "amount": sel_exp["Amount"].astype(float).values
                })

                with st.container(border=True):
                    st.plotly_chart(
                        charts.category_bar_h(preview),
                        use_container_width=True
                    )

            if st.button(
                "💾 Save selected payments",
                use_container_width=True,
                disabled=selected.empty
            ):

                saved_count = 0

                for _, r in selected.iterrows():

                    kind = r["Type"]

                    allowed = (
                        payment_import.EXPENSE_CATEGORIES
                        if kind == "Expense"
                        else payment_import.INCOME_CATEGORIES
                    )

                    cat = r["Category"] if r["Category"] in allowed else "Other"

                    if database.add_transaction(
                        uid,
                        kind,
                        float(r["Amount"]),
                        cat,
                        str(r["Description"] or ""),
                        pd.to_datetime(r["Date"]).date()
                    ):
                        saved_count += 1

                st.session_state["import_msg"] = (
                    f"{saved_count} payment(s) saved. "
                    "Check Dashboard, Analytics and Monthly Analysis."
                )

                st.rerun()


# =========================================================
# TRANSACTION HISTORY
# =========================================================

elif page == "🧾 History":

    st.title("🧾 Transaction History")

    search = st.text_input(
        "🔎 Search category, description, amount or date"
    )

    filt = st.selectbox(
        "Transaction Type",
        ["All", "Income", "Expense"]
    )

    rows = [
        r for r in transactions
        if filt == "All" or r[2] == filt
    ]

    if search:

        rows = [
            r for r in rows
            if search.lower() in " ".join(map(str, r[2:])).lower()
        ]

    st.write(f"Showing **{len(rows)}** transaction(s)")

    if transactions:

        with st.expander("⚠️ Delete All History"):

            confirm = st.checkbox(
                "I understand and want to delete all history."
            )

            if st.button(
                "Delete All History",
                disabled=not confirm
            ):

                database.delete_all_transactions(uid)

                st.rerun()

    for r in rows:

        tid, _, typ, amt, cat, desc, dt = r

        with st.container(border=True):

            x, y, z = st.columns([3, 2, 1])

            x.write(f"**{cat}**")

            x.caption(desc or "No description")

            y.write(
                ("+" if typ == "Income" else "-") + money(amt)
            )

            y.caption(dt)

            z.write(typ)

            with st.expander("✏️ Edit transaction"):

                with st.form(f"edit_{tid}"):

                    nt = st.selectbox(
                        "Type",
                        ["Expense", "Income"],
                        index=0 if typ == "Expense" else 1,
                        key=f"typ{tid}"
                    )

                    ncats = (
                        [
                            "Food", "Travel", "Shopping", "Bills",
                            "Entertainment", "Health", "Education",
                            "Rent", "Subscriptions", "Other"
                        ]
                        if nt == "Expense"
                        else [
                            "Salary", "Business", "Freelance",
                            "Investment", "Bonus", "Other"
                        ]
                    )

                    na = st.number_input(
                        "Amount",
                        min_value=.01,
                        value=float(amt),
                        key=f"amt{tid}"
                    )

                    ncat = st.selectbox(
                        "Category",
                        ncats,
                        index=ncats.index(cat) if cat in ncats else 0,
                        key=f"cat{tid}"
                    )

                    nd = st.text_input(
                        "Description",
                        desc or "",
                        key=f"desc{tid}"
                    )

                    try:
                        old = date.fromisoformat(str(dt))
                    except ValueError:
                        old = date.today()

                    ndate = st.date_input(
                        "Date",
                        old,
                        key=f"date{tid}"
                    )

                    if st.form_submit_button("Update"):

                        if database.update_transaction(
                            tid,
                            uid,
                            nt,
                            na,
                            ncat,
                            nd,
                            ndate
                        ):

                            st.success("Updated.")

                            st.rerun()

            confirm_del = st.checkbox(
                "Confirm delete",
                key=f"confirm{tid}"
            )

            if st.button(
                "🗑️ Delete",
                key=f"del{tid}",
                disabled=not confirm_del
            ):

                database.delete_transaction(tid, uid)

                st.rerun()


# =========================================================
# ANALYTICS
# =========================================================

elif page == "📊 Analytics":

    st.title("📊 Financial Analytics")

    data = database.get_expense_by_category(uid)

    if data:

        df = pd.DataFrame(
            data,
            columns=["Category", "Amount"]
        )

        st.subheader("💸 Expense Charts")

        charts.render_analytics_charts(transactions)

        st.subheader("📋 Category Table")

        table = df.copy()

        table["Share"] = (
            table["Amount"].astype(float) / expense * 100
            if expense else 0
        ).round(1).astype(str) + "%"

        table["Amount"] = table["Amount"].apply(money)

        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("Add expenses to see analytics.")


# =========================================================
# MONTHLY ANALYSIS
# =========================================================

elif page == "📅 Monthly Analysis":

    st.title("📅 Monthly Expense Analysis")

    data = database.get_monthly_expenses(uid)

    if data:

        df = pd.DataFrame(
            data,
            columns=["Month", "Expense"]
        )

        prediction = ai_engin.predict_expense(
            df["Expense"].tolist()
        )

        st.subheader("📈 Monthly Charts")

        charts.render_monthly_charts(transactions, prediction)

        st.subheader("🤖 AI Expense Prediction")

        if prediction is not None:

            st.metric(
                "Predicted Next Month Expense",
                money(prediction)
            )

            st.caption(
                "Linear regression prediction from historical monthly expenses."
            )

        else:
            st.info("At least 3 months of expense data are needed.")

        st.dataframe(
            df,
            use_container_width=True
        )

        highest = df.loc[df["Expense"].idxmax()]

        st.warning(
            f"Highest spending month: {highest['Month']} "
            f"({money(highest['Expense'])})"
        )

    else:
        st.info("Add expenses to see monthly analysis.")


# =========================================================
# SMART INSIGHTS
# =========================================================

elif page == "🤖 Smart Insights":

    st.title("🤖 Smart Budget Assistant")

    cats = database.get_expense_by_category(uid)

    if income > 0:

        pct = expense / income * 100

        if pct < 50:

            st.success(
                f"Excellent! You have spent {pct:.1f}% of income."
            )

        elif pct < 80:

            st.warning(
                f"You have spent {pct:.1f}% of income. "
                "Control non-essential expenses."
            )

        else:

            st.error(
                f"You have spent {pct:.1f}% of income. "
                "Reduce unnecessary expenses."
            )

        if balance < 0:

            st.error(
                f"Expenses exceed income by {money(abs(balance))}"
            )

    else:
        st.info("Add income first to receive personalized insights.")

    st.subheader("🎯 Savings Target")

    target_pct = float(
        database.get_user_setting(uid, "savings_target_pct", 20)
    )

    month_df = charts.build_df(transactions)

    if not month_df.empty:

        monthly_totals = charts._monthly(month_df)

        latest_month = monthly_totals.index[-1]

        m_income = float(monthly_totals.loc[latest_month, "Income"])
        m_expense = float(monthly_totals.loc[latest_month, "Expense"])

        if m_income > 0:

            rate = (m_income - m_expense) / m_income * 100

            s1, s2 = st.columns(2)

            s1.metric(
                f"Saved in {latest_month}",
                f"{rate:.1f}%"
            )

            s2.metric(
                "Your target",
                f"{target_pct:.0f}%"
            )

            st.progress(min(max(rate, 0), 100) / 100)

            if rate >= target_pct:
                st.success("You reached your savings target!")
            else:
                st.warning(
                    f"You are {target_pct - rate:.1f}% below your target. "
                    "Change the target in Profile & Settings."
                )

        else:
            st.info("Add income to track your savings target.")

    else:
        st.info("Add transactions to track your savings target.")

    st.divider()

    st.subheader("💡 Smart Saving Tips")

    tips = [
        "Track every expense, even small ones.",
        "Review your largest expense category.",
        "Set a monthly spending limit.",
        "Save a portion of every income.",
        "Avoid unnecessary impulse purchases."
    ]

    for tip in tips:
        st.write("• " + tip)

    st.divider()

    st.subheader("🚨 Unusual Expense Detection")

    limit, unusual = ai_engin.detect_unusual_transactions(transactions)

    if limit is None:

        st.info("Add at least 5 expense transactions for detection.")

    else:

        st.caption(
            f"Rule: an expense above **{money(limit)}** is treated as "
            "unusual (IQR method - much higher than your normal spending)."
        )

        charts.render_unusual_charts(transactions, limit)

        if unusual:

            st.warning(
                f"{len(unusual)} unusual expense(s) detected!"
            )

            unusual_df = pd.DataFrame(
                [
                    {
                        "Date": t[6],
                        "Category": t[4],
                        "Description": t[5] or "-",
                        "Amount": money(t[3]),
                        "Times above limit": f"{float(t[3]) / limit:.1f}x"
                    }
                    for t in unusual
                ]
            )

            st.dataframe(
                unusual_df,
                use_container_width=True,
                hide_index=True
            )

            top = unusual[0]

            st.info(
                f"Biggest one: **{money(top[3])}** on **{top[4]}** "
                f"({top[6]}) - {top[5] or 'no description'}"
            )

        else:
            st.success("No unusual expenses detected.")

    st.divider()

    st.subheader("🎯 Expense Reduction Suggestions")

    if cats:

        cat, amt = cats[0]

        st.info(
            f"Highest spending category: {cat} — {money(amt)}"
        )

        st.metric(
            "Example: 10% Expense Reduction",
            money(float(amt) * .10)
        )

        st.caption(
            "Illustrative saving scenario, not a guaranteed saving."
        )

    else:
        st.info("Add expenses to receive suggestions.")


# =========================================================
# SAVINGS TRACKER
# =========================================================

elif page == "💰 Savings Tracker":

    st.title("💰 Savings Tracker")

    with st.expander(
        "➕ Create New Savings Goal",
        expanded=True
    ):

        with st.form("goal_form"):

            goal = st.text_input(
                "Savings Goal Name",
                placeholder="Emergency Fund"
            )

            target = st.number_input(
                "Target Amount (₹)",
                min_value=1.0,
                value=10000.0,
                step=500.0
            )

            submitted = st.form_submit_button(
                "🎯 Create Savings Goal"
            )

        if submitted:

            if goal.strip():

                database.add_savings_goal(
                    uid,
                    goal.strip(),
                    target
                )

                st.success("Goal created.")

                st.rerun()

            else:
                st.error("Enter a goal name.")

    goals = database.get_savings_goals(uid)

    if goals:

        total_target = sum(float(g[2]) for g in goals)

        total_saved = sum(float(g[3]) for g in goals)

        a, b, c = st.columns(3)

        a.metric("Total Target", money(total_target))

        b.metric("Total Saved", money(total_saved))

        c.metric(
            "Remaining",
            money(max(total_target - total_saved, 0))
        )

        for g in goals:

            gid, gname, tgt, saved = g

            remaining = max(float(tgt) - float(saved), 0)

            progress = (
                min(float(saved) / float(tgt), 1)
                if tgt else 0
            )

            with st.container(border=True):

                st.subheader("🎯 " + gname)

                st.progress(progress)

                st.write(
                    f"{money(saved)} saved out of {money(tgt)}"
                )

                st.caption(
                    f"Remaining: {money(remaining)} · "
                    f"Completed: {progress*100:.1f}%"
                )

                if remaining <= 0:

                    st.success(
                        "🎉 Congratulations! Goal completed!"
                    )

                else:

                    with st.form(f"save_{gid}"):

                        amt = st.number_input(
                            "Saving Amount (₹)",
                            min_value=.01,
                            max_value=float(remaining),
                            value=min(500.0, float(remaining)),
                            key=f"saveamt{gid}"
                        )

                        dt = st.date_input(
                            "Saving Date",
                            date.today(),
                            key=f"savedate{gid}"
                        )

                        desc = st.text_input(
                            "Description",
                            key=f"savedesc{gid}"
                        )

                        if st.form_submit_button("➕ Add Savings"):

                            if database.add_savings_entry(
                                gid,
                                uid,
                                amt,
                                dt,
                                desc
                            ):

                                # Saves a "Goal Completed" notification
                                # (only once per goal).
                                alerts.check_savings_goal_alert(
                                    uid,
                                    email,
                                    gid,
                                    gname,
                                    tgt,
                                    float(saved) + float(amt)
                                )

                                st.success("Savings added.")

                                st.rerun()

                            else:
                                st.error("Unable to add savings.")

                with st.expander("📜 Savings History"):

                    entries = database.get_savings_entries(
                        gid,
                        uid
                    )

                    if entries:

                        for e in entries:

                            a, b = st.columns([3, 1])

                            a.write(money(e[3]))

                            a.caption(
                                f"{e[4]} · {e[5] or ''}"
                            )

                            if b.button(
                                "Delete",
                                key=f"entrydel{e[0]}"
                            ):

                                database.delete_savings_entry(
                                    e[0],
                                    gid,
                                    uid
                                )

                                st.rerun()

                    else:
                        st.info("No savings history.")

                with st.expander("⚙️ Goal Settings"):

                    confirm = st.checkbox(
                        "Confirm goal deletion",
                        key=f"goalconfirm{gid}"
                    )

                    if st.button(
                        "Delete This Goal",
                        key=f"goaldel{gid}",
                        disabled=not confirm
                    ):

                        database.delete_savings_goal(gid, uid)

                        st.rerun()

    else:
        st.info("Create your first savings goal above.")


# =========================================================
# MONTHLY BUDGET
# =========================================================

elif page == "🎯 Monthly Budget":

    st.title("🎯 Monthly Budget Management")

    selected = st.text_input(
        "Month (YYYY-MM)",
        value=month
    )

    valid = (
        len(selected) == 7
        and selected[4] == "-"
        and selected[:4].isdigit()
        and selected[5:].isdigit()
        and 1 <= int(selected[5:]) <= 12
    )

    if not valid:

        st.error(
            "Enter month in YYYY-MM format, e.g. 2026-11."
        )

    else:

        old = database.get_monthly_budget(
            uid,
            selected
        )

        spent = database.get_monthly_total_expense(
            uid,
            selected
        )

        st.metric(
            "Current Month Expense",
            money(spent)
        )

        with st.form("budget_form"):

            amount = st.number_input(
                "Monthly Budget (₹)",
                min_value=1.0,
                value=max(old, 10000.0),
                step=500.0
            )

            save = st.form_submit_button(
                "💾 Save Monthly Budget"
            )

        if save:

            database.set_monthly_budget(
                uid,
                selected,
                amount
            )

            st.success("Budget saved.")

            st.rerun()

        if old > 0:

            pct = spent / old * 100

            remaining = old - spent

            a, b, c = st.columns(3)

            a.metric("Budget", money(old))

            b.metric("Spent", money(spent))

            c.metric("Remaining", money(remaining))

            st.progress(min(pct, 100) / 100)

            st.write(f"Budget used: **{pct:.1f}%**")

            if pct >= 100:

                st.error("Monthly budget exceeded!")

            elif pct >= 80:

                st.warning(
                    "You have used 80% or more of your budget."
                )

            else:
                st.success("You are within your monthly budget.")

            msg = alerts.check_budget_alert(
                uid,
                email,
                selected
            )

            if msg:
                st.warning(msg)

        else:
            st.info("Save a budget to monitor spending.")


# =========================================================
# NOTIFICATIONS
# =========================================================

elif page == "🔔 Notifications":

    st.title("🔔 Notifications Center")

    st.caption(
        "SpendWise watches your budget, spending and savings goals and "
        "tells you what matters. Choose which alerts you want in "
        "Profile & Settings."
    )

    notifications = database.get_notifications(uid)

    if notifications:

        a, b, c = st.columns(3)

        a.metric("Total", len(notifications))

        b.metric(
            "New",
            sum(1 for n in notifications if n[0] > last_seen)
        )

        c.metric(
            "Warnings",
            sum(
                1 for n in notifications
                if n[1] in alerts.WARNING_TYPES
            )
        )

        chosen = st.selectbox(
            "Show",
            ["All", "New only"]
            + sorted({n[1] for n in notifications})
        )

        shown = [
            n for n in notifications
            if chosen == "All"
            or (chosen == "New only" and n[0] > last_seen)
            or n[1] == chosen
        ]

        if not shown:
            st.info("Nothing to show for this filter.")

        for n in shown:

            icon, level = alerts.NOTIFICATION_STYLES.get(
                n[1], ("🔔", "info")
            )

            with st.container(border=True):

                title = f"{icon} {n[1]}"

                if n[0] > last_seen:
                    title += "   🆕 NEW"

                getattr(st, level)(title)

                st.write(n[2])

                st.caption(f"Date: {n[4]} · Channel: {n[3]}")

        # everything shown here now counts as read
        database.set_user_setting(
            uid,
            "last_seen_notification_id",
            max(n[0] for n in notifications)
        )

        st.divider()

        confirm = st.checkbox(
            "I want to clear all notification history."
        )

        if st.button(
            "🗑️ Clear Notification History",
            disabled=not confirm
        ):

            database.delete_notifications(uid)

            st.rerun()

    else:
        st.info("No notifications yet.")


# =========================================================
# REPORTS
# =========================================================

elif page == "📁 Reports":

    st.title("📁 Financial Reports")

    df = pd.DataFrame(
        transactions,
        columns=[
            "ID",
            "User ID",
            "Type",
            "Amount",
            "Category",
            "Description",
            "Date"
        ]
    ).drop(columns=["User ID"])

    if df.empty:

        st.info(
            "No transactions available to generate reports."
        )

    else:

        st.dataframe(
            df,
            use_container_width=True
        )

        st.divider()

        st.download_button(
            "⬇️ Download CSV Report",
            df.to_csv(index=False).encode("utf-8"),
            "spendwise_report.csv",
            "text/csv",
            use_container_width=True
        )

        st.download_button(
            "⬇️ Download Excel Report",
            report_excel(df),
            "spendwise_report.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

        try:

            st.download_button(
                "⬇️ Download PDF Report",
                report_pdf(df, name),
                "spendwise_report.pdf",
                "application/pdf",
                use_container_width=True
            )

        except ImportError:

            st.warning(
                "Install PDF library: pip install reportlab"
            )


# =========================================================
# PROFILE & SETTINGS
# =========================================================

elif page == "👤 Profile & Settings":

    st.title("👤 Profile & Settings")

    prefs = alerts.get_prefs(uid)

    goals_list = database.get_savings_goals(uid)

    tracking_since = (
        min(str(t[6])[:10] for t in transactions)
        if transactions else "-"
    )

    st.markdown(
        f'<div class="dashboard-hero">'
        f'<div>'
        f'<div class="eyebrow">YOUR ACCOUNT</div>'
        f'<h2>{escape(name)}</h2>'
        f'<p>{escape(email)}</p>'
        f'</div>'
        f'<div class="hero-art">{escape(name.strip()[:1].upper() or "S")}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    p1, p2, p3, p4 = st.columns(4)

    p1.metric("Transactions", len(transactions))
    p2.metric("Savings Goals", len(goals_list))
    p3.metric("Tracking Since", tracking_since)
    p4.metric("New Alerts", unread)

    tab_profile, tab_alerts, tab_security, tab_data = st.tabs([
        "👤 Profile",
        "🔔 Alerts & Goals",
        "🔐 Security",
        "💾 My Data"
    ])

    # ---------------- PROFILE ----------------

    with tab_profile:

        with st.form("profile_form"):

            new_name = st.text_input(
                "Full Name",
                value=name
            )

            new_email = st.text_input(
                "Email",
                value=email
            )

            save = st.form_submit_button(
                "💾 Update Profile"
            )

        if save:

            if not new_name.strip():

                st.error("Name cannot be empty.")

            elif "@" not in new_email:

                st.error("Enter a valid email.")

            elif database.update_user_profile(
                uid,
                new_name,
                new_email
            ):

                st.session_state.user = (
                    uid,
                    new_name.strip(),
                    new_email.strip().lower(),
                    user[3]
                )

                st.success("Profile updated.")

                st.rerun()

            else:

                st.error(
                    "Unable to update. Email may already be registered."
                )

    # ---------------- ALERTS & GOALS ----------------

    with tab_alerts:

        try:
            email_ready = bool(
                st.secrets["EMAIL_ADDRESS"]
                and st.secrets["EMAIL_APP_PASSWORD"]
            )
        except Exception:
            email_ready = False

        if email_ready:
            st.success(
                "Email is ON: important alerts are also emailed to you."
            )
        else:
            st.info(
                "Alerts appear in the Notifications Center. "
                "Email delivery is not configured."
            )

        with st.form("prefs_form"):

            st.markdown("**Which alerts do you want?**")

            n_budget = st.toggle(
                "Budget alerts (budget almost used / exceeded)",
                value=prefs["notify_budget"]
            )

            n_high = st.toggle(
                "High expense alerts",
                value=prefs["notify_high_expense"]
            )

            n_unusual = st.toggle(
                "Unusual expense alerts",
                value=prefs["notify_unusual"]
            )

            n_goals = st.toggle(
                "Savings goal progress",
                value=prefs["notify_goals"]
            )

            n_insights = st.toggle(
                "Spending insights, weekly summary and savings target",
                value=prefs["notify_insights"]
            )

            n_remind = st.toggle(
                "Reminder when I forget to add transactions",
                value=prefs["notify_reminders"]
            )

            st.markdown("**Your limits and targets**")

            l1, l2 = st.columns(2)

            limit = l1.number_input(
                "High expense limit (₹)",
                min_value=100.0,
                value=prefs["high_expense_limit"],
                step=500.0,
                help="Alert when a single expense is this big or more."
            )

            warn = l2.number_input(
                "Budget warning at (% used)",
                min_value=50,
                max_value=99,
                value=int(prefs["budget_warn_pct"]),
                step=5
            )

            target = l1.number_input(
                "Monthly savings target (% of income)",
                min_value=1,
                max_value=90,
                value=int(prefs["savings_target_pct"]),
                step=5
            )

            days = l2.number_input(
                "Remind me after (days without any entry)",
                min_value=1,
                max_value=60,
                value=int(prefs["inactivity_days"]),
                step=1
            )

            save_prefs = st.form_submit_button("💾 Save Preferences")

        if save_prefs:

            alerts.save_prefs(uid, {
                "notify_budget": n_budget,
                "notify_high_expense": n_high,
                "notify_unusual": n_unusual,
                "notify_goals": n_goals,
                "notify_insights": n_insights,
                "notify_reminders": n_remind,
                "high_expense_limit": limit,
                "budget_warn_pct": warn,
                "savings_target_pct": target,
                "inactivity_days": days
            })

            # allow the new settings to be checked again straight away
            for key in [k for k in st.session_state
                        if str(k).startswith("auto_checked_")]:
                del st.session_state[key]

            st.success("Preferences saved.")

        st.caption(
            "Not sure alerts work? Send yourself a test notification."
        )

        if st.button("🔔 Send test notification"):

            alerts.create_alert(
                uid,
                email,
                "test_" + str(date.today()) + "_"
                + str(len(database.get_notifications(uid))),
                "Test Alert",
                "This is a test notification. Alerts are working.",
                send_mail=False
            )

            st.success(
                "Test notification sent. Open the Notifications page."
            )

    # ---------------- SECURITY ----------------

    with tab_security:

        with st.form("password_form"):

            old_pw = st.text_input("Current Password", type="password")

            new_pw = st.text_input("New Password", type="password")

            conf_pw = st.text_input(
                "Confirm New Password",
                type="password"
            )

            change_pw = st.form_submit_button("🔑 Change Password")

        if change_pw:

            if len(new_pw) < 6:

                st.warning("Password must contain at least 6 characters.")

            elif new_pw != conf_pw:

                st.error("Passwords do not match.")

            elif database.change_password(uid, old_pw, new_pw):

                st.session_state.user = (uid, name, email, new_pw)

                st.success("Password changed successfully.")

            else:

                st.error("Current password is wrong.")

    # ---------------- MY DATA ----------------

    with tab_data:

        st.write(
            "Download everything SpendWise has saved for your account: "
            "transactions, savings goals and notifications."
        )

        out = BytesIO()

        with pd.ExcelWriter(out, engine="openpyxl") as writer:

            pd.DataFrame(
                transactions,
                columns=[
                    "ID", "User ID", "Type", "Amount",
                    "Category", "Description", "Date"
                ]
            ).drop(columns=["User ID"]).to_excel(
                writer,
                index=False,
                sheet_name="Transactions"
            )

            pd.DataFrame(
                goals_list,
                columns=["ID", "Goal", "Target", "Saved", "Created"]
            ).to_excel(
                writer,
                index=False,
                sheet_name="Savings Goals"
            )

            pd.DataFrame(
                database.get_notifications(uid),
                columns=["ID", "Type", "Message", "Channel", "Date"]
            ).to_excel(
                writer,
                index=False,
                sheet_name="Notifications"
            )

        st.download_button(
            "⬇️ Download My Data (Excel)",
            out.getvalue(),
            "spendwise_my_data.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

        st.divider()

        with st.expander("⚠️ Delete my account"):

            st.warning(
                "This permanently deletes your account and ALL your data. "
                "It cannot be undone."
            )

            typed = st.text_input(
                "Type your email to confirm",
                key="delete_account_confirm"
            )

            if st.button(
                "Delete my account permanently",
                disabled=typed.strip().lower() != email.lower()
            ):

                database.delete_user(uid)

                st.session_state.logged_in = False
                st.session_state.user = None

                st.rerun()


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "💰 SpendWise | AI-Based Personal Expense Analyzer & Budget Assistant"
)