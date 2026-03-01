
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
import pymysql
import bcrypt
import smtplib
import secrets
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from functools import wraps
import re
from datetime import datetime
from werkzeug.utils import secure_filename
import json
from collections import OrderedDict

app = Flask(__name__)
UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.secret_key = os.environ.get('SECRET_KEY', 'codewaleapplication')

# ─────────────────────────────────────────
# LANGUAGE JSON FOLDER PATH
# ─────────────────────────────────────────
LANGUAGES_DIR = os.path.join("data", "languages")


def load_lang_data(lang: str):
    """
    Load individual language JSON file.
    load_lang_data("python")  ->  reads  data/languages/python.json
    load_lang_data("flask")   ->  reads  data/languages/flask.json
    Returns None if file not found or error.
    """
    lang = re.sub(r'[^a-z0-9_-]', '', lang.lower())   # sanitize
    path = os.path.join(LANGUAGES_DIR, f"{lang}.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[JSON LOAD ERROR] {lang}.json -> {e}")
        return None


def load_all_languages() -> dict:
    """
    Load ALL language JSON files from data/languages/ folder.
    Returns  { "python": {...}, "flask": {...}, "html": {...}, ... }
    Auto-creates the folder if missing.
    """
    if not os.path.exists(LANGUAGES_DIR):
        os.makedirs(LANGUAGES_DIR, exist_ok=True)
        return {}

    result = {}
    for filename in sorted(os.listdir(LANGUAGES_DIR)):
        if filename.endswith(".json"):
            lang_key = filename[:-5]        # "python.json" -> "python"
            data     = load_lang_data(lang_key)
            if data:
                result[lang_key] = data
    return result


# ─────────────────────────────────────────
# DATABASE CONFIGURATION
# ─────────────────────────────────────────
DB_CONFIG = {
    'host':        os.environ.get('DB_HOST'),
    'user':        os.environ.get('DB_USER'),
    'password':    os.environ.get('DB_PASS'),
    'db':          os.environ.get('DB_NAME'),
    'charset':     'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor,
    'autocommit':  False
}

# ─────────────────────────────────────────
# EMAIL CONFIGURATION
# ─────────────────────────────────────────
EMAIL_HOST = os.environ.get('EMAIL_HOST')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT'))
EMAIL_USER = os.environ.get('EMAIL_USER')
EMAIL_PASS = os.environ.get('EMAIL_PASS')
SITE_URL   = os.environ.get('SITE_URL')

# ─────────────────────────────────────────
# DATABASE HELPERS
# ─────────────────────────────────────────
def get_db():
    return pymysql.connect(**DB_CONFIG)


