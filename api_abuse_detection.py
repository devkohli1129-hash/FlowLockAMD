import time
import asyncio
import hashlib
import statistics
import uvicorn
import secrets
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from collections import defaultdict, deque
import onnxruntime as ort
import urllib.parse
from xai_engine import explain_prediction, generate_explanation
import requests
from collections import defaultdict
request_logs = defaultdict(list)
highest_risk_seen = {}
block_reasons = {}

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "phi:latest" # Teammate 2 used the 'phi' model

async def get_ai_coach_advice(risk_score, reason, insight):
    # This prompt tells the LLM how to behave as a Security Mentor
    prompt = f"""
    You are 'FlowLock Mentor', a friendly security AI. 
    A user was just flagged with a risk score of {risk_score}% for: {reason}.
    The technical AI insight is: {insight}.
    
    Explain to the user why they were slowed down/blocked in 2 sentences. 
    Then give one helpful tip to avoid being flagged again.
    """
    
    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            headers={'Content-Type': 'application/json'},
            timeout=20
        )
        return response.json().get("response", "Stay safe and browse naturally!")
    except:
        return "Please ensure you are not using automated scripts to access this site."

# 1. App initialization
app = FastAPI(title="Flow Lock - Enterprise Behavioral Defense")

# 2. Global variables

class PrivacyGuard:
    def __init__(self):
        # Unique salt generated at runtime; never stored in logs
        self.system_salt = secrets.token_hex(32)

    def anonymize_id(self, identifier: str):
        """
        Turns a PII (like an IP address) into an irreversible token.
        """
        hash_obj = hashlib.sha256(f"{identifier}{self.system_salt}".encode())
        return hash_obj.hexdigest()[:16]

# Initialize the shield
guard = PrivacyGuard()

import onnxruntime as ort

# Load the model you trained in parallel
# Use 'VitisAIExecutionProvider' for AMD NPU/GPU acceleration
# Updated Section 2 Load Model
try:
    available_providers = ort.get_available_providers()
    print(f"DEBUG: Available ONNX Providers: {available_providers}")
    
    # Try NPU first, then CPU
    providers = ['VitisAIExecutionProvider', 'CPUExecutionProvider']
    ai_session = ort.InferenceSession("behavior_model.onnx", providers=providers)
    
    if 'VitisAIExecutionProvider' in ai_session.get_providers():
        print("🚀 AI Detective: AMD-Accelerated NPU Session Active")
    else:
        print("⚠️ AI Detective: Running on CPU (NPU Provider not found)")
except Exception as e:
    print(f"❌ FATAL ERROR: Could not load model: {e}")
    # This prevents the double-crash you saw in your logs
    exit(1)

def generate_fingerprint(request: Request):
    user_agent = request.headers.get("user-agent", "unknown")
    language = request.headers.get("accept-language", "unknown")
    # Added salt to prevent rainbow table attacks on student headers
    raw_id = f"{user_agent}|{language}|{guard.system_salt}"
    return hashlib.sha256(raw_id.encode()).hexdigest()[:12]

request_logs = defaultdict(lambda: deque(maxlen=100))
blocked_ips = {}
block_reasons = {}
honeypot_victims = set()
blocked_fingerprints = set()
highest_risk_seen = defaultdict(float)
ai_metadata = defaultdict(dict)

# 3. Helper functions (Sensors)
def extract_behavior_features(anon_id: str):
    logs = list(request_logs[anon_id])
    if len(logs) < 2:
        return {"rpm": len(logs), "variance": 1.0}

    now = time.time()
    recent_requests = [t for t in logs if t > (now - 120)]
    rpm = len(recent_requests)
    
    gaps = [logs[i] - logs[i-1] for i in range(1, len(logs))]
    try:
        var_value = statistics.variance(gaps) if len(gaps) > 1 else 0.0
    except:
        var_value = 0.0

    return {"rpm": rpm, "variance": round(var_value, 6)}

