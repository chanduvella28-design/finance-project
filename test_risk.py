import joblib
import pandas as pd


# Load trained model
model = joblib.load("risk_model.pkl")


# Test customer
customer = pd.DataFrame([{
    "principal_amount": 50000,
    "interest_rate": 3,
    "loan_age_days": 60,
    "total_payments": 2,
    "payment_ratio": 0.50
}])


# Predict risk
prediction = model.predict(customer)


print("Predicted Risk:", prediction[0])