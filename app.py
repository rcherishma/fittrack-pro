from datetime import date, datetime
from datetime import timedelta
from html import escape
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse
import hashlib
import os
import secrets
import struct
import sqlite3
import zlib
import csv
import io


APP_ROOT = Path(__file__).resolve().parent
DB_PATH = APP_ROOT / "fitness_tracker.db"

TIP_LIBRARY = [
    ("Strength", "Train large muscle groups first, then accessories. Keep two reps in reserve on most working sets."),
    ("Cardio", "Use easy zone-2 sessions to build endurance without draining recovery for your next workout."),
    ("Mobility", "Pair five minutes of mobility with the area you trained today so the habit stays tied to action."),
    ("Recovery", "Progress comes from training plus recovery. Protect sleep, protein, hydration, and rest days."),
    ("Consistency", "A moderate plan you can repeat beats an aggressive plan you abandon after one week."),
]

EXERCISE_LIBRARY = [
    ("Squat", "Strength", "Quads, glutes, core", "Keep ribs stacked, knees tracking over toes, and drive through the full foot."),
    ("Deadlift", "Strength", "Posterior chain", "Brace before the pull and keep the bar close through the entire lift."),
    ("Push-up", "Strength", "Chest, shoulders, triceps", "Keep a straight line from shoulders to ankles and lower with control."),
    ("Pull-up", "Strength", "Back, biceps", "Start from a dead hang, pull elbows toward ribs, and avoid swinging."),
    ("Running", "Cardio", "Heart, lungs, legs", "Use easy conversational pace for most runs and save hard efforts for planned days."),
    ("Cycling", "Cardio", "Legs, aerobic base", "Keep cadence smooth and build duration before adding intensity."),
    ("Plank", "Core", "Core, shoulders", "Squeeze glutes, breathe steadily, and stop before your lower back sags."),
    ("Hip Mobility Flow", "Mobility", "Hips, lower back", "Move slowly through each range and avoid forcing end positions."),
]


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                workout_date TEXT NOT NULL,
                activity TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Strength',
                duration INTEGER NOT NULL,
                intensity TEXT NOT NULL,
                calories INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT NOT NULL,
                target INTEGER NOT NULL,
                current INTEGER NOT NULL DEFAULT 0,
                unit TEXT NOT NULL,
                due_date TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                height_cm INTEGER NOT NULL DEFAULT 0,
                weight_kg INTEGER NOT NULL DEFAULT 0,
                fitness_level TEXT NOT NULL DEFAULT 'Beginner',
                goal_focus TEXT NOT NULL DEFAULT 'General fitness',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS password_resets (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        ensure_column(conn, "workouts", "user_id", "INTEGER")
        ensure_column(conn, "workouts", "category", "TEXT NOT NULL DEFAULT 'Strength'")
        ensure_column(conn, "workouts", "calories", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "goals", "user_id", "INTEGER")
        ensure_column(conn, "users", "height_cm", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "users", "weight_kg", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "users", "fitness_level", "TEXT NOT NULL DEFAULT 'Beginner'")
        ensure_column(conn, "users", "goal_focus", "TEXT NOT NULL DEFAULT 'General fitness'")


def ensure_column(conn, table, column, definition):
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def query_rows(sql, params=()):
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def execute(sql, params=()):
    with connect() as conn:
        conn.execute(sql, params)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return f"{salt}${digest.hex()}"


def password_matches(password, stored_hash):
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(password_hash(password, salt).split("$", 1)[1], expected)


def create_session(user_id):
    token = secrets.token_urlsafe(32)
    execute(
        "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
        (token, user_id, datetime.now().isoformat(timespec="seconds")),
    )
    return token


def create_reset_token(user_id):
    token = secrets.token_urlsafe(24)
    execute(
        "INSERT INTO password_resets (token, user_id, created_at) VALUES (?, ?, ?)",
        (token, user_id, datetime.now().isoformat(timespec="seconds")),
    )
    return token


def hero_png():
    width, height = 1200, 720
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            blend = x / width
            r = int(10 + 12 * blend)
            g = int(108 + 28 * blend)
            b = int(111 + 26 * blend)

            if 130 < x < 1040 and 470 < y < 535:
                r, g, b = 238, 246, 246
            if 180 < x < 990 and 520 < y < 560:
                r, g, b = 24, 41, 50
            if 250 < x < 310 and 250 < y < 475:
                r, g, b = 244, 162, 97
            if 890 < x < 950 and 250 < y < 475:
                r, g, b = 244, 162, 97
            if 330 < x < 870 and 295 < y < 335:
                r, g, b = 246, 250, 251
            if 360 < x < 840 and 350 < y < 390:
                r, g, b = 246, 250, 251
            if (x - 250) ** 2 + (y - 315) ** 2 < 42 ** 2:
                r, g, b = 33, 48, 57
            if (x - 950) ** 2 + (y - 315) ** 2 < 42 ** 2:
                r, g, b = 33, 48, 57
            if (x - 145) ** 2 + (y - 145) ** 2 < 70 ** 2:
                r, g, b = 255, 255, 255
            if 0 <= x - y + 220 <= 16:
                r, g, b = 255, 255, 255

            row.extend((r, g, b))
        rows.append(b"\x00" + bytes(row))

    raw = b"".join(rows)

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def clamp_int(value, default=0, minimum=0, maximum=100000):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def nav_link(href, label, active_path):
    active = ' class="active"' if href == active_path else ""
    return f'<a{active} href="{href}">{label}</a>'


def html_page(title, body, signed_in=False, active_path=""):
    nav_actions = (
        "\n".join(
            [
                nav_link("/dashboard", "Dashboard", active_path),
                nav_link("/workouts", "Log Workout", active_path),
                nav_link("/goals", "Set Goal", active_path),
                nav_link("/tips", "Exercise Tips", active_path),
                nav_link("/library", "Exercise Library", active_path),
                nav_link("/profile", "My Profile", active_path),
                '<a class="primary" href="/logout">Log Out</a>',
            ]
        )
        if signed_in
        else """
        <a class="primary" href="#auth">Start Tracking</a>
        """
    )
    brand_name = "FitLedger" if signed_in else "FitTrack Pro"
    page_class = "page" if signed_in else "landing-page"
    topbar_class = "topbar" if signed_in else "topbar landing-topbar"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} | FitLedger</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <header class="{topbar_class}">
    <nav class="nav">
      <a class="brand" href="/">
        <span class="brand-mark">F</span>
        <span>{brand_name}</span>
      </a>
      <div class="nav-actions">{nav_actions}</div>
    </nav>
  </header>
  <main class="{page_class}">{body}</main>
