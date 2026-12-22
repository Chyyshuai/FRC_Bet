"""Check that an old (title-based) database migrates without touching auth settings."""
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, ".tools"))
sys.path.insert(0, os.path.join(ROOT, "apps", "private"))

tmp = tempfile.mkdtemp(prefix="private-migration-")
os.environ["PRIVATE_DATA_DIR"] = tmp
db = os.path.join(tmp, "pastpapers.db")

con = sqlite3.connect(db)
con.executescript(
    """
    CREATE TABLE units (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        accent TEXT NOT NULL DEFAULT 'blue', position INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
    CREATE TABLE papers (id INTEGER PRIMARY KEY AUTOINCREMENT, unit_id INTEGER NOT NULL REFERENCES units(id) ON DELETE CASCADE,
        title TEXT NOT NULL DEFAULT '', year INTEGER, score TEXT NOT NULL DEFAULT '', completed_on TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'to_mark' CHECK (status IN ('finished','to_mark','marking','to_fix','fixed')),
        notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    INSERT INTO units(id,name,accent,position,created_at) VALUES (1,'S1','blue',0,'x'),(2,'M1','orange',1,'x'),(3,'D1','green',2,'x'),(4,'FP3','violet',3,'x');
    INSERT INTO papers(id,unit_id,title,year,score,completed_on,status,notes,created_at,updated_at)
        VALUES (5,1,'',NULL,'','','to_mark','','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
    INSERT INTO settings(key,value) VALUES ('auth_version','7'),('password_hash','KEEP-ME-UNCHANGED');
    """
)
con.commit()
con.close()

import app as appmod  # noqa: E402

con = sqlite3.connect(db)
cols = [r[1] for r in con.execute("PRAGMA table_info(papers)")]
assert "month" in cols and "variant" in cols, cols
row = con.execute("SELECT month, variant FROM papers WHERE id=5").fetchone()
assert row == ("", "global"), row
table_sql = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='papers'").fetchone()[0]
assert "CHECK" not in table_sql.upper(), table_sql
con.execute("UPDATE papers SET status='pending' WHERE id=5")
con.commit()
assert con.execute("SELECT status FROM papers WHERE id=5").fetchone()[0] == "pending"
assert con.execute("SELECT count(*) FROM units").fetchone()[0] == 4
assert con.execute("SELECT value FROM settings WHERE key='auth_version'").fetchone()[0] == "7"
assert con.execute("SELECT value FROM settings WHERE key='password_hash'").fetchone()[0] == "KEEP-ME-UNCHANGED"
con.close()
print("MIGRATION TEST PASSED (auth settings untouched; month/variant added)")
