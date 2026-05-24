import os
import sqlite3
import smtplib
import threading
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from functools import wraps
from flask import Flask, request, redirect, url_for, session
import re
import secrets
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename


app = Flask(__name__)
# ፋይሎች የሚቀመጡበትን ቦታ ማዘጋጀት
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'mov', 'avi'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ፎልደሩ ከሌለ እንዲፈጠር ማድረግ
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

app.secret_key = os.environ.get('SESSION_SECRET', 'fallback-dev-secret')
DB_PATH = os.path.join(os.path.dirname(__file__), 'messages.db')

SMTP_SENDER   = os.environ.get('SMTP_SENDER_EMAIL', '')
SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
NOTIFY_TO     = 'ily35t@gamil.com'


def send_notification(name, email, message, sent_at):
    if not SMTP_SENDER or not SMTP_PASSWORD:
        return
    try:
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f4f6f9;font-family:'Segoe UI',sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6f9;padding:40px 0;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.08);">

        <!-- Header -->
        <tr>
          <td style="background:linear-gradient(135deg,#1a1a2e,#0f3460);padding:32px 40px;text-align:center;">
            <div style="font-size:2rem;margin-bottom:8px;">&#9729;</div>
            <h1 style="margin:0;color:#ffffff;font-size:1.4rem;font-weight:700;">Cloud ዌብሳይት</h1>
            <p style="margin:6px 0 0;color:#63b3ed;font-size:0.85rem;">New Contact Form Message</p>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:36px 40px;">
            <p style="margin:0 0 24px;color:#4a5568;font-size:0.95rem;line-height:1.6;">
              You have received a new message through the contact form on your website.
            </p>

            <!-- Sender info -->
            <table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:24px;">
              <tr>
                <td style="padding:6px 0;color:#718096;font-size:0.82rem;width:80px;">Name</td>
                <td style="padding:6px 0;color:#1a202c;font-weight:600;font-size:0.95rem;">{name}</td>
              </tr>
              <tr>
                <td style="padding:6px 0;color:#718096;font-size:0.82rem;">Email</td>
                <td style="padding:6px 0;"><a href="mailto:{email}" style="color:#3182ce;text-decoration:none;font-size:0.95rem;">{email}</a></td>
              </tr>
              <tr>
                <td style="padding:6px 0;color:#718096;font-size:0.82rem;">Sent</td>
                <td style="padding:6px 0;color:#4a5568;font-size:0.9rem;">{sent_at}</td>
              </tr>
            </table>

            <!-- Message box -->
            <div style="background:#f7fafc;border-left:4px solid #3182ce;border-radius:0 8px 8px 0;padding:20px 24px;margin-bottom:28px;">
              <p style="margin:0 0 8px;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.06em;color:#718096;font-weight:600;">Message</p>
              <p style="margin:0;color:#2d3748;font-size:0.95rem;line-height:1.7;white-space:pre-wrap;">{message}</p>
            </div>

            <!-- CTA -->
            <div style="text-align:center;">
              <a href="http://localhost:8000/admin" style="display:inline-block;background:#3182ce;color:#ffffff;text-decoration:none;padding:12px 28px;border-radius:8px;font-weight:600;font-size:0.9rem;">
                View in Admin Dashboard →
              </a>
            </div>
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#f7fafc;padding:20px 40px;text-align:center;border-top:1px solid #e2e8f0;">
            <p style="margin:0;color:#a0aec0;font-size:0.78rem;">
              Cloud ዌብሳይት &nbsp;·&nbsp; Web Developer: Addis Alem Desta<br>
              This is an automated notification. Do not reply to this email.
            </p>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'📬 New message from {name} — Cloud ዌብሳይት'
        msg['From']    = f'Cloud ዌብሳይት <{SMTP_SENDER}>'
        msg['To']      = NOTIFY_TO
        msg.attach(MIMEText(
            f"New message from {name} ({email})\nSent: {sent_at}\n\n{message}",
            'plain', 'utf-8'
        ))
        msg.attach(MIMEText(html_body, 'html', 'utf-8'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SMTP_SENDER, SMTP_PASSWORD)  # noqa: kept for send_notification
            server.sendmail(SMTP_SENDER, NOTIFY_TO, msg.as_string())
    except Exception:
        pass


def send_reset_email(to_email, reset_url, display_name):
    if not SMTP_SENDER or not SMTP_PASSWORD:
        return
    try:
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f4f6f9;font-family:'Segoe UI',sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6f9;padding:40px 0;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.08);">
        <tr>
          <td style="background:linear-gradient(135deg,#1a1a2e,#0f3460);padding:32px 40px;text-align:center;">
            <div style="font-size:2rem;margin-bottom:8px;">&#9729;</div>
            <h1 style="margin:0;color:#ffffff;font-size:1.4rem;font-weight:700;">Cloud ዌብሳይት</h1>
            <p style="margin:6px 0 0;color:#63b3ed;font-size:0.85rem;">Password Reset Request</p>
          </td>
        </tr>
        <tr>
          <td style="padding:36px 40px;">
            <p style="margin:0 0 16px;color:#4a5568;font-size:0.95rem;line-height:1.6;">
              Hello <strong>{display_name}</strong>,
            </p>
            <p style="margin:0 0 28px;color:#4a5568;font-size:0.95rem;line-height:1.6;">
              We received a request to reset your password. Click the button below to choose a new one.
              This link expires in <strong>1 hour</strong>.
            </p>
            <div style="text-align:center;margin-bottom:28px;">
              <a href="{reset_url}"
                 style="display:inline-block;background:#3182ce;color:#ffffff;text-decoration:none;
                        padding:14px 32px;border-radius:8px;font-weight:700;font-size:0.95rem;">
                &#x1F512; Reset My Password
              </a>
            </div>
            <p style="margin:0;color:#718096;font-size:0.82rem;line-height:1.6;">
              If you did not request a password reset, you can safely ignore this email.
              Your password will not change.<br><br>
              Or copy this link into your browser:<br>
              <a href="{reset_url}" style="color:#3182ce;word-break:break-all;">{reset_url}</a>
            </p>
          </td>
        </tr>
        <tr>
          <td style="background:#f7fafc;padding:20px 40px;text-align:center;border-top:1px solid #e2e8f0;">
            <p style="margin:0;color:#a0aec0;font-size:0.78rem;">
              Cloud ዌብሳይት &nbsp;·&nbsp; Web Developer: Addis Alem Desta<br>
              This is an automated message. Do not reply.
            </p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
        msg = MIMEMultipart('alternative')
        msg['Subject'] = '🔑 Reset your Cloud ዌብሳይት password'
        msg['From']    = f'Cloud ዌብሳይት <{SMTP_SENDER}>'
        msg['To']      = to_email
        msg.attach(MIMEText(
            f"Hi {display_name},\n\nReset your password here (expires in 1 hour):\n{reset_url}\n\n"
            "If you did not request this, ignore this email.",
            'plain', 'utf-8'
        ))
        msg.attach(MIMEText(html_body, 'html', 'utf-8'))
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SMTP_SENDER, SMTP_PASSWORD)
            server.sendmail(SMTP_SENDER, to_email, msg.as_string())
    except Exception:
        pass


# ── Database ───────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                message TEXT NOT NULL,
                sent_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        existing = conn.execute(
            "SELECT value FROM settings WHERE key='admin_password'"
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('admin_password', 'admin123')"
            )
        conn.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                author     TEXT NOT NULL,
                content    TEXT NOT NULL,
                created_at TEXT NOT NULL,
                likes      INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS comments (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id    INTEGER NOT NULL,
                author     TEXT NOT NULL,
                content    TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE,
                email         TEXT    NOT NULL UNIQUE,
                display_name  TEXT    NOT NULL,
                password_hash TEXT    NOT NULL,
                bio           TEXT    NOT NULL DEFAULT '',
                avatar_data   TEXT,
                is_verified   INTEGER NOT NULL DEFAULT 0,
                created_at    TEXT    NOT NULL
            )
        """)
        try:
            conn.execute("ALTER TABLE posts ADD COLUMN user_id INTEGER")
        except Exception:
            pass
        conn.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                token      TEXT    NOT NULL UNIQUE,
                expires_at TEXT    NOT NULL,
                used       INTEGER NOT NULL DEFAULT 0
            )
        """)
        # Add reply columns if they don't exist yet (safe to run on old DB)
        for col, typedef in [('admin_reply', 'TEXT'), ('replied_at', 'TEXT')]:
            try:
                conn.execute(f"ALTER TABLE messages ADD COLUMN {col} {typedef}")
            except Exception:
                pass
        conn.commit()


init_db()


def get_admin_password():
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key='admin_password'"
        ).fetchone()
        return row['value'] if row else 'admin123'


def increment_visits():
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key='visit_count'"
        ).fetchone()
        count = int(row['value']) + 1 if row else 1
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('visit_count', ?)",
            (str(count),)
        )
        conn.commit()
    return count