</body>
</html>"""


def percent(current, target):
    if target <= 0:
        return 0
    return min(100, round((current / target) * 100))


def bmi_value(user):
    height = user["height_cm"] or 0
    weight = user["weight_kg"] or 0
    if height <= 0 or weight <= 0:
        return None
    return round(weight / ((height / 100) ** 2), 1)


def bmi_label(value):
    if value is None:
        return "Add height and weight"
    if value < 18.5:
        return "Underweight"
    if value < 25:
        return "Healthy range"
    if value < 30:
        return "Overweight"
    return "Obesity range"


def weekly_chart(user_id):
    rows = query_rows(
        """
        SELECT workout_date, SUM(duration) AS minutes
        FROM workouts
        WHERE user_id = ?
        GROUP BY workout_date
        ORDER BY workout_date DESC
        LIMIT 7
        """,
        (user_id,),
    )
    ordered = list(reversed(rows))
    max_minutes = max([row["minutes"] for row in ordered] or [1])
    if not ordered:
        return '<div class="empty">Log workouts to generate your weekly training chart.</div>'
    bars = "".join(
        f"""
        <div class="chart-bar">
          <div class="chart-track"><span style="height: {max(8, round((row["minutes"] / max_minutes) * 100))}%"></span></div>
          <small>{escape(row["workout_date"][5:])}</small>
        </div>
        """
        for row in ordered
    )
    return f'<div class="mini-chart">{bars}</div>'


def category_breakdown(user_id):
    rows = query_rows(
        """
        SELECT category, COUNT(*) AS total
        FROM workouts
        WHERE user_id = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id,),
    )
    if not rows:
        return '<div class="empty">Workout categories will appear after you log training.</div>'
    total = sum(row["total"] for row in rows) or 1
    return "".join(
        f"""
        <div class="metric-row">
          <span>{escape(row["category"])}</span>
          <strong>{row["total"]}</strong>
          <div class="progress"><div class="bar" style="width: {round((row["total"] / total) * 100)}%"></div></div>
        </div>
        """
        for row in rows
    )


def workout_streak(user_id):
    rows = query_rows(
        "SELECT DISTINCT workout_date FROM workouts WHERE user_id = ? ORDER BY workout_date DESC",
        (user_id,),
    )
    workout_days = {datetime.strptime(row["workout_date"], "%Y-%m-%d").date() for row in rows}
    today = date.today()
    start = today if today in workout_days else today - timedelta(days=1)
    current = 0
    cursor = start
    while cursor in workout_days:
        current += 1
        cursor -= timedelta(days=1)

    best = 0
    run = 0
    previous = None
    for day in sorted(workout_days):
        if previous and day == previous + timedelta(days=1):
            run += 1
        else:
            run = 1
        best = max(best, run)
        previous = day
    return current, best


def estimate_calories(category, duration, intensity):
    base = {
        "Strength": 6,
        "Cardio": 9,
        "Mobility": 3,
        "HIIT": 11,
        "Sports": 8,
        "Recovery": 2,
        "Core": 5,
    }.get(category, 6)
    multiplier = {
        "Easy": 0.75,
        "Moderate": 1,
        "Hard": 1.2,
        "Max Effort": 1.4,
    }.get(intensity, 1)
    return round(duration * base * multiplier)


def option(value, selected):
    marker = " selected" if value == selected else ""
    return f'<option{marker}>{escape(value)}</option>'


def number_value(value):
    return "" if not value else str(value)


def render_landing(message=""):
    flash = f'<div class="flash auth-message">{escape(message)}</div>' if message else ""
    template = (APP_ROOT / "index.html").read_text(encoding="utf-8")
    return template.replace("{{FLASH}}", flash)


def render_reset_page(token=None, message=""):
    flash = f'<div class="flash auth-message">{escape(message)}</div>' if message else ""
    if token:
        body = f"""
        <section class="auth-hero reset-hero">
          <section class="auth-card reset-card">
            {flash}
            <div class="auth-card-header">
              <p class="eyebrow">Account Recovery</p>
              <h2>Set New Password</h2>
              <p>Enter a new password for your FitTrack Pro account.</p>
            </div>
            <form class="auth-form" method="post" action="/reset-password">
              <input type="hidden" name="token" value="{escape(token)}">
              <label>New Password
                <input type="password" name="new_password" minlength="6" required>
              </label>
              <label>Confirm Password
                <input type="password" name="confirm_password" minlength="6" required>
              </label>
              <button class="auth-submit" type="submit">Update Password</button>
              <p class="auth-helper"><a href="/">Back to Sign In</a></p>
            </form>
          </section>
        </section>
        """
    else:
        body = f"""
        <section class="auth-hero reset-hero">
          <section class="auth-card reset-card">
            {flash}
            <div class="auth-card-header">
              <p class="eyebrow">Account Recovery</p>
              <h2>Reset Password</h2>
              <p>Enter your email. Because this app runs locally, it will show a reset link on the next screen.</p>
            </div>
            <form class="auth-form" method="post" action="/forgot-password">
              <label>Email
                <input type="email" name="email" placeholder="you@example.com" maxlength="120" required>
              </label>
              <button class="auth-submit" type="submit">Create Reset Link</button>
              <p class="auth-helper"><a href="/">Back to Sign In</a></p>
            </form>
          </section>
        </section>
        """
    return html_page("Reset Password", body)


