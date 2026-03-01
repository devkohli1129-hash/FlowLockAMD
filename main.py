from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from xai_engine import explain_prediction, generate_explanation
import requests

app = FastAPI(title="FlowLock AI Backend")

# 🔥 Enable CORS (Required for React frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, replace with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "phi"


# -----------------------------
# Request Model
# -----------------------------
class BehaviorInput(BaseModel):
    rpm: float
    jitter: float
    mouse_entropy: float
    request_variance: float
    question: str | None = None


# -----------------------------
# Root Route (Avoid 404)
# -----------------------------
@app.get("/")
def root():
    return {"status": "FlowLock Backend Running"}


# -----------------------------
# Analyze Endpoint
# -----------------------------
@app.post("/analyze")
def analyze(data: BehaviorInput):

    sample = [
        data.rpm,
        data.jitter,
        data.mouse_entropy,
        data.request_variance
    ]

    # 🔹 ML Prediction + SHAP Explanation
    result = explain_prediction(sample)
    explanation = generate_explanation(result)

    ai_reply = None

    # 🔹 Optional AI Coach
    if data.question:
        context = f"""
Prediction: {result['prediction']}
Confidence: {result['confidence']}
Risk Level: {result['risk_level']}
Indicators: {', '.join(result['top_features'])}

Question: {data.question}

Respond in 3-4 sentences. If suspicious, give one practical safety step.
"""

        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": context,
                    "stream": False
                },
                timeout=10  # Prevent hanging
            )

            if response.status_code == 200:
                ai_reply = response.json().get("response", "No AI response.")
            else:
                ai_reply = f"AI service returned status {response.status_code}"

        except requests.exceptions.RequestException:
            ai_reply = "AI service not reachable. Ensure Ollama is running."

    return {
        "analysis": result,
        "human_explanation": explanation,
        "ai_coach": ai_reply
    }