def to_ethiopic(n):
    """Convert an integer to Ethiopic numeral string (e.g. 1→፩, 12→፲፪)."""
    ones  = ['', '፩', '፪', '፫', '፬', '፭', '፮', '፯', '፰', '፱']
    tens  = ['', '፲', '፳', '፴', '፵', '፶', '፷', '፸', '፹', '፺']
    if n <= 0:
        return '፩'
    if n < 100:
        return tens[n // 10] + ones[n % 10]
    if n < 1000:
        h = ones[n // 100] + '፻'
        rest = n % 100
        return h + (tens[rest // 10] + ones[rest % 10] if rest else '')
    th = to_ethiopic(n // 1000) + '፼'
    rest = n % 1000
    return th + (to_ethiopic(rest) if rest else '')


# ── Auth ───────────────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ── Shared HTML ────────────────────────────────────────────────────────────────

STYLES = """
<style>
:root {
    --bg-start: #1a1a2e;
    --bg-mid:   #16213e;
    --bg-end:   #0f3460;
    --blue:     #63b3ed;
    --orange:   #f6ad55;
    --red:      #fc8181;
    --text:     #e2e8f0;
    --muted:    #94a3b8;
    --dim:      #4a5568;
    --glass:    rgba(255,255,255,0.05);
    --border:   rgba(255,255,255,0.1);
    --nav-h:    64px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
    min-height: 100vh;
    background: linear-gradient(135deg, var(--bg-start) 0%, var(--bg-mid) 50%, var(--bg-end) 100%);
    font-family: 'Segoe UI', sans-serif;
    color: white;
    display: flex;
    flex-direction: column;
}

/* ── Nav ── */
nav {
    height: var(--nav-h);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 2rem;
    background: rgba(15,20,40,0.85);
    border-bottom: 1px solid var(--border);
    backdrop-filter: blur(12px);
    position: sticky;
    top: 0;
    z-index: 200;
    flex-shrink: 0;
}

.nav-brand {
    font-size: 1.15rem;
    font-weight: 700;
    color: var(--blue);
    white-space: nowrap;
}

.nav-links {
    list-style: none;
    display: flex;
    gap: 0.4rem;
    align-items: center;
}

.nav-links a {
    text-decoration: none;
    color: var(--muted);
    padding: 0.4rem 0.95rem;
    border-radius: 100px;
    font-size: 0.9rem;
    transition: background 0.2s, color 0.2s;
    white-space: nowrap;
}
.nav-links a:hover            { background: rgba(99,179,237,0.12); color: #fff; }
.nav-links a.active           { background: rgba(99,179,237,0.18); color: var(--blue); font-weight: 600; }
.nav-links a.admin-link       { color: var(--orange); }
.nav-links a.admin-link:hover { background: rgba(246,173,85,0.12); color: #fff; }
.nav-links a.admin-link.active{ background: rgba(246,173,85,0.18); color: var(--orange); font-weight: 600; }

/* Hamburger */
.hamburger {
    display: none;
    flex-direction: column;
    justify-content: center;
    gap: 5px;
    width: 36px;
    height: 36px;
    cursor: pointer;
    background: none;
    border: none;
    padding: 4px;
    border-radius: 8px;
    transition: background 0.2s;
}
.hamburger:hover { background: var(--glass); }
.hamburger span {
    display: block;
    height: 2px;
    width: 100%;
    background: var(--muted);
    border-radius: 2px;
    transition: transform 0.25s, opacity 0.25s;
}
.hamburger.open span:nth-child(1) { transform: translateY(7px) rotate(45deg); }
.hamburger.open span:nth-child(2) { opacity: 0; }
.hamburger.open span:nth-child(3) { transform: translateY(-7px) rotate(-45deg); }

/* Mobile drawer */
.mobile-menu {
    display: none;
    position: fixed;
    top: var(--nav-h);
    left: 0; right: 0;
    background: rgba(15,20,40,0.97);
    border-bottom: 1px solid var(--border);
    backdrop-filter: blur(12px);
    z-index: 190;
    padding: 1rem 1.5rem 1.5rem;
    flex-direction: column;
    gap: 0.5rem;
}
.mobile-menu.open { display: flex; }
.mobile-menu a {
    text-decoration: none;
    color: var(--muted);
    padding: 0.75rem 1rem;
    border-radius: 12px;
    font-size: 1rem;
    transition: background 0.2s, color 0.2s;
    border: 1px solid transparent;
}
.mobile-menu a:hover            { background: var(--glass); color: #fff; }
.mobile-menu a.active           { background: rgba(99,179,237,0.12); color: var(--blue); border-color: rgba(99,179,237,0.2); font-weight: 600; }
.mobile-menu a.admin-link       { color: var(--orange); }
.mobile-menu a.admin-link.active{ background: rgba(246,173,85,0.1); border-color: rgba(246,173,85,0.2); color: var(--orange); }

/* ── Main ── */
main {
    flex: 1;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 2.5rem 1.25rem 3rem;
}

/* ── Cards ── */
.card {
    text-align: center;
    padding: 2.5rem 2rem;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    backdrop-filter: blur(10px);
    box-shadow: 0 25px 50px rgba(0,0,0,0.4);
    max-width: 600px;
    width: 100%;
}
.icon { font-size: 3rem; margin-bottom: 1rem; display: block; }
h1 { font-size: 1.75rem; font-weight: 700; line-height: 1.4; color: var(--text); margin-bottom: 0.85rem; }
p  { color: var(--muted); line-height: 1.7; font-size: 0.95rem; }
.badge {
    display: inline-block;
    margin-top: 1.25rem;
    padding: 0.4rem 1rem;
    background: rgba(99,179,237,0.15);
    border: 1px solid rgba(99,179,237,0.3);
    border-radius: 100px;
    font-size: 0.82rem;
    color: var(--blue);
}

/* ── Info grid ── */
.info-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.85rem; margin-top: 1.25rem; text-align: left; }
.info-item { background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 0.9rem; }
.info-item .label { font-size: 0.72rem; color: var(--blue); font-weight: 600; margin-bottom: 0.3rem; text-transform: uppercase; letter-spacing: 0.05em; }
.info-item .value { color: var(--text); font-size: 0.88rem; }

/* ── Forms ── */
.form-group { display: flex; flex-direction: column; gap: 0.75rem; margin-top: 1.25rem; text-align: left; }
.form-group input,
.form-group textarea {
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 10px;
    padding: 0.7rem 0.95rem;
    color: white;
    font-size: 0.9rem;
    outline: none;
    transition: border-color 0.2s;
    font-family: inherit;
    resize: vertical;
    width: 100%;
}
.form-group input::placeholder,
.form-group textarea::placeholder { color: var(--dim); }
.form-group input:focus,
.form-group textarea:focus { border-color: var(--blue); }

.btn {
    padding: 0.7rem 1.2rem;
    border: none;
    border-radius: 10px;
    font-size: 0.95rem;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s, opacity 0.2s;
    width: 100%;
}
.btn-blue   { background: #3182ce; color: white; }
.btn-blue:hover   { background: #2b6cb0; }
.btn-orange { background: #c05621; color: white; }
.btn-orange:hover { background: #9c4221; }

/* ── Banners ── */
.banner {
    border-radius: 10px;
    padding: 0.7rem 1rem;
    font-size: 0.88rem;
    margin-bottom: 0.85rem;
    text-align: left;
}
.banner-green  { background: rgba(104,211,145,0.1); border: 1px solid rgba(104,211,145,0.3); color: #68d391; }
.banner-red    { background: rgba(245,101,101,0.1); border: 1px solid rgba(245,101,101,0.3); color: var(--red); }

/* ── Admin page ── */
.admin-card {
    padding: 2rem;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    backdrop-filter: blur(10px);
    box-shadow: 0 25px 50px rgba(0,0,0,0.4);
    width: 100%;
    max-width: 960px;
}
.admin-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1.5rem;
    flex-wrap: wrap;
    gap: 0.75rem;
}
.admin-header h1 { font-size: 1.4rem; margin: 0; }
.admin-actions { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }

.count-badge {
    background: rgba(246,173,85,0.15);
    border: 1px solid rgba(246,173,85,0.3);
    border-radius: 100px;
    padding: 0.3rem 0.85rem;
    font-size: 0.82rem;
    color: var(--orange);
    white-space: nowrap;
}

/* Section divider */
.section-title {
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--dim);
    margin: 1.75rem 0 0.75rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
}

/* Password change */
.pw-form { display: flex; flex-direction: column; gap: 0.7rem; max-width: 400px; }
.pw-form input {
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 10px;
    padding: 0.65rem 0.95rem;
    color: white;
    font-size: 0.9rem;
    outline: none;
    transition: border-color 0.2s;
    font-family: inherit;
    width: 100%;
}
.pw-form input::placeholder { color: var(--dim); }
.pw-form input:focus { border-color: var(--orange); }
.pw-btn {
    padding: 0.65rem 1.2rem;
    background: rgba(246,173,85,0.15);
    border: 1px solid rgba(246,173,85,0.3);
    color: var(--orange);
    border-radius: 10px;
    font-size: 0.9rem;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s;
    align-self: flex-start;
    padding-left: 1.5rem;
    padding-right: 1.5rem;
}
.pw-btn:hover { background: rgba(246,173,85,0.25); }

/* Messages table */
.table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
table { width: 100%; border-collapse: collapse; min-width: 520px; }
th {
    text-align: left;
    padding: 0.65rem 0.9rem;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--blue);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
}
td {
    padding: 0.8rem 0.9rem;
    font-size: 0.88rem;
    color: var(--muted);
    border-bottom: 1px solid rgba(255,255,255,0.05);
    vertical-align: top;
}
tr:last-child td { border-bottom: none; }
tr:hover td { background: rgba(255,255,255,0.02); }
.msg-text { color: var(--muted); font-size: 0.82rem; max-width: 260px; word-break: break-word; }
.date-text { color: var(--dim); font-size: 0.78rem; white-space: nowrap; }
.delete-btn {
    background: rgba(245,101,101,0.1);
    border: 1px solid rgba(245,101,101,0.2);
    color: var(--red);
    border-radius: 6px;
    padding: 0.28rem 0.65rem;
    font-size: 0.78rem;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s;
    white-space: nowrap;
}
.delete-btn:hover { background: rgba(245,101,101,0.2); }

.empty-state { text-align: center; padding: 2.5rem 1rem; color: var(--dim); }
.empty-state .e-icon { font-size: 2.25rem; margin-bottom: 0.65rem; }

/* Logout */
.logout-btn {
    background: rgba(245,101,101,0.1);
    border: 1px solid rgba(245,101,101,0.2);
    color: var(--red);
    border-radius: 100px;
    padding: 0.3rem 0.85rem;
    font-size: 0.8rem;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s;
    white-space: nowrap;
}
.logout-btn:hover { background: rgba(245,101,101,0.2); }

/* Login page */
.login-card {
    width: 100%;
    max-width: 380px;
    padding: 2.25rem 2rem;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    backdrop-filter: blur(10px);
    box-shadow: 0 25px 50px rgba(0,0,0,0.4);
    text-align: center;
}
.login-card h1 { font-size: 1.5rem; margin-bottom: 0.4rem; }
.login-card p  { color: var(--muted); font-size: 0.88rem; margin-bottom: 1.25rem; }

/* Reply UI */
.reply-btn {
    background: rgba(104,211,145,0.1);
    border: 1px solid rgba(104,211,145,0.25);
    color: #68d391;
    border-radius: 6px;
    padding: 0.28rem 0.65rem;
    font-size: 0.78rem;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s;
    white-space: nowrap;
}
.reply-btn:hover { background: rgba(104,211,145,0.2); }
.replied-badge {
    display: inline-block;
    background: rgba(104,211,145,0.1);
    border: 1px solid rgba(104,211,145,0.25);
    color: #68d391;
    border-radius: 6px;
    padding: 0.2rem 0.55rem;
    font-size: 0.72rem;
    white-space: nowrap;
}
.reply-drawer {
    display: none;
    background: rgba(104,211,145,0.04);
    border-top: 1px solid rgba(104,211,145,0.15);
}
.reply-drawer.open { display: table-row; }
.reply-drawer td { padding: 0.75rem 0.9rem; }
.reply-drawer textarea {
    width: 100%;
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(104,211,145,0.3);
    border-radius: 8px;
    padding: 0.6rem 0.85rem;
    color: white;
    font-size: 0.85rem;
    font-family: inherit;
    resize: vertical;
    outline: none;
}
.reply-drawer textarea:focus { border-color: #68d391; }
.reply-drawer .save-reply-btn {
    margin-top: 0.5rem;
    padding: 0.45rem 1.1rem;
    background: rgba(104,211,145,0.15);
    border: 1px solid rgba(104,211,145,0.3);
    color: #68d391;
    border-radius: 8px;
    font-size: 0.82rem;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s;
}
.reply-drawer .save-reply-btn:hover { background: rgba(104,211,145,0.25); }
.existing-reply {
    margin-top: 0.5rem;
    padding: 0.6rem 0.85rem;
    background: rgba(104,211,145,0.06);
    border-left: 3px solid rgba(104,211,145,0.4);
    border-radius: 0 6px 6px 0;
    font-size: 0.82rem;
    color: #9ae6b4;
    font-style: italic;
}

/* ── Feed ── */
.feed-wrap {
    width: 100%;
    max-width: 620px;
    display: flex;
    flex-direction: column;
    gap: 1.1rem;
}

/* Create-post card */
.create-post {
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 1.25rem 1.5rem;
    backdrop-filter: blur(10px);
}
.create-post textarea {
    width: 100%;
    background: rgba(255,255,255,0.05);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 0.75rem 1rem;
    color: white;
    font-size: 0.95rem;
    font-family: inherit;
    resize: none;
    outline: none;
    transition: border-color 0.2s, height 0.15s;
    min-height: 72px;
    line-height: 1.55;
}
.create-post textarea::placeholder { color: var(--dim); }
.create-post textarea:focus { border-color: var(--blue); min-height: 110px; }
.create-post-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 0.75rem;
    gap: 0.75rem;
    flex-wrap: wrap;
}
.create-post-footer input {
    background: rgba(255,255,255,0.05);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.5rem 0.85rem;
    color: white;
    font-size: 0.85rem;
    font-family: inherit;
    outline: none;
    flex: 1;
    min-width: 140px;
    transition: border-color 0.2s;
}
.create-post-footer input::placeholder { color: var(--dim); }
.create-post-footer input:focus { border-color: var(--blue); }
.post-btn {
    padding: 0.5rem 1.3rem;
    background: var(--blue);
    color: #0f1c2e;
    border: none;
    border-radius: 8px;
    font-size: 0.88rem;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s, transform 0.1s;
    white-space: nowrap;
}
.post-btn:hover { background: #90cdf4; }
.post-btn:active { transform: scale(0.97); }

/* Post card */
.post-card {
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 1.25rem 1.5rem;
    backdrop-filter: blur(10px);
    transition: border-color 0.2s;
    animation: fadeIn 0.3s ease;
}
.post-card:hover { border-color: rgba(255,255,255,0.18); }
@keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }

.post-header {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.85rem;
}
.post-avatar {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: linear-gradient(135deg, #3182ce, #63b3ed);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 0.95rem;
    color: white;
    flex-shrink: 0;
}
.post-meta { flex: 1; min-width: 0; }
.post-author { font-weight: 600; font-size: 0.9rem; color: var(--text); }
.post-time { font-size: 0.75rem; color: var(--dim); margin-top: 1px; }

.post-body {
    color: #d1d5db;
    font-size: 0.95rem;
    line-height: 1.65;
    word-break: break-word;
    white-space: pre-wrap;
    margin-bottom: 1rem;
}

.post-footer {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    border-top: 1px solid var(--border);
    padding-top: 0.75rem;
}
.action-btn {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    background: none;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0.4rem 0.8rem;
    color: var(--dim);
    font-size: 0.82rem;
    font-family: inherit;
    cursor: pointer;
    transition: background 0.2s, color 0.2s, border-color 0.2s;
}
.action-btn:hover { background: var(--glass); color: var(--muted); border-color: var(--border); }
.like-btn.liked { color: #fc8181; border-color: rgba(252,129,129,0.3); background: rgba(252,129,129,0.08); }
.like-btn.liked:hover { background: rgba(252,129,129,0.15); }
.share-btn:hover { color: #68d391; border-color: rgba(104,211,145,0.3); }

/* Sentinel / loader */
.sentinel { height: 1px; margin-top: 0.5rem; }
.feed-loader {
    text-align: center;
    padding: 1.5rem;
    color: var(--dim);
    font-size: 0.85rem;
    display: none;
}
.feed-loader.visible { display: block; }
.spinner {
    display: inline-block;
    width: 18px; height: 18px;
    border: 2px solid var(--border);
    border-top-color: var(--blue);
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
    vertical-align: middle;
    margin-right: 0.5rem;
}
@keyframes spin { to { transform: rotate(360deg); } }
.feed-end {
    text-align: center;
    color: var(--dim);
    font-size: 0.8rem;
    padding: 1rem;
    display: none;
}
.feed-end.visible { display: block; }

/* Search bar */
.search-wrap {
    position: relative;
    width: 100%;
}
.search-wrap input {
    width: 100%;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 100px;
    padding: 0.65rem 2.6rem 0.65rem 1.2rem;
    color: white;
    font-size: 0.88rem;
    font-family: inherit;
    outline: none;
    transition: border-color 0.2s, background 0.2s;
    backdrop-filter: blur(10px);
    box-sizing: border-box;
}
.search-wrap input::placeholder { color: var(--dim); }
.search-wrap input:focus { border-color: var(--blue); }
.search-clear {
    position: absolute;
    right: 0.85rem;
    top: 50%;
    transform: translateY(-50%);
    color: var(--dim);
    font-size: 1rem;
    cursor: pointer;
    display: none;
    width: 20px;
    height: 20px;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    background: rgba(255,255,255,0.1);
    line-height: 1;
}
.search-clear:hover { color: white; background: rgba(255,255,255,0.18); }

/* Comment section */
.comment-section {
    border-top: 1px solid var(--border);
    margin-top: 0.75rem;
    padding-top: 0.75rem;
}
.comment-item {
    display: flex;
    gap: 0.65rem;
    margin-bottom: 0.75rem;
    align-items: flex-start;
}
.comment-avatar {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: linear-gradient(135deg, #2d3748, #4a5568);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 0.75rem;
    color: white;
    flex-shrink: 0;
}
.comment-body { flex: 1; min-width: 0; }
.comment-author { font-weight: 600; font-size: 0.8rem; color: var(--text); }
.comment-time   { font-size: 0.72rem; color: var(--dim); margin-left: 0.5rem; }
.comment-text   { font-size: 0.85rem; color: #d1d5db; margin-top: 0.2rem; line-height: 1.55; word-break: break-word; white-space: pre-wrap; }
.comment-form {
    margin-top: 0.65rem;
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
}
.comment-form input,
.comment-form textarea {
    background: rgba(255,255,255,0.05);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.5rem 0.75rem;
    color: white;
    font-size: 0.82rem;
    font-family: inherit;
    outline: none;
    resize: none;
    transition: border-color 0.2s;
}
.comment-form input::placeholder,
.comment-form textarea::placeholder { color: var(--dim); }
.comment-form input:focus,
.comment-form textarea:focus { border-color: var(--blue); }

/* ── User Auth & Profile ── */
.verified-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: #3182ce;
    color: white;
    font-size: 9px;
    font-weight: 900;
    margin-left: 3px;
    vertical-align: middle;
    flex-shrink: 0;
}
.post-avatar-wrap { flex-shrink: 0; }
.post-avatar-img {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    object-fit: cover;
    border: 1px solid var(--border);
}
.post-author-link { color: var(--text); text-decoration: none; font-weight: 600; font-size: 0.9rem; }
.post-author-link:hover { color: var(--blue); }
.post-author-text { font-weight: 600; font-size: 0.9rem; color: var(--text); }

/* Nav user section */
.nav-user-section {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    margin-left: auto;
    margin-right: 0.75rem;
    flex-shrink: 0;
}
.nav-user-link {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    color: var(--text);
    text-decoration: none;
    font-size: 0.82rem;
    font-weight: 500;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 100px;
    padding: 0.28rem 0.7rem 0.28rem 0.35rem;
    transition: border-color 0.2s;
    max-width: 160px;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
}
.nav-user-link:hover { border-color: rgba(255,255,255,0.3); }
.nav-avatar-img { width: 22px; height: 22px; border-radius: 50%; object-fit: cover; flex-shrink: 0; }
.nav-avatar-letter {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: linear-gradient(135deg, #3182ce, #63b3ed);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.68rem;
    font-weight: 700;
    color: white;
    flex-shrink: 0;
}
.nav-login-link {
    color: var(--blue);
    text-decoration: none;
    font-size: 0.8rem;
    background: rgba(49,130,206,0.1);
    border: 1px solid rgba(49,130,206,0.3);
    border-radius: 100px;
    padding: 0.28rem 0.7rem;
    transition: background 0.2s;
    white-space: nowrap;
}
.nav-login-link:hover { background: rgba(49,130,206,0.2); }
.nav-logout-link {
    color: var(--dim);
    text-decoration: none;
    font-size: 0.75rem;
    padding: 0.28rem 0.6rem;
    border: 1px solid var(--border);
    border-radius: 100px;
    transition: color 0.2s, border-color 0.2s;
    white-space: nowrap;
}
.nav-logout-link:hover { color: #fc8181; border-color: rgba(252,129,129,0.3); }

/* Auth forms */
.auth-wrap { width: 100%; max-width: 420px; margin: 0 auto; }
.auth-card {
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 2rem;
    backdrop-filter: blur(10px);
}
.auth-title { font-size: 1.35rem; font-weight: 700; color: var(--text); margin-bottom: 0.25rem; }
.auth-sub   { font-size: 0.85rem; color: var(--dim); margin-bottom: 1.5rem; }
.auth-field { margin-bottom: 1rem; }
.auth-label { display: block; font-size: 0.8rem; color: var(--muted); margin-bottom: 0.4rem; font-weight: 500; }
.auth-input {
    width: 100%;
    background: rgba(255,255,255,0.05);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.7rem 0.9rem;
    color: white;
    font-size: 0.88rem;
    font-family: inherit;
    outline: none;
    transition: border-color 0.2s;
    box-sizing: border-box;
}
.auth-input::placeholder { color: var(--dim); }
.auth-input:focus { border-color: var(--blue); }
.auth-btn {
    width: 100%;
    padding: 0.75rem;
    background: var(--blue);
    color: #0f1c2e;
    border: none;
    border-radius: 10px;
    font-size: 0.95rem;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.2s, transform 0.1s;
    margin-top: 0.25rem;
}
.auth-btn:hover { background: #90cdf4; }
.auth-btn:active { transform: scale(0.99); }
.auth-switch { text-align: center; margin-top: 1.25rem; font-size: 0.85rem; color: var(--dim); }
.auth-switch a { color: var(--blue); text-decoration: none; }
.auth-switch a:hover { text-decoration: underline; }
.auth-error {
    background: rgba(252,129,129,0.1);
    border: 1px solid rgba(252,129,129,0.3);
    border-radius: 8px;
    padding: 0.6rem 0.8rem;
    color: #fc8181;
    font-size: 0.85rem;
    margin-bottom: 1rem;
}

/* Profile page */
.profile-wrap { width: 100%; max-width: 640px; }
.profile-header-card {
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 1.75rem 2rem;
    backdrop-filter: blur(10px);
    display: flex;
    gap: 1.5rem;
    align-items: flex-start;
    margin-bottom: 1.25rem;
    flex-wrap: wrap;
}
.profile-avatar-lg {
    width: 80px;
    height: 80px;
    border-radius: 50%;
    background: linear-gradient(135deg, #3182ce, #63b3ed);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 2rem;
    font-weight: 700;
    color: white;
    flex-shrink: 0;
    overflow: hidden;
    border: 2px solid var(--border);
}
.profile-avatar-lg img { width: 100%; height: 100%; object-fit: cover; }
.profile-info { flex: 1; min-width: 180px; }
.profile-display-name { font-size: 1.25rem; font-weight: 700; color: var(--text); display: flex; align-items: center; gap: 0.3rem; flex-wrap: wrap; }
.profile-username { color: var(--dim); font-size: 0.88rem; margin-top: 0.2rem; }
.profile-bio { color: #d1d5db; font-size: 0.9rem; margin-top: 0.75rem; line-height: 1.6; }
.profile-joined { color: var(--dim); font-size: 0.78rem; margin-top: 0.5rem; }
.profile-edit-btn {
    display: inline-block;
    margin-top: 1rem;
    padding: 0.4rem 1rem;
    background: rgba(255,255,255,0.07);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--muted);
    font-size: 0.82rem;
    text-decoration: none;
    transition: background 0.2s;
}
.profile-edit-btn:hover { background: rgba(255,255,255,0.12); }
.profile-posts-title { font-size: 0.78rem; color: var(--dim); margin-bottom: 0.75rem; text-transform: uppercase; letter-spacing: 0.06em; }

/* Settings */
.settings-card {
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 1.5rem 1.75rem;
    backdrop-filter: blur(10px);
    width: 100%;
    max-width: 520px;
    margin-bottom: 1.25rem;
    box-sizing: border-box;
}
.settings-section-title {
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--dim);
    margin-bottom: 1rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
}

/* Admin users table */
.user-row { display: flex; align-items: center; gap: 0.75rem; padding: 0.65rem 0; border-bottom: 1px solid var(--border); }
.user-row:last-child { border-bottom: none; }
.user-row-avatar {
    width: 32px; height: 32px; border-radius: 50%;
    background: linear-gradient(135deg, #2d3748, #4a5568);
    display: flex; align-items: center; justify-content: center;
    font-size: 0.75rem; font-weight: 700; color: white; flex-shrink: 0; overflow: hidden;
}
.user-row-avatar img { width: 100%; height: 100%; object-fit: cover; }
.user-row-info { flex: 1; min-width: 0; }
.user-row-name { font-weight: 600; font-size: 0.88rem; color: var(--text); }
.user-row-meta { font-size: 0.75rem; color: var(--dim); }
.verify-btn {
    padding: 0.3rem 0.7rem; border-radius: 6px; font-size: 0.78rem;
    font-family: inherit; cursor: pointer; border: 1px solid; transition: background 0.2s;
}
.verify-btn.unverified { background: rgba(49,130,206,0.1); border-color: rgba(49,130,206,0.3); color: var(--blue); }
.verify-btn.unverified:hover { background: rgba(49,130,206,0.2); }
.verify-btn.verified-user { background: rgba(104,211,145,0.1); border-color: rgba(104,211,145,0.3); color: #68d391; }
.verify-btn.verified-user:hover { background: rgba(104,211,145,0.15); }

/* Toast */
.toast {
    position: fixed;
    bottom: 1.5rem;
    left: 50%;
    transform: translateX(-50%) translateY(20px);
    background: #2d3748;
    border: 1px solid var(--border);
    color: var(--text);
    padding: 0.6rem 1.2rem;
    border-radius: 100px;
    font-size: 0.85rem;
    opacity: 0;
    transition: opacity 0.25s, transform 0.25s;
    z-index: 999;
    pointer-events: none;
    white-space: nowrap;
}
.toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }

/* Public replies page */
.replies-card {
    width: 100%;
    max-width: 700px;
    padding: 2.5rem 2rem;
    background: var(--glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    backdrop-filter: blur(10px);
    box-shadow: 0 25px 50px rgba(0,0,0,0.4);
}
.replies-card h1 { font-size: 1.75rem; margin-bottom: 0.5rem; }
.reply-thread {
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
    margin-top: 1.5rem;
}
.thread-item {
    background: rgba(255,255,255,0.03);
    border: 1px solid var(--border);
    border-radius: 14px;
    overflow: hidden;
}
.thread-question {
    padding: 1rem 1.25rem;
    border-bottom: 1px solid var(--border);
}
.thread-question .q-meta {
    font-size: 0.75rem;
    color: var(--dim);
    margin-bottom: 0.4rem;
}
.thread-question .q-meta strong { color: var(--muted); }
.thread-question .q-text { color: var(--text); font-size: 0.92rem; }
.thread-answer {
    padding: 1rem 1.25rem;
    background: rgba(104,211,145,0.04);
    display: flex;
    gap: 0.85rem;
    align-items: flex-start;
}
.thread-answer .a-icon {
    font-size: 1.1rem;
    flex-shrink: 0;
    margin-top: 0.1rem;
}
.thread-answer .a-body {}
.thread-answer .a-label {
    font-size: 0.72rem;
    color: #68d391;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 0.3rem;
}
.thread-answer .a-text { color: #c6f6d5; font-size: 0.9rem; line-height: 1.6; }
.thread-answer .a-date { font-size: 0.75rem; color: var(--dim); margin-top: 0.3rem; }
.no-replies { text-align: center; padding: 2.5rem 1rem; color: var(--dim); }
.no-replies .e-icon { font-size: 2.25rem; margin-bottom: 0.65rem; }

/* Visitor counter */
.visit-counter {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.35rem;
    margin: 1.5rem auto 0;
    padding: 1rem 1.5rem;
    background: rgba(99,179,237,0.06);
    border: 1px solid rgba(99,179,237,0.18);
    border-radius: 14px;
    max-width: 320px;
}
.visit-eth {
    font-size: 2rem;
    line-height: 1;
    color: var(--blue);
    letter-spacing: 0.05em;
}
.visit-label {
    font-size: 0.88rem;
    color: var(--muted);
}
.visit-label strong {
    color: var(--text);
    font-weight: 700;
}

/* Footer */
footer { text-align: center; padding: 1rem; color: var(--dim); font-size: 0.78rem; border-top: 1px solid rgba(255,255,255,0.06); flex-shrink: 0; }

/* ── Responsive ── */
@media (max-width: 640px) {
    nav { padding: 0 1.25rem; }
    .nav-links { display: none; }
    .hamburger { display: flex; }

    main { padding: 1.5rem 1rem 2.5rem; align-items: flex-start; }

    .card { padding: 1.75rem 1.25rem; border-radius: 16px; }
    h1 { font-size: 1.4rem; }
    .icon { font-size: 2.5rem; }

    .info-grid { grid-template-columns: 1fr; }

    .admin-card { padding: 1.25rem; border-radius: 16px; }
    .admin-header h1 { font-size: 1.15rem; }

    .login-card { padding: 1.75rem 1.25rem; }
}
</style>
"""

HAMBURGER_JS = """
<script>
const btn = document.getElementById('ham-btn');
const menu = document.getElementById('mobile-menu');
if (btn && menu) {
    btn.addEventListener('click', () => {
        btn.classList.toggle('open');
        menu.classList.toggle('open');
    });
    menu.querySelectorAll('a').forEach(a => a.addEventListener('click', () => {
        btn.classList.remove('open');
        menu.classList.remove('open');
    }));
}
function toggleReply(id) {
    const drawer = document.getElementById('drawer-' + id);
    if (drawer) {
        drawer.classList.toggle('open');
        if (drawer.classList.contains('open')) {
            drawer.querySelector('textarea').focus();
        }
    }
}
</script>
"""


def nav_html(active):
    uid       = session.get('user_id')
    uname     = session.get('username', '')
    udname    = session.get('user_display_name', '')
    uavatar   = session.get('user_avatar', '')
    uverified = session.get('user_verified', False)

    items = [
        ('/', 'ዋና ገጽ', 'home', ''),
        ('/about', 'ስለ እኛ', 'about', ''),
        ('/contact', 'አግኙን', 'contact', ''),
        ('/feed', 'ፌዱ', 'feed', ''),
        ('/replies', 'ምላሾች', 'replies', ''),
        ('/admin', '⚙ አስተዳዳሪ', 'admin', 'admin-link'),
    ]

    def link_class(key, extra):
        cls = extra + (' active' if key == active else '')
        return cls.strip()

    desktop_links = ''.join(
        f'<li><a href="{href}" class="{link_class(key, extra)}">{label}</a></li>'
        for href, label, key, extra in items
    )
    mobile_links = ''.join(
        f'<a href="{href}" class="{link_class(key, extra)}">{label}</a>'
        for href, label, key, extra in items
    )

    vbadge = ' <span class="verified-badge">&#x2713;</span>' if uverified else ''
    if uid:
        av = (f'<img src="{uavatar}" class="nav-avatar-img" />' if uavatar
              else f'<span class="nav-avatar-letter">{udname[0].upper() if udname else "U"}</span>')
        user_section = (
            f'<a href="/profile/{uname}" class="nav-user-link">{av} {udname}{vbadge}</a>'
            f'<a href="/logout-user" class="nav-logout-link">ውጣ</a>'
        )
        mobile_user = (
            f'<a href="/profile/{uname}">&#x1F464; {udname}{vbadge}</a>'
            f'<a href="/logout-user" style="color:#fc8181;">ውጣ — Logout</a>'
        )
    else:
        user_section = (
            f'<a href="/signup" class="nav-login-link">ይምዝገቡ</a>'
            f'<a href="/login-user" class="nav-login-link">ይግቡ</a>'
        )
        mobile_user = (
            f'<a href="/signup">ይምዝገቡ — Sign Up</a>'
            f'<a href="/login-user">ይግቡ — Log In</a>'
        )

    return f"""
<nav>
    <div class="nav-brand">&#9729; Cloud ዌብሳይት</div>
    <ul class="nav-links">{desktop_links}</ul>
    <div class="nav-user-section">{user_section}</div>
    <button class="hamburger" id="ham-btn" aria-label="Menu">
        <span></span><span></span><span></span>
    </button>
</nav>
<div class="mobile-menu" id="mobile-menu">{mobile_links}{mobile_user}</div>"""


def page(active, title, body):
    return f"""<!DOCTYPE html>
<html lang="am">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} — Cloud ዌብሳይት</title>
    {STYLES}
</head>
<body>
{nav_html(active)}
<main>{body}</main>
<footer>© 2026 Cloud ዌብሳይት — Flask + Python + SQLite &nbsp;|&nbsp; Web Developer: Addis Alem Desta</footer>
{HAMBURGER_JS}
</body>
</html>"""


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route('/')
def home():
    count = increment_visits()
    eth   = to_ethiopic(count)
    body = f"""
    <div class="card">
        <span class="icon">&#9729;</span>
        <h1>ይህ በ Cloud የተሰራ ዌብሳይት ነው!</h1>
        <p>እንኳን ደህና መጡ። ይህ ዌብሳይት በ Python እና Flask ተሰርቷል።<br>
        ሦስት ገጾች አሉ — ዋና ገጽ፣ ስለ እኛ እና አግኙን።</p>
        <div class="visit-counter">
            <span class="visit-eth">{eth}</span>
            <span class="visit-label">ይህ ገጽ ለ <strong>{count:,}</strong> ጊዜ ተጎብኝቷል</span>
        </div>
        <span class="badge">Flask + Python 3.11 + SQLite</span>
        <div style="margin-top:1.25rem;padding-top:1.25rem;border-top:1px solid var(--border);font-size:0.82rem;color:var(--dim);">
            Built with &#x1F1EA;&#x1F1F9; by <strong style="color:var(--muted);">Addis Alem Desta</strong>
        </div>
    </div>"""
    return page('home', 'ዋና ገጽ', body)


@app.route('/about')
def about():
    body = """
    <div class="card">
        <span class="icon">&#x1F1EA;&#x1F1F9;</span>
        <h1>ስለ እኛ — About Us</h1>
        <p>ይህ ዌብሳይት ለማሳያ ዓላማ የተሰራ ቀላል የ Flask ፕሮጀክት ነው።<br>
        ሁሉም ገጾች አማርኛ ርዕስ ያላቸው ሲሆን፣ ዘመናዊ ዲዛይን ይጠቀሙ።</p>
        <div class="info-grid">
            <div class="info-item"><div class="label">ቋንቋ / Language</div><div class="value">Python 3.11</div></div>
            <div class="info-item"><div class="label">ፍሬምወርክ / Framework</div><div class="value">Flask</div></div>
            <div class="info-item"><div class="label">ዳታቤዝ / Database</div><div class="value">SQLite</div></div>
            <div class="info-item"><div class="label">አዘጋጅ / Host</div><div class="value">Cloud (Replit)</div></div>
        </div>
    </div>"""
    return page('about', 'ስለ እኛ', body)


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    sent = False
    if request.method == 'POST':
        name    = request.form.get('name', '').strip()
        email   = request.form.get('email', '').strip()
        message = request.form.get('message', '').strip()
        if name and email and message:
            sent_at = datetime.now().strftime('%Y-%m-%d %H:%M')
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO messages (name, email, message, sent_at) VALUES (?, ?, ?, ?)",
                    (name, email, message, sent_at)
                )
                conn.commit()
            threading.Thread(
                target=send_notification,
                args=(name, email, message, sent_at),
                daemon=True
            ).start()
            sent = True

    banner = '<div class="banner banner-green">&#x2713; መልዕክትዎ ተልኳል! / Message sent successfully!</div>' if sent else ''
    body = f"""
    <div class="card">
        <span class="icon">&#x2709;&#xFE0F;</span>
        <h1>አግኙን — Contact Us</h1>
        <p>ጥያቄ ወይም አስተያየት ካለዎት፣ ከዚህ በታች ይጻፉ።</p>
        {banner}
        <form class="form-group" method="POST" action="/contact">
            <input type="text"  name="name"    placeholder="ስምዎ / Your Name"     required />
            <input type="email" name="email"   placeholder="ኢሜይልዎ / Your Email"  required />
            <textarea name="message" rows="4"  placeholder="መልዕክትዎ / Your Message" required></textarea>
            <button type="submit" class="btn btn-blue">ላክ — Send</button>
        </form>
    </div>"""
    return page('contact', 'አግኙን', body)


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = ''
    if request.method == 'POST':
        if request.form.get('password') == get_admin_password():
            session['logged_in'] = True
            return redirect(url_for('admin'))
        error = '<div class="banner banner-red">&#x2717; የተሳሳተ የሚስጥር ቃል — Wrong password.</div>'

    body = f"""
    <div class="login-card">
        <span style="font-size:2.25rem;display:block;margin-bottom:0.75rem">&#x1F512;</span>
        <h1>የአስተዳዳሪ መግቢያ</h1>
        <p>Admin Login — Enter your password to continue.</p>
        {error}
        <form class="form-group" method="POST" action="/login">
            <input type="password" name="password" placeholder="የሚስጥር ቃል / Password" autofocus required />
            <button type="submit" class="btn btn-orange">ግባ — Login</button>
        </form>
    </div>"""
    return page('admin', 'መግቢያ', body)


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('login'))


def _admin_get_users():
    with get_db() as conn:
        return conn.execute("SELECT * FROM users ORDER BY id ASC").fetchall()


@app.route('/admin')
@login_required
def admin():
    pw_success = request.args.get('pw') == 'changed'
    pw_error   = request.args.get('pw') == 'error'

    with get_db() as conn:
        rows = conn.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()
        vc_row = conn.execute(
            "SELECT value FROM settings WHERE key='visit_count'"
        ).fetchone()
    visit_count = int(vc_row['value']) if vc_row else 0

    # Build users HTML before the body f-string
    user_rows = _admin_get_users()
    if user_rows:
        def _urow(u):
            av = (f'<img src="{u["avatar_data"]}" />' if u["avatar_data"]
                  else (u["display_name"][0].upper() if u["display_name"] else "?"))
            badge = ' <span class="verified-badge">&#x2713;</span>' if u["is_verified"] else ''
            btn_cls = 'verified-user' if u["is_verified"] else 'unverified'
            btn_lbl = '&#x2713; Verified' if u["is_verified"] else 'Verify'
            return (f'<div class="user-row">'
                    f'<div class="user-row-avatar">{av}</div>'
                    f'<div class="user-row-info">'
                    f'<div class="user-row-name">{u["display_name"]}{badge}</div>'
                    f'<div class="user-row-meta">@{u["username"]} &middot; {u["email"]} &middot; Joined {u["created_at"]}</div>'
                    f'</div>'
                    f'<form method="POST" action="/admin/verify/{u["id"]}" style="margin:0">'
                    f'<button type="submit" class="verify-btn {btn_cls}">{btn_lbl}</button>'
                    f'</form></div>')
        users_html = ''.join(_urow(u) for u in user_rows)
    else:
        users_html = '<div style="color:var(--dim);padding:1rem 0;font-size:0.88rem;">No registered users yet.</div>'

    count = len(rows)

    if count == 0:
        table_html = """
        <div class="empty-state">
            <div class="e-icon">&#x1F4EC;</div>
            <p>ምንም መልዕክት የለም — No messages yet.</p>
        </div>"""
    else:
        rows_html = ''
        for r in rows:
            has_reply   = bool(r['admin_reply'])
            reply_badge = '<span class="replied-badge">&#x2713; ምላሽ ተሰጥቷል</span>' if has_reply else ''
            existing    = f'<div class="existing-reply">&#x1F4AC; {r["admin_reply"]}</div>' if has_reply else ''
            btn_label   = 'Edit Reply' if has_reply else 'Reply &#x21A9;'
            rows_html += f"""
            <tr id="row-{r['id']}">
                <td style="color:var(--dim)">{r['id']}</td>
                <td>
                    <strong style="color:var(--text)">{r['name']}</strong><br>
                    <span style="color:var(--dim);font-size:0.8rem">{r['email']}</span>
                </td>
                <td class="msg-text">{r['message']}{existing}</td>
                <td class="date-text">{r['sent_at']}</td>
                <td style="white-space:nowrap;vertical-align:top">
                    <div style="display:flex;flex-direction:column;gap:0.4rem;align-items:flex-start">
                        {reply_badge}
                        <button class="reply-btn" onclick="toggleReply({r['id']})">{btn_label}</button>
                        <form method="POST" action="/admin/delete/{r['id']}" style="margin:0">
                            <button class="delete-btn" type="submit">Delete</button>
                        </form>
                    </div>
                </td>
            </tr>
            <tr class="reply-drawer" id="drawer-{r['id']}">
                <td colspan="5">
                    <form method="POST" action="/admin/reply/{r['id']}">
                        <textarea name="reply" rows="3" placeholder="ምላሽዎን ይጻፉ / Type your reply…">{r['admin_reply'] or ''}</textarea>
                        <div><button class="save-reply-btn" type="submit">&#x1F4BE; Save Reply — ምላሽ አስቀምጥ</button></div>
                    </form>
                </td>
            </tr>"""
        table_html = f"""
        <div class="table-wrap">
        <table>
            <thead><tr>
                <th>#</th>
                <th>ላኪ / Sender</th>
                <th>መልዕክት / Message</th>
                <th>ቀን / Date</th>
                <th>Actions</th>
            </tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        </div>"""

    pw_banner = ''
    if pw_success:
        pw_banner = '<div class="banner banner-green" style="margin-bottom:0.75rem">&#x2713; የሚስጥር ቃሉ ተቀይሯል! / Password changed successfully.</div>'
    elif pw_error:
        pw_banner = '<div class="banner banner-red" style="margin-bottom:0.75rem">&#x2717; የሚስጥር ቃሎቹ አይዛመዱም — Passwords do not match.</div>'

    body = f"""
    <div class="admin-card">
        <div class="admin-header">
            <h1>&#9881; የአስተዳዳሪ ገጽ — Admin</h1>
            <div class="admin-actions">
                <span class="count-badge" title="Total page visits">&#128065; {visit_count:,} ጎብኚ</span>
                <span class="count-badge">{count} መልዕክት{'ች' if count != 1 else ''}</span>
                <form method="POST" action="/logout" style="margin:0">
                    <button class="logout-btn" type="submit">ውጣ — Logout</button>
                </form>
            </div>
        </div>

        <div class="section-title">&#x1F4EC; Messages</div>
        {table_html}

        <div class="section-title">&#x1F465; Users — ተጠቃሚዎች</div>
        {users_html}

        <div class="section-title">&#x1F512; Change Password — የሚስጥር ቃል ቀይር</div>
        {pw_banner}
        <form class="pw-form" method="POST" action="/admin/change-password">
            <input type="password" name="new_password"     placeholder="አዲስ የሚስጥር ቃል / New password"     required />
            <input type="password" name="confirm_password" placeholder="ያረጋግጡ / Confirm new password"    required />
            <button class="pw-btn" type="submit">ቀይር — Change Password</button>
        </form>
    </div>"""
    return page('admin', 'አስተዳዳሪ', body)


@app.route('/admin/change-password', methods=['POST'])
@login_required
def change_password():
    new_pw     = request.form.get('new_password', '').strip()
    confirm_pw = request.form.get('confirm_password', '').strip()
    if not new_pw or new_pw != confirm_pw:
        return redirect(url_for('admin', pw='error'))
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('admin_password', ?)",
            (new_pw,)
        )
        conn.commit()
    return redirect(url_for('admin', pw='changed'))


@app.route('/admin/reply/<int:msg_id>', methods=['POST'])
@login_required
def reply_message(msg_id):
    reply_text = request.form.get('reply', '').strip()
    with get_db() as conn:
        conn.execute(
            "UPDATE messages SET admin_reply=?, replied_at=? WHERE id=?",
            (reply_text or None, datetime.now().strftime('%Y-%m-%d %H:%M') if reply_text else None, msg_id)
        )
        conn.commit()
    return redirect(url_for('admin'))


@app.route('/admin/delete/<int:msg_id>', methods=['POST'])
@login_required
def delete_message(msg_id):
    with get_db() as conn:
        conn.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
        conn.commit()
    return redirect(url_for('admin'))


@app.route('/replies')
def replies():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE admin_reply IS NOT NULL ORDER BY replied_at DESC"
        ).fetchall()

    if not rows:
        threads = """
        <div class="no-replies">
            <div class="e-icon">&#x1F4ED;</div>
            <p>እስካሁን ምንም ምላሽ የለም — No replies yet.<br>
            <span style="font-size:0.82rem">Check back soon!</span></p>
        </div>"""
    else:
        threads = '<div class="reply-thread">'
        for r in rows:
            threads += f"""
            <div class="thread-item">
                <div class="thread-question">
                    <div class="q-meta">
                        <strong>{r['name']}</strong> &nbsp;·&nbsp; {r['sent_at']}
                    </div>
                    <div class="q-text">{r['message']}</div>
                </div>
                <div class="thread-answer">
                    <span class="a-icon">&#x1F4AC;</span>
                    <div class="a-body">
                        <div class="a-label">የአስተዳዳሪ ምላሽ — Admin Reply</div>
                        <div class="a-text">{r['admin_reply']}</div>
                        <div class="a-date">{r['replied_at']}</div>
                    </div>
                </div>
            </div>"""
        threads += '</div>'

    body = f"""
    <div class="replies-card">
        <span class="icon">&#x1F4AC;</span>
        <h1>ምላሾች — Replies</h1>
        <p>እዚህ ላይ ከቀረቡ ጥያቄዎች ጋር የተያዙ የአስተዳዳሪ ምላሾች ይታያሉ።<br>
        Admin responses to contact messages are shown here.</p>
        {threads}
    </div>"""
    return page('replies', 'ምላሾች', body)


POSTS_PER_PAGE = 5


def post_to_dict(r):
    d = {
        'id':               r['id'],
        'author':           r['author'],
        'content':          r['content'],
        'created_at':       r['created_at'],
        'likes':            r['likes'],
        'comment_count':    0,
        'user_id':          None,
        'user_username':    None,
        'user_display_name': None,
        'user_verified':    False,
        'user_avatar':      None,
    }
    for key in ('comment_count', 'user_id', 'user_username',
                'user_display_name', 'user_avatar'):
        try:
            d[key] = r[key]
        except (IndexError, KeyError):
            pass
    try:
        d['user_verified'] = bool(r['user_verified'])
    except (IndexError, KeyError):
        pass
    return d


def render_post_card(p, permalink=False):
    pid        = p['id']
    share_attr = p['content'].replace("'", "\\'").replace('\n', ' ')[:120]
    cc         = p.get('comment_count', 0)
    cs_style   = '' if permalink else 'display:none'

    if p.get('user_avatar'):
        avatar_html = f'<img src="{p["user_avatar"]}" class="post-avatar-img" alt="" />'
    else:
        initial     = (p['author'][0].upper()) if p['author'] else '?'
        avatar_html = f'<div class="post-avatar">{initial}</div>'

    display_name = p.get('user_display_name') or p['author']
    badge = (' <span class="verified-badge" title="Verified">&#x2713;</span>'
             if p.get('user_verified') else '')
    if p.get('user_username'):
        author_html = (
            f'<a href="/profile/{p["user_username"]}" class="post-author-link">'
            f'{display_name}</a>{badge}'
        )
    else:
        author_html = f'<span class="post-author-text">{display_name}</span>{badge}'

    permalink_a = (
        f'<a href="/feed/{pid}" style="margin-left:auto;font-size:0.78rem;'
        f'color:var(--dim);text-decoration:none;">permalink</a>'
        if not permalink else ''
    )
    return f"""
<div class="post-card" id="post-{pid}">
  <div class="post-header">
    <div class="post-avatar-wrap">{avatar_html}</div>
    <div class="post-meta">
      <div class="post-author">{author_html}</div>
      <div class="post-time">{p['created_at']}</div>
    </div>
  </div>
  <div class="post-body">{p['content']}</div>
  <div class="post-footer">
    <button class="action-btn like-btn" id="like-{pid}" onclick="likePost({pid})">
      &#x2665; <span id="likes-{pid}">{p['likes']}</span>
    </button>
    <button class="action-btn comment-btn" onclick="toggleComments({pid})">
      &#x1F4AC; <span id="ccount-{pid}">{cc}</span>
    </button>
    <button class="action-btn share-btn" onclick="sharePost({pid}, '{share_attr}')">
      &#x1F517; Share
    </button>
    {permalink_a}
  </div>
  <div class="comment-section" id="cs-{pid}" style="{cs_style}">
    <div class="comment-list" id="clist-{pid}"></div>
    <div class="comment-form">
      <input type="text" id="cname-{pid}" placeholder="ስምዎ / Your name" maxlength="60" />
      <textarea id="ctext-{pid}" placeholder="አስተያየትዎ / Your comment..." rows="2"></textarea>
      <button id="csubmit-{pid}" class="post-btn" onclick="submitComment({pid})"
              style="margin-top:0.5rem;width:100%;">Post</button>
    </div>
  </div>
</div>"""


FEED_JS = """
<div class="toast" id="toast"></div>
<script>
const ORIGIN = window.location.origin;
let page = 1, loading = false, hasMore = true, searchQuery = '';
let searchTimer = null;

// ── Sentinel elements ──
const sentinel = document.getElementById('sentinel');
const loader   = document.getElementById('feed-loader');
const endMsg   = document.getElementById('feed-end');

// ── Infinite scroll ──
const observer = new IntersectionObserver(async (entries) => {
    if (!entries[0].isIntersecting || loading || !hasMore) return;
    loading = true;
    loader.classList.add('visible');
    page++;
    try {
        const url = searchQuery
            ? `/api/posts?q=${encodeURIComponent(searchQuery)}&page=${page}`
            : `/api/posts?page=${page}`;
        const res  = await fetch(url);
        const data = await res.json();
        data.posts.forEach(p => {
            document.getElementById('feed-list').insertAdjacentHTML('beforeend', buildCard(p));
        });
        hasMore = data.has_more;
        if (!hasMore) { endMsg.classList.add('visible'); observer.disconnect(); }
    } catch(e) {}
    loader.classList.remove('visible');
    loading = false;
}, { rootMargin: '200px' });

if (sentinel) observer.observe(sentinel);

// ── Search ──
const searchInput = document.getElementById('search-input');
const searchClear = document.getElementById('search-clear');
if (searchInput) {
    searchInput.addEventListener('input', e => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => runSearch(e.target.value.trim()), 300);
    });
}
if (searchClear) searchClear.addEventListener('click', clearSearch);

async function runSearch(q) {
    searchQuery = q;
    const feedList = document.getElementById('feed-list');
    if (searchClear) searchClear.style.display = q ? 'flex' : 'none';
    hasMore = false;
    observer.disconnect();
    endMsg.classList.remove('visible');
    page = 1;

    if (q === '') {
        feedList.innerHTML = '';
        try {
            const res  = await fetch('/api/posts?page=1');
            const data = await res.json();
            if (data.posts.length === 0) {
                feedList.innerHTML = '<div style="text-align:center;color:var(--dim);padding:2rem;">ምንም ልጥፍ የለም — No posts yet.</div>';
            } else {
                data.posts.forEach(p => feedList.insertAdjacentHTML('beforeend', buildCard(p)));
            }
            hasMore = data.has_more;
            if (hasMore) observer.observe(sentinel);
            else endMsg.classList.add('visible');
        } catch(e) {}
        return;
    }

    feedList.innerHTML = '<div style="text-align:center;color:var(--dim);padding:1.5rem;"><span class="spinner"></span></div>';
    try {
        const res  = await fetch(`/api/posts?q=${encodeURIComponent(q)}&page=1`);
        const data = await res.json();
        if (data.posts.length === 0) {
            feedList.innerHTML = `<div style="text-align:center;color:var(--dim);padding:2rem;">No results for "<strong>${q}</strong>"</div>`;
        } else {
            feedList.innerHTML = '';
            data.posts.forEach(p => feedList.insertAdjacentHTML('beforeend', buildCard(p)));
            hasMore = data.has_more;
            if (hasMore) observer.observe(sentinel);
            else endMsg.classList.add('visible');
        }
    } catch(e) {
        feedList.innerHTML = '<div style="text-align:center;color:#fc8181;padding:2rem;">Search failed. Try again.</div>';
    }
}

function clearSearch() {
    if (searchInput) { searchInput.value = ''; runSearch(''); }
}

// ── Build card (mirrors server-side render_post_card) ──
function buildCard(p) {
    const displayName = p.user_display_name || p.author;
    const initial = displayName ? displayName[0].toUpperCase() : '?';
    const preview = p.content.replace(/'/g, "\\\\'").replace(/\\n/g,' ').substring(0,120);
    const cc = p.comment_count || 0;
    const avatarHtml = p.user_avatar
        ? `<img src="${p.user_avatar}" class="post-avatar-img" />`
        : `<div class="post-avatar">${initial}</div>`;
    const badge = p.user_verified ? ' <span class="verified-badge" title="Verified">&#x2713;</span>' : '';
    const authorHtml = p.user_username
        ? `<a href="/profile/${p.user_username}" class="post-author-link">${displayName}</a>${badge}`
        : `<span class="post-author-text">${displayName}</span>${badge}`;
    return `
<div class="post-card" id="post-${p.id}">
  <div class="post-header">
    <div class="post-avatar-wrap">${avatarHtml}</div>
    <div class="post-meta">
      <div class="post-author">${authorHtml}</div>
      <div class="post-time">${p.created_at}</div>
    </div>
  </div>
  <div class="post-body">${p.content}</div>
  <div class="post-footer">
    <button class="action-btn like-btn" id="like-${p.id}" onclick="likePost(${p.id})">
      &#x2665; <span id="likes-${p.id}">${p.likes}</span>
    </button>
    <button class="action-btn comment-btn" onclick="toggleComments(${p.id})">
      &#x1F4AC; <span id="ccount-${p.id}">${cc}</span>
    </button>
    <button class="action-btn share-btn" onclick="sharePost(${p.id}, '${preview}')">
      &#x1F517; Share
    </button>
    <a href="/feed/${p.id}" style="margin-left:auto;font-size:0.78rem;color:var(--dim);text-decoration:none;">permalink</a>
  </div>
  <div class="comment-section" id="cs-${p.id}" style="display:none;">
    <div class="comment-list" id="clist-${p.id}"></div>
    <div class="comment-form">
      <input type="text" id="cname-${p.id}" placeholder="ስምዎ / Your name" maxlength="60" />
      <textarea id="ctext-${p.id}" placeholder="አስተያየትዎ / Your comment..." rows="2"></textarea>
      <button id="csubmit-${p.id}" class="post-btn" onclick="submitComment(${p.id})"
              style="margin-top:0.5rem;width:100%;">Post</button>
    </div>
  </div>
</div>`;
}

// ── Like ──
async function likePost(id) {
    const btn = document.getElementById('like-' + id);
    if (btn.classList.contains('liked')) return;
    btn.classList.add('liked');
    try {
        const res  = await fetch(`/api/posts/${id}/like`, { method: 'POST' });
        const data = await res.json();
        document.getElementById('likes-' + id).textContent = data.likes;
    } catch(e) { btn.classList.remove('liked'); }
}

// ── Share ──
async function sharePost(id, text) {
    const url = ORIGIN + '/feed/' + id;
    if (navigator.share) {
        try { await navigator.share({ title: 'Cloud ዌብሳይት', text, url }); return; } catch(e) {}
    }
    try {
        await navigator.clipboard.writeText(url);
        showToast('&#x1F517; Link copied to clipboard!');
    } catch(e) {
        showToast('Copy this link: ' + url);
    }
}

// ── Comments ──
async function toggleComments(id) {
    const section = document.getElementById('cs-' + id);
    const isOpen  = section.style.display !== 'none';
    if (isOpen) {
        section.style.display = 'none';
    } else {
        section.style.display = 'block';
        if (!section.dataset.loaded) {
            await loadComments(id);
            section.dataset.loaded = '1';
        }
    }
}

async function loadComments(id) {
    const list = document.getElementById('clist-' + id);
    list.innerHTML = '<div style="color:var(--dim);font-size:0.82rem;padding:0.5rem 0;">Loading\u2026</div>';
    try {
        const res  = await fetch(`/api/posts/${id}/comments`);
        const data = await res.json();
        if (data.comments.length === 0) {
            list.innerHTML = '<div style="color:var(--dim);font-size:0.82rem;padding:0.5rem 0;" data-empty="1">ምንም አስተያየት የለም \u2014 No comments yet.</div>';
        } else {
            list.innerHTML = data.comments.map(renderComment).join('');
        }
    } catch(e) {
        list.innerHTML = '<div style="color:#fc8181;font-size:0.82rem;">Failed to load.</div>';
    }
}

function renderComment(c) {
    const initial = c.author ? c.author[0].toUpperCase() : '?';
    return `<div class="comment-item">
      <div class="comment-avatar">${initial}</div>
      <div class="comment-body">
        <span class="comment-author">${c.author}</span>
        <span class="comment-time">${c.created_at}</span>
        <div class="comment-text">${c.content}</div>
      </div>
    </div>`;
}

async function submitComment(id) {
    const author  = (document.getElementById('cname-' + id)?.value || '').trim() || 'Anonymous';
    const content = (document.getElementById('ctext-' + id)?.value || '').trim();
    if (!content) { showToast('Please write a comment first.'); return; }
    const btn = document.getElementById('csubmit-' + id);
    if (btn) { btn.disabled = true; btn.textContent = 'Posting\u2026'; }
    try {
        const res  = await fetch(`/api/posts/${id}/comments`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ author, content })
        });
        const data = await res.json();
        if (data.ok) {
            const list    = document.getElementById('clist-' + id);
            const emptyEl = list.querySelector('[data-empty]');
            if (emptyEl) emptyEl.remove();
            list.insertAdjacentHTML('beforeend', renderComment(data.comment));
            const textEl = document.getElementById('ctext-' + id);
            if (textEl) textEl.value = '';
            const countEl = document.getElementById('ccount-' + id);
            if (countEl) countEl.textContent = parseInt(countEl.textContent || '0') + 1;
            showToast('&#x2714; Comment posted!');
        }
    } catch(e) { showToast('Failed to post comment.'); }
    if (btn) { btn.disabled = false; btn.textContent = 'Post'; }
}

// ── Toast ──
function showToast(msg) {
    const t = document.getElementById('toast');
    t.innerHTML = msg;
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 2800);
}

// ── Auto-expand textareas ──
document.addEventListener('input', e => {
    if (e.target.tagName === 'TEXTAREA') {
        e.target.style.height = 'auto';
        e.target.style.height = e.target.scrollHeight + 'px';
    }
});
</script>"""


@app.route('/feed')
def feed():
    author_val   = session.get('user_display_name', '')
    author_attrs = f'value="{author_val}" readonly' if author_val else 'placeholder="ስምዎ / Your name (optional)"'
    with get_db() as conn:
        rows = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   u.username     AS user_username,
                   u.display_name AS user_display_name,
                   u.is_verified  AS user_verified,
                   u.avatar_data  AS user_avatar
            FROM posts p LEFT JOIN users u ON p.user_id = u.id
            ORDER BY p.id DESC LIMIT ?
        """, (POSTS_PER_PAGE,)).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]

    cards = ''.join(render_post_card(post_to_dict(r)) for r in rows)
    has_more_js = 'true' if total > POSTS_PER_PAGE else 'false'
    empty = '<div style="text-align:center;color:var(--dim);padding:2rem;">ምንም ልጥፍ የለም — No posts yet. Be the first!</div>'

    body = f"""
<div class="feed-wrap">
  <div class="create-post">
    <form method="POST" action="/feed/create" id="post-form">
      <textarea name="content" placeholder="ምን አስባሉ? / What's on your mind?" required></textarea>
      <div class="create-post-footer">
        <input type="text" name="author" maxlength="60" {author_attrs} />
        <button type="submit" class="post-btn">ለጥፍ — Post</button>
      </div>
    </form>
  </div>

  <div class="search-wrap">
    <input type="text" id="search-input" placeholder="ልጥፍ ፈልግ / Search posts…" />
    <div class="search-clear" id="search-clear">&#x2715;</div>
  </div>

  <div id="feed-list">{cards if cards else empty}</div>

  <div class="sentinel" id="sentinel"></div>
  <div class="feed-loader" id="feed-loader"><span class="spinner"></span> Loading…</div>
  <div class="feed-end" id="feed-end">&#x2713; ሁሉም ልጥፎች ታይተዋል — All posts loaded</div>
</div>
{FEED_JS}
<script>if (!{has_more_js}) {{ hasMore = false; }}</script>"""

    return page('feed', 'ፌዱ', body)


@app.route('/feed/create', methods=['POST'])
def feed_create():
    content = request.form.get('content', '').strip()
    uid     = session.get('user_id')
    if uid:
        with get_db() as conn:
            u = conn.execute("SELECT display_name FROM users WHERE id=?", (uid,)).fetchone()
        author = u['display_name'] if u else 'Anonymous'
    else:
        author = request.form.get('author', '').strip() or 'Anonymous'
    if content:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO posts (author, content, created_at, likes, user_id) VALUES (?,?,?,0,?)",
                (author, content, datetime.now().strftime('%Y-%m-%d %H:%M'), uid)
            )
            conn.commit()
    return redirect(url_for('feed'))


@app.route('/feed/<int:post_id>')
def feed_post(post_id):
    with get_db() as conn:
        row = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   u.username     AS user_username,
                   u.display_name AS user_display_name,
                   u.is_verified  AS user_verified,
                   u.avatar_data  AS user_avatar
            FROM posts p LEFT JOIN users u ON p.user_id = u.id
            WHERE p.id=?
        """, (post_id,)).fetchone()
    if not row:
        return redirect(url_for('feed'))
    p = post_to_dict(row)
    body = f"""
<div class="feed-wrap">
  <div style="margin-bottom:0.5rem;">
    <a href="/feed" style="color:var(--blue);text-decoration:none;font-size:0.88rem;">&#x2190; ወደ ፌዱ ተመለስ / Back to Feed</a>
  </div>
  {render_post_card(p, permalink=True)}
</div>
{FEED_JS}
<script>
  // Auto-load comments on permalink page
  (async () => {{
    const section = document.getElementById('cs-{p["id"]}');
    if (section) {{
      await loadComments({p["id"]});
      section.dataset.loaded = '1';
    }}
  }})();
</script>"""
    return page('feed', 'ልጥፍ', body)


