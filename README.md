FlowLock: Enterprise Behavioral Defense and AI Coach
FlowLock is an edge-first, privacy-preserving cybersecurity system designed to detect, explain, and mitigate API abuse and automated bot attacks. By combining ONNX-accelerated machine learning, Explainable AI (XAI), and local Large Language Models (LLMs), FlowLock not only blocks threats but acts as a transparent Security Mentor for users.

Core Features
Privacy Shield Fingerprinting: Converts PII (like IP addresses) into irreversible, anonymized tokens using salted SHA-256 hashing to ensure user privacy during behavioral analysis.

AMD-Accelerated Behavioral AI: Utilizes an ONNX Runtime model (behavior_model.onnx), optimized for AMD NPU hardware via VitisAIExecutionProvider, to evaluate request velocity (RPM) and variance (jitter).

Multi-Layered Defense and Tarpitting: Implements a progressive defense staircase: learning mode (0-7 RPM), dynamic tarpitting to slow down suspicious traffic (60-89% risk), and hard blocks (90%+ risk).

Shadow Data Vault (Honeypot): A deception layer at /api/v1/debug_login that traps malicious actors, permanently blacklists their digital DNA, and serves simulated fake exfiltration data.

Explainable AI (XAI): Uses XGBoost and SHAP (shap.TreeExplainer) to break down the exact behavioral signals (e.g., mouse entropy, request variance) that triggered a block, ensuring transparent security decisions.

Local AI Security Mentor: Connects to a local Ollama instance (running the phi model) to provide users with clear, localized explanations of why their traffic was flagged, without exposing data to the cloud.

Architecture and File Structure
api_abuse_detection.py: The main FastAPI application. It houses the multi-layered middleware, risk assessment logic, honeypot endpoints, and the HTML-based Neural Command Center status dashboard.

xai_engine.py: The Explainable AI backend. It generates synthetic classification data, trains an XGBoost model, and uses SHAP values to output human-readable explanations of risk levels.

dashboard.py: A Streamlit frontend ("FlowLock Academic") that provides an interactive UI to manually analyze behavioral features (RPM, Jitter, etc.) and chat directly with the AI Coach.

main (1).py: An alternative FastAPI backend exposing a clean /analyze endpoint with CORS enabled, ideal for connecting to external frontend frameworks like React.

attacker.py and attacker2.py: Simulation scripts. attacker.py bypasses the tarpit using strict timeouts to force a 100% block, while attacker2.py mimics low-variance bot behavior to trigger AI detection.

generate_model.py: A PyTorch script used to define and export the base 2-input behavior_model.onnx neural network.

Getting Started
Prerequisites
You will need Python 3.8+ and a running local instance of Ollama with the phi model installed.

Install Ollama and pull the required model:

Bash
ollama run phi
Install Python Dependencies:

Bash
pip install fastapi uvicorn onnxruntime requests xgboost shap scikit-learn streamlit pydantic
(Note: For AMD NPU acceleration, ensure the appropriate ONNX Vitis AI execution providers are configured on your machine.)

Running the System
1. Start the Primary FastAPI Defense Engine:

Bash
python api_abuse_detection.py
The API will run on http://127.0.0.1:8000.

Access the live Neural Command Center at: http://127.0.0.1:8000/status.

2. Start the Streamlit Academic Dashboard (Optional):

Bash
streamlit run dashboard.py
Provides the interactive behavioral analysis sandbox.

Simulating Attacks
To see FlowLock in action, run the included attacker scripts while watching the /status dashboard:

Bot Behavior Simulation:

Bash
python attacker2.py
This fires rapid, zero-variance requests to trigger the AI's Hard Block and prompt the AI Mentor Coach.

Tarpit Bypass Simulation:

Bash
python attacker.py
This script sets a 1-second timeout to ignore the FastAPI tarpitting delays, escalating its risk score until neutralized.

TEAM MEMBERS : 
PRALAV KUMAR SINGH :  github.com/pralav-25
AARYAN AADITYA : github.com/Aarditya07
