from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import os
import base64
import sqlite3
import json
import bcrypt
import paho.mqtt.publish as mqtt_publish
from datetime import datetime, timedelta
from database import get_db, init_db, log_event

app = Flask(__name__)
app.secret_key = "cybersafe_super_secret_key_change_in_prod"

# --- SNAPSHOT FOLDER SETUP ---
SNAPSHOT_DIR = os.path.join("static", "snapshots")
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

def init_snapshot_table():
    conn = sqlite3.connect("cybersafe.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            reason TEXT,
            timestamp TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_snapshot_table()

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

class User(UserMixin):
    def __init__(self, id, username, role):
        self.id = id
        self.username = username
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT id, username, role FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user["id"], user["username"], user["role"])
    return None

# --- AUTH ROUTES (Brute Force + SQLi + bcrypt) ---

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if not user:
            conn.close()
            flash("Invalid username or password.", "danger")
            return render_template("login.html")

        # Check if account is locked (Brute Force Protection)
        if user["lockout_until"]:
            lockout_time = datetime.strptime(user["lockout_until"], "%Y-%m-%d %H:%M:%S")
            if datetime.now() < lockout_time:
                remaining = int((lockout_time - datetime.now()).total_seconds() // 60) + 1
                conn.close()
                flash(f"Account locked due to 3 failed attempts. Try again in {remaining} min.", "danger")
                return render_template("login.html")
            else:
                conn.execute("UPDATE users SET failed_attempts = 0, lockout_until = NULL WHERE id = ?", (user["id"],))
                conn.commit()

        # Verify bcrypt password
        if bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            conn.execute("UPDATE users SET failed_attempts = 0, lockout_until = NULL WHERE id = ?", (user["id"],))
            conn.commit()
            conn.close()
            login_user(User(user["id"], user["username"], user["role"]))
            log_event("LOGIN", f"User '{username}' logged in ({user['role']}).", "INFO")
            return redirect(url_for("dashboard"))
        else:
            attempts = user["failed_attempts"] + 1
            if attempts >= 3:
                lock_until = (datetime.now() + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
                conn.execute("UPDATE users SET failed_attempts = ?, lockout_until = ? WHERE id = ?", (attempts, lock_until, user["id"]))
                conn.commit()
                conn.close()
                log_event("BRUTE_FORCE", f"Account '{username}' locked for 5 mins after 3 failed attempts.", "CRITICAL")
                flash("Too many failed attempts! Account locked for 5 minutes.", "danger")
            else:
                conn.execute("UPDATE users SET failed_attempts = ? WHERE id = ?", (attempts, user["id"]))
                conn.commit()
                conn.close()
                flash(f"Invalid password. Attempt {attempts}/3.", "warning")

    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3 or len(password) < 6:
            flash("Username min 3 chars and password min 6 chars required.", "warning")
            return render_template("signup.html")

        pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'family')",
                (username, pw_hash)
            )
            conn.commit()
            log_event("SIGNUP", f"New user registered: '{username}' (family).", "INFO")
            flash("Account created successfully! Please sign in.", "warning")
            return redirect(url_for("login"))
        except Exception:
            flash("Username already exists. Try another one.", "danger")
        finally:
            conn.close()

    return render_template("signup.html")

@app.route("/logout")
@login_required
def logout():
    log_event("LOGOUT", f"User '{current_user.username}' logged out.", "INFO")
    logout_user()
    return redirect(url_for("login"))

# --- DASHBOARD & LOGS PAGES ---

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", user=current_user)

