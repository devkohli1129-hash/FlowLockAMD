import shap
import xgboost as xgb
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.datasets import make_classification

# ---------------------------------
# Feature Names
# ---------------------------------
feature_names = ["rpm", "jitter", "mouse_entropy", "request_variance"]

# ---------------------------------
# Create Synthetic Dataset
# ---------------------------------
X, y = make_classification(
    n_samples=500,
    n_features=4,
    n_informative=3,
    n_redundant=0,
    random_state=42
)

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

# ---------------------------------
# Train Model
# ---------------------------------
model = xgb.XGBClassifier()
model.fit(X_train, y_train)

# SHAP Explainer
explainer = shap.TreeExplainer(model)


# ---------------------------------
# Risk Level Logic
# ---------------------------------
def get_risk_level(confidence):
    if confidence > 0.9:
        return "High Risk"
    elif confidence > 0.7:
        return "Medium Risk"
    else:
        return "Low Risk"


# ---------------------------------
# Main Explain Function
# ---------------------------------
def explain_prediction(feature_vector):

    sample = np.array(feature_vector).reshape(1, -1)

    # Prediction
    prediction = model.predict(sample)[0]
    confidence = model.predict_proba(sample)[0][prediction]

    # SHAP Values
    shap_values = explainer.shap_values(sample)
    importance = np.abs(shap_values[0])

    # Top 3 Features Ranked
    top_indices = np.argsort(importance)[-3:][::-1]
    important_features = [feature_names[i] for i in top_indices]

    risk_level = get_risk_level(confidence)

    result = {
        "prediction": "Suspicious" if prediction == 1 else "Normal",
        "confidence": round(float(confidence), 2),
        "risk_level": risk_level,
        "top_features": important_features
    }

    return result


# ---------------------------------
# Human Explanation Layer
# ---------------------------------
def generate_explanation(xai_output):

    if xai_output["prediction"] == "Suspicious":
        return (
            "Unusual behavioral signals were detected. "
            f"The system identified abnormal patterns in {', '.join(xai_output['top_features'])}. "
            "This may indicate automated or malicious interaction."
        )
    else:
        return "User behavior appears consistent with normal interaction patterns."