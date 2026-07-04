"""Base de données SQLite : leads, contacts, audits, opportunités, messages, historique."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone

DB_DIR = os.environ.get("LEADGEN_DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data"))
DB_PATH = os.path.join(DB_DIR, "leadgen.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    siren TEXT UNIQUE,
    siret TEXT,
    company_name TEXT,
    legal_name TEXT,
    trade_name TEXT,
    creation_date TEXT,
    ape_code TEXT,
    ape_label TEXT,
    legal_form TEXT,
    address TEXT,
    city TEXT,
    postal_code TEXT,
    department TEXT,
    region TEXT,
    director_name TEXT,
    sector TEXT,
    source TEXT,
    global_score INTEGER,
    score_contact INTEGER,
    score_digital_need INTEGER,
    score_urgency INTEGER,
    score_ease INTEGER,
    priority TEXT,
    status TEXT DEFAULT 'nouveau',
    do_not_contact INTEGER DEFAULT 0,
    enriched_at TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    type TEXT,
    value TEXT,
    source_url TEXT,
    source_name TEXT,
    reliability_score INTEGER,
    verified_at TEXT
);

CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    has_website INTEGER,
    website_url TEXT,
    website_quality_score INTEGER,
    has_google_business INTEGER,
    google_rating REAL,
    google_reviews_count INTEGER,
    has_instagram INTEGER,
    has_facebook INTEGER,
    has_linkedin INTEGER,
    digital_presence_score INTEGER,
    weaknesses TEXT,
    strengths TEXT,
    extra TEXT,
    notes TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    main_offer TEXT,
    secondary_offers TEXT,
    estimated_value TEXT,
    urgency_score INTEGER,
    sales_angle TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS outreach_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    channel TEXT,
    message TEXT,
    tone TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS search_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    query TEXT,
    url TEXT,
    title TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS contacted_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    channel TEXT,
    note TEXT,
    status_after TEXT,
    contacted_at TEXT
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
    title TEXT,
    due_date TEXT,
    done INTEGER DEFAULT 0,
    created_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_leads_score ON leads(global_score);
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_contacts_lead ON contacts(lead_id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_conn() -> sqlite3.Connection:
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------

LEAD_FIELDS = [
    "siren", "siret", "company_name", "legal_name", "trade_name", "creation_date",
    "ape_code", "ape_label", "legal_form", "address", "city", "postal_code",
    "department", "region", "director_name", "sector", "source",
]


def upsert_lead(lead: dict) -> int:
    """Insère un lead ou met à jour les champs d'identité si le SIREN existe déjà.

    Retourne l'id du lead.
    """
    data = {k: lead.get(k) for k in LEAD_FIELDS}
    now = _now()
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM leads WHERE siren = ?", (data["siren"],)).fetchone()
        if row:
            sets = ", ".join(f"{k} = ?" for k in LEAD_FIELDS)
            conn.execute(
                f"UPDATE leads SET {sets}, updated_at = ? WHERE id = ?",
                [*data.values(), now, row["id"]],
            )
            return row["id"]
        cols = ", ".join(LEAD_FIELDS)
        marks = ", ".join("?" for _ in LEAD_FIELDS)
        cur = conn.execute(
            f"INSERT INTO leads ({cols}, status, created_at, updated_at) VALUES ({marks}, 'nouveau', ?, ?)",
            [*data.values(), now, now],
        )
        return cur.lastrowid


def get_lead(lead_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return dict(row) if row else None


def list_leads(filters: dict | None = None) -> list[dict]:
    """Liste les leads avec filtres optionnels (voir dashboard)."""
    f = filters or {}
    where, params = [], []
    if f.get("sector"):
        where.append("sector = ?"); params.append(f["sector"])
    if f.get("ape_code"):
        where.append("ape_code = ?"); params.append(f["ape_code"])
    if f.get("city"):
        where.append("LOWER(city) LIKE ?"); params.append(f"%{f['city'].lower()}%")
    if f.get("department"):
        where.append("department = ?"); params.append(f["department"])
    if f.get("min_score") is not None:
        where.append("COALESCE(global_score, 0) >= ?"); params.append(f["min_score"])
    if f.get("priority"):
        where.append("priority = ?"); params.append(f["priority"])
    if f.get("status"):
        where.append("status = ?"); params.append(f["status"])
    if f.get("not_contacted"):
        where.append("status IN ('nouveau', 'à contacter')")
    if f.get("exclude_do_not_contact", True):
        where.append("do_not_contact = 0")
    if f.get("created_after"):
        where.append("creation_date >= ?"); params.append(f["created_after"])
    if f.get("with_email"):
        where.append("id IN (SELECT lead_id FROM contacts WHERE type = 'email')")
    if f.get("with_phone"):
        where.append("id IN (SELECT lead_id FROM contacts WHERE type = 'telephone')")
    if f.get("without_website"):
        where.append("id IN (SELECT lead_id FROM audits WHERE has_website = 0)")
    if f.get("bad_website"):
        where.append(
            "id IN (SELECT lead_id FROM audits WHERE has_website = 1 "
            "AND COALESCE(website_quality_score, 100) < 50)"
        )
    sql = "SELECT * FROM leads"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY COALESCE(global_score, -1) DESC, id DESC"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def update_lead_scores(lead_id: int, scores: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            """UPDATE leads SET global_score = ?, score_contact = ?, score_digital_need = ?,
               score_urgency = ?, score_ease = ?, priority = ?, enriched_at = ?, updated_at = ?
               WHERE id = ?""",
            (
                scores.get("global_score"), scores.get("score_contact"),
                scores.get("score_digital_need"), scores.get("score_urgency"),
                scores.get("score_ease"), scores.get("priority"), _now(), _now(), lead_id,
            ),
        )


def set_lead_status(lead_id: int, status: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE leads SET status = ?, updated_at = ? WHERE id = ?", (status, _now(), lead_id))


def set_do_not_contact(lead_id: int, flag: bool) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE leads SET do_not_contact = ?, updated_at = ? WHERE id = ?",
            (1 if flag else 0, _now(), lead_id),
        )


# ---------------------------------------------------------------------------
# Données liées : contacts, audits, opportunités, messages, sources, historique
# ---------------------------------------------------------------------------

def replace_contacts(lead_id: int, contacts: list[dict]) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM contacts WHERE lead_id = ?", (lead_id,))
        for c in contacts:
            conn.execute(
                """INSERT INTO contacts (lead_id, type, value, source_url, source_name,
                   reliability_score, verified_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    lead_id, c.get("type"), c.get("value"), c.get("source_url"),
                    c.get("source_name"), c.get("reliability_score"), _now(),
                ),
            )