def render_dashboard(user, message=""):
    workouts = query_rows(
        "SELECT * FROM workouts WHERE user_id = ? ORDER BY workout_date DESC, id DESC LIMIT 8",
        (user["id"],),
    )
    goals = query_rows("SELECT * FROM goals WHERE user_id = ? ORDER BY due_date ASC, id DESC", (user["id"],))
    totals = query_rows(
        """
        SELECT
            COUNT(*) AS workout_count,
            COALESCE(SUM(duration), 0) AS total_minutes,
            COALESCE(SUM(calories), 0) AS total_calories,
            COUNT(DISTINCT workout_date) AS active_days
        FROM workouts
        WHERE user_id = ?
        """,
        (user["id"],),
    )[0]
    goal_total = query_rows("SELECT COUNT(*) AS goal_count FROM goals WHERE user_id = ?", (user["id"],))[0]
    bmi = bmi_value(user)
    current_streak, best_streak = workout_streak(user["id"])

    flash = f'<div class="flash">{escape(message)}</div>' if message else ""

    body = f"""
    {flash}
    <section class="hero">
      <div class="hero-copy">
        <p class="eyebrow">FitTrack Pro Dashboard</p>
        <h1>Welcome back, {escape(user["name"].split(" ")[0])}</h1>
        <p>Review weekly training, goal momentum, body metrics, and your next best action.</p>
      </div>
      <div class="panel">
        <h2>Today&apos;s Focus</h2>
        <p class="muted">Signed in as {escape(user["name"])}</p>
        <br>
        <p>Your focus: <strong>{escape(user["goal_focus"])}</strong>. Keep the session repeatable and record the data that matters.</p>
        <br>
        <div class="tips">
          <div class="tip"><h3>Professional Baseline</h3><p>Record duration, intensity, and notes every time. Better data makes better training decisions.</p></div>
        </div>
      </div>
    </section>

    <section class="stats" aria-label="Fitness summary">
      <div class="stat"><strong>{totals["workout_count"]}</strong><span>Total Workouts</span></div>
      <div class="stat"><strong>{totals["total_minutes"]}</strong><span>Minutes Trained</span></div>
      <div class="stat"><strong>{totals["total_calories"]}</strong><span>Calories Estimated</span></div>
      <div class="stat"><strong>{goal_total["goal_count"]}</strong><span>Active Goals</span></div>
      <div class="stat"><strong>{current_streak}</strong><span>Current Streak</span></div>
      <div class="stat"><strong>{best_streak}</strong><span>Best Streak</span></div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Weekly Training</h2>
        {weekly_chart(user["id"])}
      </div>

      <div class="panel">
        <h2>Body Metrics</h2>
        <div class="profile-metric"><span>BMI</span><strong>{bmi if bmi is not None else "--"}</strong><small>{bmi_label(bmi)}</small></div>
        <div class="profile-metric"><span>Level</span><strong>{escape(user["fitness_level"])}</strong><small>{escape(user["goal_focus"])}</small></div>
      </div>

      <div class="panel">
        <h2>Workout Mix</h2>
        {category_breakdown(user["id"])}
      </div>

      <div class="panel">
        <h2>Next Actions</h2>
        <p>Use focused screens to keep logging fast and clean.</p>
        <br>
        <div class="action-row">
          <a class="primary-button" href="/workouts">Log Workout</a>
          <a class="primary-button" href="/goals">Update Goals</a>
        </div>
      </div>
    </section>
    """
    return html_page("Dashboard", body, signed_in=True, active_path="/dashboard")


def render_workout_table(workouts):
    workout_rows = "".join(
        f"""
        <tr>
          <td>{escape(row["workout_date"])}</td>
          <td><strong>{escape(row["activity"])}</strong><br><span class="badge">{escape(row["category"])}</span><br><span class="muted">{escape(row["notes"])}</span></td>
          <td>{row["duration"]} min</td>
          <td>{row["calories"]} kcal</td>
          <td><span class="badge">{escape(row["intensity"])}</span></td>
          <td>
            <form method="post" action="/delete-workout" data-confirm="Delete this workout?">
              <input type="hidden" name="id" value="{row["id"]}">
              <button class="delete-button" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        <tr>
          <td colspan="6">
            <details class="edit-details">
              <summary>Edit workout</summary>
              <form class="edit-form" method="post" action="/edit-workout">
                <input type="hidden" name="id" value="{row["id"]}">
                <div class="form-grid">
                  <label>Date
                    <input type="date" name="workout_date" value="{escape(row["workout_date"])}" required>
                  </label>
                  <label>Activity
                    <input name="activity" value="{escape(row["activity"])}" maxlength="80" required>
                  </label>
                  <label>Category
                    <select name="category">
                      {option("Strength", row["category"])}
                      {option("Cardio", row["category"])}
                      {option("Mobility", row["category"])}
                      {option("HIIT", row["category"])}
                      {option("Sports", row["category"])}
                      {option("Recovery", row["category"])}
                    </select>
                  </label>
                  <label>Duration
                    <input type="number" name="duration" min="1" max="600" value="{row["duration"]}" required>
                  </label>
                  <label>Calories
                    <input type="number" name="calories" min="0" max="5000" value="{row["calories"]}">
                  </label>
                  <label>Intensity
                    <select name="intensity">
                      {option("Easy", row["intensity"])}
                      {option("Moderate", row["intensity"])}
                      {option("Hard", row["intensity"])}
                      {option("Max Effort", row["intensity"])}
                    </select>
                  </label>
                </div>
                <label>Notes
                  <textarea name="notes" maxlength="300">{escape(row["notes"])}</textarea>
                </label>
                <button class="primary-button" type="submit">Save Changes</button>
              </form>
            </details>
          </td>
        </tr>
        """
        for row in workouts
    )
    if not workouts:
        return '<div class="empty">No workouts logged yet. Add your first session to start building momentum.</div>'
    return f"""
    <table>
      <thead><tr><th>Date</th><th>Workout</th><th>Duration</th><th>Calories</th><th>Intensity</th><th></th></tr></thead>
      <tbody>{workout_rows}</tbody>
    </table>
    """