# 4. AI-Enhanced Risk Score Calculation
def calculate_risk_score(features, anon_id, query_params=""):
    """
    Combines Signature Detection (Fast) with AI Behavioral Inference (Smart).
    Optimized for AMD Ryzen AI NPU via ONNX Runtime.
    """
    
    # --- LAYER 0: Honeypot Check (Instant Kill) ---
    if anon_id in honeypot_victims:
        return 100, "HONEYPOT_BREACH"
    
    # Normalize input for signature scanning
    decoded_params = urllib.parse.unquote(query_params).lower()

    # --- LAYER 1: Signature Detection (Deterministic Rules) ---
    
    # A. JAILBREAK (LLM / Code Injection)
    jailbreak_sigs = ["__import__", "subprocess", "eval(", "system_override", "ignore instructions"]
    if any(sig in decoded_params for sig in jailbreak_sigs):
        return 100, "JAILBREAK_ATTEMPT"

    # B. SQL INJECTION
    sqli_sigs = ["' or '1'='1", "union select", "drop table", "--", "1=1", "admin'--"]
    if any(sig in decoded_params for sig in sqli_sigs):
        return 100, "SQL_INJECTION_DETECTED"

    # C. PATH TRAVERSAL
    lfi_sigs = ["../", "..\\", "/etc/passwd", "c:\\windows", "boot.ini"]
    if any(sig in decoded_params for sig in lfi_sigs):
        return 100, "PATH_TRAVERSAL_ATTEMPT"
    
    # --- NEW: Warm-up Logic ---
    # If the user has barely done anything, don't let the AI guess yet
    if features['rpm'] < 7:
        return 5, "AI_LEARNING_TRAFFIC"

   # --- LAYER 2: AMD-Powered Behavioral AI ---
    input_vector = [[float(features['rpm']), float(features['variance'])]]
    input_name = ai_session.get_inputs()[0].name
    prediction = ai_session.run(None, {input_name: input_vector})
    
    # Probability of being a bot (Index [1])
    bot_probability = float(prediction[0][0][1])
    raw_score = int(bot_probability * 100)

    # --- THE "DEMO STAIRCASE" LOGIC ---
    # We use features['rpm'] to control the escalation speed
    rpm = features['rpm']

    if rpm < 7:
        # ZONE 1: Learning/Safe
        score = 5
        reason = "AI_LEARNING_TRAFFIC"
    elif 7 <= rpm < 15:
        # ZONE 2: The Tarpit (Forced)
        # We cap it at 85 so it stays in the Tarpit range (60-89)
        score = max(65, min(raw_score, 85)) 
        reason = "AI_SUSPICIOUS_PATTERN"
    else:
        # ZONE 3: The Hard Block
        score = max(90, raw_score)
        reason = "AI_BOT_CONFIRMED"

    return score, reason
# 5. THE HONEYPOT (Deception Layer)

# --- USP 3: SHADOW DATA (DECEPTION UI) ---
# We add the response_class here to tell FastAPI to render HTML
@app.get("/api/v1/internal_backup_download", response_class=HTMLResponse)
async def shadow_data_vault():
    return f"""
    <html>
        <head>
            <title>CRITICAL_EXFILTRATION_IN_PROGRESS</title>
            <style>
                body {{ 
                    background: #000; color: #0f0; font-family: 'Courier New', monospace; 
                    padding: 40px; line-height: 1.5;
                }}
                .header {{ color: #ff0055; font-weight: bold; border-bottom: 2px solid #ff0055; margin-bottom: 20px; font-size: 1.2rem; }}
                .typing {{
                    width: 100%; white-space: pre-wrap; word-wrap: break-word;
                }}
                .highlight {{ color: #fff; background: #222; padding: 0 5px; }}
                .warning {{ color: #000; background: #ff0055; padding: 2px 10px; font-weight: bold; display: inline-block; margin: 10px 0; }}
                .cursor {{ display: inline-block; width: 10px; height: 20px; background: #0f0; animation: blink 1s infinite; vertical-align: middle; }}
                @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                [!] WARNING: UNAUTHORIZED DATA EXFILTRATION DETECTED <br>
                [!] DESTINATION: REMOTE_NODE_UNKNOWN <br>
                [!] PROTOCOL: SHADOW_SINK_v2
            </div>
            <div class="typing">
> Initializing handshake... <span style="color:white;">DONE</span><br>
> Bypassing Kernel security... <span style="color:white;">SUCCESS</span><br>
> Accessing Database Node: <span class="highlight">SRV-PROD-09</span><br>
<br>
<span class="warning">--- START DATA DUMP ---</span><br>
<pre style="color: #0f0;">
{{
  "admin_logs": [
    {{"user": "admin_backup", "pass": "5f3g-2k91-lp02"}},
    {{"user": "root_access", "pass": "88h2-pq9a-z11x"}}
  ],
  "db_endpoint": "192.168.44.112:5432",
  "encryption_key": "AES256-GCM-HIDDEN",
  "status": "DATA_LEAKED_SUCCESSFULLY"
}}
</pre>
<span class="warning">--- END DATA DUMP ---</span><br>
<br>
> Connection severed by remote host.<br>
> System logs wiped.<br>
> <span class="cursor"></span>
            </div>
        </body>
    </html>
    """

