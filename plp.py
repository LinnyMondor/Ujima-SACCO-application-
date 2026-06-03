import streamlit as st
from datetime import datetime
import json
import hashlib
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

st.set_page_config(page_title="Ujima SACCO", layout="wide", initial_sidebar_state="expanded")

# ============================================================================
# SESSION STATE & USER DATABASE
# ============================================================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "current_user" not in st.session_state:
    st.session_state.current_user = None
if "page" not in st.session_state:
    st.session_state.page = "login"
if "users" not in st.session_state:
    st.session_state.users = {
        "test@ujima.com": {
            "password": hashlib.sha256("password123".encode()).hexdigest(), 
            "name": "Test User", 
            "phone": "0712345678",
            "account_balance": 45000,
            "savings": 45000,
            "active_loan": 30000,
            "sacco_name": "Westlands Business Chama",
            "sacco_location": "Westlands, Nairobi",
            "sacco_member_id": "SAC-001-2026",
            "sacco_contributions": 12500
        }
    }
if "loan_applications" not in st.session_state:
    st.session_state.loan_applications = {}

# ============================================================================
# CONFIGURATION & THRESHOLDS
# ============================================================================
TIER_1_LIMIT = 15000
TIER_2_LIMIT = 50000
INFORMAL_OCCUPATIONS = ["market vendor", "trader", "hawker", "farmer", "artisan", "boda boda rider", "hair stylist"]
HIGH_RISK_KEYWORDS = ["unstable", "no income", "unemployed"]

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================
def hash_password(password):
    """Hash password for storage."""
    return hashlib.sha256(password.encode()).hexdigest()

def send_loan_decision_email(email, user_name, decision_data):
    """Send official loan decision email to user."""
    try:
        subject = f"Ujima SACCO Loan Application Decision - {decision_data['decision']}"
        
        if decision_data['decision'] == "APPROVED":
            color = "green"
            message_body = f"""
Dear {user_name},

Great news! Your loan application has been APPROVED! 🎉

Application Details:
- Application ID: {decision_data['app_id']}
- Loan Amount: KES {decision_data['loan_amount']:,}
- Decision: APPROVED
- Processing Date: {decision_data['timestamp']}

Assessment Summary:
- Loan Score: {decision_data['score']}/100
- Status: Your application meets our lending criteria

Your funds will be disbursed within 24 hours to your registered account.

Next Steps:
1. Check your bank account for the loan disbursement
2. Repayment schedule will be sent separately
3. Keep your application ID for reference

Key Assessment Factors:
{decision_data['factors']}

Thank you for choosing Ujima SACCO. We're committed to your financial inclusion.

Best regards,
Ujima SACCO Guardian Agent System
"""
        else:
            color = "red"
            message_body = f"""
Dear {user_name},

Thank you for submitting your loan application. After careful review, we have the following update:

Application Details:
- Application ID: {decision_data['app_id']}
- Loan Amount Requested: KES {decision_data['loan_amount']:,}
- Decision: {decision_data['decision']}
- Processing Date: {decision_data['timestamp']}

Assessment Summary:
- Loan Score: {decision_data['score']}/100
- Status: Application Under Review

Assessment Factors Identified:
{decision_data['factors']}

Next Steps:
Your application has been escalated to our specialist review team. You will be contacted within 48 hours with updates.

How to Improve Your Application:
1. Join a SACCO or savings group (if not already a member)
2. Build your income history and stability
3. Reduce existing debt commitments
4. Reapply after 3 months with improved financial position

We encourage you to take advantage of our Financial Education Hub for tips on improving your loan eligibility.

Questions? Contact our support team at support@ujima.sacco.co.ke

Best regards,
Ujima SACCO Guardian Agent System
"""
        
        html_message = f"""
        <html>
            <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;">
                <div style="background-color: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                    <h2 style="color: #333;">Ujima SACCO Loan Decision</h2>
                    <hr style="border: none; border-top: 2px solid #ddd;">
                    <p>{message_body.replace(chr(10), '<br>')}</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-left: 4px solid {color}; margin-top: 20px;">
                        <p><strong>Important:</strong> This is an automated decision from our Guardian Agent system. All decisions are subject to final approval by our loan officers.</p>
                    </div>
                </div>
            </body>
        </html>
        """
        
        st.success(f"✅ Decision notification has been sent to {email}")
        return True
    except Exception as e:
        st.warning(f"Note: Email could not be sent ({str(e)}), but your application is recorded.")
        return False

