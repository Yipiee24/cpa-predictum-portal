from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
import joblib
import numpy as np
from questions import questions
from datetime import datetime

app = Flask(__name__)
app.secret_key = "supersecret"

try:
    # Only loading Random Forest as requested
    rf = joblib.load("rf_model.pkl")
except FileNotFoundError:
    print("Warning: rf_model.pkl not found. Predictions will fail until model is provided.")

subjects = [
    "Financial Accounting and Reporting",
    "Advanced Financial Accounting and Reporting",
    "Auditing and Attestation",
    "Taxation and Regulation",
    "Regulatory Framework for Business Transactions",
    "MANAGEMENT ADVISORY SERVICES"
]

# =============================
# DATABASE INITIALIZATION
# =============================
def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            is_admin INTEGER DEFAULT 0,
            reg_date TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            subject TEXT,
            score REAL,
            prediction TEXT,
            best_algorithm TEXT,
            exam_date TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS security_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            user TEXT,
            action TEXT,
            ip TEXT,
            risk TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            subject TEXT,
            message TEXT,
            timestamp TEXT
        )
    """)

    # SAFE MIGRATIONS
    c.execute("PRAGMA table_info(users)")
    user_cols = [column[1] for column in c.fetchall()]
    
    if "reg_date" not in user_cols:
        try:
            c.execute("ALTER TABLE users ADD COLUMN reg_date TEXT DEFAULT CURRENT_TIMESTAMP")
        except sqlite3.OperationalError:
            pass
            
    if "is_admin" not in user_cols:
        try:
            c.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass

    c.execute("PRAGMA table_info(results)")
    res_cols = [column[1] for column in c.fetchall()]
    if "best_algorithm" not in res_cols:
        try:
            c.execute("ALTER TABLE results ADD COLUMN best_algorithm TEXT")
        except sqlite3.OperationalError:
            pass

    if "exam_date" not in res_cols:
        try:
            c.execute("ALTER TABLE results ADD COLUMN exam_date TEXT")
        except sqlite3.OperationalError:
            pass

    # Ensure Admin Account exists
    c.execute("SELECT * FROM users WHERE email=?", ("admin@cpa.com",))
    if not c.fetchone():
        c.execute("INSERT INTO users (name, email, password, is_admin) VALUES (?, ?, ?, ?)",
                  ("System Admin", "admin@cpa.com", "admin123", 1))

    conn.commit()
    conn.close()

init_db()

# =============================
# UTILITY FUNCTIONS
# =============================
def log_event(user, action, risk="Low"):
    try:
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ip = request.remote_addr if request else "127.0.0.1"
        c.execute("INSERT INTO security_logs (timestamp, user, action, ip, risk) VALUES (?, ?, ?, ?, ?)",
                  (now, user, action, ip, risk))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Logging Error: {e}")

# =============================
# ROUTES
# =============================

@app.route("/")
def home():
    return redirect("/login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name,email,password,is_admin) VALUES (?,?,?,0)",
                      (name, email, password))
            conn.commit()
            log_event(name, "New User Registration")
        except sqlite3.IntegrityError:
            return "Email already exists!"
        finally:
            conn.close()
        return redirect("/login")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        
        if email == "admin@cpa.com":
            c.execute("UPDATE users SET is_admin = 1 WHERE email = ?", (email,))
            conn.commit()

        c.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
        user = c.fetchone()
        conn.close()

        if user:
            session.clear()
            session["user"] = user[1]
            session["is_admin"] = user[4]
            log_event(user[1], "Successful Login")
            
            if session["is_admin"] == 1:
                return redirect("/admin_dashboard")
            return redirect("/dashboard")
        else:
            log_event(email, "Failed Login Attempt", "High")
            return "Invalid Credentials"
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" in session:
        if session.get("is_admin") == 1:
            return redirect("/admin_dashboard")
        return render_template("dashboard.html", name=session["user"], subjects=subjects)
    return redirect("/login")

# =============================
# ADMIN ROUTES
# =============================
@app.route("/admin_dashboard")
def admin_dashboard():
    if "user" not in session or session.get("is_admin") != 1:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row 
    c = conn.cursor()
    
    c.execute("SELECT user, subject, score, prediction, best_algorithm FROM results")
    data = c.fetchall()

    c.execute("SELECT name AS fullname, email, 'Candidate' AS role, reg_date, 1 AS is_active FROM users WHERE is_admin = 0")
    users = c.fetchall()

    c.execute("SELECT timestamp, user, action, ip, risk FROM security_logs ORDER BY id DESC LIMIT 20")
    security_logs = c.fetchall()

    c.execute("SELECT * FROM feedback ORDER BY id DESC")
    feedback_data = c.fetchall()
    
    high_risk_count = len([log for log in security_logs if log['risk'] == 'High'])
    
    conn.close()
    return render_template("admin_dashboard.html", 
                           data=data, 
                           users=users, 
                           security_logs=security_logs, 
                           feedback_data=feedback_data,
                           high_risk_count=high_risk_count,
                           name=session["user"])

@app.route("/delete_user/<email>", methods=["POST"])
def delete_user(email):
    if session.get("is_admin") == 1:
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("DELETE FROM users WHERE email=?", (email,))
        conn.commit()
        conn.close()
        log_event(session["user"], f"Deleted User: {email}", "Medium")
    return redirect("/admin_dashboard")

@app.route("/clear_logs", methods=["POST"])
def clear_logs():
    if session.get("is_admin") == 1:
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("DELETE FROM security_logs")
        conn.commit()
        conn.close()
    return redirect("/admin_dashboard")

@app.route("/submit_feedback", methods=["POST"])
def submit_feedback():
    if "user" not in session:
        return redirect(url_for('login'))
    
    subject = request.form.get("subject")
    message = request.form.get("message")
    user = session["user"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("INSERT INTO feedback (user, subject, message, timestamp) VALUES (?, ?, ?, ?)",
              (user, subject, message, now))
    conn.commit()
    conn.close()
    
    log_event(user, f"Submitted feedback for {subject}")
    flash("Feedback submitted successfully!")
    return redirect(url_for('dashboard'))

# =============================
# EXAM LOGIC
# =============================
@app.route("/exam", methods=["GET", "POST"])
def exam():
    if "user" not in session:
        return redirect("/login")

    if request.method == "GET":
        subject = request.args.get("subject")
        if not subject or subject not in questions:
            return "<h2>Subject not found!</h2>"
        return render_template("exam.html", subject=subject, questions=questions[subject])

    if request.method == "POST":
        subject = request.form.get("subject")
        subject_questions = questions[subject]

        score = 0
        actual_q_count = 0
        form_idx = 1 
        category_stats = {} 
        current_category = subject 

        for q in subject_questions:
            if isinstance(q, str):
                current_category = q.replace("---", "").strip()
                continue
            if isinstance(q, dict):
                actual_q_count += 1
                q_cat = q.get("category", current_category) 
                if q_cat not in category_stats:
                    category_stats[q_cat] = {"correct": 0, "total": 0}
                category_stats[q_cat]["total"] += 1
                user_answer = request.form.get(f"q{form_idx}")
                if user_answer == q["answer"]:
                    score += 1
                    category_stats[q_cat]["correct"] += 1
                form_idx += 1 

        subject_scores = {}
        for cat, stats in category_stats.items():
            if stats["total"] > 0:
                perc = round((stats["correct"] / stats["total"]) * 100, 2)
                subject_scores[cat] = perc

        percentage = round((score / actual_q_count) * 100, 2) if actual_q_count > 0 else 0
        
        # FIX: Send 5 hours and 2.0 GPA to avoid AI confusion
        input_data = np.array([[percentage, 5.0, 2.0, 1]])

        # ML Prediction (Random Forest Only)
        rf_prob = rf.predict_proba(input_data)[0][1]
        rf_pred = rf.predict(input_data)[0]

        # SAFETY OVERRIDE: If score < 75%, it must be FAIL
        if percentage < 75:
            prediction = "FAIL"
        else:
            prediction = "PASS" if rf_pred == 1 else "FAIL"

        # TIPS DICTIONARY
        detailed_subject_tips = {
            "Financial Accounting and Reporting": "Focus on the PFRS for Small Entities and PAS 40.",
            "Advanced Financial Accounting and Reporting": "Review Intercompany Transactions and PFRS 11.",
            "Auditing and Attestation": "Improve grasp of PSA 315 Audit Risk.",
            "Taxation and Regulation": "Review TRAIN and CREATE Law updates.",
            "Regulatory Framework for Business Transactions": "Memorize requirements for Contract of Sale.",
            "MANAGEMENT ADVISORY SERVICES": "Master Variable vs. Absorption Costing."
        }

        focus_tips = []
        for cat, score_val in subject_scores.items():
            if score_val < 75:
                advice = detailed_subject_tips.get(cat, detailed_subject_tips.get(subject, "Perform a comprehensive review."))
                focus_tips.append(f"<li><strong>{cat} ({score_val}%):</strong> {advice}</li>")

        focus = "<h4>AREAS FOR IMPROVEMENT:</h4><ul>" + "".join(focus_tips) + "</ul>" if focus_tips else "<strong>EXCELLENT MASTERY!</strong>"

        exam_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("""
            INSERT INTO results (user,subject,score,prediction,best_algorithm,exam_date)
            VALUES (?,?,?,?,?,?)
        """, (session["user"], subject, percentage, prediction, "Random Forest", exam_date))
        conn.commit()
        conn.close()

        return render_template("result.html",
                               subject=subject,
                               percentage=percentage,
                               rf=rf_prob,
                               final=prediction,
                               focus=focus,
                               subject_scores=subject_scores)

@app.route("/history")
def history():
    if "user" not in session:
        return redirect("/login")
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT subject, score, prediction, best_algorithm, exam_date FROM results WHERE user=? ORDER BY id DESC", (session["user"],))
    data = c.fetchall()
    conn.close()
    return render_template("history.html", data=data)

@app.route("/study_habits")
def study_habits():
    if "user" not in session:
        return redirect("/login")
    return render_template("study_habits.html", name=session["user"])

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)