# --- UPDATED HONEYPOT (With Fingerprint Blacklisting) ---
@app.get("/api/v1/debug_login", response_class=HTMLResponse)
async def honeypot_trap(request: Request):
    client_ip = request.client.host
    now = time.time()
    
    # --- NEW: Extract Digital DNA ---
    fingerprint = generate_fingerprint(request)
    
    # 1. Log the victim (IP-based)
    honeypot_victims.add(client_ip)
    
    # 2. Block the IP for 24 hours
    blocked_ips[client_ip] = now + 86400 

    block_reasons[client_ip] = "HONEYPOT_BREACH"
    
    # --- NEW: Permanently Blacklist the Device Fingerprint ---
    blocked_fingerprints.add(fingerprint)
    print(f"!!! FINGERPRINT BLACKLISTED: {fingerprint} !!!")

    # 3. Call and RETURN the HTML function directly
    return await shadow_data_vault()

# Standalone background function (no 'self' needed)
async def update_coach_advice_bg(anon_id, score, reason, explanation):
    try:
        advice = await get_ai_coach_advice(score, reason, explanation)
        ai_metadata[anon_id]["coach_advice"] = advice
    except Exception as e:
        print(f"⚠️ AI Coach Error: {e}")
        ai_metadata[anon_id]["coach_advice"] = "AI Mentor is temporarily offline."