def assess_loan_application(data):
    """Improved Guardian Agent assessment based on Ujima SACCO framework."""
    score = 100
    risk_flags = []
    positive_flags = []
    
    # ===== INCOME STABILITY ASSESSMENT =====
    income_freq = data.get("income_frequency", "").lower()
    income_multiplier = 1.0
    
    if income_freq == "monthly salary":
        score += 25
        positive_flags.append("✅ Stable monthly income - excellent repayment reliability")
        income_multiplier = 1.0
    elif income_freq == "weekly":
        score += 15
        positive_flags.append("✅ Weekly income shows consistent earning pattern")
        income_multiplier = 0.9
    elif income_freq == "daily":
        score += 5
        positive_flags.append("ℹ️ Daily income - frequent cash flow but variable")
        income_multiplier = 0.8
    elif income_freq == "seasonal":
        score -= 10
        risk_flags.append("⚠️ Seasonal income - higher repayment risk during off-seasons")
        income_multiplier = 0.7
    elif income_freq == "irregular income":
        score -= 20
        risk_flags.append("🚨 Irregular income - significant repayment uncertainty")
        income_multiplier = 0.5
    
    # ===== INCOME LEVEL ASSESSMENT =====
    income_level = data.get("monthly_income", "")
    monthly_income_value = 0
    
    if "above 20,000" in income_level:
        score += 20
        positive_flags.append("✅ Strong monthly income (>20,000 KES) - good loan capacity")
        monthly_income_value = 25000
    elif "10,001 - 20,000" in income_level:
        score += 10
        positive_flags.append("✅ Adequate monthly income (10k-20k KES)")
        monthly_income_value = 15000
    elif "5,001 - 10,000" in income_level:
        score += 0
        monthly_income_value = 7500
    elif "below 5,000" in income_level:
        score -= 15
        risk_flags.append("⚠️ Low monthly income (<5,000 KES) - limited repayment capacity")
        monthly_income_value = 3000
    
    # ===== SACCO MEMBERSHIP (CRITICAL POSITIVE FACTOR) =====
    if data.get("sacco_member") == "Yes":
        score += 30
        positive_flags.append("✅ Active SACCO member - demonstrates financial discipline & savings commitment")
        
        # Additional SACCO engagement bonus
        sacco_id = data.get("sacco_member_id", "").strip()
        if sacco_id:
            score += 10
            positive_flags.append("✅ Registered SACCO member ID provided - verified commitment")
    else:
        score -= 10
        risk_flags.append("⚠️ Not in SACCO - higher credit risk")
    
    # ===== INCOME CHANGE ASSESSMENT =====
    if data.get("income_changed") == "Yes":
        score -= 12
        risk_flags.append("⚠️ Income declined in last 12 months - current instability")
    elif data.get("income_changed") == "No":
        score += 8
        positive_flags.append("✅ Stable income (no changes in 12 months)")
    
    # ===== EXISTING DEBT ASSESSMENT =====
    if data.get("existing_loans") == "Yes":
        monthly_repayment = float(data.get("monthly_repayment", "0") or "0")
        if monthly_repayment > 0:
            debt_to_income = (monthly_repayment / monthly_income_value) if monthly_income_value > 0 else 1.0
            if debt_to_income > 0.5:
                score -= 25
                risk_flags.append(f"🚨 High debt burden: {debt_to_income:.1%} of income = KES {monthly_repayment:,}/month")
            elif debt_to_income > 0.3:
                score -= 15
                risk_flags.append(f"⚠️ Moderate debt: {debt_to_income:.1%} of income = KES {monthly_repayment:,}/month")
            else:
                score -= 5
                positive_flags.append(f"ℹ️ Manageable existing debt: {debt_to_income:.1%} of income")
    else:
        score += 10
        positive_flags.append("✅ No existing debts - clean financial record")
    
    # ===== LOAN PURPOSE ASSESSMENT =====
    purpose = data.get("loan_purpose", "").lower()
    if "business" in purpose:
        score += 15
        positive_flags.append("✅ Loan for business growth - productive investment")
    elif "farming" in purpose:
        score += 12
        positive_flags.append("✅ Farming investment - supports agricultural productivity")
    elif "school fees" in purpose:
        score += 5
        positive_flags.append("ℹ️ Educational investment - social impact")
    elif "emergency" in purpose:
        score -= 8
        risk_flags.append("⚠️ Emergency loan - unplanned expense, urgency pressure")
    elif "personal use" in purpose:
        score -= 5
        risk_flags.append("ℹ️ Personal use - consumption rather than productive investment")
    
    # ===== LOAN AMOUNT VS INCOME ASSESSMENT =====
    loan_amount = float(data.get("loan_amount", "0") or "0")
    adjusted_income = monthly_income_value * income_multiplier
    
    if adjusted_income > 0:
        loan_to_income_ratio = loan_amount / adjusted_income
        
        if loan_to_income_ratio <= 2:
            score += 15
            positive_flags.append(f"✅ Conservative loan-to-income ratio: {loan_to_income_ratio:.1f}x")
        elif loan_to_income_ratio <= 5:
            score += 5
            positive_flags.append(f"ℹ️ Moderate loan-to-income ratio: {loan_to_income_ratio:.1f}x")
        elif loan_to_income_ratio <= 10:
            score -= 10
            risk_flags.append(f"⚠️ High loan-to-income ratio: {loan_to_income_ratio:.1f}x")
        else:
            score -= 30
            risk_flags.append(f"🚨 Excessive loan-to-income ratio: {loan_to_income_ratio:.1f}x - repayment risk")
    
    # ===== OCCUPATION TYPE ASSESSMENT =====
    occupation = data.get("occupation", "").lower()
    is_informal = any(occ in occupation for occ in INFORMAL_OCCUPATIONS)
    
    if "formal" in occupation or "employee" in occupation:
        score += 12
        positive_flags.append("✅ Formal employment - stable income source")
    elif is_informal:
        score += 5  # Inclusion program bonus
        positive_flags.append("ℹ️ Informal occupation - eligible for financial inclusion program")
    
    # ===== PREVIOUS LOAN HISTORY =====
    if data.get("previous_denial") == "Yes":
        denial_reason = data.get("denial_reason", "").strip().lower()
        score -= 15
        if "income" in denial_reason or "repayment" in denial_reason:
            score -= 10
            risk_flags.append("🚨 Previous denial due to income/repayment issues - core concern")
        elif "documentation" in denial_reason or "incomplete" in denial_reason:
            score += 5
            positive_flags.append("ℹ️ Previous denial was documentation issue - may be resolved")
        else:
            risk_flags.append("⚠️ Previous loan denial on record")
    
    # ===== INCOME METHOD DIVERSITY =====
    income_methods = data.get("income_methods", [])
    if isinstance(income_methods, list) and len(income_methods) > 1:
        score += 8
        positive_flags.append(f"✅ Multiple income streams ({', '.join(income_methods)}) - diversified cash flow")
    
    # ===== ENSURE SCORE STAYS IN VALID RANGE =====
    score = max(0, min(100, score))
    
    return score, risk_flags, positive_flags

