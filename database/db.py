import sqlite3
import json
from datetime import datetime

DB_PATH = "site_hunter.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT NOT NULL,
            score INTEGER NOT NULL,
            classification TEXT NOT NULL,
            title TEXT,
            description TEXT,
            emails TEXT,
            phones TEXT,
            social_links TEXT,
            cms_detected TEXT,
            cms_version TEXT,
            problems TEXT,
            analyzed_at TEXT NOT NULL,
            screenshot_path TEXT,
            opportunity_score INTEGER
        )
    """)
    # Migrate existing DB: add columns if they don't exist yet
    for col, typedef in [("screenshot_path", "TEXT"), ("opportunity_score", "INTEGER")]:
        try:
            conn.execute(f"ALTER TABLE scans ADD COLUMN {col} {typedef}")
        except Exception:
            pass  # column already exists
    conn.commit()
    conn.close()


def save_scan(data: dict) -> int:
    conn = get_connection()
    cursor = conn.execute("""
        INSERT INTO scans
            (domain, score, classification, title, description,
             emails, phones, social_links, cms_detected, cms_version,
             problems, analyzed_at, screenshot_path, opportunity_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["domain"],
        data["score"],
        data["classification"],
        data.get("title"),
        data.get("description"),
        json.dumps(data.get("emails", [])),
        json.dumps(data.get("phones", [])),
        json.dumps(data.get("social_links", [])),
        data.get("cms_detected"),
        data.get("cms_version"),
        json.dumps(data.get("problems", [])),
        datetime.now().isoformat(),
        data.get("screenshot_path"),
        data.get("opportunity_score"),
    ))
    conn.commit()
    scan_id = cursor.lastrowid
    conn.close()
    return scan_id


def get_all_scans(search=None, classification=None, min_score=None, max_score=None):
    conn = get_connection()
    query = "SELECT * FROM scans WHERE 1=1"
    params = []

    if search:
        query += " AND domain LIKE ?"
        params.append(f"%{search}%")
    if classification:
        query += " AND classification = ?"
        params.append(classification)
    if min_score is not None:
        query += " AND score >= ?"
        params.append(min_score)
    if max_score is not None:
        query += " AND score <= ?"
        params.append(max_score)

    query += " ORDER BY analyzed_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


def get_scan_by_id(scan_id: int):
    conn = get_connection()
    row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
    conn.close()
    return _row_to_dict(row) if row else None


def get_stats():
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0]
    critica = conn.execute("SELECT COUNT(*) FROM scans WHERE classification = 'Crítica'").fetchone()[0]
    ruim = conn.execute("SELECT COUNT(*) FROM scans WHERE classification = 'Ruim'").fetchone()[0]
    regular = conn.execute("SELECT COUNT(*) FROM scans WHERE classification = 'Regular'").fetchone()[0]
    boa = conn.execute("SELECT COUNT(*) FROM scans WHERE classification = 'Boa'").fetchone()[0]
    excelente = conn.execute("SELECT COUNT(*) FROM scans WHERE classification = 'Excelente'").fetchone()[0]
    conn.close()
    return {
        "total": total,
        "critica": critica,
        "ruim": ruim,
        "regular": regular,
        "boa": boa,
        "excelente": excelente,
    }


def _row_to_dict(row) -> dict:
    d = dict(row)
    for field in ("emails", "phones", "social_links", "problems"):
        if d.get(field):
            d[field] = json.loads(d[field])
        else:
            d[field] = []
    return d