def init_db():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW COLUMNS FROM users LIKE 'full_name'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE users ADD COLUMN full_name VARCHAR(200) AFTER username")
                print("Added full_name column")

            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(100) NOT NULL,
                    full_name VARCHAR(200),
                    email VARCHAR(150) UNIQUE NOT NULL,
                    password VARCHAR(255) NOT NULL,
                    is_verified TINYINT(1) DEFAULT 0,
                    verification_token VARCHAR(255),
                    avatar VARCHAR(255) DEFAULT NULL,
                    is_admin TINYINT(1) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS course_progress (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    language VARCHAR(100) NOT NULL,
                    completed_topics INT DEFAULT 0,
                    total_topics INT DEFAULT 0,
                    quiz_scores JSON,
                    quiz_score INT DEFAULT 0,
                    last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY unique_user_language (user_id, language),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS quiz_attempts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    language VARCHAR(100) NOT NULL,
                    topic VARCHAR(200) NOT NULL,
                    score INT DEFAULT 0,
                    total INT DEFAULT 0,
                    answers JSON,
                    attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS final_tests (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    language VARCHAR(100) NOT NULL,
                    questions_order JSON,
                    answers JSON,
                    score INT DEFAULT 0,
                    total_marks INT DEFAULT 100,
                    passed BOOLEAN DEFAULT FALSE,
                    attempts INT DEFAULT 0,
                    max_attempts INT DEFAULT 1,
                    cheating_detected BOOLEAN DEFAULT FALSE,
                    completed BOOLEAN DEFAULT FALSE,
                    certificate_generated BOOLEAN DEFAULT FALSE,
                    certificate_id VARCHAR(100) UNIQUE,
                    started_at TIMESTAMP NULL,
                    completed_at TIMESTAMP NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

        conn.commit()
        os.makedirs(LANGUAGES_DIR, exist_ok=True)
        print(f"Database ready. Languages folder: {LANGUAGES_DIR}/")

    except Exception as e:
        print(f"[DB INIT ERROR] {e}")
    finally:
        conn.close()


# ─────────────────────────────────────────
# EMAIL HELPERS
# ─────────────────────────────────────────
def send_verification_email(to_email: str, token: str) -> bool:
    verify_url = f"{SITE_URL}/verify/{token}"
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = 'Verify your Code Wale account'
        msg['From']    = f"Code Wale <{EMAIL_USER}>"
        msg['To']      = to_email

        html_body = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>body{{font-family:Arial,sans-serif;background:#0a0a14;color:#e2e8f0;margin:0;padding:40px 20px;}}
.card{{max-width:560px;margin:0 auto;background:#111128;border-radius:20px;padding:48px;border:1px solid #1e1e40;}}
.logo{{font-size:28px;font-weight:800;color:#6366f1;margin-bottom:8px;}}
h2{{color:#e2e8f0;margin:16px 0 8px;font-size:22px;}}
p{{color:#94a3b8;line-height:1.7;margin:8px 0;}}
.btn{{display:inline-block;background:linear-gradient(135deg,#6366f1,#818cf8);color:#fff;padding:14px 32px;border-radius:12px;text-decoration:none;font-weight:600;margin:24px 0;font-size:16px;}}
.footer{{color:#475569;font-size:12px;margin-top:32px;padding-top:24px;border-top:1px solid #1e1e40;}}</style></head>
<body><div class="card"><div class="logo">Code Wale</div>
<h2>Verify your email address</h2>
<p>Click below to verify your email and activate your account.</p>
<a href="{verify_url}" class="btn">Verify My Email</a>
<p>Or copy: <span style="color:#6366f1;word-break:break-all;">{verify_url}</span></p>
<div class="footer"><p>Link expires in 24 hours. &copy; 2024 Code Wale.</p></div>
</div></body></html>"""

        msg.attach(MIMEText(html_body, 'html'))
        with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
            server.ehlo(); server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, to_email, msg.as_string())
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False


def send_contact_notification(name, email, subject, message):
    try:
        msg = MIMEMultipart()
        msg['Subject'] = f'New Contact: {name}'
        msg['From']    = f"Code Wale <{EMAIL_USER}>"
        msg['To']      = EMAIL_USER
        body = f"Name: {name}\nEmail: {email}\nSubject: {subject}\n\n{message}\n\nSent: {datetime.now()}"
        msg.attach(MIMEText(body, 'plain'))
        with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
            server.ehlo(); server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, EMAIL_USER, msg.as_string())
        return True
    except Exception as e:
        print("[CONTACT EMAIL ERROR]", e)
        return False


# ─────────────────────────────────────────
# AUTH DECORATORS
# ─────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def guest_only(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' in session:
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT is_admin FROM users WHERE id=%s", (session['user_id'],))
                user = cur.fetchone()
            if not user or user['is_admin'] != 1:
                flash("Admins only.", "error")
                return redirect(url_for('index'))
        finally:
            conn.close()
        return f(*args, **kwargs)
    return decorated


# ─────────────────────────────────────────
# CONTEXT PROCESSOR
# ─────────────────────────────────────────
@app.context_processor
def inject_user():
    return dict(
        current_user=session.get('username'),
        user_id=session.get('user_id'),
        user_email=session.get('email')
    )


# ─────────────────────────────────────────
# PUBLIC ROUTES
# ─────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/materials')
def materials():
    return render_template('materials.html')

@app.route('/codes')
def codes():
    return render_template('codes.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name    = request.form.get('name', '').strip()
        email   = request.form.get('email', '').strip()
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()

        if not all([name, email, message]):
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('contact'))

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO contact_messages (name, email, subject, message) VALUES (%s,%s,%s,%s)",
                    (name, email, subject, message)
                )
            conn.commit()
            send_contact_notification(name, email, subject, message)
            flash("Message sent! We'll get back to you soon.", 'success')
        except Exception:
            conn.rollback()
            flash('Something went wrong. Please try again.', 'error')
        finally:
            conn.close()
        return redirect(url_for('contact'))

    return render_template('contact.html')


# ─────────────────────────────────────────
# AUTHENTICATION ROUTES
# ─────────────────────────────────────────
@app.route('/signup', methods=['GET', 'POST'])
@guest_only
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        errors = []
        if len(username) < 3:  errors.append('Username must be at least 3 characters.')
        if '@' not in email:   errors.append('Enter a valid email address.')
        if len(password) < 6:  errors.append('Password must be at least 6 characters.')
        if password != confirm: errors.append('Passwords do not match.')

        if errors:
            for e in errors: flash(e, 'error')
            return render_template('signup.html', form_data={'username': username, 'email': email})

        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        token  = secrets.token_urlsafe(48)

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (username, email, password, verification_token) VALUES (%s,%s,%s,%s)",
                    (username, email, hashed, token)
                )
            conn.commit()
            if send_verification_email(email, token):
                flash(f'Account created! Check <strong>{email}</strong> for verification.', 'success')
            else:
                flash('Account created but verification email failed.', 'warning')
            return redirect(url_for('login'))
        except pymysql.IntegrityError:
            conn.rollback()
            flash('Email already registered.', 'error')
        except Exception as e:
            conn.rollback()
            flash(f'Registration failed: {e}', 'error')
        finally:
            conn.close()

    return render_template('signup.html', form_data={})


@app.route('/login', methods=['GET', 'POST'])
@guest_only
def login():
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, username, password, is_admin, is_verified FROM users WHERE email=%s",
                    (email,)
                )
                user = cur.fetchone()

            if user and bcrypt.checkpw(password.encode(), user['password'].encode()):
                if not user['is_verified']:
                    flash('Please verify your email first.', 'warning')
                    return redirect(url_for('login'))
                session.update({
                    'user_id':  user['id'],
                    'username': user['username'],
                    'is_admin': user['is_admin'],
                    'email':    email
                })
                flash(f'Welcome back, <strong>{user["username"]}</strong>!', 'success')
                next_page = request.args.get('next', '/')
                sep = '&' if '?' in next_page else '?'
                return redirect(next_page + sep + 'src=login')
            else:
                flash('Invalid email or password.', 'error')
        finally:
            conn.close()

    return render_template('login.html')


@app.route('/verify/<token>')
def verify_email(token):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE verification_token=%s", (token,))
            user = cur.fetchone()
        if user:
            with conn.cursor() as cur:
                cur.execute("UPDATE users SET is_verified=1, verification_token=NULL WHERE id=%s", (user['id'],))
            conn.commit()
            flash('Email verified! You can now log in.', 'success')
            return redirect(url_for('login'))
        flash('Invalid or used verification link.', 'error')
        return redirect(url_for('signup'))
    finally:
        conn.close()


@app.route('/resend-verification', methods=['POST'])
def resend_verification():
    email = request.form.get('email', '').strip().lower()
    conn  = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email=%s AND is_verified=0", (email,))
            user = cur.fetchone()
        if user:
            new_token = secrets.token_urlsafe(48)
            with conn.cursor() as cur:
                cur.execute("UPDATE users SET verification_token=%s WHERE id=%s", (new_token, user['id']))
            conn.commit()
            send_verification_email(email, new_token)
            flash('Verification email resent!', 'success')
        else:
            flash('No unverified account found.', 'error')
    finally:
        conn.close()
    return redirect(url_for('login'))


@app.route('/logout')
@login_required
def logout():
    username = session.get('username', 'User')
    session.clear()
    flash(f'Goodbye, <strong>{username}</strong>!', 'success')
    return redirect(url_for('index'))


@app.route('/auto-logout')
def auto_logout():
    session.clear()
    return redirect(url_for('index'))


# ─────────────────────────────────────────
# API — MATERIALS
# Uses load_all_languages() → reads data/languages/*.json
# ─────────────────────────────────────────
@app.route('/api/materials')
def api_materials():
    tutorials = load_all_languages()        # ← all per-lang JSON files

    materials_data = {"frontend": [], "backend": []}

    language_categories = {
        "python": "backend",     "javascript": "frontend", "java": "backend",
        "cpp": "backend",        "c": "backend",           "csharp": "backend",
        "ruby": "backend",       "php": "backend",         "go": "backend",
        "rust": "backend",       "typescript": "frontend", "html": "frontend",
        "css": "frontend",       "react": "frontend",      "vue": "frontend",
        "angular": "frontend",   "svelte": "frontend",     "nextjs": "frontend",
        "sql": "backend",        "mongodb": "backend",     "django": "backend",
        "flask": "backend",      "fastapi": "backend",     "spring": "backend",
        "laravel": "backend"
    }

    language_defaults = {
        "python":     {"icon": "🐍", "color": "#3776ab", "level": "Beginner"},
        "javascript": {"icon": "⚡", "color": "#f7df1e", "level": "Beginner"},
        "java":       {"icon": "☕", "color": "#ed8b00", "level": "Intermediate"},
        "cpp":        {"icon": "⚙️", "color": "#00599c", "level": "Intermediate"},
        "c":          {"icon": "🔧", "color": "#555555", "level": "Intermediate"},
        "csharp":     {"icon": "♯",  "color": "#239120", "level": "Intermediate"},
        "ruby":       {"icon": "💎", "color": "#cc342d", "level": "Beginner"},
        "php":        {"icon": "🐘", "color": "#777bb4", "level": "Beginner"},
        "go":         {"icon": "🐹", "color": "#00add8", "level": "Intermediate"},
        "rust":       {"icon": "🦀", "color": "#ce422b", "level": "Advanced"},
        "typescript": {"icon": "📘", "color": "#3178c6", "level": "Intermediate"},
        "html":       {"icon": "🌐", "color": "#e34f26", "level": "Beginner"},
        "css":        {"icon": "🎨", "color": "#264de4", "level": "Beginner"},
        "react":      {"icon": "⚛️", "color": "#61dafb", "level": "Intermediate"},
        "vue":        {"icon": "💚", "color": "#42b883", "level": "Intermediate"},
        "angular":    {"icon": "🔴", "color": "#dd0031", "level": "Advanced"},
        "svelte":     {"icon": "🔥", "color": "#ff3e00", "level": "Intermediate"},
        "nextjs":     {"icon": "▲",  "color": "#000000", "level": "Intermediate"},
        "sql":        {"icon": "🗄️", "color": "#336791", "level": "Beginner"},
        "mongodb":    {"icon": "🍃", "color": "#47A248", "level": "Intermediate"},
        "django":     {"icon": "🎸", "color": "#092e20", "level": "Intermediate"},
        "flask":      {"icon": "🧪", "color": "#000000", "level": "Beginner"},
        "fastapi":    {"icon": "⚡", "color": "#009688", "level": "Intermediate"},
        "spring":     {"icon": "🍃", "color": "#6db33f", "level": "Advanced"},
        "laravel":    {"icon": "🎯", "color": "#ff2d20", "level": "Intermediate"}
    }

    for lang_key, lang_data in tutorials.items():
        if not isinstance(lang_data, dict):
            continue

        category = language_categories.get(lang_key, "backend")
        defaults = language_defaults.get(lang_key, {"icon": "📚", "color": "#6366f1", "level": "Beginner"})

        content = lang_data.get("content", {})
        topics  = []
        for sid in lang_data.get("order", [])[:5]:
            sec = content.get(sid, {})
            topics.append(sec.get("title", sid.title()) if isinstance(sec, dict) else sid.title())

        if not topics:
            topics = ["Introduction", "Syntax", "Examples", "Practice"]

        desc = (lang_data.get("description")
                if isinstance(lang_data.get("description"), str)
                else f"Learn {lang_data.get('name', lang_key.title())} with comprehensive tutorials.")

        materials_data[category].append({
            "name":   lang_data.get("name", lang_key.title()),
            "icon":   defaults["icon"],
            "color":  defaults["color"],
            "desc":   desc,
            "level":  defaults["level"],
            "topics": topics,
            "cat":    category,
            "key":    lang_key
        })

    materials_data["frontend"].sort(key=lambda x: x["name"])
    materials_data["backend"].sort(key=lambda x: x["name"])
    return jsonify(materials_data)


# ─────────────────────────────────────────
# API — UNIVERSITY MATERIALS
# ─────────────────────────────────────────
@app.route('/api/university-materials')
def api_university_materials():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT field, course, semester, subject_code, subject_name,
                       chapter_name, type, filename
                FROM university_materials
                ORDER BY field, course, semester, subject_name, chapter_name
            """)
            rows = cur.fetchall()

        data = {"parul_university": {"departments": {}}}
        for row in rows:
            subject      = f"{row['subject_name']} ({row['subject_code']})"
            subject_dict = (data["parul_university"]["departments"]
                            .setdefault(row['field'], {})
                            .setdefault("courses", {})
                            .setdefault(row['course'], {})
                            .setdefault("semesters", {})
                            .setdefault(row['semester'], {})
                            .setdefault(subject, {}))
            entry = {"type": row['type'], "file": row['filename']}
            if row['chapter_name'] and row['chapter_name'].lower().startswith("unit"):
                subject_dict.setdefault("chapters", {}).setdefault(row['chapter_name'], []).append(entry)
            else:
                subject_dict.setdefault("general", []).append(entry)

        return jsonify(data)
    finally:
        conn.close()


# ─────────────────────────────────────────
# API — CODE SAMPLES
# ─────────────────────────────────────────
@app.route('/api/codes')
def api_codes():
    codes = {
        "python": {
            "icon": "🐍", "color": "#3776ab",
            "samples": [
                {"title": "Hello World",        "code": "print('Hello, World!')"},
                {"title": "List Comprehension", "code": "squares = [x**2 for x in range(10)]\nprint(squares)"},
                {"title": "Fibonacci",          "code": "def fib(n):\n    a, b = 0, 1\n    for _ in range(n):\n        print(a, end=' ')\n        a, b = b, a+b\nfib(10)"},
                {"title": "File Read",          "code": "with open('file.txt', 'r') as f:\n    for line in f:\n        print(line.strip())"},
                {"title": "Flask API",          "code": "from flask import Flask, jsonify\napp = Flask(__name__)\n@app.route('/api')\ndef api():\n    return jsonify({'msg':'Hello!'})\napp.run()"}
            ],
            "practice": [
                {"id":1,"title":"Reverse a String","difficulty":"Easy","desc":"Reverse a string without built-in reverse.","hint":"Use slicing."},
                {"id":2,"title":"Count Vowels","difficulty":"Easy","desc":"Count vowels in a string.","hint":"Iterate and check."},
                {"id":3,"title":"Palindrome Check","difficulty":"Easy","desc":"Check if string reads same both ways.","hint":"Compare with reverse."},
                {"id":4,"title":"FizzBuzz","difficulty":"Easy","desc":"Print FizzBuzz for 1-100.","hint":"Use modulo %."},
                {"id":5,"title":"Merge Sorted Lists","difficulty":"Medium","desc":"Merge two sorted arrays without sort().","hint":"Two pointers."},
                {"id":6,"title":"Binary Search","difficulty":"Medium","desc":"Implement binary search.","hint":"Divide and conquer."},
                {"id":7,"title":"Matrix Transpose","difficulty":"Medium","desc":"Transpose NxN matrix in-place.","hint":"Swap [i][j] and [j][i]."},
                {"id":8,"title":"LCS","difficulty":"Hard","desc":"Longest common subsequence length.","hint":"Dynamic programming."}
            ]
        },
        "javascript": {
            "icon": "⚡", "color": "#f7df1e",
            "samples": [
                {"title": "Arrow Function", "code": "const greet = name => `Hello, ${name}!`;\nconsole.log(greet('World'));"},
                {"title": "Async/Await",    "code": "const getData = async url => {\n  const res = await fetch(url);\n  return res.json();\n};"},
                {"title": "Array Methods",  "code": "const n=[1,2,3,4,5];\nconsole.log(n.map(x=>x*2));\nconsole.log(n.filter(x=>x%2===0));\nconsole.log(n.reduce((a,x)=>a+x,0));"},
                {"title": "Destructuring",  "code": "const {name,age,...rest}={name:'Alice',age:25,city:'NYC'};\nconst [first,...others]=[1,2,3];\nconsole.log(name,first);"},
                {"title": "Fetch API",      "code": "fetch('/api')\n  .then(r=>r.json())\n  .then(console.log)\n  .catch(console.error);"}
            ],
            "practice": [
                {"id":1,"title":"Closure Counter","difficulty":"Easy","desc":"Return increment counter using closures.","hint":"Return a function."},
                {"id":2,"title":"Deep Clone","difficulty":"Medium","desc":"Deep clone object without JSON.parse.","hint":"Recursive approach."},
                {"id":3,"title":"Debounce","difficulty":"Medium","desc":"Delay execution until N ms inactivity.","hint":"setTimeout+clearTimeout."},
                {"id":4,"title":"Promise.all Polyfill","difficulty":"Hard","desc":"Implement Promise.all from scratch.","hint":"Track resolved count."},
                {"id":5,"title":"Event Emitter","difficulty":"Hard","desc":"Build EventEmitter with on/off/emit.","hint":"Use a Map."}
            ]
        },
        "java": {
            "icon": "☕", "color": "#ed8b00",
            "samples": [
                {"title":"Hello World","code":"public class Hello {\n    public static void main(String[] args) {\n        System.out.println(\"Hello, World!\");\n    }\n}"},
                {"title":"Stream","code":"Arrays.asList(1,2,3,4,5).stream()\n  .filter(n->n%2==0)\n  .forEach(System.out::println);"},
                {"title":"Interface","code":"interface Animal{String speak();}\nclass Dog implements Animal{\n  public String speak(){return \"Woof!\";}\n}\nSystem.out.println(new Dog().speak());"}
            ],
            "practice": [
                {"id":1,"title":"Linked List","difficulty":"Medium","desc":"Implement singly linked list.","hint":"Node inner class."},
                {"id":2,"title":"Stack Array","difficulty":"Easy","desc":"Implement Stack with array.","hint":"Track top index."},
                {"id":3,"title":"Tree Traversal","difficulty":"Medium","desc":"in/pre/post-order traversals.","hint":"Recursion."}
            ]
        },
        "cpp": {
            "icon": "⚙️", "color": "#00599c",
            "samples": [
                {"title":"Hello World","code":"#include<iostream>\nusing namespace std;\nint main(){\n  cout<<\"Hello World\"<<endl;\n  return 0;\n}"},
                {"title":"Templates","code":"template<typename T>\nT maxVal(T a,T b){return a>b?a:b;}\nint main(){cout<<maxVal(3,7);}"},
                {"title":"Vector","code":"#include<vector>\n#include<algorithm>\nvector<int> v={5,3,1,4,2};\nsort(v.begin(),v.end());\nfor(auto n:v)cout<<n<<\" \";"}
            ],
            "practice": [
                {"id":1,"title":"Pointer Basics","difficulty":"Easy","desc":"Pointer arithmetic and dereferencing.","hint":"Use * and &."},
                {"id":2,"title":"Class & Constructor","difficulty":"Medium","desc":"Student class with overloaded constructors.","hint":"Init lists."}
            ]
        },
        "sql": {
            "icon": "🗄️", "color": "#336791",
            "samples": [
                {"title":"SELECT","code":"SELECT name, age FROM users\nWHERE age>18\nORDER BY name ASC\nLIMIT 10;"},
                {"title":"JOIN","code":"SELECT u.name, o.total\nFROM users u\nINNER JOIN orders o ON u.id=o.user_id\nWHERE o.total>100;"},
                {"title":"Aggregate","code":"SELECT dept, COUNT(*) emp, AVG(salary) avg\nFROM employees\nGROUP BY dept\nHAVING COUNT(*)>5;"}
            ],
            "practice": [
                {"id":1,"title":"Find Duplicates","difficulty":"Medium","desc":"Find duplicate emails.","hint":"GROUP BY + HAVING."},
                {"id":2,"title":"2nd Highest Salary","difficulty":"Medium","desc":"Find second highest salary.","hint":"LIMIT OFFSET."}
            ]
        },
        "go": {
            "icon": "🐹", "color": "#00add8",
            "samples": [
                {"title":"Hello World","code":"package main\nimport \"fmt\"\nfunc main(){\n  fmt.Println(\"Hello, World!\")\n}"},
                {"title":"Goroutines","code":"package main\nimport(\"fmt\";\"sync\")\nfunc worker(id int,wg *sync.WaitGroup){\n  defer wg.Done()\n  fmt.Printf(\"Worker %d\\n\",id)\n}\nfunc main(){\n  var wg sync.WaitGroup\n  for i:=1;i<=5;i++{wg.Add(1);go worker(i,&wg)}\n  wg.Wait()\n}"}
            ],
            "practice": [
                {"id":1,"title":"HTTP Server","difficulty":"Medium","desc":"Simple HTTP server.","hint":"net/http package."}
            ]
        }
    }
    return jsonify(codes)


# ─────────────────────────────────────────
# UPLOAD ROUTE
# ─────────────────────────────────────────
@app.route('/upload-material', methods=['GET', 'POST'])
def upload_material():
    if 'user_id' not in session: return redirect(url_for('login'))
    if not session.get('is_admin'): return "Unauthorized", 403

    if request.method == 'POST':
        file = request.files['file']
        if file:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            conn = get_db()
            try:
                f  = request.form
                field = f['field'].strip().title(); course = f['course'].strip().upper()
                sem = f['semester'].strip(); sname = f['subject_name'].strip().title()
                scode = f['subject_code'].strip().upper(); chapter = f['chapter_name'].strip().title()
                mtype = f['type']

                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO university_materials
                        (field,course,semester,subject_code,subject_name,chapter_name,type,filename)
                        VALUES(%s,%s,%s,%s,%s,%s,%s,%s)
                    """, (field, course, sem, scode, sname, chapter, mtype, filename))
                conn.commit()

                def clean(t): return re.sub(r'[^A-Za-z0-9]','',t.strip().replace('.',''))
                def num(t): m=re.search(r'\d+',t); return m.group() if m else ''

                new_fn = secure_filename(
                    f"PU_{clean(field)}_{clean(course)}_S{num(sem)}"
                    f"_{clean(scode)}_U{num(chapter)}_{clean(mtype)}_{datetime.now().year}.pdf"
                )
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], new_fn))
            finally:
                conn.close()
            return redirect(url_for('materials'))

    return render_template('admin_upload.html')


# ─────────────────────────────────────────
# FILE DOWNLOAD
# ─────────────────────────────────────────
@app.route('/download/<filename>')
def download_file(filename):
    uploads_dir = os.path.join(app.root_path, 'static', 'uploads')
    if os.path.exists(os.path.join(uploads_dir, filename)):
        return send_from_directory(uploads_dir, filename, as_attachment=True)
    flash('File not available yet.', 'warning')
    return redirect(url_for('materials'))


# ─────────────────────────────────────────
# ERROR HANDLERS
# ─────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):   return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e): return render_template('500.html'), 500

@app.route('/check-auth')
def check_auth():
    return jsonify({'authenticated': 'user_id' in session})


# ─────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    conn    = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT language, completed_topics, total_topics, quiz_score
                FROM course_progress WHERE user_id=%s
            """, (user_id,))
            rows = cur.fetchall()

        progress_data = []
        for row in rows:
            completed = min(row['completed_topics'], row['total_topics'])
            total     = row['total_topics'] or 1
            progress_data.append({
                'key':         row['language'],
                'name':        row['language'].title(),
                'icon':        get_language_icon(row['language']),
                'completed':   completed,
                'total':       total,
                'percentage':  int((completed/total)*100),
                'quiz_score':  row.get('quiz_score') or 0,
                'test_taken':  False,
                'test_passed': False
            })

        stats = {
            'total_courses':    len(progress_data),
            'completed_topics': sum(p['completed'] for p in progress_data),
            'total_topics':     max(sum(p['total'] for p in progress_data), 1),
            'avg_score': (sum(p['quiz_score'] for p in progress_data) // len(progress_data) if progress_data else 0),
            'certificates': 0
        }

    except Exception as e:
        print(f"Dashboard error: {e}")
        progress_data = []
        stats = {'total_courses':0,'completed_topics':0,'total_topics':1,'avg_score':0,'certificates':0}

    return render_template('dashboard.html',
                           user={'username': session.get('username', 'User')},
                           stats=stats, progress=progress_data,
                           recent_quizzes=[], tests=[])


def get_language_icon(lang: str) -> str:
    return {
        'python':'🐍','javascript':'⚡','java':'☕','cpp':'⚙️',
        'html':'🌐','css':'🎨','react':'⚛️','sql':'🗄️',
        'flask':'🧪','django':'🎸','go':'🐹','rust':'🦀'
    }.get(lang.lower(), '📚')


# ─────────────────────────────────────────
# LEARN ROUTE  ←  KEY ROUTE
# Reads from  data/languages/<lang>.json
# ─────────────────────────────────────────
@app.route('/learn/<lang>/')
@app.route('/learn/<lang>/<section>')
@login_required
def learn_language(lang, section="intro"):

    # ✅ Load from individual JSON file
    lang_data = load_lang_data(lang)

    if not lang_data:
        flash(f'Tutorial for "{lang}" not found. Create data/languages/{lang}.json', 'error')
        return render_template('404.html'), 404

    order   = lang_data.get("order", [])
    content = lang_data.get("content", {})

    # Auto-fill missing content entries
    for topic in order:
        if topic not in content:
            content[topic] = {
                "title":    topic.replace("-", " ").replace("_", " ").title(),
                "category": "basics",
                "content":  f"<p>Content for <b>{topic}</b> is coming soon.</p>",
                "quiz":     []
            }

    # ── Dynamic category groups ─────────────────────────────────────────
    # Reads 'category' field from each topic in JSON.
    # New category in JSON = automatic new section in sidebar, zero code change.
    category_groups = OrderedDict()
    for section_id in order:
        cat = content.get(section_id, {}).get('category', 'basics')
        category_groups.setdefault(cat, []).append(section_id)
    # ────────────────────────────────────────────────────────────────────

    # Default to first topic if section not valid
    if section not in order and order:
        section = order[0]

    section_data = content.get(section, {
        "title":   section.title(),
        "content": "<p>Content coming soon...</p>",
        "quiz":    []
    })
    if 'quiz' not in section_data:
        section_data['quiz'] = []

    index        = order.index(section) if section in order else -1
    prev_section = order[index - 1] if index > 0 else None
    next_section = order[index + 1] if 0 <= index < len(order) - 1 else None

    return render_template(
        "learn.html",
        lang=lang,
        section=section,
        lang_data=lang_data,
        section_data=section_data,
        order=order,
        category_groups=category_groups,
        prev_section=prev_section,
        next_section=next_section
    )


# ─────────────────────────────────────────
# DEBUG ROUTE
# ─────────────────────────────────────────
@app.route('/debug-simple')
@login_required
def debug_simple():
    user_id = session['user_id']
    conn    = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM course_progress WHERE user_id=%s", (user_id,))
            rows = cur.fetchall()
        html = f"<h1>Debug</h1><p>User: {user_id}</p><p>Records: {len(rows)}</p><pre>"
        for r in rows: html += str(r) + "\n"
        return html + "</pre>"
    except Exception as e: return f"Error: {e}"
    finally: conn.close()


# ─────────────────────────────────────────
# API — SAVE QUIZ PROGRESS
# ─────────────────────────────────────────
@app.route('/api/save-quiz-progress', methods=['POST'])
@login_required
def save_quiz_progress():
    try:
        data     = request.get_json()
        user_id  = session['user_id']
        language = data.get('language')
        topic    = data.get('topic')
        score    = data.get('score')
        total    = data.get('total')

        if not all([user_id, language, topic, score is not None, total]):
            return jsonify({'success': False, 'error': 'Missing fields'})

        # ✅ Load total topics from individual JSON
        lang_data    = load_lang_data(language)
        valid_topics = [t for t in lang_data.get('order', []) if t in lang_data.get('content', {})] if lang_data else []
        total_topics = len(valid_topics)

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO quiz_attempts (user_id, language, topic, score, total)
                    VALUES (%s,%s,%s,%s,%s)
                """, (user_id, language, topic, score, total))

                cur.execute("""
                    SELECT AVG(score) as avg FROM quiz_attempts
                    WHERE user_id=%s AND language=%s
                """, (user_id, language))
                res       = cur.fetchone()
                avg_score = int(res['avg']) if res and res['avg'] else score

                cur.execute("""
                    SELECT COUNT(DISTINCT topic) as c FROM quiz_attempts
                    WHERE user_id=%s AND language=%s
                """, (user_id, language))
                res              = cur.fetchone()
                completed_topics = res['c'] if res else 0

                cur.execute("SELECT id FROM course_progress WHERE user_id=%s AND language=%s", (user_id, language))
                if cur.fetchone():
                    cur.execute("""
                        UPDATE course_progress
                        SET completed_topics=%s, total_topics=%s, quiz_score=%s, last_accessed=NOW()
                        WHERE user_id=%s AND language=%s
                    """, (completed_topics, total_topics, avg_score, user_id, language))
                else:
                    cur.execute("""
                        INSERT INTO course_progress
                        (user_id,language,completed_topics,total_topics,quiz_score,last_accessed)
                        VALUES(%s,%s,%s,%s,%s,NOW())
                    """, (user_id, language, completed_topics, total_topics, avg_score))

                conn.commit()
                return jsonify({'success':True,'avg_score':avg_score,'completed':completed_topics,'total':total_topics})

        except Exception as e:
            conn.rollback()
            return jsonify({'success': False, 'error': str(e)})
        finally:
            conn.close()

    except Exception as e:
        return jsonify({'success': False, 'error': 'Server error'})


# ─────────────────────────────────────────
# API — USER PROGRESS
# ─────────────────────────────────────────
@app.route('/api/user-progress')
@login_required
def get_user_progress():
    user_id = session['user_id']
    conn    = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT language,completed_topics,total_topics FROM course_progress WHERE user_id=%s",(user_id,))
            progress = cur.fetchall()
            cur.execute("SELECT language,AVG(score) as avg_score FROM quiz_attempts WHERE user_id=%s GROUP BY language",(user_id,))
            quiz_scores = cur.fetchall()
            cur.execute("SELECT language,score,passed,certificate_generated FROM final_tests WHERE user_id=%s ORDER BY attempted_at DESC",(user_id,))
            tests = cur.fetchall()
        return jsonify({'success':True,'progress':progress,'quiz_scores':quiz_scores,'tests':tests})
    except Exception as e:
        return jsonify({'success':False,'error':str(e)})
    finally:
        conn.close()


# ─────────────────────────────────────────
# FINAL TEST ROUTES
# ─────────────────────────────────────────
@app.route('/api/get-test-questions')
@login_required
def get_test_questions():
    import random
    lang = request.args.get('lang')
    try:
        with open(os.path.join("data","test_questions.json"),"r",encoding="utf-8") as f:
            all_tests = json.load(f)
    except FileNotFoundError:
        all_tests = {}
    questions = all_tests.get(lang,[])
    random.shuffle(questions)
    for q in questions: q.pop('correct',None)
    return jsonify({'questions': questions})


@app.route('/api/test-started', methods=['POST'])
@login_required
def test_started():
    data     = request.get_json()
    user_id  = session['user_id']
    language = data.get('language')
    conn     = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT attempts FROM final_tests WHERE user_id=%s AND language=%s ORDER BY attempts DESC LIMIT 1",(user_id,language))
            res = cur.fetchone()
            attempt = (res['attempts']+1) if res else 1
            cur.execute("INSERT INTO final_tests (user_id,language,attempts,started_at) VALUES(%s,%s,%s,NOW())",(user_id,language,attempt))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success':True})


@app.route('/api/submit-final-test', methods=['POST'])
@login_required
def submit_final_test():
    user_id     = session['user_id']
    data        = request.get_json()
    language    = data.get('language')
    score       = int(data.get('score', 0))
    total_marks = int(data.get('total_marks', 100))
    if not language: return jsonify({'success':False,'error':'Language missing'})

    pct    = (score/total_marks)*100
    passed = pct >= 30

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO final_tests (user_id,language,score,total_marks,passed,completed,completed_at)
                VALUES(%s,%s,%s,%s,%s,TRUE,NOW())
                ON DUPLICATE KEY UPDATE score=%s,total_marks=%s,passed=%s,completed=TRUE,completed_at=NOW()
            """, (user_id,language,score,total_marks,passed,score,total_marks,passed))
        conn.commit()
        return jsonify({'success':True,'score':score,'percentage':round(pct,2),'passed':passed})
    except Exception as e:
        conn.rollback()
        return jsonify({'success':False,'error':str(e)})
    finally:
        conn.close()


@app.route('/api/test-cheating', methods=['POST'])
@login_required
def test_cheating():
    data     = request.get_json()
    user_id  = session['user_id']
    language = data.get('language')
    conn     = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM final_tests WHERE user_id=%s AND language=%s",(user_id,language))
            if cur.fetchone():
                cur.execute("UPDATE final_tests SET cheating_detected=TRUE,score=0,passed=FALSE,completed=TRUE,completed_at=NOW() WHERE user_id=%s AND language=%s",(user_id,language))
            else:
                cur.execute("INSERT INTO final_tests(user_id,language,cheating_detected,score,passed,completed,completed_at)VALUES(%s,%s,TRUE,0,FALSE,TRUE,NOW())",(user_id,language))
        conn.commit()
    except: conn.rollback()
    finally: conn.close()
    return jsonify({'success':True})


@app.route('/final-test/<lang>')
@login_required
def final_test(lang):
    user_id = session['user_id']

    try:
        with open(os.path.join("data","test_questions.json"),"r",encoding="utf-8") as f:
            all_tests = json.load(f)
    except FileNotFoundError:
        all_tests = {}

    questions = all_tests.get(lang, [])
    if not questions:
        flash('Test questions not found.', 'error')
        return redirect(url_for('dashboard'))

    # ✅ Load from individual JSON
    lang_data = load_lang_data(lang) or {}

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT completed_topics,total_topics FROM course_progress WHERE user_id=%s AND language=%s",(user_id,lang))
            progress = cur.fetchone()
        if not progress or progress['completed_topics'] < progress['total_topics']:
            flash('Complete all topics first!', 'warning')
            return redirect(url_for('learn_language', lang=lang))
    finally:
        conn.close()

    return render_template('final_test.html', language=lang_data, questions=questions, lang_key=lang, lang=lang)


# ─────────────────────────────────────────
# CERTIFICATE
# ─────────────────────────────────────────
@app.route('/certificate/<language>')
@login_required
def generate_certificate(language):
    user_id = session['user_id']
    conn    = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT score,total_marks,passed,certificate_generated,certificate_id
                FROM final_tests WHERE user_id=%s AND language=%s AND completed=TRUE
                ORDER BY completed_at DESC LIMIT 1
            """, (user_id, language))
            test = cur.fetchone()

        if not test:
            flash("No test attempt found.", "error")
            return redirect(url_for('dashboard'))
        if not test['passed']:
            flash("Need 30%+ to get certificate.", "warning")
            return redirect(url_for('dashboard'))

        if not test['certificate_generated']:
            cert_id = f"CW-{language.upper()}-{user_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            with conn.cursor() as cur:
                cur.execute("UPDATE final_tests SET certificate_generated=TRUE,certificate_id=%s WHERE user_id=%s AND language=%s",(cert_id,user_id,language))
            conn.commit()
        else:
            cert_id = test['certificate_id']

        lang_data = load_lang_data(language) or {}
        return render_template('certificate.html',
                               certificate_generated=True, certificate_id=cert_id,
                               language={'name': lang_data.get('name',language.title()), 'icon': lang_data.get('icon','📘')},
                               user={'username': session.get('username')})
    except Exception as e:
        flash("Error generating certificate.", "error")
        return redirect(url_for('dashboard'))
    finally:
        conn.close()


@app.route('/api/save-full-name', methods=['POST'])
@login_required
def save_full_name():
    data      = request.get_json()
    full_name = data.get('full_name', '').upper()
    user_id   = session['user_id']
    conn      = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET full_name=%s WHERE id=%s", (full_name, user_id))
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    finally:
        conn.close()