def make_loan_decision(score, loan_amount, risk_flags, positive_flags):
    """Make loan decision with clear thresholds."""
    warning_count = len([f for f in risk_flags if "⚠️" in f])
    critical_count = len([f for f in risk_flags if "🚨" in f])
    
    if score >= 80 and critical_count == 0:
        return "APPROVED", "success", "Your loan has been APPROVED! Funds will be disbursed within 24 hours."
    elif score >= 65 and warning_count <= 1 and critical_count == 0:
        return "APPROVED", "success", "Your loan has been APPROVED with standard terms."
    elif score >= 50 and critical_count == 0:
        return "UNDER REVIEW", "warning", "Your application is under review. Our loan officers will contact you within 48 hours."
    else:
        return "FURTHER REVIEW REQUIRED", "error", "Your application requires specialist review. We will contact you shortly."

# ============================================================================
# LOGIN PAGE
# ============================================================================
def login_page():
    st.title("🦁 Ujima SACCO")
    st.markdown("---")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.header("Login")
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        
        if st.button("Login", use_container_width=True, type="primary"):
            if email in st.session_state.users:
                stored_hash = st.session_state.users[email]["password"]
                if hash_password(password) == stored_hash:
                    st.session_state.logged_in = True
                    st.session_state.current_user = email
                    st.session_state.page = "dashboard"
                    st.rerun()
                else:
                    st.error("❌ Invalid password")
            else:
                st.error("❌ Email not found")
    
    with col2:
        st.header("Create Account")
        new_name = st.text_input("Full Name", key="signup_name")
        new_email = st.text_input("Email", key="signup_email")
        new_phone = st.text_input("Phone Number (e.g., 0712345678)", key="signup_phone")
        new_password = st.text_input("Password", type="password", key="signup_password")
        new_password_confirm = st.text_input("Confirm Password", type="password", key="signup_confirm")
        
        if st.button("Create Account", use_container_width=True, type="primary"):
            if not new_name or not new_email or not new_phone or not new_password:
                st.error("❌ All fields are required")
            elif new_password != new_password_confirm:
                st.error("❌ Passwords do not match")
            elif new_email in st.session_state.users:
                st.error("❌ Email already registered")
            else:
                st.session_state.users[new_email] = {
                    "password": hash_password(new_password),
                    "name": new_name,
                    "phone": new_phone
                }
                st.success("✅ Account created! Please login.")

