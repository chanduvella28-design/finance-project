import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

import joblib


# --------------------------------
# 1. LOAD DATASET
# --------------------------------

data = pd.read_csv("training_dataset.csv")

print("Dataset:")
print(data)


# --------------------------------
# 2. SELECT FEATURES
# --------------------------------

X = data[
    [
        "principal_amount",
        "interest_rate",
        "loan_age_days",
        "total_payments",
        "payment_ratio"
    ]
]


# --------------------------------
# 3. SELECT TARGET
# --------------------------------

y = data["risk"]
print("\nRisk distribution:")
print(y.value_counts())


print("\nFeatures (X):")
print(X)

print("\nTarget (y):")
print(y)


# --------------------------------
# 4. SPLIT DATA
# --------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.30,
    random_state=42,
    stratify=y
)


print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))


# --------------------------------
# 5. CREATE MODEL
# --------------------------------

model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)


# --------------------------------
# 6. TRAIN MODEL
# --------------------------------

model.fit(X_train, y_train)


print("\nModel training completed!")


# --------------------------------
# 7. MAKE PREDICTIONS
# --------------------------------

y_pred = model.predict(X_test)


print("\nPredictions:")
print(y_pred)


# --------------------------------
# 8. CHECK ACCURACY
# --------------------------------

accuracy = accuracy_score(
    y_test,
    y_pred
)

print("\nAccuracy:", accuracy)


# --------------------------------
# 9. CLASSIFICATION REPORT
# --------------------------------

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        y_pred,
        zero_division=0
    )
)


# --------------------------------
# 10. SAVE MODEL
# --------------------------------

joblib.dump(
    model,
    "risk_model.pkl"
)

print("\nModel saved as risk_model.pkl")