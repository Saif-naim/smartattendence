from flask import Flask, request, jsonify, render_template, session, redirect, url_for
import sqlite3
import numpy as np
import base64
import os
from datetime import datetime, date
from PIL import Image
import io
import pickle
import json
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "attendance_secret_key_2024"

DB_PATH = "employees.db"

# ─────────────────── DATABASE SETUP ───────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            employee_id TEXT UNIQUE NOT NULL,
            department TEXT,
            email TEXT,
            face_encoding BLOB,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            employee_name TEXT NOT NULL,
            date TEXT NOT NULL,
            time_in TEXT,
            status TEXT DEFAULT 'present',
            UNIQUE(employee_id, date)
        )
    """)

    existing = c.execute("SELECT * FROM admins").fetchone()
    if not existing:
        hashed = generate_password_hash("admin123")
        c.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("admin", hashed))

    conn.commit()
    conn.close()

# ─────────────────── HELPERS ───────────────────

def decode_base64_image(data_url):
    header, encoded = data_url.split(",", 1)
    img_bytes = base64.b64decode(encoded)
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    return img

def get_face_embedding(img):
    """Get face embedding using deepface."""
    from deepface import DeepFace
    import tempfile, uuid
    # Save image to temp file (DeepFace needs a file path)
    tmp_path = os.path.join(tempfile.gettempdir(), f"{uuid.uuid4()}.jpg")
    img.save(tmp_path)
    try:
        result = DeepFace.represent(img_path=tmp_path, model_name="Facenet", enforce_detection=True)
        embedding = np.array(result[0]["embedding"])
        return embedding
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

def get_all_face_encodings():
    conn = get_db()
    rows = conn.execute("SELECT employee_id, name, face_encoding FROM employees WHERE face_encoding IS NOT NULL").fetchall()
    conn.close()
    result = []
    for row in rows:
        encoding = pickle.loads(row["face_encoding"])
        result.append({"employee_id": row["employee_id"], "name": row["name"], "encoding": encoding})
    return result

# ─────────────────── AUTH ROUTES ───────────────────

@app.route("/")
def index():
    if "admin" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "")
    conn = get_db()
    admin = conn.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
    conn.close()
    if admin and check_password_hash(admin["password"], password):
        session["admin"] = username
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Invalid username or password"}), 401

@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))

# ─────────────────── PAGES ───────────────────

@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        return redirect(url_for("index"))
    return render_template("dashboard.html")

@app.route("/register-page")
def register_page():
    if "admin" not in session:
        return redirect(url_for("index"))
    return render_template("register.html")

@app.route("/attendance-page")
def attendance_page():
    return render_template("attendance.html")

# ─────────────────── API: EMPLOYEE ───────────────────

@app.route("/api/register", methods=["POST"])
def register_employee():
    if "admin" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    name = data.get("name", "").strip()
    emp_id = data.get("employee_id", "").strip()
    department = data.get("department", "").strip()
    email = data.get("email", "").strip()
    photo_data = data.get("photo")

    if not all([name, emp_id, photo_data]):
        return jsonify({"error": "Name, Employee ID and photo are required"}), 400

    try:
        img = decode_base64_image(photo_data)
        embedding = get_face_embedding(img)
        encoding_blob = pickle.dumps(embedding)
    except Exception as e:
        err = str(e)
        if "Face could not be detected" in err or "detection" in err.lower():
            return jsonify({"error": "No face detected. Please take a clearer photo with good lighting."}), 400
        return jsonify({"error": f"Face processing failed: {err}"}), 500

    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO employees (name, employee_id, department, email, face_encoding) VALUES (?, ?, ?, ?, ?)",
            (name, emp_id, department, email, encoding_blob)
        )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": f"{name} registered successfully!"})
    except sqlite3.IntegrityError:
        return jsonify({"error": f"Employee ID '{emp_id}' already exists"}), 409

@app.route("/api/employees", methods=["GET"])
def list_employees():
    if "admin" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_db()
    rows = conn.execute("SELECT id, name, employee_id, department, email, created_at FROM employees ORDER BY name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/employees/<int:emp_id>", methods=["DELETE"])
def delete_employee(emp_id):
    if "admin" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_db()
    conn.execute("DELETE FROM employees WHERE id=?", (emp_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

# ─────────────────── API: ATTENDANCE ───────────────────

@app.route("/api/attendance", methods=["POST"])
def mark_attendance():
    data = request.get_json()
    photo_data = data.get("photo")
    if not photo_data:
        return jsonify({"error": "No photo provided"}), 400

    try:
        img = decode_base64_image(photo_data)
        unknown_embedding = get_face_embedding(img)
    except Exception as e:
        err = str(e)
        if "Face could not be detected" in err or "detection" in err.lower():
            return jsonify({"error": "No face detected. Please look at the camera clearly."}), 400
        return jsonify({"error": f"Image processing failed: {err}"}), 500

    known = get_all_face_encodings()
    if not known:
        return jsonify({"error": "No employees registered yet."}), 400

    best_score = -1
    best_match = None
    for k in known:
        score = cosine_similarity(unknown_embedding, k["encoding"])
        if score > best_score:
            best_score = score
            best_match = k

    THRESHOLD = 0.80
    if best_score < THRESHOLD:
        return jsonify({"error": "Face not recognized. Please register first or try again."}), 404

    matched = best_match
    today = date.today().isoformat()
    now = datetime.now().strftime("%H:%M:%S")

    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM attendance WHERE employee_id=? AND date=?",
        (matched["employee_id"], today)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify({
            "already_marked": True,
            "name": matched["name"],
            "employee_id": matched["employee_id"],
            "date": today,
            "time_in": existing["time_in"]
        })

    conn.execute(
        "INSERT INTO attendance (employee_id, employee_name, date, time_in) VALUES (?, ?, ?, ?)",
        (matched["employee_id"], matched["name"], today, now)
    )
    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "name": matched["name"],
        "employee_id": matched["employee_id"],
        "date": today,
        "time_in": now
    })

@app.route("/api/records", methods=["GET"])
def get_records():
    if "admin" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    date_filter = request.args.get("date", date.today().isoformat())
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM attendance WHERE date=? ORDER BY time_in DESC",
        (date_filter,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/stats", methods=["GET"])
def get_stats():
    if "admin" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    today = date.today().isoformat()
    conn = get_db()
    total_emp = conn.execute("SELECT COUNT(*) as c FROM employees").fetchone()["c"]
    today_count = conn.execute("SELECT COUNT(*) as c FROM attendance WHERE date=?", (today,)).fetchone()["c"]
    total_records = conn.execute("SELECT COUNT(*) as c FROM attendance").fetchone()["c"]
    conn.close()
    return jsonify({
        "total_employees": total_emp,
        "today_present": today_count,
        "today_absent": max(0, total_emp - today_count),
        "total_records": total_records
    })

if __name__ == "__main__":
    init_db()
    print("✅ Database initialized")
    print("🚀 Starting server at http://localhost:5000")
    print("👤 Default admin: admin / admin123")
    app.run(debug=True, port=5000)