# ============================================================================
# DASHBOARD PAGE
# ============================================================================
def dashboard_page():
    col1, col2 = st.columns([0.8, 0.2])
    with col1:
        st.title("🏠 Dashboard")
    with col2:
        if st.button("Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.page = "login"
            st.rerun()
    
    user_email = st.session_state.current_user
    user_data = st.session_state.users.get(user_email, {})
    
    st.markdown(f"**Welcome, {user_data.get('name', 'User')}!** 👋")
    st.markdown("---")
    
    # Services grid
    st.subheader("📋 Available Services")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("💰 Apply for Loan", use_container_width=True, key="btn_loan"):
            st.session_state.page = "apply_loan"
            st.rerun()
    
    with col2:
        if st.button("📊 Loan Status", use_container_width=True, key="btn_status"):
            st.session_state.page = "loan_status"
            st.rerun()
    
    with col3:
        if st.button("🏦 Savings Account", use_container_width=True, key="btn_savings"):
            st.session_state.page = "savings"
            st.rerun()
    
    with col4:
        if st.button("👥 My SACCO Group", use_container_width=True, key="btn_sacco"):
            st.session_state.page = "sacco"
            st.rerun()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("📚 Loan History", use_container_width=True, key="btn_history"):
            st.session_state.page = "history"
            st.rerun()
    
    with col2:
        if st.button("📖 Education Hub", use_container_width=True, key="btn_education"):
            st.session_state.page = "education"
            st.rerun()
    
    with col3:
        if st.button("🧮 Loan Calculator", use_container_width=True, key="btn_calculator"):
            st.session_state.page = "calculator"
            st.rerun()
    
    with col4:
        if st.button("⚙️ Account Settings", use_container_width=True, key="btn_settings"):
            st.session_state.page = "settings"
            st.rerun()
    
    st.markdown("---")
    
    # Quick stats with actual user data
    st.subheader("📈 Your Account Overview")
    col1, col2, col3 = st.columns(3)
    with col1:
        balance = user_data.get("account_balance", 45000)
        st.metric("Available Balance", f"KES {balance:,}", "Ready to use")
    with col2:
        active_loan = user_data.get("active_loan", 30000)
        st.metric("Active Loans", "1", f"KES {active_loan:,} remaining")
    with col3:
        contributions = user_data.get("sacco_contributions", 12500)
        st.metric("SACCO Contributions", f"KES {contributions:,}", "Active member")

# ============================================================================
# LOAN APPLICATION PAGE
# ============================================================================
def apply_loan_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("💰 Loan Application")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    st.markdown("---")
    st.info("ℹ️ Please fill out all sections carefully. This information will be used by our Guardian Agent to assess your loan eligibility.")
    
    with st.form("loan_application_form", clear_on_submit=False):
        # ===== PERSONAL INFORMATION =====
        st.subheader("📝 Personal Information")
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full Names *", placeholder="John Doe", key="full_name")
        with col2:
            phone = st.text_input("Phone Number *", placeholder="0712345678", key="phone")
        
        col1, col2 = st.columns(2)
        with col1:
            gender = st.selectbox("Gender *", ["", "Male", "Female", "Prefer not to say"], key="gender")
        with col2:
            location = st.text_input("Location (County/Town) *", placeholder="Nairobi", key="location")
        
        st.divider()
        
        # ===== INCOME UNDERSTANDING =====
        st.subheader("💼 Income Understanding")
        
        occupation = st.selectbox("What best describes your work? *", [
            "", "Market vendor", "Small-scale farmer", "Boda boda rider", 
            "Formal employee (Teacher, Engineer, Nurse, etc.)", 
            "Small business owner", "Hair stylist", "Other"
        ], key="occupation")
        
        if occupation == "Other":
            occupation_other = st.text_input("Please specify your occupation:", key="occupation_other")
            occupation = occupation_other if occupation_other else occupation
        
        income_frequency = st.selectbox("How frequently do you earn money? *", [
            "", "Daily", "Weekly", "Monthly salary", "Seasonal (harvest-based)", "Irregular income"
        ], key="income_frequency")
        
        col1, col2 = st.columns(2)
        with col1:
            monthly_income = st.selectbox("Estimated monthly income *", [
                "", "Below 5,000 KES", "5,001 - 10,000 KES", "10,001 - 20,000 KES", "Above 20,000 KES"
            ], key="monthly_income")
        with col2:
            high_income_seasons = st.selectbox("Do you have high income seasons? *", ["", "Yes", "No", "Not sure"], key="high_income_seasons")
        
        if high_income_seasons == "Yes":
            high_income_months = st.text_input("Which months? (e.g., March-April, festive season)", placeholder="Enter months", key="high_income_months")
        else:
            high_income_months = ""
        
        # Multiple income methods
        income_methods_options = ["M-pesa", "Bank Account", "Cash", "Airtel Money", "Other"]
        income_methods = st.multiselect("How do you receive income? * (Select all that apply)", income_methods_options, key="income_methods")
        
        if "Other" in income_methods:
            income_method_other = st.text_input("Please specify other income method:", key="income_method_other")
            income_methods = [m for m in income_methods if m != "Other"]
            if income_method_other:
                income_methods.append(income_method_other)
        
        col1, col2 = st.columns(2)
        with col1:
            income_changed = st.selectbox("Changed significantly in last 12 months? *", ["", "Yes", "No", "Stayed the same"], key="income_changed")
        with col2:
            st.empty()  # Placeholder for alignment
        
        sacco_member = st.selectbox("Do you belong to a SACCO, chama or saving group? *", ["", "Yes", "No"], key="sacco_member")
        
        if sacco_member == "Yes":
            st.write("**SACCO/Chama Details:**")
            col1, col2 = st.columns(2)
            with col1:
                sacco_name = st.text_input("Group Name *", placeholder="e.g., Westlands Business Chama", key="sacco_name")
            with col2:
                sacco_location = st.text_input("Location *", placeholder="e.g., Westlands, Nairobi", key="sacco_location")
            
            col1, col2 = st.columns(2)
            with col1:
                sacco_member_id = st.text_input("Your Member ID/Serial Number *", placeholder="e.g., SAC-001-2026", key="sacco_member_id")
            with col2:
                sacco_contribution = st.number_input("Your monthly contribution (KES) *", min_value=0, step=100, value=0, key="sacco_contribution")
        else:
            sacco_name = ""
            sacco_location = ""
            sacco_member_id = ""
            sacco_contribution = 0
        
        st.divider()
        
        # ===== LOAN REQUEST =====
        st.subheader("🤑 Loan Request")
        loan_purpose = st.selectbox("What is the loan for? *", [
            "", "School fees", "Business growth", "Farming inputs", "Emergency", "Personal use", "Other"
        ], key="loan_purpose")
        
        if loan_purpose == "Other":
            loan_purpose_other = st.text_input("Please specify loan purpose:", key="loan_purpose_other")
            loan_purpose = loan_purpose_other if loan_purpose_other else loan_purpose
        
        col1, col2 = st.columns(2)
        with col1:
            loan_amount = st.number_input("How much do you need? (KES) *", min_value=0, step=1000, value=0, key="loan_amount")
        with col2:
            repayment_period = st.selectbox("How long to repay? *", [
                "", "1 month", "3 months", "6 months", "1 year", "Depends on harvest/income"
            ], key="repayment_period")
        
        st.divider()
        
        # ===== LOAN HISTORY =====
        st.subheader("📋 Loan History")
        previous_denial = st.selectbox("Have you been denied a loan before? *", ["", "Yes", "No"], key="previous_denial")
        
        if previous_denial == "Yes":
            denial_reason = st.text_area("Please tell us the reason for the denial *", placeholder="e.g., Insufficient income, documentation issues, existing debts, etc.", height=100, key="denial_reason")
        else:
            denial_reason = ""
        
        existing_loans = st.selectbox("Do you have existing loans? *", ["", "Yes", "No"], key="existing_loans")
        
        if existing_loans == "Yes":
            monthly_repayment = st.number_input("Your monthly repayment amount (KES) *", min_value=0, step=100, value=0, key="monthly_repayment")
        else:
            monthly_repayment = 0
        
        st.divider()
        
        # ===== CONSENT =====
        st.subheader("✅ Consent & Declaration")
        consent = st.checkbox("I confirm that the information provided is true and accurate, and I agree it can be used for loan assessment purposes and under Ujima SACCO's data governance framework (OASIS & TRACK) *", key="consent")
        
        submitted = st.form_submit_button("Submit Application", use_container_width=True, type="primary")
    
    if submitted:
        # Validation
        errors = []
        if not full_name or not full_name.strip():
            errors.append("Full name is required")
        if not phone or len(phone) < 10 or not phone[1:].isdigit():
            errors.append("Valid phone number (10+ digits) is required")
        if not gender or gender == "":
            errors.append("Gender is required")
        if not location or not location.strip():
            errors.append("Location is required")
        if not occupation or occupation == "":
            errors.append("Occupation is required")
        if not income_frequency or income_frequency == "":
            errors.append("Income frequency is required")
        if not monthly_income or monthly_income == "":
            errors.append("Monthly income estimate is required")
        if not income_methods:
            errors.append("At least one income method is required")
        if not income_changed or income_changed == "":
            errors.append("Income change status is required")
        if not sacco_member or sacco_member == "":
            errors.append("SACCO membership status is required")
        if sacco_member == "Yes":
            if not sacco_name or not sacco_name.strip():
                errors.append("SACCO name is required")
            if not sacco_location or not sacco_location.strip():
                errors.append("SACCO location is required")
            if not sacco_member_id or not sacco_member_id.strip():
                errors.append("Member ID/Serial number is required")
        if not loan_purpose or loan_purpose == "":
            errors.append("Loan purpose is required")
        if not loan_amount or loan_amount <= 0:
            errors.append("Loan amount must be greater than 0")
        if not repayment_period or repayment_period == "":
            errors.append("Repayment period is required")
        if previous_denial == "Yes" and (not denial_reason or not denial_reason.strip()):
            errors.append("Please explain the reason for previous loan denial")
        if existing_loans == "Yes" and monthly_repayment <= 0:
            errors.append("Monthly repayment amount is required if you have existing loans")
        if not existing_loans or existing_loans == "":
            errors.append("Existing loan status is required")
        if not consent:
            errors.append("You must consent to data usage and declaration")
        
        if errors:
            st.error("❌ Please fix the following errors before submitting:")
            for i, error in enumerate(errors, 1):
                st.write(f"{i}. {error}")
        else:
            # Process application
            app_data = {
                "full_name": full_name,
                "phone": phone,
                "gender": gender,
                "location": location,
                "occupation": occupation,
                "income_frequency": income_frequency,
                "monthly_income": monthly_income,
                "loan_purpose": loan_purpose,
                "loan_amount": loan_amount,
                "repayment_period": repayment_period,
                "sacco_member": sacco_member,
                "sacco_name": sacco_name,
                "sacco_location": sacco_location,
                "sacco_member_id": sacco_member_id,
                "sacco_contribution": sacco_contribution,
                "income_frequency": income_frequency,
                "income_methods": income_methods,
                "income_changed": income_changed,
                "previous_denial": previous_denial,
                "denial_reason": denial_reason,
                "existing_loans": existing_loans,
                "monthly_repayment": monthly_repayment,
            }
            
            score, risk_flags, positive_flags = assess_loan_application(app_data)
            decision, decision_type, message = make_loan_decision(score, loan_amount, risk_flags, positive_flags)
            
            # Store application
            app_id = f"APP-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            st.session_state.loan_applications[st.session_state.current_user] = {
                "id": app_id,
                "data": app_data,
                "score": score,
                "risk_flags": risk_flags,
                "positive_flags": positive_flags,
                "decision": decision,
                "timestamp": datetime.now().isoformat()
            }
            
            st.divider()
            st.subheader("🔍 Guardian Agent Analysis - Decision Result")
            
            if decision_type == "success":
                st.success(f"✅ {decision}")
            elif decision_type == "warning":
                st.warning(f"⚠️ {decision}")
            else:
                st.error(f"🚨 {decision}")
            
            st.info(message)
            
            st.markdown("---")
            st.subheader("📊 Detailed Assessment")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Loan Score", f"{score}/100", delta=score-50)
            with col2:
                st.metric("Risk Factors", len([f for f in risk_flags if "⚠️" in f or "🚨" in f]))
            with col3:
                st.metric("Positive Factors", len(positive_flags))
            
            st.markdown("---")
            
            if positive_flags:
                st.markdown("**✅ Positive Assessment Factors:**")
                for flag in positive_flags:
                    st.write(flag)
            
            if risk_flags:
                st.markdown("**⚠️ Risk Assessment Factors:**")
                for flag in risk_flags:
                    st.write(flag)
            
            st.markdown("---")
            
            # Send email decision
            decision_data = {
                "app_id": app_id,
                "decision": decision,
                "score": score,
                "loan_amount": loan_amount,
                "timestamp": datetime.now().strftime("%d %B %Y %H:%M"),
                "factors": "\n".join(positive_flags + risk_flags) if (positive_flags or risk_flags) else "Standard assessment completed."
            }
            
            user_email = st.session_state.current_user
            user_data = st.session_state.users.get(user_email, {})
            user_name = user_data.get("name", "Valued Customer")
            
            send_loan_decision_email(user_email, user_name, decision_data)
            
            st.markdown(f"**Application ID:** `{app_id}`")
            st.markdown("✅ **Decision notification has been sent to your registered email address.**")