@app.route('/api/posts')
def api_posts():
    import json
    pg     = max(1, request.args.get('page', 1, type=int))
    q      = request.args.get('q', '').strip()
    offset = (pg - 1) * POSTS_PER_PAGE
    like_q = f'%{q}%' if q else '%'
    with get_db() as conn:
        rows = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   u.username     AS user_username,
                   u.display_name AS user_display_name,
                   u.is_verified  AS user_verified,
                   u.avatar_data  AS user_avatar
            FROM posts p LEFT JOIN users u ON p.user_id = u.id
            WHERE p.content LIKE ? OR p.author LIKE ?
            ORDER BY p.id DESC LIMIT ? OFFSET ?
        """, (like_q, like_q, POSTS_PER_PAGE, offset)).fetchall()
        total = conn.execute(
            "SELECT COUNT(*) FROM posts WHERE content LIKE ? OR author LIKE ?",
            (like_q, like_q)
        ).fetchone()[0]
    posts    = [post_to_dict(r) for r in rows]
    has_more = (offset + POSTS_PER_PAGE) < total
    return app.response_class(
        json.dumps({'posts': posts, 'has_more': has_more, 'page': pg}),
        mimetype='application/json'
    )


@app.route('/api/posts/<int:post_id>/like', methods=['POST'])
def api_like(post_id):
    import json
    with get_db() as conn:
        conn.execute("UPDATE posts SET likes = likes + 1 WHERE id=?", (post_id,))
        conn.commit()
        row = conn.execute("SELECT likes FROM posts WHERE id=?", (post_id,)).fetchone()
    likes = row['likes'] if row else 0
    return app.response_class(json.dumps({'likes': likes}), mimetype='application/json')


@app.route('/api/posts/<int:post_id>/comments')
def api_get_comments(post_id):
    import json
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM comments WHERE post_id=? ORDER BY id ASC",
            (post_id,)
        ).fetchall()
    comments = [
        {'id': r['id'], 'author': r['author'],
         'content': r['content'], 'created_at': r['created_at']}
        for r in rows
    ]
    return app.response_class(
        json.dumps({'comments': comments}), mimetype='application/json'
    )


@app.route('/api/posts/<int:post_id>/comments', methods=['POST'])
def api_post_comment(post_id):
    import json
    data    = request.get_json(silent=True) or {}
    author  = str(data.get('author', '')).strip() or 'Anonymous'
    content = str(data.get('content', '')).strip()
    if not content:
        return app.response_class(
            json.dumps({'ok': False, 'error': 'empty'}), mimetype='application/json'
        ), 400
    with get_db() as conn:
        # verify post exists
        if not conn.execute("SELECT id FROM posts WHERE id=?", (post_id,)).fetchone():
            return app.response_class(
                json.dumps({'ok': False, 'error': 'not found'}), mimetype='application/json'
            ), 404
        now = datetime.now().strftime('%Y-%m-%d %H:%M')
        conn.execute(
            "INSERT INTO comments (post_id, author, content, created_at) VALUES (?,?,?,?)",
            (post_id, author, content, now)
        )
        conn.commit()
    comment = {'author': author, 'content': content, 'created_at': now}
    return app.response_class(
        json.dumps({'ok': True, 'comment': comment}), mimetype='application/json'
    )


# ── User Authentication ────────────────────────────────────────────────────────

def _set_user_session(row):
    session['user_id']           = row['id']
    session['username']          = row['username']
    session['user_display_name'] = row['display_name']
    session['user_verified']     = bool(row['is_verified'])
    session['user_avatar']       = row['avatar_data'] or ''


def user_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login_user_page', next=request.path))
        return f(*args, **kwargs)
    return decorated


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if session.get('user_id'):
        return redirect(url_for('feed'))
    error = None
    if request.method == 'POST':
        username     = request.form.get('username', '').strip().lower()
        email        = request.form.get('email', '').strip().lower()
        display_name = request.form.get('display_name', '').strip()
        password     = request.form.get('password', '')
        confirm      = request.form.get('confirm', '')
        if not all([username, email, display_name, password]):
            error = 'All fields are required.'
        elif len(username) < 3 or len(username) > 30:
            error = 'Username must be 3–30 characters.'
        elif not re.match(r'^[a-z0-9_]+$', username):
            error = 'Username: letters, numbers, and underscores only.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters.'
        elif password != confirm:
            error = 'Passwords do not match.'
        else:
            with get_db() as conn:
                existing = conn.execute(
                    "SELECT id FROM users WHERE username=? OR email=?",
                    (username, email)
                ).fetchone()
            if existing:
                error = 'Username or email already taken.'
            else:
                with get_db() as conn:
                    pw_hash = generate_password_hash(password)
                    now     = datetime.now().strftime('%Y-%m-%d %H:%M')
                    conn.execute(
                        "INSERT INTO users (username,email,display_name,password_hash,created_at)"
                        " VALUES (?,?,?,?,?)",
                        (username, email, display_name, pw_hash, now)
                    )
                    conn.commit()
                    row = conn.execute(
                        "SELECT * FROM users WHERE username=?", (username,)
                    ).fetchone()
                _set_user_session(row)
                return redirect(url_for('feed'))

    err_html = f'<div class="auth-error">{error}</div>' if error else ''
    body = f"""
