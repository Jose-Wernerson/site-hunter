import os
import sqlite3
import json
from datetime import datetime

DATA_DIR = os.environ.get("DATA_DIR", ".")
DB_PATH = os.path.join(DATA_DIR, "site_hunter.db")


def get_connection():
    os.makedirs(DATA_DIR, exist_ok=True)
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

    # Deduplicate existing rows before creating unique index (keep latest per domain)
    conn.execute("""
        DELETE FROM scans WHERE id NOT IN (
            SELECT MAX(id) FROM scans GROUP BY domain
        )
    """)
    # Enforce one record per domain going forward
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_scans_domain ON scans(domain)")

    conn.commit()
    conn.close()


def save_scan(data: dict) -> int:
    """Upsert scan by domain — updates existing record if domain already scanned."""
    conn = get_connection()
    cursor = conn.execute("""
        INSERT INTO scans
            (domain, score, classification, title, description,
             emails, phones, social_links, cms_detected, cms_version,
             problems, analyzed_at, screenshot_path, opportunity_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(domain) DO UPDATE SET
            score           = excluded.score,
            classification  = excluded.classification,
            title           = excluded.title,
            description     = excluded.description,
            emails          = excluded.emails,
            phones          = excluded.phones,
            social_links    = excluded.social_links,
            cms_detected    = excluded.cms_detected,
            cms_version     = excluded.cms_version,
            problems        = excluded.problems,
            analyzed_at     = excluded.analyzed_at,
            screenshot_path = excluded.screenshot_path,
            opportunity_score = excluded.opportunity_score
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
    scan_id = cursor.lastrowid or conn.execute(
        "SELECT id FROM scans WHERE domain = ?", (data["domain"],)
    ).fetchone()[0]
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