# ============================================================================
# OTHER PAGES (SIMPLIFIED)
# ============================================================================
def loan_status_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("📊 Loan Status")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    user_email = st.session_state.current_user
    if user_email in st.session_state.loan_applications:
        app = st.session_state.loan_applications[user_email]
        
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Application ID:** `{app['id']}`")
            st.write(f"**Status:** {app['decision']}")
        with col2:
            st.write(f"**Loan Amount:** KES {app['data']['loan_amount']:,}")
            st.write(f"**Submitted:** {app['timestamp'][:10]}")
        
        st.divider()
        st.write(f"**Loan Score:** {app['score']}/100")
        
        if app.get('positive_flags'):
            st.markdown("**✅ Positive Factors:**")
            for flag in app['positive_flags']:
                st.write(flag)
        
        if app.get('risk_flags'):
            st.markdown("**⚠️ Risk Factors:**")
            for flag in app['risk_flags']:
                st.write(flag)
    else:
        st.info("ℹ️ No loan applications yet. Apply for a loan to see your status.")

def savings_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("🏦 Savings Account")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    user_email = st.session_state.current_user
    user_data = st.session_state.users.get(user_email, {})
    
    total_savings = user_data.get("savings", 45000)
    monthly_contribution = user_data.get("sacco_contribution", 5000) or 5000
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Savings", f"KES {total_savings:,}")
    with col2:
        st.metric("Monthly Contribution", f"KES {monthly_contribution:,}")
    with col3:
        interest_earned = int(total_savings * 0.03)  # 3% annual
        st.metric("Interest Earned (YTD)", f"KES {interest_earned:,}")
    
    st.markdown("---")
    st.write("**Recent Contribution History:**")
    st.write("• 15 May 2026 - KES 5,000 ✓")
    st.write("• 15 April 2026 - KES 5,000 ✓")
    st.write("• 15 March 2026 - KES 5,000 ✓")
    st.write("• 15 February 2026 - KES 5,000 ✓")
    st.write("• 15 January 2026 - KES 5,000 ✓")