@app.route("/logs")
@login_required
def logs():
    conn = get_db()
    all_logs = conn.execute("SELECT * FROM security_logs ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return render_template("logs.html", logs=all_logs, user=current_user)

# --- API: RECEIVE TELEMETRY FROM SIMULATOR / WOKWI ---

@app.route("/api/telemetry", methods=["POST"])
def receive_telemetry():
    data = request.get_json()
    temp = data.get("temperature", 25.0)
    gas = data.get("gas_level", 150)
    motion = int(data.get("pir_motion", 0))
    door = data.get("door_status", "CLOSED")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    conn.execute("""
        INSERT INTO sensor_data (temperature, gas_level, pir_motion, door_status, timestamp)
        VALUES (?, ?, ?, ?, ?)
    """, (temp, gas, motion, door, ts))

    state = conn.execute("SELECT security_mode FROM device_states WHERE id = 1").fetchone()
    mode = state["security_mode"] if state else "HOME"
    conn.commit()
    conn.close()

    # Auto Alerts
    if gas > 400:
        log_event("GAS_ALERT", f"High Gas/Smoke detected: {gas} ppm!", "CRITICAL")
    if temp <= 5 or temp >= 45:
        log_event("TEMP_ALERT", f"Dangerous Temperature detected: {temp} °C!", "CRITICAL")
    if mode == "AWAY" and motion == 1:
        log_event("INTRUSION", "Motion detected while home is in AWAY Mode!", "CRITICAL")
    if mode in ["AWAY", "NIGHT"] and door == "OPEN":
        log_event("DOOR_BREACH", f"Door opened while home is in {mode} Mode!", "CRITICAL")

    return jsonify({"status": "ok"})

# --- API: LIVE DATA FOR DASHBOARD ---

@app.route("/api/live-data")
@login_required
def live_data():
    conn = get_db()
    sensor = conn.execute("SELECT * FROM sensor_data ORDER BY id DESC LIMIT 1").fetchone()
    history = conn.execute("SELECT temperature, gas_level, timestamp FROM sensor_data ORDER BY id DESC LIMIT 10").fetchall()
    state = conn.execute("SELECT * FROM device_states WHERE id = 1").fetchone()
    conn.close()

    history_list = [dict(row) for row in reversed(history)]
    return jsonify({
        "sensor": dict(sensor) if sensor else {"temperature": 0, "gas_level": 0, "pir_motion": 0, "door_status": "CLOSED", "timestamp": "-"},
        "state": dict(state),
        "history": history_list
    })

# --- API: REMOTE DEVICE CONTROL & SECURITY MODE ---

@app.route("/api/control", methods=["POST"])
@login_required
def control_device():
    data = request.get_json()
    device = data.get("device")
    value = data.get("value")

    if device not in ["light", "fan", "smart_lock", "security_mode"]:
        return jsonify({"error": "Invalid device"}), 400

    # Role-Based Access: Only Admin can change Smart Lock or Security Mode
    if device in ["smart_lock", "security_mode"] and current_user.role != "admin":
        return jsonify({"error": "Only Admin can control Smart Lock or Security Mode."}), 403

    # Smart Lock PIN Check (Default PIN: 1234)
    if device == "smart_lock" and value == "UNLOCKED":
        pin = data.get("pin", "")
        if pin != "1234":
            log_event("LOCK_FAIL", f"Wrong Smart Lock PIN attempted by {current_user.username}!", "WARNING")
            return jsonify({"error": "Incorrect 4-digit PIN! Door remains LOCKED."}), 403

    conn = get_db()
    conn.execute(f"UPDATE device_states SET {device} = ? WHERE id = 1", (value,))
    conn.commit()
    conn.close()

    log_event("CONTROL", f"{current_user.username} set {device.upper()} to {value}", "INFO")

    try:
        mqtt_publish.single(
            "cybersafe/home/control",
            payload=json.dumps({"device": device, "value": value}),
            hostname="broker.hivemq.com",
            port=1883
        )
    except Exception as e:
        print("MQTT publish error:", e)

    return jsonify({"status": "updated", "device": device, "value": value})

# --- API: EMERGENCY SOS ---

@app.route("/api/sos", methods=["POST"])
@login_required
def trigger_sos():
    log_event("SOS", f"EMERGENCY SOS triggered by {current_user.username}!", "CRITICAL")
    return jsonify({"status": "sos_triggered"})

# --- API: SIMULATE HACKER ATTACK (For Viva Demo) ---

@app.route("/api/simulate-attack", methods=["POST"])
@login_required
def simulate_attack():
    if current_user.role != "admin":
        return jsonify({"error": "Admin only!"}), 403

    attack_type = request.get_json().get("type", "sqli")
    if attack_type == "sqli":
        log_event("SQLI_BLOCKED", "Blocked SQL Injection payload: ' OR '1'='1' -- (Parameterized Query Active)", "WARNING")
        return jsonify({"message": "SQL Injection Attack Blocked by Parameterized Queries!"})
    else:
        log_event("BRUTE_FORCE", "Simulated 4 rapid wrong logins -> Account Auto-Locked for 5 mins.", "CRITICAL")
        return jsonify({"message": "Brute Force Attack Simulated & Blocked!"})

# --- API: SAVE AUTO SNAPSHOT ---

@app.route("/api/save-snapshot", methods=["POST"])
def save_snapshot():
    data = request.get_json()
    image_data = data.get("image", "")
    reason = data.get("reason", "Security Alert")

    if not image_data or "," not in image_data:
        return jsonify({"status": "error", "message": "Invalid image data"}), 400

    header, encoded = image_data.split(",", 1)
    img_bytes = base64.b64decode(encoded)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"snap_{timestamp}.png"
    filepath = os.path.join(SNAPSHOT_DIR, filename)

    with open(filepath, "wb") as f:
        f.write(img_bytes)

    conn = sqlite3.connect("cybersafe.db")
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO snapshots (filename, reason, timestamp) VALUES (?, ?, ?)",
        (filename, reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

    return jsonify({"status": "success", "filename": filename})

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
