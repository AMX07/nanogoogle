"""
db.py — Database layer for nanogoogle.

All data lives in a single SQLite database. We use four tables:

  pages    — every URL we've seen (crawled or just discovered via links)
  links    — the link graph: page A links to page B
  postings — the inverted index: term → list of (page, frequency, positions)
  stats    — corpus-wide statistics for BM25 (avg doc length, total docs)

SQLite is in the Python stdlib, so this adds zero dependencies. The entire
search engine's state fits in one file: data/nanogoogle.db.
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "nanogoogle.db")

SCHEMA = """
-- Every page we've seen. crawled=0 means we discovered the URL but haven't
-- fetched it yet (it appeared as a link on some other page).
CREATE TABLE IF NOT EXISTS pages (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    url       TEXT UNIQUE NOT NULL,
    title     TEXT DEFAULT '',
    body_text TEXT DEFAULT '',
    doc_len   INTEGER DEFAULT 0,        -- number of tokens (for BM25)
    crawled   INTEGER DEFAULT 0,        -- 0=discovered, 1=fetched+parsed
    pagerank  REAL DEFAULT 0.0
);

-- Link graph: from_id links to to_id. Used by PageRank.
CREATE TABLE IF NOT EXISTS links (
    from_id  INTEGER NOT NULL REFERENCES pages(id),
    to_id    INTEGER NOT NULL REFERENCES pages(id),
    PRIMARY KEY (from_id, to_id)
);

-- Inverted index. For each (term, page) pair we store:
--   tf        = raw term count (we compute BM25 at query time)
--   positions = JSON array of token positions (for snippet extraction)
CREATE TABLE IF NOT EXISTS postings (
    term     TEXT NOT NULL,
    page_id  INTEGER NOT NULL REFERENCES pages(id),
    tf       INTEGER NOT NULL,
    positions TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (term, page_id)
);

-- Corpus-level stats needed by BM25.
CREATE TABLE IF NOT EXISTS stats (
    key   TEXT PRIMARY KEY,
    value REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_postings_term ON postings(term);
CREATE INDEX IF NOT EXISTS idx_pages_crawled ON pages(crawled);
"""


def get_db():
    """Return a connection to the database, creating it if needed."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables (idempotent)."""
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def add_page(conn, url):
    """Insert a URL if we haven't seen it before. Returns the page id."""
    conn.execute("INSERT OR IGNORE INTO pages (url) VALUES (?)", (url,))
    row = conn.execute("SELECT id FROM pages WHERE url = ?", (url,)).fetchone()
    return row["id"]


def save_page_content(conn, page_id, title, body_text, doc_len):
    """Mark a page as crawled and store its extracted content."""
    conn.execute(
        "UPDATE pages SET title=?, body_text=?, doc_len=?, crawled=1 WHERE id=?",
        (title, body_text, doc_len, page_id),
    )


def add_link(conn, from_id, to_id):
    """Record that from_id links to to_id."""
    conn.execute("INSERT OR IGNORE INTO links (from_id, to_id) VALUES (?, ?)",
                 (from_id, to_id))


def set_stat(conn, key, value):
    """Store a corpus-level statistic."""
    conn.execute(
        "INSERT OR REPLACE INTO stats (key, value) VALUES (?, ?)",
        (key, value),
    )


def get_stat(conn, key):
    """Retrieve a corpus-level statistic."""
    row = conn.execute("SELECT value FROM stats WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None