<div class="auth-wrap">
  <div class="auth-card">
    <div class="auth-title">&#x1F464; ይምዝገቡ — Sign Up</div>
    <div class="auth-sub">Create your account to post and interact with the community.</div>
    {err_html}
    <form method="POST">
      <div class="auth-field">
        <label class="auth-label">Username</label>
        <input class="auth-input" type="text" name="username" placeholder="e.g. addis_alem"
               maxlength="30" autocomplete="username" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Display Name (ስምዎ)</label>
        <input class="auth-input" type="text" name="display_name" placeholder="e.g. Addis Alem"
               maxlength="80" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Email</label>
        <input class="auth-input" type="email" name="email" placeholder="your@email.com" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Password</label>
        <input class="auth-input" type="password" name="password"
               placeholder="Minimum 6 characters" autocomplete="new-password" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Confirm Password</label>
        <input class="auth-input" type="password" name="confirm"
               placeholder="Repeat password" autocomplete="new-password" required />
      </div>
      <button type="submit" class="auth-btn">&#x2713; Create Account</button>
    </form>
    <div class="auth-switch">Already have an account? <a href="/login-user">Log in</a></div>
  </div>
</div>"""
    return page('feed', 'ይምዝገቡ', body)


@app.route('/login-user', methods=['GET', 'POST'])
def login_user_page():
    if session.get('user_id'):
        return redirect(url_for('feed'))
    error = None
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip().lower()
        password   = request.form.get('password', '')
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username=? OR email=?",
                (identifier, identifier)
            ).fetchone()
        if row and check_password_hash(row['password_hash'], password):
            _set_user_session(row)
            return redirect(request.args.get('next') or url_for('feed'))
        error = 'Invalid username/email or password.'

    err_html = f'<div class="auth-error">{error}</div>' if error else ''
    body = f"""