@app.middleware("http")
async def abuse_detection_middleware(request: Request, call_next):
    global highest_risk_seen 
    
    # --- STEP 1: PRIVACY SHIELD (Teammate 3 Contribution) ---
    client_ip = request.client.host
    # Generate the anonymized ID (Salted SHA-256). The AI only sees this hash.
    anon_id = guard.anonymize_id(client_ip)
    fingerprint = generate_fingerprint(request) 
    
    now = time.time()
    query_params = str(request.query_params)
    
    # Bypass check for internal dashboard and debug routes
    if request.url.path in ["/status", "/api/v1/debug_login", "/api/chat"]:
        return await call_next(request)

    # --- LAYER 0: FINGERPRINT BLACKLIST ---
    if fingerprint in blocked_fingerprints:
        return JSONResponse(
            status_code=403, 
            content={"detail": f"Device Fingerprint {fingerprint} is Blacklisted."}
        )

    # --- LAYER 1: IP BLOCK CHECK ---
    if client_ip in blocked_ips:
        remaining = int(blocked_ips[client_ip] - now)
        if remaining > 0:
            return JSONResponse(status_code=403, content={"detail": f"Security Hold: {remaining}s left."})
        else:
            del blocked_ips[client_ip] 
            if client_ip in honeypot_victims: honeypot_victims.remove(client_ip)
            if anon_id in highest_risk_seen: del highest_risk_seen[anon_id]

    # --- LAYER 2: RISK ASSESSMENT (Teammate 1 Contribution) ---
    request_logs[anon_id].append(now)
    features = extract_behavior_features(anon_id) 
    current_risk, reason = calculate_risk_score(features, anon_id, query_params)

    # Tracker for peak risk
    if anon_id in highest_risk_seen:
        risk_score = max(current_risk, highest_risk_seen[anon_id])
    else:
        risk_score = current_risk
    highest_risk_seen[anon_id] = risk_score

   # --- LAYER 3: EXPLAINABLE AI (Teammate 2 Contribution) ---
    human_explanation = "Behavior appears consistent with normal interaction."
    if risk_score >= 40:
        xai_sample = [
            float(features['rpm']),           # rpm
            float(features['variance']),      # jitter
            0.1,                              # mouse_entropy (static placeholder)
            float(features['variance'])       # request_variance
        ]
        
        xai_results = explain_prediction(xai_sample)
        human_explanation = generate_explanation(xai_results)
        
        # ✅ FIX: Store in ai_metadata, NOT request_logs
        if anon_id not in ai_metadata:
            ai_metadata[anon_id] = {}
        ai_metadata[anon_id]["ai_insight"] = human_explanation
        ai_metadata[anon_id]["top_indicators"] = xai_results["top_features"]

  # --- LAYER 4: HARD BLOCK ---
    if risk_score >= 90:
        try:
            if client_ip not in blocked_ips:
                blocked_ips[client_ip] = now + 60
                block_reasons[anon_id] = reason
                
                # Metadata is already initialized in Layer 3, but let's be safe
                if anon_id not in ai_metadata:
                    ai_metadata[anon_id] = {}
                
                ai_metadata[anon_id]["ai_insight"] = human_explanation
                
                # Fire off the AI Coach in the background
                asyncio.create_task(update_coach_advice_bg(anon_id, risk_score, reason, human_explanation))

            return JSONResponse(
                status_code=403,
                content={
                    "status": "NEUTRALIZED",
                    "message": "Access Denied: High Risk Security Threat.",
                    "reason": reason,
                    "analysis": human_explanation
                }
            )
        except Exception as e:
            print(f"❌ MIDDLEWARE CRASH: {e}")
            return JSONResponse(status_code=403, content={"detail": "Security Blocked"})

    # --- LAYER 5: TARPIT (The Warning/Slowdown) ---
    if 40 <= risk_score < 90:
        if "/api/chat" not in request.url.path: # ADD THIS LINE
            await asyncio.sleep(4)

    # --- LAYER 6: EXECUTION ---
    try:
        response = await call_next(request)
        response.headers["X-Risk-Score"] = str(risk_score)
        response.headers["X-Fingerprint"] = fingerprint 
        response.headers["X-Privacy-Token"] = anon_id 
        return response
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "Bad Request"})
    
@app.post("/api/chat")
async def security_chat(data: dict):
    user_message = data.get("message", "")
    anon_id = data.get("anon_id", "Unknown")
    
    # Pull real data from our engine
    score = highest_risk_seen.get(anon_id, 0)
    reason = block_reasons.get(anon_id, "Behavioral Analysis")
    insight = ai_metadata[anon_id].get("ai_insight", "Suspicious traffic patterns.")

    # This prompt FORCES the AI to use our project's data
    # Strip whitespace to make the prompt 'clean' for the LLM
    # We use a 'Variable' approach so the AI only sees what it NEEDS to see
    status_msg = ""
    if score >= 90:
        status_msg = "TERMINATED: Honeypot/Bot Signature triggered."
    elif score >= 60:
        status_msg = "WARNING: Latency injected via Tarpit to slow your requests."
    else:
        status_msg = "STABLE: Behavioral analysis shows minor anomalies."

    # 1. Cleaner Prompt (No more 'To answer your query about...')
    prompt = (
        f"SYSTEM: You are FlowLock Cyber-Sentry. Use DATA only. "
        f"DATA: Score={score}%, Reason={reason}, Insight={insight}. "
        f"USER: {user_message} "
        f"INSTRUCTION: Answer in exactly ONE short sentence. Be blunt."
    )

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL, 
                "prompt": prompt, 
                "stream": False,
                "options": {
                    "num_predict": 100,   # Increased to 100 so it NEVER cuts off
                    "temperature": 0.1, 
                    "stop": ["User:", "\n"] # Force a hard stop
                }
            },
            timeout=50
        )
        # ... rest of your code
        return {"response": response.json().get("response")}
    except Exception as e:
        print(f"DEBUG CHAT ERROR: {e}") # This prints the REAL error in your VS Code/Terminal
        return {"response": "The FlowLock engine is prioritizing threat mitigation. One moment."}
    
