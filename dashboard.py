import streamlit as st
import streamlit.components.v1 as components
import requests
from xai_engine import explain_prediction

# -------------------------------
# CONFIG
# -------------------------------
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "phi"

st.set_page_config(
    page_title="FlowLock Academic",
    page_icon="🔐",
    layout="wide"
)

# -------------------------------
# GLOBAL STYLING
# -------------------------------
st.markdown("""
<style>

html, body, [class*="css"]  {
    background: radial-gradient(circle at 20% 20%, #0f172a 0%, #020617 70%);
    color: white;
}

/* Remove Streamlit top padding */
.block-container {
    padding-top: 2rem;
    padding-left: 3rem;
    padding-right: 3rem;
}

/* Navbar */
.navbar {
    display:flex;
    justify-content:space-between;
    align-items:center;
    padding-bottom:20px;
    font-weight:600;
    font-size:18px;
}

/* Hero */
.hero-title {
    font-size:48px;
    font-weight:700;
    text-align:center;
    margin-top:30px;
}

.hero-sub {
    text-align:center;
    font-size:18px;
    color:#94a3b8;
    margin-bottom:50px;
}

/* Glass Cards */
.glass {
    background: rgba(255,255,255,0.05);
    backdrop-filter: blur(14px);
    border-radius:16px;
    padding:25px;
    transition: all 0.3s ease;
    border: 1px solid rgba(255,255,255,0.05);
}

.glass:hover {
    transform: translateY(-5px);
    box-shadow: 0 0 25px rgba(255, 70, 70, 0.3);
}

/* Section Spacing */
.section {
    margin-top:60px;
}

/* Footer */
.footer {
    text-align:center;
    margin-top:80px;
    color:#64748b;
    font-size:14px;
}

</style>
""", unsafe_allow_html=True)

# -------------------------------
# NAVBAR
# -------------------------------
st.markdown("""
<div class="navbar">
    <div>🔐 FlowLock Academic</div>
    <div>Explainable AI • Edge Security • Privacy-First</div>
</div>
""", unsafe_allow_html=True)

# -------------------------------
# HERO SECTION
# -------------------------------
st.markdown('<div class="hero-title">AI-Powered Student Security Coach</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Detect suspicious behavior. Explain it clearly. Protect students — all locally.</div>', unsafe_allow_html=True)

# -------------------------------
# FEATURES
# -------------------------------
col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    <div class="glass">
    <h4>🧠 Behavioral AI</h4>
    Detects bot-like patterns using machine learning models trained on interaction rhythm.
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="glass">
    <h4>🔍 Explainable AI</h4>
    SHAP analysis reveals exactly which behavioral signals triggered detection.
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="glass">
    <h4>🤖 On-Device LLM</h4>
    Generates security advice locally — no cloud, no data exposure.
    </div>
    """, unsafe_allow_html=True)

# -------------------------------
# ANALYSIS SECTION
# -------------------------------
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.header("🔎 Live Behavioral Analysis")

left, right = st.columns(2)

with left:
    st.markdown('<div class="glass">', unsafe_allow_html=True)
    rpm = st.slider("RPM", 0, 300, 120)
    jitter = st.slider("Jitter", 0.0, 1.0, 0.05)
    mouse_entropy = st.slider("Mouse Entropy", 0.0, 1.0, 0.1)
    request_variance = st.slider("Request Variance", 0, 300, 150)
    analyze = st.button("Analyze Behavior")
    st.markdown('</div>', unsafe_allow_html=True)

with right:
    if analyze:
        sample = [rpm, jitter, mouse_entropy, request_variance]
        result = explain_prediction(sample)

        st.markdown('<div class="glass">', unsafe_allow_html=True)
        st.subheader(result["prediction"])
        st.write(f"Confidence: {result['confidence']}")
        st.progress(result["confidence"])
        st.write(f"Risk Level: {result['risk_level']}")
        st.write("Top Indicators:")
        for f in result["top_features"]:
            st.write(f"• {f}")
        st.markdown('</div>', unsafe_allow_html=True)

        st.session_state.last_result = result

# -------------------------------
# AI COACH SECTION
# -------------------------------
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.header("🤖 Ask the Security Coach")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

question = st.text_input("Ask about the analysis...")

def chatbot_response(question, result):
    if result is None:
        return "Please run the analysis first."

    context = f"""
You are FlowLock Academic, an AI cybersecurity mentor running locally.

Prediction: {result['prediction']}
Confidence: {result['confidence']}
Risk Level: {result['risk_level']}
Indicators: {', '.join(result['top_features'])}

Question: {question}

Respond clearly in 3-4 sentences.
If suspicious, give one practical safety action.
"""

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": OLLAMA_MODEL,
            "prompt": context,
            "stream": False
        }
    )

    return response.json()["response"]

if st.button("Ask") and question:
    with st.spinner("AI generating response..."):
        reply = chatbot_response(question, st.session_state.get("last_result"))
    st.session_state.chat_history.append(("You", question))
    st.session_state.chat_history.append(("FlowLock AI", reply))

for sender, message in st.session_state.chat_history:
    if sender == "You":
        st.markdown(f"**You:** {message}")
    else:
        st.markdown(f"**FlowLock AI:** {message}")

# -------------------------------
# FOOTER
# -------------------------------
st.markdown("""
<div class="footer">
🔒 All AI processing runs locally. No student data leaves the device.<br>
Built for AMD Slingshot — Edge AI • Privacy • Explainability
</div>
""", unsafe_allow_html=True)