<div class="auth-wrap">
  <div class="auth-card">
    <div class="auth-title">&#x1F511; ይግቡ — Log In</div>
    <div class="auth-sub">Welcome back! Enter your credentials to continue.</div>
    {err_html}
    <form method="POST">
      <div class="auth-field">
        <label class="auth-label">Username or Email</label>
        <input class="auth-input" type="text" name="identifier"
               placeholder="username or email" autocomplete="username" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Password</label>
        <input class="auth-input" type="password" name="password"
               placeholder="Your password" autocomplete="current-password" required />
      </div>
      <button type="submit" class="auth-btn">ይግቡ — Log In</button>
    </form>
    <div class="auth-switch" style="margin-bottom:0.5rem">
        <a href="/forgot-password" style="color:var(--dim);font-size:0.82rem;">Forgot password?</a>
    </div>
    <div class="auth-switch">Don't have an account? <a href="/signup">Sign up</a></div>
  </div>
</div>"""
    return page('feed', 'ይግቡ', body)


@app.route('/logout-user')
def logout_user():
    for key in ('user_id', 'username', 'user_display_name', 'user_avatar', 'user_verified'):
        session.pop(key, None)
    return redirect(url_for('home'))


@app.route('/profile/<username>')
def user_profile(username):
    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username=?", (username.lower(),)
        ).fetchone()
    if not user:
        return redirect(url_for('home'))

    with get_db() as conn:
        user_posts = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   u.username     AS user_username,
                   u.display_name AS user_display_name,
                   u.is_verified  AS user_verified,
                   u.avatar_data  AS user_avatar
            FROM posts p LEFT JOIN users u ON p.user_id = u.id
            WHERE p.user_id=? ORDER BY p.id DESC
        """, (user['id'],)).fetchall()

    is_own = session.get('user_id') == user['id']
    badge  = ('<span class="verified-badge" style="width:18px;height:18px;font-size:10px;">&#x2713;</span>'
              if user['is_verified'] else '')
    if user['avatar_data']:
        big_av = f'<img src="{user["avatar_data"]}" />'
    else:
        big_av = user['display_name'][0].upper() if user['display_name'] else '?'

    edit_btn  = '<a href="/settings" class="profile-edit-btn">&#x270E; Edit Profile</a>' if is_own else ''
    bio_block = f'<div class="profile-bio">{user["bio"]}</div>' if user['bio'] else ''
    post_cards = ''.join(render_post_card(post_to_dict(r)) for r in user_posts)
    if not post_cards:
        post_cards = '<div style="text-align:center;color:var(--dim);padding:2rem;">ምንም ልጥፍ የለም — No posts yet.</div>'

    body = f"""
<div class="profile-wrap">
  <div class="profile-header-card">
    <div class="profile-avatar-lg">{big_av}</div>
    <div class="profile-info">
      <div class="profile-display-name">{user['display_name']} {badge}</div>
      <div class="profile-username">@{user['username']}</div>
      {bio_block}
      <div class="profile-joined">&#x1F4C5; Joined {user['created_at']}</div>
      {edit_btn}
    </div>
  </div>
  <div class="profile-posts-title">&#x1F4DD; Posts by @{user['username']}</div>
  <div class="feed-wrap" style="max-width:100%">
    {post_cards}
  </div>
</div>
{FEED_JS}
<script>hasMore = false;</script>"""
    return page('feed', f'@{user["username"]}', body)