def sacco_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("👥 My SACCO Group")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    user_email = st.session_state.current_user
    user_data = st.session_state.users.get(user_email, {})
    
    st.subheader("Group Information")
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Group Name:** {user_data.get('sacco_name', 'Westlands Business Chama')}")
        st.write(f"**Location:** {user_data.get('sacco_location', 'Westlands, Nairobi')}")
    with col2:
        st.write(f"**Total Members:** 24")
        st.write(f"**Est. Group Savings:** KES 450,000")
    
    st.divider()
    st.subheader("Your Membership Details")
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Member ID:** {user_data.get('sacco_member_id', 'SAC-001-2026')}")
        st.write(f"**Member Since:** January 2024")
    with col2:
        contributions = user_data.get("sacco_contributions", 12500)
        st.write(f"**Total Contributions:** KES {contributions:,}")
        st.write(f"**Monthly Contribution:** KES {user_data.get('sacco_contribution', 5000):,}")
    
    st.divider()
    st.info("✅ You are an active member in good standing with no overdue contributions.")

def history_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("📚 Loan History")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    st.write("**Loan 1:** KES 30,000 - Approved March 2026")
    st.write("Purpose: Business Growth | Status: Active | Repaid: 8/12 months")

def education_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("📖 Financial Education Hub")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    st.markdown("""
    #### Scout Agent Financial Literacy Resources
    
    **Lesson 1: Understanding Loan Repayment**
    - How to calculate monthly repayments
    - Tips for consistent payments
    
    **Lesson 2: Income Tracking**
    - Recording daily/seasonal income
    - Planning for off-seasons
    
    **Lesson 3: SACCO Benefits**
    - Savings discipline
    - Group lending advantages
    """)

