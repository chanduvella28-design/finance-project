import pandas as pd

# Load your real dataset
data = pd.read_csv("risk_dataset.csv")

print("Real data:")
print(data["risk"].value_counts())


# Create extra LOW-risk examples
low_data = pd.DataFrame({
    "principal_amount": [
        20000, 30000, 40000, 50000,
        25000, 35000, 45000, 60000,
        30000, 55000
    ],

    "interest_rate": [
        2, 2, 2.5, 2,
        2.5, 3, 2, 2.5,
        2, 3
    ],

    "loan_age_days": [
        30, 45, 60, 90,
        40, 50, 70, 80,
        35, 60
    ],

    "total_payments": [
        1, 2, 2, 3,
        2, 2, 3, 4,
        1, 2
    ],

    "payment_ratio": [
        1.0, 1.0, 0.95, 1.0,
        0.90, 0.95, 1.0, 0.95,
        1.0, 0.90
    ],

    "risk": [
        "LOW", "LOW", "LOW", "LOW",
        "LOW", "LOW", "LOW", "LOW",
        "LOW", "LOW"
    ]
})
# --------------------------------
# CREATE MEDIUM-RISK EXAMPLES
# --------------------------------

medium_data = pd.DataFrame({
    "principal_amount": [
        50000, 75000, 100000, 60000,
        80000, 120000, 45000, 90000,
        70000, 110000
    ],

    "interest_rate": [
        3, 4, 2.5, 3,
        4, 3, 5, 2.5,
        3.5, 4
    ],

    "loan_age_days": [
        60, 90, 75, 100,
        80, 120, 70, 110,
        95, 85
    ],

    "total_payments": [
        1, 1, 2, 2,
        2, 3, 1, 2,
        2, 2
    ],

    "payment_ratio": [
        0.50, 0.40, 0.60, 0.55,
        0.50, 0.65, 0.45, 0.55,
        0.60, 0.50
    ],

    "risk": [
        "MEDIUM", "MEDIUM", "MEDIUM", "MEDIUM",
        "MEDIUM", "MEDIUM", "MEDIUM", "MEDIUM",
        "MEDIUM", "MEDIUM"
    ]
})


# Combine real + temporary data
training_data = pd.concat(
    [data, low_data, medium_data],
    ignore_index=True
)


# Save
training_data.to_csv(
    "training_dataset.csv",
    index=False
)


print("\nTraining dataset:")
print(training_data)

print("\nRisk distribution:")
print(training_data["risk"].value_counts())

print("\nSaved as training_dataset.csv")