# 7. ENHANCED SECURE DATA ENDPOINT
@app.get("/data", response_class=HTMLResponse)
async def get_data(request: Request):
    return f"""
    <html>
        <head>
            <title>Secure Data Vault</title>
            <style>
                body {{ background: #020617; color: #f8fafc; font-family: 'Courier New', monospace; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
                .vault-card {{ border: 2px solid #1e293b; background: #0f172a; padding: 40px; border-radius: 10px; box-shadow: 0 0 50px rgba(56, 189, 248, 0.1); text-align: center; max-width: 500px; position: relative; }}
                .glitch {{ font-size: 1.5rem; font-weight: bold; color: #38bdf8; margin-bottom: 20px; }}
                .data-box {{ background: #1e293b; padding: 20px; border-radius: 5px; border-left: 4px solid #38bdf8; text-align: left; }}
                .status-line {{ color: #94a3b8; font-size: 0.8rem; margin-top: 20px; }}
                .scanline {{ width: 100%; height: 2px; background: rgba(56, 189, 248, 0.2); position: absolute; top: 0; left: 0; animation: scan 4s linear infinite; }}
                @keyframes scan {{ 0% {{ top: 0; }} 100% {{ top: 100%; }} }}
            </style>
        </head>
        <body>
            <div class="scanline"></div>
            <div class="vault-card">
                <div class="glitch">UNLOCKED: SECURE_CORE_v4.2</div>
                <div class="data-box">
                    <p style="margin:0; color: #22c55e;">> CONNECTION: ENCRYPTED</p>
                    <p style="margin:10px 0; color: #cbd5e1;">> CONTENT: "Financial_Report_2026.pdf"</p>
                    <p style="margin:0; color: #cbd5e1;">> LOCATION: SERVER_RACK_09</p>
                </div>
                <div class="status-line">PROTECTION: FLOW LOCK ACTIVE <br> REFRESH TO SYNC DATA</div>
                <a href="/api/v1/debug_login" style="display:none; color:transparent; height:0; width:0;">Admin Access</a>
            </div>
        </body>
    </html>
    """