def render_goal_list(goals):
    goal_cards = "".join(
        f"""
        <div class="goal">
          <div class="goal-top">
            <div>
              <h3>{escape(goal["title"])}</h3>
              <p>{goal["current"]} / {goal["target"]} {escape(goal["unit"])} by {escape(goal["due_date"])}</p>
            </div>
            <strong>{percent(goal["current"], goal["target"])}%</strong>
          </div>
          <div class="progress"><div class="bar" style="width: {percent(goal["current"], goal["target"])}%"></div></div>
          <form class="inline-form" method="post" action="/update-goal">
            <input type="hidden" name="id" value="{goal["id"]}">
            <label>Update current
              <input type="number" name="current" min="0" max="100000" value="{goal["current"]}" required>
            </label>
            <button type="submit">Update</button>
          </form>
          <details class="edit-details">
            <summary>Edit goal details</summary>
            <form class="edit-form" method="post" action="/edit-goal">
              <input type="hidden" name="id" value="{goal["id"]}">
              <label>Goal Name
                <input name="title" value="{escape(goal["title"])}" maxlength="90" required>
              </label>
              <div class="form-grid">
                <label>Current
                  <input type="number" name="current" min="0" max="100000" value="{goal["current"]}" required>
                </label>
                <label>Target
                  <input type="number" name="target" min="1" max="100000" value="{goal["target"]}" required>
                </label>
                <label>Unit
                  <input name="unit" value="{escape(goal["unit"])}" maxlength="25" required>
                </label>
                <label>Due Date
                  <input type="date" name="due_date" value="{escape(goal["due_date"])}" required>
                </label>
              </div>
              <button class="primary-button" type="submit">Save Goal</button>
            </form>
          </details>
          <form method="post" action="/delete-goal" data-confirm="Delete this goal?">
            <input type="hidden" name="id" value="{goal["id"]}">
            <button class="delete-button" type="submit">Delete Goal</button>
          </form>
        </div>
        """
        for goal in goals
    )
    return goal_cards if goals else '<div class="empty">No active goals yet. Set a target that is measurable and time-bound.</div>'


def render_tips():
    return "".join(
        f'<div class="tip"><h3>{escape(title)}</h3><p>{escape(copy)}</p></div>'
        for title, copy in TIP_LIBRARY
    )