@app.route('/settings', methods=['GET', 'POST'])
@user_login_required
def settings():
    uid     = session['user_id']
    success = None
    error   = None

    if request.method == 'POST':
        action = request.form.get('action', '')

        if action == 'profile':
            display_name = request.form.get('display_name', '').strip()
            bio          = request.form.get('bio', '').strip()
            avatar_file  = request.files.get('avatar')
            if not display_name:
                error = 'Display name is required.'
            else:
                avatar_data = None
                if avatar_file and avatar_file.filename:
                    import base64 as _b64
                    raw  = avatar_file.read(600 * 1024)
                    mime = avatar_file.content_type or 'image/jpeg'
                    avatar_data = f'data:{mime};base64,{_b64.b64encode(raw).decode()}'
                with get_db() as conn:
                    if avatar_data:
                        conn.execute(
                            "UPDATE users SET display_name=?, bio=?, avatar_data=? WHERE id=?",
                            (display_name, bio, avatar_data, uid)
                        )
                    else:
                        conn.execute(
                            "UPDATE users SET display_name=?, bio=? WHERE id=?",
                            (display_name, bio, uid)
                        )
                    conn.commit()
                    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                _set_user_session(row)
                success = 'Profile updated successfully.'

        elif action == 'password':
            old_pw     = request.form.get('old_password', '')
            new_pw     = request.form.get('new_password', '')
            confirm_pw = request.form.get('confirm_password', '')
            with get_db() as conn:
                row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not check_password_hash(row['password_hash'], old_pw):
                error = 'Current password is incorrect.'
            elif len(new_pw) < 6:
                error = 'New password must be at least 6 characters.'
            elif new_pw != confirm_pw:
                error = 'New passwords do not match.'
            else:
                with get_db() as conn:
                    conn.execute(
                        "UPDATE users SET password_hash=? WHERE id=?",
                        (generate_password_hash(new_pw), uid)
                    )
                    conn.commit()
                success = 'Password changed successfully.'

    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    ok_html  = (f'<div class="banner banner-green" style="margin-bottom:1rem">&#x2713; {success}</div>'
                if success else '')
    err_html = (f'<div class="auth-error" style="margin-bottom:1rem">{error}</div>'
                if error else '')

    body = f"""
<div style="width:100%;max-width:520px">
  <h2 style="margin-bottom:1.5rem;font-size:1.15rem;">&#x2699; Settings — ቅንጅቶች</h2>
  {ok_html}{err_html}
  <div class="settings-card">
    <div class="settings-section-title">Profile Information</div>
    <form method="POST" enctype="multipart/form-data">
      <input type="hidden" name="action" value="profile" />
      <div class="auth-field">
        <label class="auth-label">Display Name</label>
        <input class="auth-input" type="text" name="display_name"
               value="{user['display_name']}" maxlength="80" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Bio</label>
        <textarea class="auth-input" name="bio" rows="3"
                  placeholder="Tell the community about yourself…"
                  style="resize:vertical">{user['bio'] or ''}</textarea>
      </div>
      <div class="auth-field">
        <label class="auth-label">Profile Picture (JPG/PNG, max 600 KB)</label>
        <input class="auth-input" type="file" name="avatar" accept="image/*"
               style="padding:0.5rem" />
      </div>
      <button type="submit" class="auth-btn">&#x1F4BE; Save Profile</button>
    </form>
  </div>
  <div class="settings-card">
    <div class="settings-section-title">Change Password</div>
    <form method="POST">
      <input type="hidden" name="action" value="password" />
      <div class="auth-field">
        <label class="auth-label">Current Password</label>
        <input class="auth-input" type="password" name="old_password"
               autocomplete="current-password" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">New Password</label>
        <input class="auth-input" type="password" name="new_password"
               autocomplete="new-password" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Confirm New Password</label>
        <input class="auth-input" type="password" name="confirm_password"
               autocomplete="new-password" required />
      </div>
      <button type="submit" class="auth-btn">&#x1F512; Change Password</button>
    </form>
  </div>
</div>"""
    return page('feed', 'Settings', body)


