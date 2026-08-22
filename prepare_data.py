import psycopg2
import pandas as pd


# -----------------------------
# 1. DATABASE CONNECTION
# -----------------------------

conn = psycopg2.connect(
    host="aws-1-ap-south-1.pooler.supabase.com",
    database="postgres",
    user="postgres.grbthehtduyjalhtefmb",
    password="Raghu@707586",
    port="6543"
)

print("Database connected successfully!")


# -----------------------------
# 2. GET CUSTOMER DATA
# -----------------------------

customers = pd.read_sql(
    "SELECT * FROM customers",
    conn
)

print("\nCustomers:")
print(customers)


# -----------------------------
# 3. GET PAYMENT DATA
# -----------------------------

payments = pd.read_sql(
    "SELECT * FROM interest_payments",
    conn
)

print("\nInterest Payments:")
print(payments)
# -----------------------------
# 4. CONVERT DATE COLUMNS
# -----------------------------

customers["loan_date"] = pd.to_datetime(
    customers["loan_date"]
)

customers["due_date"] = pd.to_datetime(
    customers["due_date"]
)


# -----------------------------
# 5. COUNT TOTAL PAYMENTS
# -----------------------------

payment_counts = (
    payments
    .groupby("customer_id")
    .size()
    .reset_index(name="total_payments")
)

print("\nPayment counts:")
print(payment_counts)


# -----------------------------
# 6. JOIN PAYMENT COUNT
# WITH CUSTOMER DATA
# -----------------------------

customers = customers.merge(
    payment_counts,
    left_on="id",
    right_on="customer_id",
    how="left"
)

customers["total_payments"] = (
    customers["total_payments"]
    .fillna(0)
)


# -----------------------------
# 7. CALCULATE LOAN AGE
# -----------------------------

today = pd.Timestamp.today().normalize()

customers["loan_age_days"] = (
    today - customers["loan_date"]
).dt.days


# -----------------------------
# 8. CALCULATE DAYS OVERDUE
# -----------------------------

customers["days_overdue"] = (
    today - customers["due_date"]
).dt.days

customers["days_overdue"] = (
    customers["days_overdue"].clip(lower=0)
)


# -----------------------------
# 9. DISPLAY RESULT
# -----------------------------

print("\nCustomer ML Features:")
print(
    customers[
        [
            "id",
            "principal_amount",
            "interest_rate",
            "loan_age_days",
            "total_payments",
            "days_overdue"
        ]
    ]
)
customers["days_overdue"] = (
    today - customers["due_date"]
).dt.days

customers["days_overdue"] = (
    customers["days_overdue"].clip(lower=0)
)
# -----------------------------
# 9. CALCULATE EXPECTED PAYMENTS
# -----------------------------

def calculate_expected_payments(row):

    if row["duration_type"] == "DAILY":
        return row["loan_age_days"]

    elif row["duration_type"] == "MONTHLY":
        return row["loan_age_days"] // 30

    elif row["duration_type"] == "YEARLY":
        return row["loan_age_days"] // 365

    else:
        return 0


customers["expected_payments"] = customers.apply(
    calculate_expected_payments,
    axis=1
)


# -----------------------------
# 10. CALCULATE MISSED PAYMENTS
# -----------------------------

customers["missed_payments"] = (
    customers["expected_payments"]
    - customers["total_payments"]
)

customers["missed_payments"] = (
    customers["missed_payments"].clip(lower=0)
)


# -----------------------------
# 11. CALCULATE PAYMENT RATIO
# -----------------------------

customers["payment_ratio"] = (
    customers["total_payments"]
    /
    customers["expected_payments"].replace(0, 1)
)
# -----------------------------
# 12. CREATE RISK LABEL
# -----------------------------

def calculate_risk(row):

    missed = row["missed_payments"]
    overdue = row["days_overdue"]

    score = 0

    # Missed payment points
    if missed >= 3:
        score += 2
    elif missed >= 1:
        score += 1

    # Overdue points
    if overdue >= 30:
        score += 2
    elif overdue >= 7:
        score += 1

    # Final risk
    if score >= 4:
        return "HIGH"

    elif score >= 2:
        return "MEDIUM"

    else:
        return "LOW"


customers["risk"] = customers.apply(
    calculate_risk,
    axis=1
)
# -----------------------------
# 13. SHOW RISK
# -----------------------------

print("\nCustomer Risk:")

print(
    customers[
        [
            "id",
            "principal_amount",
            "total_payments",
            "expected_payments",
            "missed_payments",
            "days_overdue",
            "payment_ratio",
            "risk"
        ]
    ]
)
# -----------------------------
# 14. SAVE ML DATASET
# -----------------------------

dataset = customers[
    [
        "principal_amount",
        "interest_rate",
        "loan_age_days",
        "total_payments",
        "payment_ratio",
        "risk"
    ]
]

dataset.to_csv(
    "risk_dataset.csv",
    index=False
)

print("\nML Dataset:")
print(dataset)

print("\nRisk Distribution:")
print(dataset["risk"].value_counts())

print("\nSaved as risk_dataset.csv")

# -----------------------------
# 4. CLOSE DATABASE
# -----------------------------

conn.close()

print("\nDatabase connection closed.")