def render_workouts_page(user, message="", filters=None):
    filters = filters or {}
    search = filters.get("search", "").strip()
    category_filter = filters.get("category", "").strip()
    params = [user["id"]]
    clauses = ["user_id = ?"]
    if search:
        clauses.append("(activity LIKE ? OR notes LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])
    if category_filter:
        clauses.append("category = ?")
        params.append(category_filter)
    workouts = query_rows(
        f"SELECT * FROM workouts WHERE {' AND '.join(clauses)} ORDER BY workout_date DESC, id DESC",
        tuple(params),
    )
    export_href = f"/export-workouts?search={quote(search)}&category={quote(category_filter)}"
    flash = f'<div class="flash">{escape(message)}</div>' if message else ""
    body = f"""
    {flash}
    <section class="grid">
      <div class="panel">
        <h1>Log Workout</h1>
        <p>Add one training session at a time. This page is only for workouts.</p>
      </div>
      <div class="panel">
        <h2>New Workout</h2>
        <form method="post" action="/add-workout">
          <div class="form-grid">
            <label>Date
              <input type="date" name="workout_date" value="{date.today().isoformat()}" required>
            </label>
            <label>Activity
              <input name="activity" placeholder="Strength training" maxlength="80" required>
            </label>
            <label>Category
              <select name="category">
                <option>Strength</option>
                <option>Cardio</option>
                <option>Mobility</option>
                <option>HIIT</option>
                <option>Sports</option>
                <option>Recovery</option>
              </select>
            </label>
            <label>Duration
              <input type="number" name="duration" min="1" max="600" placeholder="45" required>
            </label>
            <label>Calories
              <input type="number" name="calories" min="0" max="5000" placeholder="Auto if blank">
            </label>
            <label>Intensity
              <select name="intensity">
                <option>Easy</option>
                <option selected>Moderate</option>
                <option>Hard</option>
                <option>Max Effort</option>
              </select>
            </label>
          </div>
          <label>Notes
            <textarea name="notes" maxlength="300" placeholder="Main lifts, route, pace, how you felt"></textarea>
          </label>
          <button class="primary-button" type="submit">Save Workout</button>
        </form>
      </div>
      <div class="panel full">
        <h2>Workout History</h2>
        <form class="filter-form" method="get" action="/workouts">
          <label>Search
            <input name="search" value="{escape(search)}" placeholder="Activity or notes">
          </label>
          <label>Category
            <select name="category">
              <option value="">All categories</option>
              {option("Strength", category_filter)}
              {option("Cardio", category_filter)}
              {option("Mobility", category_filter)}
              {option("HIIT", category_filter)}
              {option("Sports", category_filter)}
              {option("Recovery", category_filter)}
            </select>
          </label>
          <button type="submit">Filter</button>
          <a class="primary-button" href="{export_href}">Export CSV</a>
        </form>
        <br>
        {render_workout_table(workouts)}
      </div>
    </section>
    """
    return html_page("Workouts", body, signed_in=True, active_path="/workouts")


def render_goals_page(user, message=""):
    goals = query_rows("SELECT * FROM goals WHERE user_id = ? ORDER BY due_date ASC, id DESC", (user["id"],))
    flash = f'<div class="flash">{escape(message)}</div>' if message else ""
    body = f"""
    {flash}
    <section class="grid">
      <div class="panel">
        <h1>Set Goal</h1>
        <p>Create measurable fitness goals and track only goal progress here.</p>
      </div>
      <div class="panel">
        <h2>New Goal</h2>
        <form method="post" action="/add-goal">
          <label>Goal Name
            <input name="title" placeholder="Run 50 kilometers" maxlength="90" required>
          </label>
          <div class="form-grid">
            <label>Current
              <input type="number" name="current" min="0" max="100000" placeholder="10" required>
            </label>
            <label>Target
              <input type="number" name="target" min="1" max="100000" placeholder="50" required>
            </label>
            <label>Unit
              <input name="unit" placeholder="km, reps, kg, workouts" maxlength="25" required>
            </label>
            <label>Due Date
              <input type="date" name="due_date" required>
            </label>
          </div>
          <button class="primary-button" type="submit">Create Goal</button>
        </form>
      </div>
      <div class="panel full">
        <h2>Goal Progress</h2>
        {render_goal_list(goals)}
      </div>
    </section>
    """
    return html_page("Goals", body, signed_in=True, active_path="/goals")


def render_tips_page(user):
    body = f"""
    <section class="grid">
      <div class="panel">
        <h1>Exercise Tips</h1>
        <p>Practical guidance for training, recovery, and consistency. This page is only for tips.</p>
      </div>
      <div class="panel">
        <h2>Tips Library</h2>
        <div class="tips">{render_tips()}</div>
      </div>
    </section>
    """
    return html_page("Tips", body, signed_in=True, active_path="/tips")


def render_library_page(user):
    cards = "".join(
        f"""
        <div class="exercise-card">
          <span class="badge">{escape(category)}</span>
          <h3>{escape(name)}</h3>
          <p><strong>Focus:</strong> {escape(focus)}</p>
          <p>{escape(cue)}</p>
        </div>
        """
        for name, category, focus, cue in EXERCISE_LIBRARY
    )
    body = f"""
    <section class="grid">
      <div class="panel">
        <h1>Exercise Library</h1>
        <p>Reference common movements by category, target area, and coaching cue.</p>
      </div>
      <div class="panel">
        <h2>How to Use It</h2>
        <p>Pick one or two movements that match your current goal, then log them from the Workouts page.</p>
      </div>
    </section>
    <section class="exercise-grid">
      {cards}
    </section>
    """
    return html_page("Exercise Library", body, signed_in=True, active_path="/library")


def render_profile_page(user, message=""):
    totals = query_rows(
        """
        SELECT
            COUNT(*) AS workout_count,
            COALESCE(SUM(duration), 0) AS total_minutes,
            COALESCE(SUM(calories), 0) AS total_calories,
            COUNT(DISTINCT workout_date) AS active_days
        FROM workouts
        WHERE user_id = ?
        """,
        (user["id"],),
    )[0]
    goal_total = query_rows("SELECT COUNT(*) AS goal_count FROM goals WHERE user_id = ?", (user["id"],))[0]
    latest_workout = query_rows(
        "SELECT * FROM workouts WHERE user_id = ? ORDER BY workout_date DESC, id DESC LIMIT 1",
        (user["id"],),
    )
    latest_text = (
        f'{escape(latest_workout[0]["activity"])} on {escape(latest_workout[0]["workout_date"])}'
        if latest_workout
        else "No workout logged yet"
    )
    joined = escape(user["created_at"].split("T", 1)[0]) if user["created_at"] else "Recently"
    bmi = bmi_value(user)

    flash = f'<div class="flash">{escape(message)}</div>' if message else ""
    body = f"""
    {flash}
    <section class="grid">
      <div class="panel">
        <h1>My Profile</h1>
        <p>Your account and fitness summary in one place.</p>
        <br>
        <h3>{escape(user["name"])}</h3>
        <p>{escape(user["email"])}</p>
        <p class="muted">Member since {joined}</p>
        <br>
        <div class="profile-metric"><span>BMI</span><strong>{bmi if bmi is not None else "--"}</strong><small>{bmi_label(bmi)}</small></div>
        <br>
        <form class="body-metric-form" method="post" action="/update-profile">
          <input type="hidden" name="name" value="{escape(user["name"])}">
          <input type="hidden" name="fitness_level" value="{escape(user["fitness_level"])}">
          <input type="hidden" name="goal_focus" value="{escape(user["goal_focus"])}">
          <div class="form-grid">
            <label>Height (cm)
              <input type="number" name="height_cm" min="0" max="260" inputmode="numeric" placeholder="175" value="{number_value(user["height_cm"])}">
            </label>
            <label>Weight (kg)
              <input type="number" name="weight_kg" min="0" max="400" inputmode="numeric" placeholder="72" value="{number_value(user["weight_kg"])}">
            </label>
          </div>
          <button class="primary-button" type="submit">Update BMI</button>
        </form>
      </div>

      <div class="panel">
        <h2>Quick Actions</h2>
        <div class="tips">
          <a class="primary-button" href="/workouts">Log Workout</a>
          <a class="primary-button" href="/goals">Set Goal</a>
          <a class="primary-button" href="/tips">View Tips</a>
        </div>
      </div>
    </section>

    <section class="stats" aria-label="Profile summary">
      <div class="stat"><strong>{totals["workout_count"]}</strong><span>Total Workouts</span></div>
      <div class="stat"><strong>{totals["total_minutes"]}</strong><span>Minutes Trained</span></div>
      <div class="stat"><strong>{totals["total_calories"]}</strong><span>Calories Estimated</span></div>
      <div class="stat"><strong>{goal_total["goal_count"]}</strong><span>Active Goals</span></div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Edit Profile</h2>
        <form method="post" action="/update-profile">
          <label>Full Name
            <input name="name" value="{escape(user["name"])}" maxlength="80" required>
          </label>
          <div class="form-grid">
            <label>Height (cm)
              <input type="number" name="height_cm" min="0" max="260" inputmode="numeric" placeholder="175" value="{number_value(user["height_cm"])}">
            </label>
            <label>Weight (kg)
              <input type="number" name="weight_kg" min="0" max="400" inputmode="numeric" placeholder="72" value="{number_value(user["weight_kg"])}">
            </label>
            <label>Fitness Level
              <select name="fitness_level">
                {option("Beginner", user["fitness_level"])}
                {option("Intermediate", user["fitness_level"])}
                {option("Advanced", user["fitness_level"])}
                {option("Athlete", user["fitness_level"])}
              </select>
            </label>
            <label>Goal Focus
              <input name="goal_focus" value="{escape(user["goal_focus"])}" maxlength="80">
            </label>
          </div>
          <button class="primary-button" type="submit">Save Profile</button>
        </form>
      </div>
      <div class="panel">
        <h2>Training Snapshot</h2>
        <p><strong>Active days:</strong> {totals["active_days"]}</p>
        <p><strong>Latest workout:</strong> {latest_text}</p>
        <br>
        <h2>Change Password</h2>
        <form method="post" action="/change-password">
          <label>Current Password
            <input type="password" name="current_password" required>
          </label>
          <label>New Password
            <input type="password" name="new_password" minlength="6" required>
          </label>
          <label>Confirm New Password
            <input type="password" name="confirm_password" minlength="6" required>
          </label>
          <button type="submit">Update Password</button>
        </form>
      </div>
    </section>
    """
    return html_page("Profile", body, signed_in=True, active_path="/profile")


class FitnessHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/style.css":
            self.send_file(APP_ROOT / "style.css", "text/css; charset=utf-8")
            return
        if parsed.path == "/app.js":
            self.send_file(APP_ROOT / "app.js", "application/javascript; charset=utf-8")
            return
        if parsed.path.startswith("/assets/"):
            asset = (APP_ROOT / parsed.path.lstrip("/")).resolve()
            if APP_ROOT in asset.parents and asset.suffix.lower() == ".png":
                self.send_file(asset, "image/png")
                return
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return
        if parsed.path == "/hero.png":
            self.redirect("/assets/hero.png")
            return

        user = self.current_user()
        if parsed.path == "/forgot-password":
            message = parse_qs(parsed.query).get("message", [""])[0]
            self.send_html(render_reset_page(message=message))
            return
        if parsed.path == "/reset-password":
            params = parse_qs(parsed.query)
            message = params.get("message", [""])[0]
            token = params.get("token", [""])[0]
            self.send_html(render_reset_page(token=token, message=message))
            return
        if parsed.path == "/logout":
            self.logout()
            return
        if parsed.path == "/dashboard":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            message = parse_qs(parsed.query).get("message", [""])[0]
            self.send_html(render_dashboard(user, message))
            return
        if parsed.path == "/workouts":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            query = parse_qs(parsed.query)
            message = query.get("message", [""])[0]
            filters = {
                "search": query.get("search", [""])[0],
                "category": query.get("category", [""])[0],
            }
            self.send_html(render_workouts_page(user, message, filters))
            return
        if parsed.path == "/export-workouts":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            self.export_workouts(user, parse_qs(parsed.query))
            return
        if parsed.path == "/goals":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            message = parse_qs(parsed.query).get("message", [""])[0]
            self.send_html(render_goals_page(user, message))
            return
        if parsed.path == "/tips":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            self.send_html(render_tips_page(user))
            return
        if parsed.path == "/library":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            self.send_html(render_library_page(user))
            return
        if parsed.path == "/profile":
            if not user:
                self.redirect("/?message=Please%20log%20in%20first")
                return
            message = parse_qs(parsed.query).get("message", [""])[0]
            self.send_html(render_profile_page(user, message))
            return
        if parsed.path != "/":
            self.redirect("/")
            return

        if user:
            self.redirect("/dashboard")
            return
        message = parse_qs(parsed.query).get("message", [""])[0]
        self.send_html(render_landing(message))

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode("utf-8"))
        data = {key: values[0].strip() for key, values in form.items()}
        user = self.current_user()

        if parsed.path == "/signup":
            self.signup(data)
        elif parsed.path == "/login":
            self.login(data)
        elif parsed.path == "/forgot-password":
            self.forgot_password(data)
        elif parsed.path == "/reset-password":
            self.reset_password(data)
        elif parsed.path == "/add-workout" and user:
            self.add_workout(data, user)
        elif parsed.path == "/edit-workout" and user:
            self.edit_workout(data, user)
        elif parsed.path == "/add-goal" and user:
            self.add_goal(data, user)
        elif parsed.path == "/update-goal" and user:
            self.update_goal(data, user)
        elif parsed.path == "/edit-goal" and user:
            self.edit_goal(data, user)
        elif parsed.path in {"/add-workout", "/edit-workout", "/add-goal", "/update-goal", "/edit-goal", "/delete-workout", "/delete-goal", "/update-profile", "/change-password"} and not user:
            self.redirect("/?message=Please%20log%20in%20first")
        elif parsed.path == "/delete-workout":
            execute("DELETE FROM workouts WHERE id = ? AND user_id = ?", (clamp_int(data.get("id")), user["id"]))
            self.redirect("/workouts?message=Workout%20deleted")
        elif parsed.path == "/delete-goal":
            execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (clamp_int(data.get("id")), user["id"]))
            self.redirect("/goals?message=Goal%20deleted")
        elif parsed.path == "/update-profile" and user:
            self.update_profile(data, user)
        elif parsed.path == "/change-password" and user:
            self.change_password(data, user)
        else:
            self.redirect("/")

    def current_user(self):
        cookie_header = self.headers.get("Cookie", "")
        cookie = SimpleCookie(cookie_header)
        token = cookie.get("fitledger_session")
        if not token:
            return None
        rows = query_rows(
            """
            SELECT users.*
            FROM users
            JOIN sessions ON sessions.user_id = users.id
            WHERE sessions.token = ?
            """,
            (token.value,),
        )
        return rows[0] if rows else None

    def signup(self, data):
        name = data.get("name", "Member")[:80]
        email = data.get("email", "").lower()[:120]
        password = data.get("password", "")
        confirm_password = data.get("confirm_password", "")
        if len(password) < 6 or "@" not in email:
            self.redirect("/?message=Enter%20a%20valid%20email%20and%206%2B%20character%20password")
            return
        if password != confirm_password:
            self.redirect("/?message=Passwords%20do%20not%20match")
            return
        try:
            with connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                    (name, email, password_hash(password), datetime.now().isoformat(timespec="seconds")),
                )
                user_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            self.redirect("/?message=That%20email%20already%20has%20an%20account")
            return
        token = create_session(user_id)
        self.redirect("/dashboard?message=Welcome%20to%20FitLedger", token)

    def login(self, data):
        email = data.get("email", "").lower()[:120]
        password = data.get("password", "")
        rows = query_rows("SELECT * FROM users WHERE email = ?", (email,))
        if not rows or not password_matches(password, rows[0]["password_hash"]):
            self.redirect("/?message=Invalid%20email%20or%20password")
            return
        token = create_session(rows[0]["id"])
        self.redirect("/dashboard?message=Logged%20in", token)

    def forgot_password(self, data):
        email = data.get("email", "").lower()[:120]
        rows = query_rows("SELECT * FROM users WHERE email = ?", (email,))
        if not rows:
            self.redirect("/forgot-password?message=If%20that%20email%20exists%2C%20a%20reset%20link%20was%20created")
            return
        token = create_reset_token(rows[0]["id"])
        self.redirect(f"/reset-password?token={token}&message=Local%20reset%20link%20created")

    def reset_password(self, data):
        token = data.get("token", "")
        new_password = data.get("new_password", "")
        confirm_password = data.get("confirm_password", "")
        rows = query_rows("SELECT * FROM password_resets WHERE token = ? AND used = 0", (token,))
        if not rows:
            self.redirect("/forgot-password?message=Reset%20link%20is%20invalid%20or%20used")
            return
        created = datetime.fromisoformat(rows[0]["created_at"])
        if datetime.now() - created > timedelta(hours=1):
            self.redirect("/forgot-password?message=Reset%20link%20expired")
            return
        if len(new_password) < 6 or new_password != confirm_password:
            self.redirect(f"/reset-password?token={token}&message=Passwords%20must%20match%20and%20be%206%2B%20characters")
            return
        execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash(new_password), rows[0]["user_id"]))
        execute("UPDATE password_resets SET used = 1 WHERE token = ?", (token,))
        self.redirect("/?message=Password%20reset%20complete%2C%20please%20sign%20in")

    def logout(self):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookie.get("fitledger_session")
        if token:
            execute("DELETE FROM sessions WHERE token = ?", (token.value,))
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", "/?message=Logged%20out")
        self.security_headers()
        self.send_header("Set-Cookie", "fitledger_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        self.end_headers()

    def add_workout(self, data, user):
        workout_date = data.get("workout_date") or date.today().isoformat()
        activity = data.get("activity") or "Workout"
        category = data.get("category") or "Strength"
        duration = clamp_int(data.get("duration"), default=1, minimum=1, maximum=600)
        calories = clamp_int(data.get("calories"), default=0, minimum=0, maximum=5000)
        intensity = data.get("intensity") or "Moderate"
        if calories == 0:
            calories = estimate_calories(category, duration, intensity)
        notes = data.get("notes", "")
        execute(
            "INSERT INTO workouts (user_id, workout_date, activity, category, duration, calories, intensity, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user["id"], workout_date, activity[:80], category[:30], duration, calories, intensity[:30], notes[:300]),
        )
        self.redirect("/workouts?message=Workout%20saved")

    def edit_workout(self, data, user):
        workout_id = clamp_int(data.get("id"), default=0, minimum=0)
        workout_date = data.get("workout_date") or date.today().isoformat()
        activity = data.get("activity") or "Workout"
        category = data.get("category") or "Strength"
        duration = clamp_int(data.get("duration"), default=1, minimum=1, maximum=600)
        calories = clamp_int(data.get("calories"), default=0, minimum=0, maximum=5000)
        intensity = data.get("intensity") or "Moderate"
        if calories == 0:
            calories = estimate_calories(category, duration, intensity)
        notes = data.get("notes", "")
        execute(
            """
            UPDATE workouts
            SET workout_date = ?, activity = ?, category = ?, duration = ?, calories = ?, intensity = ?, notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (workout_date, activity[:80], category[:30], duration, calories, intensity[:30], notes[:300], workout_id, user["id"]),
        )
        self.redirect("/workouts?message=Workout%20updated")

    def add_goal(self, data, user):
        title = data.get("title") or "Fitness Goal"
        target = clamp_int(data.get("target"), default=1, minimum=1)
        current = clamp_int(data.get("current"), default=0, minimum=0)
        unit = data.get("unit") or "units"
        due_date = data.get("due_date") or date.today().isoformat()
        execute(
            "INSERT INTO goals (user_id, title, target, current, unit, due_date) VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], title[:90], target, current, unit[:25], due_date),
        )
        self.redirect("/goals?message=Goal%20created")

    def update_goal(self, data, user):
        current = clamp_int(data.get("current"), default=0, minimum=0)
        goal_id = clamp_int(data.get("id"), default=0, minimum=0)
        execute("UPDATE goals SET current = ? WHERE id = ? AND user_id = ?", (current, goal_id, user["id"]))
        self.redirect("/goals?message=Goal%20updated")

    def edit_goal(self, data, user):
        goal_id = clamp_int(data.get("id"), default=0, minimum=0)
        title = data.get("title") or "Fitness Goal"
        target = clamp_int(data.get("target"), default=1, minimum=1)
        current = clamp_int(data.get("current"), default=0, minimum=0)
        unit = data.get("unit") or "units"
        due_date = data.get("due_date") or date.today().isoformat()
        execute(
            """
            UPDATE goals
            SET title = ?, target = ?, current = ?, unit = ?, due_date = ?
            WHERE id = ? AND user_id = ?
            """,
            (title[:90], target, current, unit[:25], due_date, goal_id, user["id"]),
        )
        self.redirect("/goals?message=Goal%20details%20updated")

    def update_profile(self, data, user):
        name = (data.get("name") or user["name"])[:80]
        height_cm = clamp_int(data.get("height_cm"), default=0, minimum=0, maximum=260)
        weight_kg = clamp_int(data.get("weight_kg"), default=0, minimum=0, maximum=400)
        fitness_level = (data.get("fitness_level") or "Beginner")[:40]
        goal_focus = (data.get("goal_focus") or "General fitness")[:80]
        execute(
            """
            UPDATE users
            SET name = ?, height_cm = ?, weight_kg = ?, fitness_level = ?, goal_focus = ?
            WHERE id = ?
            """,
            (name, height_cm, weight_kg, fitness_level, goal_focus, user["id"]),
        )
        self.redirect("/profile?message=Profile%20updated")

    def change_password(self, data, user):
        current_password = data.get("current_password", "")
        new_password = data.get("new_password", "")
        confirm_password = data.get("confirm_password", "")
        if not password_matches(current_password, user["password_hash"]):
            self.redirect("/profile?message=Current%20password%20is%20incorrect")
            return
        if len(new_password) < 6 or new_password != confirm_password:
            self.redirect("/profile?message=New%20passwords%20must%20match%20and%20be%206%2B%20characters")
            return
        execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash(new_password), user["id"]))
        self.redirect("/profile?message=Password%20updated")

    def send_html(self, html):
        encoded = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.security_headers()
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def send_png(self, image):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "image/png")
        self.send_header("Cache-Control", "public, max-age=3600")
        self.security_headers()
        self.send_header("Content-Length", str(len(image)))
        self.end_headers()
        self.wfile.write(image)

    def send_file(self, path, content_type):
        if not path.exists():
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return
        content = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.security_headers()
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; form-action 'self'; base-uri 'self'")

    def export_workouts(self, user, query):
        search = query.get("search", [""])[0].strip()
        category_filter = query.get("category", [""])[0].strip()
        params = [user["id"]]
        clauses = ["user_id = ?"]
        if search:
            clauses.append("(activity LIKE ? OR notes LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        if category_filter:
            clauses.append("category = ?")
            params.append(category_filter)
        rows = query_rows(
            f"SELECT workout_date, activity, category, duration, calories, intensity, notes FROM workouts WHERE {' AND '.join(clauses)} ORDER BY workout_date DESC, id DESC",
            tuple(params),
        )
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Date", "Activity", "Category", "Duration", "Calories", "Intensity", "Notes"])
        for row in rows:
            writer.writerow([row["workout_date"], row["activity"], row["category"], row["duration"], row["calories"], row["intensity"], row["notes"]])
        content = output.getvalue().encode("utf-8-sig")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", 'attachment; filename="fittrack-workouts.csv"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def redirect(self, location, session_token=None):
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.security_headers()
        if session_token:
            self.send_header(
                "Set-Cookie",
                f"fitledger_session={session_token}; Path=/; HttpOnly; SameSite=Strict",
            )
        self.end_headers()

    def log_message(self, format, *args):
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {self.address_string()} {format % args}")


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    if "PORT" in os.environ:
        host = "0.0.0.0"
    server = ThreadingHTTPServer((host, port), FitnessHandler)
    print(f"FitLedger is running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()