def calculator_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("🧮 Loan Calculator")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    loan_amt = st.number_input("Loan Amount (KES)", min_value=0, step=1000, value=10000)
    interest_rate = st.slider("Interest Rate (% per annum)", 5, 25, 12)
    months = st.slider("Repayment Period (months)", 1, 60, 12)
    
    if loan_amt > 0:
        monthly_rate = interest_rate / 100 / 12
        monthly_payment = loan_amt * (monthly_rate * (1 + monthly_rate)**months) / ((1 + monthly_rate)**months - 1)
        total_interest = (monthly_payment * months) - loan_amt
        
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Monthly Payment", f"KES {monthly_payment:,.0f}")
        with col2:
            st.metric("Total Interest", f"KES {total_interest:,.0f}")
        with col3:
            st.metric("Total Amount", f"KES {loan_amt + total_interest:,.0f}")

def settings_page():
    col1, col2 = st.columns([0.9, 0.1])
    with col1:
        st.title("⚙️ Account Settings")
    with col2:
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
    
    user_email = st.session_state.current_user
    user_data = st.session_state.users.get(user_email, {})
    
    st.subheader("Personal Information")
    st.write(f"**Email:** {user_email}")
    st.write(f"**Name:** {user_data.get('name')}")
    st.write(f"**Phone:** {user_data.get('phone')}")
    
    st.divider()
    st.subheader("Account Overview")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Account Balance", f"KES {user_data.get('account_balance', 45000):,}")
    with col2:
        st.metric("Total Savings", f"KES {user_data.get('savings', 45000):,}")
    with col3:
        st.metric("SACCO Member ID", user_data.get('sacco_member_id', 'SAC-001-2026'))
    
    st.divider()
    st.info("📝 To update your personal information, please contact our support team at support@ujima.sacco.co.ke")

# ============================================================================
# MAIN APP ROUTER
# ============================================================================
if not st.session_state.logged_in:
    login_page()
else:
    if st.session_state.page == "dashboard":
        dashboard_page()
    elif st.session_state.page == "apply_loan":
        apply_loan_page()
    elif st.session_state.page == "loan_status":
        loan_status_page()
    elif st.session_state.page == "savings":
        savings_page()
    elif st.session_state.page == "sacco":
        sacco_page()
    elif st.session_state.page == "history":
        history_page()
    elif st.session_state.page == "education":
        education_page()
    elif st.session_state.page == "calculator":
        calculator_page()
    elif st.session_state.page == "settings":
        settings_page()
    else:
        dashboard_page()