@app.route('/admin/verify/<int:user_id>', methods=['POST'])
@login_required
def admin_verify_user(user_id):
    with get_db() as conn:
        row = conn.execute("SELECT is_verified FROM users WHERE id=?", (user_id,)).fetchone()
        if row:
            new_val = 0 if row['is_verified'] else 1
            conn.execute("UPDATE users SET is_verified=? WHERE id=?", (new_val, user_id))
            conn.commit()
            if session.get('user_id') == user_id:
                session['user_verified'] = bool(new_val)
    return redirect(url_for('admin'))


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if session.get('user_id'):
        return redirect(url_for('feed'))
    sent    = False
    error   = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE email=?", (email,)
            ).fetchone()
        if user:
            token      = secrets.token_urlsafe(32)
            expires_at = datetime.now().strftime('%Y-%m-%d %H:%M')
            # store expiry as ISO string; checked on use
            from datetime import timedelta
            expires_dt = datetime.now() + timedelta(hours=1)
            expires_at = expires_dt.strftime('%Y-%m-%d %H:%M')
            with get_db() as conn:
                # invalidate any existing unused tokens for this user
                conn.execute(
                    "UPDATE password_resets SET used=1 WHERE user_id=? AND used=0",
                    (user['id'],)
                )
                conn.execute(
                    "INSERT INTO password_resets (user_id, token, expires_at) VALUES (?,?,?)",
                    (user['id'], token, expires_at)
                )
                conn.commit()
            base_url  = request.host_url.rstrip('/')
            reset_url = f"{base_url}/reset-password/{token}"
            threading.Thread(
                target=send_reset_email,
                args=(user['email'], reset_url, user['display_name']),
                daemon=True
            ).start()
        # Always show success (avoids email enumeration)
        sent = True

    if sent:
        body = """
<div class="auth-wrap">
  <div class="auth-card" style="text-align:center;">
    <div style="font-size:2.5rem;margin-bottom:1rem;">&#x2709;</div>
    <div class="auth-title">Check your inbox</div>
    <div class="auth-sub" style="margin-bottom:1.5rem;">
      If that email is registered, a reset link has been sent.<br>
      The link expires in 1 hour.
    </div>
    <a href="/login-user" class="auth-btn" style="display:inline-block;text-decoration:none;
       padding:0.7rem 2rem;border-radius:10px;">Back to Log In</a>
  </div>
</div>"""
        return page('feed', 'Check Email', body)

    err_html = f'<div class="auth-error">{error}</div>' if error else ''
    body = f"""
<div class="auth-wrap">
  <div class="auth-card">
    <div class="auth-title">&#x1F512; Forgot Password</div>
    <div class="auth-sub">Enter your account email and we'll send you a reset link.</div>
    {err_html}
    <form method="POST">
      <div class="auth-field">
        <label class="auth-label">Email Address</label>
        <input class="auth-input" type="email" name="email"
               placeholder="your@email.com" autocomplete="email" required />
      </div>
      <button type="submit" class="auth-btn">&#x2709; Send Reset Link</button>
    </form>
    <div class="auth-switch"><a href="/login-user">&#x2190; Back to Log In</a></div>
  </div>
</div>"""
    return page('feed', 'Forgot Password', body)


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if session.get('user_id'):
        return redirect(url_for('feed'))

    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM password_resets WHERE token=? AND used=0 AND expires_at >= ?",
            (token, now)
        ).fetchone()

    if not row:
        body = """
<div class="auth-wrap">
  <div class="auth-card" style="text-align:center;">
    <div style="font-size:2.5rem;margin-bottom:1rem;">&#x26A0;</div>
    <div class="auth-title">Link Expired or Invalid</div>
    <div class="auth-sub" style="margin-bottom:1.5rem;">
      This reset link is invalid or has already been used.<br>
      Please request a new one.
    </div>
    <a href="/forgot-password" class="auth-btn"
       style="display:inline-block;text-decoration:none;padding:0.7rem 2rem;border-radius:10px;">
      Request New Link
    </a>
  </div>
</div>"""
        return page('feed', 'Invalid Link', body)

    error = None
    if request.method == 'POST':
        new_pw  = request.form.get('password', '')
        confirm = request.form.get('confirm', '')
        if len(new_pw) < 6:
            error = 'Password must be at least 6 characters.'
        elif new_pw != confirm:
            error = 'Passwords do not match.'
        else:
            with get_db() as conn:
                conn.execute(
                    "UPDATE users SET password_hash=? WHERE id=?",
                    (generate_password_hash(new_pw), row['user_id'])
                )
                conn.execute(
                    "UPDATE password_resets SET used=1 WHERE token=?", (token,)
                )
                conn.commit()
            body = """
<div class="auth-wrap">
  <div class="auth-card" style="text-align:center;">
    <div style="font-size:2.5rem;margin-bottom:1rem;">&#x2713;</div>
    <div class="auth-title">Password Updated!</div>
    <div class="auth-sub" style="margin-bottom:1.5rem;">
      Your password has been changed successfully.<br>You can now log in.
    </div>
    <a href="/login-user" class="auth-btn"
       style="display:inline-block;text-decoration:none;padding:0.7rem 2rem;border-radius:10px;">
      Log In
    </a>
  </div>
</div>"""
            return page('feed', 'Password Updated', body)

    err_html = f'<div class="auth-error">{error}</div>' if error else ''
    body = f"""
<div class="auth-wrap">
  <div class="auth-card">
    <div class="auth-title">&#x1F511; Set New Password</div>
    <div class="auth-sub">Choose a strong password for your account.</div>
    {err_html}
    <form method="POST">
      <div class="auth-field">
        <label class="auth-label">New Password</label>
        <input class="auth-input" type="password" name="password"
               placeholder="Minimum 6 characters" autocomplete="new-password" required />
      </div>
      <div class="auth-field">
        <label class="auth-label">Confirm New Password</label>
        <input class="auth-input" type="password" name="confirm"
               placeholder="Repeat password" autocomplete="new-password" required />
      </div>
      <button type="submit" class="auth-btn">&#x2713; Update Password</button>
    </form>
  </div>
</div>"""
    return page('feed', 'Reset Password', body)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    app.run(host='0.0.0.0', port=port)
