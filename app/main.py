"""GM University Student Management Portal - Flask microservice."""
import csv
import io
import os
import re
import sqlite3
import time

from flask import Flask, Response, g, jsonify, render_template, request
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               generate_latest)

USN_PATTERN = re.compile(r"^1GM\d{2}[A-Z]{2}\d{3}$")  # e.g. 1GM23CS001

REQUESTS = Counter("http_requests_total", "Total HTTP requests",
                   ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency",
                    ["endpoint"])
STUDENTS_IMPORTED = Counter("students_imported_total", "Students imported from CSV")

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    usn TEXT PRIMARY KEY, name TEXT NOT NULL,
    section TEXT NOT NULL DEFAULT 'A', semester INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL, credits INTEGER NOT NULL DEFAULT 3,
    semester INTEGER NOT NULL DEFAULT 1);
"""


def valid_usn(usn: str) -> bool:
    return bool(USN_PATTERN.match((usn or "").strip().upper()))


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get("DB_PATH", "data/students.db")
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DB_PATH"])), exist_ok=True)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    with sqlite3.connect(app.config["DB_PATH"]) as conn:
        conn.executescript(SCHEMA)

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.before_request
    def start_timer():
        g.t0 = time.perf_counter()

    @app.after_request
    def record(resp):
        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        REQUESTS.labels(request.method, endpoint, resp.status_code).inc()
        LATENCY.labels(endpoint).observe(time.perf_counter() - g.get("t0", time.perf_counter()))
        return resp

    # ---------- pages ----------
    @app.route("/")
    def dashboard():
        section = request.args.get("section", "A").upper()
        students = db().execute(
            "SELECT * FROM students WHERE section=? ORDER BY usn", (section,)).fetchall()
        total = db().execute("SELECT COUNT(*) FROM students").fetchone()[0]
        sections = db().execute("SELECT COUNT(DISTINCT section) FROM students").fetchone()[0]
        modules = db().execute("SELECT * FROM modules ORDER BY semester, code").fetchall()
        return render_template("index.html", students=students, modules=modules,
                               total=total, sections=sections, section=section)

    @app.route("/health")
    def health():
        db().execute("SELECT 1")
        return jsonify(status="ok")

    @app.route("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    # ---------- students ----------
    @app.route("/api/students", methods=["GET"])
    def list_students():
        rows = db().execute("SELECT * FROM students ORDER BY usn").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.route("/api/students", methods=["POST"])
    def add_student():
        d = request.get_json(silent=True) or {}
        usn = (d.get("usn") or "").strip().upper()
        if not valid_usn(usn):
            return jsonify(error="Invalid USN. Expected format like 1GM23CS001."), 400
        if not (d.get("name") or "").strip():
            return jsonify(error="Name is required."), 400
        db().execute("INSERT OR REPLACE INTO students VALUES (?,?,?,?)",
                     (usn, d["name"].strip(), (d.get("section") or "A").upper(),
                      int(d.get("semester") or 1)))
        db().commit()
        return jsonify(usn=usn), 201

    @app.route("/api/students/upload", methods=["POST"])
    def upload_csv():
        f = request.files.get("file")
        if not f:
            return jsonify(error="No file uploaded."), 400
        reader = csv.DictReader(io.StringIO(f.read().decode("utf-8-sig")))
        imported, rejected = 0, []
        for row in reader:
            usn = (row.get("usn") or "").strip().upper()
            name = (row.get("name") or "").strip()
            if not valid_usn(usn) or not name:
                rejected.append(usn or "(blank)")
                continue
            db().execute("INSERT OR REPLACE INTO students VALUES (?,?,?,?)",
                         (usn, name, (row.get("section") or "A").strip().upper(),
                          int(row.get("semester") or 1)))
            imported += 1
        db().commit()
        STUDENTS_IMPORTED.inc(imported)
        return jsonify(imported=imported, rejected=rejected)

    # ---------- modules (CRUD) ----------
    @app.route("/api/modules", methods=["GET"])
    def list_modules():
        rows = db().execute("SELECT * FROM modules ORDER BY semester, code").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.route("/api/modules", methods=["POST"])
    def create_module():
        d = request.get_json(silent=True) or {}
        code, title = (d.get("code") or "").strip().upper(), (d.get("title") or "").strip()
        if not code or not title:
            return jsonify(error="Code and title are required."), 400
        try:
            cur = db().execute("INSERT INTO modules (code,title,credits,semester) VALUES (?,?,?,?)",
                               (code, title, int(d.get("credits") or 3), int(d.get("semester") or 1)))
            db().commit()
        except sqlite3.IntegrityError:
            return jsonify(error="Module code already exists."), 409
        return jsonify(id=cur.lastrowid), 201

    @app.route("/api/modules/<int:mid>", methods=["PUT"])
    def update_module(mid):
        d = request.get_json(silent=True) or {}
        cur = db().execute(
            "UPDATE modules SET title=COALESCE(?,title), credits=COALESCE(?,credits), "
            "semester=COALESCE(?,semester) WHERE id=?",
            (d.get("title"), d.get("credits"), d.get("semester"), mid))
        db().commit()
        if cur.rowcount == 0:
            return jsonify(error="Module not found."), 404
        return jsonify(id=mid)

    @app.route("/api/modules/<int:mid>", methods=["DELETE"])
    def delete_module(mid):
        cur = db().execute("DELETE FROM modules WHERE id=?", (mid,))
        db().commit()
        if cur.rowcount == 0:
            return jsonify(error="Module not found."), 404
        return jsonify(deleted=mid)

    return app