def get_contacts(lead_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM contacts WHERE lead_id = ?", (lead_id,)).fetchall()
        return [dict(r) for r in rows]


def save_audit(lead_id: int, audit: dict) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM audits WHERE lead_id = ?", (lead_id,))
        conn.execute(
            """INSERT INTO audits (lead_id, has_website, website_url, website_quality_score,
               has_google_business, google_rating, google_reviews_count, has_instagram,
               has_facebook, has_linkedin, digital_presence_score, weaknesses, strengths,
               extra, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                lead_id,
                _to_int(audit.get("has_website")), audit.get("website_url"),
                audit.get("website_quality_score"),
                _to_int(audit.get("has_google_business")), audit.get("google_rating"),
                audit.get("google_reviews_count"),
                _to_int(audit.get("has_instagram")), _to_int(audit.get("has_facebook")),
                _to_int(audit.get("has_linkedin")), audit.get("digital_presence_score"),
                json.dumps(audit.get("weaknesses", []), ensure_ascii=False),
                json.dumps(audit.get("strengths", []), ensure_ascii=False),
                json.dumps(audit.get("extra", {}), ensure_ascii=False),
                audit.get("notes"), _now(),
            ),
        )


def get_audit(lead_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM audits WHERE lead_id = ? ORDER BY id DESC LIMIT 1", (lead_id,)
        ).fetchone()
    if not row:
        return None
    audit = dict(row)
    for key in ("weaknesses", "strengths", "extra"):
        try:
            audit[key] = json.loads(audit.get(key) or "null") or ([] if key != "extra" else {})
        except (TypeError, ValueError):
            audit[key] = [] if key != "extra" else {}
    return audit


def save_opportunity(lead_id: int, opp: dict) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM opportunities WHERE lead_id = ?", (lead_id,))
        conn.execute(
            """INSERT INTO opportunities (lead_id, main_offer, secondary_offers,
               estimated_value, urgency_score, sales_angle, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                lead_id, opp.get("main_offer"),
                json.dumps(opp.get("secondary_offers", []), ensure_ascii=False),
                opp.get("estimated_value"), opp.get("urgency_score"),
                opp.get("sales_angle"), _now(),
            ),
        )


def get_opportunity(lead_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM opportunities WHERE lead_id = ? ORDER BY id DESC LIMIT 1", (lead_id,)
        ).fetchone()
    if not row:
        return None
    opp = dict(row)
    try:
        opp["secondary_offers"] = json.loads(opp.get("secondary_offers") or "[]")
    except (TypeError, ValueError):
        opp["secondary_offers"] = []
    return opp


def save_messages(lead_id: int, messages: dict[str, str], tone: str = "standard") -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM outreach_messages WHERE lead_id = ?", (lead_id,))
        for channel, message in messages.items():
            if message:
                conn.execute(
                    """INSERT INTO outreach_messages (lead_id, channel, message, tone, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (lead_id, channel, message, tone, _now()),
                )


def get_messages(lead_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM outreach_messages WHERE lead_id = ? ORDER BY id", (lead_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def save_search_sources(lead_id: int, sources: list[dict]) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM search_sources WHERE lead_id = ?", (lead_id,))
        for s in sources:
            conn.execute(
                "INSERT INTO search_sources (lead_id, query, url, title, created_at) VALUES (?, ?, ?, ?, ?)",
                (lead_id, s.get("query"), s.get("url"), s.get("title"), _now()),
            )


def get_search_sources(lead_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM search_sources WHERE lead_id = ?", (lead_id,)).fetchall()
        return [dict(r) for r in rows]


def mark_contacted(lead_id: int, channel: str, note: str = "", status_after: str = "contacté") -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO contacted_history (lead_id, channel, note, status_after, contacted_at)
               VALUES (?, ?, ?, ?, ?)""",
            (lead_id, channel, note, status_after, _now()),
        )
        conn.execute("UPDATE leads SET status = ?, updated_at = ? WHERE id = ?", (status_after, _now(), lead_id))


def get_contact_history(lead_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM contacted_history WHERE lead_id = ? ORDER BY id DESC", (lead_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def _to_int(value) -> int | None:
    if value is None:
        return None
    return 1 if value else 0