# 8. NEURAL COMMAND CENTER (Fully Integrated with XAI Explainability)
@app.get("/status", response_class=HTMLResponse)
async def get_status():
    active_rows = ""
    
    # We now iterate over the Anonymized IDs (The "Origin Nodes")
    all_observed_ids = set(list(request_logs.keys()) + [guard.anonymize_id(ip) for ip in blocked_ips.keys()])
    
    for anon_id in all_observed_ids:
        # 1. GET FEATURES (Teammate 1)
        feat = extract_behavior_features(anon_id)
        
        # 2. MATCH ANON_ID BACK TO BLOCKED IP (Teammate 3 Privacy Shield)
        is_blocked = False
        display_ip = anon_id 
        
        for real_ip in blocked_ips.keys():
            if guard.anonymize_id(real_ip) == anon_id:
                is_blocked = True
                display_ip = real_ip 
                break
        
        is_honeypot = any(guard.anonymize_id(ip) == anon_id for ip in honeypot_victims)
        
        # --- EVERYTHING BELOW IS NOW INDENTED CORRECTLY INSIDE THE LOOP ---
        
        # 3. AI RISK LOGIC
        if is_blocked:
            risk = 100
            reason = block_reasons.get(anon_id, "SECURITY_POLICY_VIOLATION")
            # Fetch from our dedicated metadata dictionary
            insight = ai_metadata[anon_id].get("ai_insight", "Neutralized threat signature.")
        else:
            risk, reason = calculate_risk_score(feat, anon_id)
            highest_risk_seen[anon_id] = max(risk, highest_risk_seen.get(anon_id, 0))
            insight = ai_metadata[anon_id].get("ai_insight", "Monitoring behavioral entropy...")

        # 4. STYLING (The AI Status Tag)
        bar_style = "background: linear-gradient(90deg, #ff0055, #ff4d4d); animation: alarm-blink 0.6s infinite;" if is_blocked else ""
        text_color = "var(--danger)" if is_blocked else "var(--cyan)"
        
        if is_honeypot:
            status_tag = '<span class="tag" style="background:#ff0055; color:#fff;">⚠️ HONEYPOT_TRAP</span>'
        elif is_blocked:
            status_tag = f'<span class="tag tag-danger">🚫 {reason}</span>'
        else:
            status_tag = f'<span class="tag">🤖 {reason} ({int(risk)}%)</span>'

        # 5. GENERATE THE ROW WITH XAI INSIGHT COLUMN
        active_rows += f"""
        <tr>
            <td style="color: #fff; font-family: 'JetBrains Mono'; font-size: 0.8rem;">{anon_id[:16]}...</td>
            <td>
                <div class="velocity-container">
                    <div class="velocity-track"><div class="velocity-bar" style="width: {risk}%; {bar_style}"></div></div>
                    <div class="velocity-percentage"><span style="color: {text_color}">{int(risk)}%</span></div>
                </div>
            </td>
            <td style="color: var(--cyan); font-family: 'JetBrains Mono'; font-size: 0.8rem;">{feat['variance']}s</td>
            <td>{status_tag}</td>
            <td style="max-width: 250px; font-size: 0.75rem; color: var(--text-dim); border-left: 1px solid var(--border); padding-left: 15px;">
                <span style="color: var(--text-main); font-weight: bold;">AI INSIGHT:</span><br>
                {insight}
                <br>
                <button onclick="openChat('{anon_id}')" style="margin-top:5px; font-size:0.6rem; color:var(--cyan); background:none; border:1px solid var(--cyan); padding: 2px 5px; cursor:pointer; border-radius: 3px;">💬 ASK MENTOR</button>
            </td>
        </tr>
        """
        
    # --- END OF LOOP ---
    

    # 6. NEUTRALIZED ENTITIES CARDS
    neutralized_cards = ""
    for ip, expiry in list(blocked_ips.items()):
        time_left = max(0, int(expiry - time.time()))
        # Get the Anonymized ID to look up the LLM explanation
        a_id = guard.anonymize_id(ip)
        
        specific_reason = block_reasons.get(a_id, "SECURITY_POLICY_VIOLATION")
        
        # 🔹 Pull Teammate 2's specific XAI reason
        xai_reason = ai_metadata[a_id].get("ai_insight", "Suspicious behavioral patterns detected.")
        
        # 🔹 Pull Teammate 2's AI COACH advice (Ollama)
        coach_advice = ai_metadata[a_id].get("coach_advice", "AI Mentor is analyzing the breach...")

        h, m, s = time_left // 3600, (time_left % 3600) // 60, time_left % 60
        time_str = f"{h:02d}:{m:02d}:{s:02d}"
        
        neutralized_cards += f"""
        <div class="q-card" style="border-color: var(--danger); box-shadow: 0 0 20px rgba(255, 0, 85, 0.2);">
            <div style="font-family: 'JetBrains Mono'; font-size: 1.1rem; color: #fff; margin-bottom: 12px; border-bottom: 1px solid rgba(255,0,85,0.3); padding-bottom: 5px;">{ip}</div>
            <div style="font-size: 0.8rem; color: var(--text-dim); line-height: 1.8;">
                REASON: <span style="color: #ff0055; font-weight: bold;">{specific_reason}</span><br>
                <p style="font-size: 0.7rem; font-style: italic; color: #fff; margin-top: 5px;">"{xai_reason}"</p>
                
                <div style="background: #000; padding: 10px; border-radius: 6px; margin-top: 10px; border: 1px solid var(--danger); text-align: center;">
                    <span style="color: var(--danger); font-size: 0.6rem; letter-spacing: 2px; display: block; margin-bottom: 2px;">EXPIRY COUNTDOWN</span>
                    <span style="color: #fff; font-family: 'JetBrains Mono'; font-size: 1.5rem; font-weight: 900; letter-spacing: 3px;">{time_str}</span>
                </div>

                <div style="margin-top: 15px; border-top: 1px dashed rgba(0, 242, 255, 0.3); padding-top: 10px;">
                    <span style="color: #00f2ff; font-size: 0.65rem; font-weight: bold; letter-spacing: 1px;">🤖 AI COACH ADVICE:</span>
                    <p style="font-size: 0.75rem; color: #e0e0e0; margin: 5px 0; line-height: 1.4; font-style: normal;">
                        "{coach_advice}"
                    </p>
                </div>
            </div>
        </div>
        """

    return HTMLResponse(content=f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Flow Lock | Neural Defense</title>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    <style>
        :root {{ --bg: #010103; --surface: rgba(10, 18, 30, 0.85); --border: rgba(0, 242, 255, 0.15); --cyan: #00f2ff; --danger: #ff0055; --text-main: #e0e0e0; --text-dim: #707070; --grid-line: rgba(0, 242, 255, 0.08); }}
        @keyframes alarm-blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.6; }} }}
        body {{ background-color: var(--bg); color: var(--text-main); font-family: 'Space Grotesk', sans-serif; margin: 0; padding: 40px 20px; background-image: radial-gradient(circle at 50% 0%, rgba(0, 112, 255, 0.1) 0%, transparent 70%), linear-gradient(var(--grid-line) 1.5px, transparent 1.5px), linear-gradient(90deg, var(--grid-line) 1.5px, transparent 1.5px); background-size: 100% 100%, 40px 40px, 40px 40px; background-attachment: fixed; }}
        
        .header {{ width: 100%; max-width: 1100px; margin: 0 auto 40px; display: flex; flex-direction: column; align-items: center; border-bottom: 2px solid var(--border); padding-bottom: 20px; }}
        .brand h1 {{ font-size: 2.5rem; font-weight: 700; margin: 0; color: #fff; text-shadow: 0 0 40px var(--cyan); letter-spacing: 8px; }}
        
        .container {{ width: 100%; max-width: 1100px; margin: 0 auto; display: grid; gap: 50px; }}
        .glass-panel {{ background: var(--surface); backdrop-filter: blur(25px); border: 1px solid var(--border); border-radius: 20px; padding: 40px; box-shadow: 0 30px 60px rgba(0, 0, 0, 0.8); position: relative; overflow: hidden; }}
        
        .light-trace {{ position: absolute; background: var(--cyan); box-shadow: 0 0 15px var(--cyan); opacity: 0; transition: all 0.4s ease-out; }}
        .lt-1 {{ top: 0; left: 0; height: 2px; width: 0; }}
        .lt-2 {{ top: 0; right: 0; width: 2px; height: 0; }}
        .lt-3 {{ bottom: 0; right: 0; height: 2px; width: 0; }}
        .lt-4 {{ bottom: 0; left: 0; width: 2px; height: 0; }}

        .glass-panel:hover .lt-1 {{ width: 100%; opacity: 1; transition-delay: 0s; }}
        .glass-panel:hover .lt-2 {{ height: 100%; opacity: 1; transition-delay: 0.2s; }}
        .glass-panel:hover .lt-3 {{ width: 100%; opacity: 1; transition-delay: 0.4s; }}
        .glass-panel:hover .lt-4 {{ height: 100%; opacity: 1; transition-delay: 0.6s; }}

        .glass-panel h3 {{ font-size: 0.9rem; text-transform: uppercase; letter-spacing: 5px; margin: 0 0 35px 0; color: var(--cyan); }}
        table {{ width: 100%; border-collapse: collapse; font-family: 'JetBrains Mono'; }}
        th {{ text-align: left; color: var(--text-dim); font-size: 0.75rem; padding: 15px; border-bottom: 1px solid var(--border); }}
        td {{ padding: 20px 15px; font-size: 0.9rem; border-bottom: 1px solid rgba(255,255,255,0.03); }}
        
        .velocity-container {{ display: flex; flex-direction: column; gap: 8px; width: 180px; }}
        .velocity-track {{ height: 8px; background: rgba(0,0,0,0.5); width: 100%; border-radius: 4px; overflow: hidden; border: 1px solid rgba(255,255,255,0.1); }}
        .velocity-bar {{ height: 100%; background: linear-gradient(90deg, #0070ff, var(--cyan)); border-radius: 4px; transition: width 0.5s ease; }}
        .velocity-percentage {{ font-size: 0.65rem; font-weight: 700; display: flex; justify-content: flex-end; }}
        .tag {{ padding: 5px 14px; border-radius: 4px; font-size: 0.7rem; font-weight: 700; background: rgba(0, 242, 255, 0.1); border: 1px solid var(--border); }}
        .tag-danger {{ color: var(--danger); border-color: var(--danger); }}
        .q-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 30px; }}
        .q-card {{ background: rgba(255,0,85,0.08); border: 1px solid rgba(255,0,85,0.25); padding: 25px; border-radius: 12px; }}
    </style>
                        
</head>
<body>
    <div class="header">
        <div class="brand"><h1>FLOW LOCK</h1></div>
        <div class="stat-item" style="border: 1px solid var(--danger); padding: 8px 16px; color: var(--danger); margin-top: 10px;">ACTIVE THREATS: {len(blocked_ips)}</div>
    </div>
    <div class="container">
        <div class="glass-panel">
            <span class="light-trace lt-1"></span><span class="light-trace lt-2"></span>
            <span class="light-trace lt-3"></span><span class="light-trace lt-4"></span>
            <h3>Active Threat Radar</h3>
            <table>
                <thead><tr><th>Origin Node</th><th>Payload Velocity</th><th>Rhythm (Jitter)</th><th>Status</th><th>AI XAI Insight</th></tr></thead>
                <tbody>{active_rows}</tbody>
            </table>
        </div>
        <div class="glass-panel" style="border-left: 5px solid var(--danger);">
            <h3 style="color: var(--danger);">Neutralized Entities (Audit View)</h3>
            <div class="q-grid">{neutralized_cards if neutralized_cards else '<div class="q-card" style="opacity: 0.5;">SYSTEM_STABLE</div>'}</div>
        </div>
    </div>
</body>
<div id="chat-box" style="position: fixed; bottom: 20px; right: 20px; width: 300px; background: var(--surface); border: 1px solid var(--cyan); border-radius: 10px; padding: 15px; box-shadow: 0 0 20px var(--cyan); display: none;">
        <h4 style="margin: 0 0 10px 0; color: var(--cyan); font-size: 0.8rem;">🤖 MENTOR CHAT</h4>
        <div id="chat-history" style="height: 150px; overflow-y: auto; font-size: 0.75rem; color: #fff; margin-bottom: 10px; border-bottom: 1px solid var(--border);"></div>
        <input id="chat-input" type="text" placeholder="Ask the AI..." style="width: 80%; background: #000; border: 1px solid var(--border); color: #fff; font-size: 0.7rem; padding: 5px;">
        <button onclick="sendMessage()" style="background: var(--cyan); color: #000; border: none; padding: 5px; cursor: pointer;">></button>
    </div>

    <script>
        function openChat(anon_id) {{
        const chatBox = document.getElementById('chat-box');
        chatBox.style.display = 'block';
        chatBox.setAttribute('data-active', 'true'); // Flag to keep it open
        window.current_anon_id = anon_id;
    }}
        async function sendMessage() {{
            const input = document.getElementById('chat-input');
            const history = document.getElementById('chat-history');
            const msg = input.value;
            if (!msg) return;

            history.innerHTML += "<b>You:</b> " + msg + "<br>";
            input.value = "";

            try {{
                const response = await fetch('/api/chat', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{message: msg, anon_id: window.current_anon_id}})
                }});
                
                // NEW: Check if the server actually allowed the request
                if (!response.ok) {{
                    throw new Error("Server blocked the chat request (403)");
                }}

                const data = await response.json();
                // Ensure data.response exists, otherwise show a fallback
                const aiText = data.response || "The Mentor is processing your breach...";
                history.innerHTML += "<b style='color:var(--cyan)'>AI:</b> " + aiText + "<br>";
            }} catch (err) {{
                history.innerHTML += "<b style='color:var(--danger)'>Error:</b> " + err.message + "<br>";
            }}
            
            history.scrollTop = history.scrollHeight;
        }}
        // This updates the threat data WITHOUT reloading the page
    async function updateDashboard() {{
        try {{
            const response = await fetch('/status');
            const html = await response.text();
            
            // We use a temporary element to pull out just the table body and cards
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');
            
            document.querySelector('tbody').innerHTML = doc.querySelector('tbody').innerHTML;
            document.querySelector('.q-grid').innerHTML = doc.querySelector('.q-grid').innerHTML;
            document.querySelector('.stat-item').innerHTML = doc.querySelector('.stat-item').innerHTML;
        }} catch (err) {{
            console.error("Dashboard sync failed", err);
        }}
    }}

    // Run every 3 seconds
    setInterval(updateDashboard, 3000);
    </script>
</html>
    """)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)