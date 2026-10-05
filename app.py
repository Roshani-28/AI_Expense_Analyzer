import streamlit as st
import database
from datetime import date


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="AI-Based Personal Expense Analyzer",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# DATABASE
# =========================================================

database.create_database()


# =========================================================
# SESSION STATE
# =========================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = None


# =========================================================
# SIMPLE APP STYLE
# =========================================================

st.markdown(
    """
    <style>

    .stApp {
        background-color: #f8fafc;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    [data-testid="stMetric"] {
        background-color: white;
        border: 1px solid #e2e8f0;
        padding: 18px;
        border-radius: 15px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }

    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# =========================================================
# LOGIN PAGE
# =========================================================

if not st.session_state.logged_in:

    st.title("💰 SpendWise")

    st.subheader(
        "AI-Based Personal Expense Analyzer & Budget Assistant"
    )

    st.write(
        "Manage your income, expenses and financial activity in one place."
    )

    st.divider()

    login_tab, register_tab, forgot_tab = st.tabs(
        [
            "🔐 Login",
            "📝 Create Account",
            "🔑 Forgot Password"
        ]
    )


    # =====================================================
    # LOGIN
    # =====================================================

    with login_tab:

        st.header("Welcome Back 👋")

        email = st.text_input(
            "Email",
            key="login_email"
        )

        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button(
            "🔐 Login",
            key="login_button",
            use_container_width=True
        ):

            email = email.strip().lower()

            if not email:

                st.warning(
                    "Please enter your email."
                )

            elif not password:

                st.warning(
                    "Please enter your password."
                )

            else:

                user = database.login_user(
                    email,
                    password
                )

                if user:

                    st.session_state.logged_in = True
                    st.session_state.user = user

                    st.rerun()

                else:

                    st.error(
                        "Invalid email or password."
                    )


    # =====================================================
    # CREATE ACCOUNT
    # =====================================================

    with register_tab:

        st.header("Create Your Account 🚀")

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

        confirm_password = st.text_input(
            "Confirm Password",
            type="password",
            key="register_confirm"
        )

        if st.button(
            "📝 Create Account",
            key="register_button",
            use_container_width=True
        ):

            name = name.strip()
            email = email.strip().lower()

            if not name:

                st.warning(
                    "Please enter your name."
                )

            elif not email:

                st.warning(
                    "Please enter your email."
                )

            elif "@" not in email:

                st.warning(
                    "Please enter a valid email."
                )

            elif not password:

                st.warning(
                    "Please enter your password."
                )

            elif not confirm_password:

                st.warning(
                    "Please confirm your password."
                )

            elif password != confirm_password:

                st.error(
                    "Passwords do not match."
                )

            else:

                result = database.add_user(
                    name,
                    email,
                    password
                )

                if result:

                    st.success(
                        "🎉 Account created successfully!"
                    )

                    st.info(
                        "Now open Login and sign in."
                    )

                else:

                    st.error(
                        "This email is already registered."
                    )


    # =====================================================
    # FORGOT PASSWORD
    # =====================================================

    with forgot_tab:

        st.header("Reset Password 🔑")

        email = st.text_input(
            "Registered Email",
            key="forgot_email"
        )

        new_password = st.text_input(
            "New Password",
            type="password",
            key="new_password"
        )

        confirm_password = st.text_input(
            "Confirm New Password",
            type="password",
            key="confirm_new_password"
        )

        if st.button(
            "🔄 Reset Password",
            key="reset_button",
            use_container_width=True
        ):

            email = email.strip().lower()

            if not email:

                st.warning(
                    "Please enter your email."
                )

            elif not new_password:

                st.warning(
                    "Please enter a new password."
                )

            elif new_password != confirm_password:

                st.error(
                    "Passwords do not match."
                )

            else:

                result = database.reset_password(
                    email,
                    new_password
                )

                if result:

                    st.success(
                        "✅ Password reset successfully!"
                    )

                else:

                    st.error(
                        "Email not found."
                    )


# =========================================================
# DASHBOARD
# =========================================================

else:

    user = st.session_state.user

    if user is None:

        st.session_state.logged_in = False
        st.rerun()


    user_id = user[0]
    user_name = user[1]


    # =====================================================
    # SIDEBAR
    # =====================================================

    with st.sidebar:

        st.title("💰 SpendWise")

        st.write(
            f"Welcome, **{user_name}** 👋"
        )

        st.divider()

        page = st.radio(
            "MENU",
            [
                "🏠 Dashboard",
                "➕ Add Transaction",
                "🧾 History",
                "📊 Analytics",
                "🤖 Smart Insights"
            ]
        )

        st.divider()

        st.info(
            "Track your money regularly "
            "to build better financial habits."
        )

        st.divider()

        if st.button(
            "🚪 Logout",
            use_container_width=True
        ):

            st.session_state.logged_in = False
            st.session_state.user = None

            st.rerun()


    # =====================================================
    # GET FINANCIAL DATA
    # =====================================================

    total_income = database.get_total_income(
        user_id
    )

    total_expense = database.get_total_expense(
        user_id
    )

    balance = total_income - total_expense

    transactions = database.get_transactions(
        user_id
    )


    # =====================================================
    # DASHBOARD PAGE
    # =====================================================

    if page == "🏠 Dashboard":

        st.title(
            f"Hello, {user_name}! 👋"
        )

        st.subheader(
            "AI-Based Personal Expense Analyzer & Budget Assistant"
        )

        st.write(
            "Manage your money smarter and keep track of your financial activity."
        )

        st.divider()


        # =================================================
        # FINANCIAL SUMMARY
        # =================================================

        st.subheader(
            "💰 Financial Overview"
        )

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.metric(
                "💰 Total Income",
                f"₹{total_income:,.2f}"
            )

        with col2:

            st.metric(
                "💸 Total Expense",
                f"₹{total_expense:,.2f}"
            )

        with col3:

            st.metric(
                "📊 Balance",
                f"₹{balance:,.2f}"
            )

        with col4:

            st.metric(
                "🧾 Transactions",
                len(transactions)
            )

        st.divider()


        # =================================================
        # SPENDING HEALTH
        # =================================================

        st.subheader(
            "🎯 Spending Health"
        )

        if total_income > 0:

            percentage = (
                total_expense / total_income
            ) * 100

            st.progress(
                min(percentage, 100) / 100
            )

            if percentage < 50:

                st.success(
                    f"Excellent! You have used "
                    f"{percentage:.1f}% of your income."
                )

            elif percentage < 80:

                st.warning(
                    f"Be careful. You have used "
                    f"{percentage:.1f}% of your income."
                )

            else:

                st.error(
                    f"Your spending is high. "
                    f"You have used {percentage:.1f}% "
                    f"of your income."
                )

        else:

            st.info(
                "Add your income to see your spending health."
            )

        st.divider()


        # =================================================
        # QUICK ACTIONS
        # =================================================

        st.subheader(
            "⚡ Quick Actions"
        )

        col1, col2, col3 = st.columns(3)

        with col1:

            st.info(
                "➕ Add income or expense from "
                "the Add Transaction section."
            )

        with col2:

            st.info(
                "🧾 View and delete transactions "
                "from the History section."
            )

        with col3:

            st.info(
                "📊 Analyze your spending "
                "from the Analytics section."
            )

        st.divider()


        # =================================================
        # RECENT ACTIVITY
        # =================================================

        st.subheader(
            "🕐 Recent Activity"
        )

        if transactions:

            for transaction in transactions[:5]:

                transaction_type = transaction[2]
                amount = transaction[3]
                category = transaction[4]
                description = transaction[5]
                transaction_date = transaction[6]

                if transaction_type == "Income":

                    st.success(
                        f"🟢 **{category}**  |  "
                        f"+₹{amount:,.2f}  |  "
                        f"{transaction_date}"
                    )

                else:

                    st.error(
                        f"🔴 **{category}**  |  "
                        f"-₹{amount:,.2f}  |  "
                        f"{transaction_date}"
                    )

                if description:

                    st.caption(
                        description
                    )

        else:

            st.info(
                "No transactions yet. "
                "Add your first transaction!"
            )


    # =====================================================
    # ADD TRANSACTION PAGE
    # =====================================================

    elif page == "➕ Add Transaction":

        st.title(
            "➕ Add Transaction"
        )

        st.write(
            "Record your income or expense."
        )

        transaction_type = st.radio(
            "Transaction Type",
            [
                "Expense",
                "Income"
            ],
            horizontal=True
        )

        col1, col2 = st.columns(2)

        with col1:

            amount = st.number_input(
                "Amount (₹)",
                min_value=0.0,
                value=0.0,
                step=100.0
            )

        with col2:

            transaction_date = st.date_input(
                "Date",
                value=date.today()
            )

        if transaction_type == "Expense":

            categories = [
                "Food",
                "Travel",
                "Shopping",
                "Bills",
                "Entertainment",
                "Health",
                "Education",
                "Rent",
                "Subscriptions",
                "Other"
            ]

        else:

            categories = [
                "Salary",
                "Business",
                "Freelance",
                "Investment",
                "Bonus",
                "Other"
            ]

        category = st.selectbox(
            "Category",
            categories
        )

        description = st.text_area(
            "Description",
            placeholder="Example: Grocery shopping"
        )

        if st.button(
            "💾 Save Transaction",
            use_container_width=True
        ):

            if amount <= 0:

                st.warning(
                    "Please enter an amount greater than zero."
                )

            else:

                database.add_transaction(
                    user_id,
                    transaction_type,
                    amount,
                    category,
                    description,
                    transaction_date
                )

                st.success(
                    "✅ Transaction added successfully!"
                )

                st.rerun()


    # =====================================================
    # HISTORY PAGE
    # =====================================================

    elif page == "🧾 History":

        st.title(
            "🧾 Transaction History"
        )

        st.write(
            "Search, filter and delete your financial transactions."
        )

        search = st.text_input(
            "🔎 Search",
            placeholder="Search category, description, amount or date..."
        )

        filter_type = st.selectbox(
            "Transaction Type",
            [
                "All",
                "Income",
                "Expense"
            ]
        )

        filtered_transactions = transactions

        if filter_type != "All":

            filtered_transactions = [
                transaction
                for transaction in filtered_transactions
                if transaction[2] == filter_type
            ]

        if search:

            search_text = search.lower()

            filtered_transactions = [
                transaction
                for transaction in filtered_transactions
                if (
                    search_text in str(transaction[3]).lower()
                    or search_text in str(transaction[4]).lower()
                    or search_text in str(transaction[5]).lower()
                    or search_text in str(transaction[6]).lower()
                )
            ]

        st.write(
            f"Showing **{len(filtered_transactions)}** transaction(s)"
        )


        # =================================================
        # DELETE ALL
        # =================================================

        if transactions:

            with st.expander(
                "⚠️ Delete All History"
            ):

                st.warning(
                    "This will permanently delete all your transactions."
                )

                confirm_delete = st.checkbox(
                    "I understand and want to delete all history.",
                    key="delete_all_confirm"
                )

                if st.button(
                    "🗑️ Delete All History",
                    disabled=not confirm_delete,
                    use_container_width=True
                ):

                    database.delete_all_transactions(
                        user_id
                    )

                    st.success(
                        "All transaction history deleted."
                    )

                    st.rerun()

        st.divider()


        # =================================================
        # TRANSACTION LIST
        # =================================================

        if filtered_transactions:

            for transaction in filtered_transactions:

                transaction_id = transaction[0]
                transaction_type = transaction[2]
                amount = transaction[3]
                category = transaction[4]
                description = transaction[5]
                transaction_date = transaction[6]

                col1, col2, col3, col4 = st.columns(
                    [3, 2, 2, 1]
                )

                with col1:

                    if transaction_type == "Income":

                        st.success(
                            f"🟢 {category}"
                        )

                    else:

                        st.error(
                            f"🔴 {category}"
                        )

                    if description:

                        st.caption(
                            description
                        )

                with col2:

                    if transaction_type == "Income":

                        st.write(
                            f"**+₹{amount:,.2f}**"
                        )

                    else:

                        st.write(
                            f"**-₹{amount:,.2f}**"
                        )

                with col3:

                    st.write(
                        f"📅 {transaction_date}"
                    )

                with col4:

                    if st.button(
                        "🗑️",
                        key=f"delete_{transaction_id}"
                    ):

                        database.delete_transaction(
                            transaction_id,
                            user_id
                        )

                        st.rerun()

                st.divider()

        else:

            st.info(
                "No transactions found."
            )


    # =====================================================
    # ANALYTICS PAGE
    # =====================================================

    elif page == "📊 Analytics":

        st.title(
            "📊 Financial Analytics"
        )

        st.write(
            "Understand where your money is going."
        )

        expense_categories = (
            database.get_expense_by_category(
                user_id
            )
        )

        if expense_categories:

            st.subheader(
                "💸 Expense by Category"
            )

            chart_data = {
                "Category": [],
                "Amount": []
            }

            for category, amount in expense_categories:

                chart_data["Category"].append(
                    category
                )

                chart_data["Amount"].append(
                    amount
                )

            st.bar_chart(
                chart_data,
                x="Category",
                y="Amount",
                color="#ef4444"
            )

            st.subheader(
                "📋 Category Breakdown"
            )

            for category, amount in expense_categories:

                percentage = 0

                if total_expense > 0:

                    percentage = (
                        amount / total_expense
                    ) * 100

                col1, col2 = st.columns(
                    [4, 1]
                )

                with col1:

                    st.write(
                        f"**{category}**"
                    )

                    st.progress(
                        min(percentage, 100) / 100
                    )

                with col2:

                    st.write(
                        f"₹{amount:,.2f}"
                    )

                    st.caption(
                        f"{percentage:.1f}%"
                    )

        else:

            st.info(
                "Add some expenses to see analytics."
            )


    # =====================================================
    # SMART INSIGHTS PAGE
    # =====================================================

    elif page == "🤖 Smart Insights":

        st.title(
            "🤖 Smart Budget Assistant"
        )

        st.write(
            "Get simple financial recommendations "
            "based on your transactions."
        )

        expense_categories = (
            database.get_expense_by_category(
                user_id
            )
        )

        if total_income == 0:

            st.info(
                "💡 Add your income first to receive "
                "personalized insights."
            )

        else:

            percentage = (
                total_expense / total_income
            ) * 100

            st.subheader(
                "📌 Spending Status"
            )

            if percentage < 50:

                st.success(
                    f"Excellent! You have spent only "
                    f"{percentage:.1f}% of your income."
                )

            elif percentage < 80:

                st.warning(
                    f"You have spent {percentage:.1f}% "
                    f"of your income. Control your "
                    f"non-essential expenses."
                )

            else:

                st.error(
                    f"You have spent {percentage:.1f}% "
                    f"of your income. Consider reducing "
                    f"unnecessary expenses."
                )

            if expense_categories:

                highest = expense_categories[0]

                st.info(
                    f"🔍 Highest expense category: "
                    f"**{highest[0]}** — "
                    f"₹{highest[1]:,.2f}"
                )

            if balance > 0:

                st.success(
                    f"💰 Your current balance is "
                    f"₹{balance:,.2f}. "
                    f"Consider saving a portion."
                )

            elif balance < 0:

                st.error(
                    f"⚠️ Your expenses are higher than "
                    f"your income by "
                    f"₹{abs(balance):,.2f}."
                )

            else:

                st.warning(
                    "Your income and expenses are equal."
                )

            st.subheader(
                "💡 Smart Saving Tips"
            )

            tips = [
                "Track every expense, even small ones.",
                "Review your largest expense category.",
                "Set a monthly spending limit.",
                "Save a portion of every income.",
                "Avoid unnecessary impulse purchases."
            ]

            for tip in tips:

                st.write(
                    f"• {tip}"
                )


# =========================================================
# FOOTER
# =========================================================

if st.session_state.logged_in:

    st.divider()

    st.caption(
        "💰 SpendWise | AI-Based Personal Expense Analyzer & Budget Assistant"
    )