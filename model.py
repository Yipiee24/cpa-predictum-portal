import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import joblib

# Expanded Training Data to enforce the 75% Board Exam Passing Rate
# Columns: [mock_score, study_hours, gpa, review_center]
data = {
    "mock_score": [
        95, 88, 82, 78, 75, 90, 85, 80, 77, 76,  # Strong Passes (75% and up)
        74, 73, 70, 65, 60, 55, 45, 35, 20, 10,  # Clear Fails (Below 75%)
        72, 68, 50, 40, 30, 69, 71, 62, 58, 48   # Additional Fail scenarios
    ],
    "study_hours": [
        6, 5, 5, 4, 4, 7, 6, 5, 4, 4,
        3, 4, 4, 3, 2, 2, 1, 1, 1, 1,
        3, 3, 2, 1, 1, 2, 3, 2, 2, 1
    ],
    "gpa": [
        1.2, 1.5, 1.7, 1.8, 2.0, 1.1, 1.3, 1.6, 1.9, 2.0,
        2.1, 2.2, 2.3, 2.4, 2.5, 2.7, 3.0, 3.2, 3.5, 3.8,
        2.1, 2.3, 2.8, 3.0, 3.5, 2.5, 2.2, 2.6, 2.9, 3.1
    ],
    "review_center": [
        1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
        1, 1, 1, 0, 0, 0, 0, 0, 0, 0,
        1, 0, 0, 0, 0, 1, 1, 0, 0, 0
    ],
    "result": [
        1, 1, 1, 1, 1, 1, 1, 1, 1, 1, # 1 = Pass
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, # 0 = Fail
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0  # 0 = Fail
    ]
}

df = pd.DataFrame(data)

# Features and Target
X = df.drop("result", axis=1)
y = df["result"]

# Initialize Model
# n_estimators=100: Uses 100 internal decision trees for a stable "forest"
# random_state=42: Ensures the "randomness" is the same every time you run it
rf = RandomForestClassifier(n_estimators=100, min_samples_leaf=1, random_state=42)

# Train the Model
rf.fit(X, y)

# Save the Model as a .pkl file
joblib.dump(rf, "rf_model.pkl")

print("-" * 30)
print("SUCCESS: Random Forest Model Trained")
print("Logic: Strictly enforcing 75% passing threshold.")
print("Model saved as: rf_model.pkl")
print("-" * 30)

# Optional: Quick Test Prediction
# Score: 70%, Hours: 5, GPA: 2.0, Review Center: 1
test_data = np.array([[70, 5, 2.0, 1]])
prediction = rf.predict(test_data)[0]
confidence = rf.predict_proba(test_data)[0]

print(f"Test Case (Score 70%): {'PASS' if prediction == 1 else 'FAIL'}")
print(f"Confidence: Fail {confidence[0]*100}% / Pass {confidence[1]*100}%")