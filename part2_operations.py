"""Part 2 - SQL operations through Python 3 and SQLAlchemy 2.x (PostgreSQL).

Usage:
    export DATABASE_URL=postgresql+psycopg2://user:password@host:5432/confdb
    python part2_operations.py | tee output/part2_output.txt

Every task is labelled with its number. For each one the program prints the SQL
statement, the bound parameter values and the result.

  * Tasks 1 and 2 create the schema and load the seed data (committed).
  * Every update/delete (tasks 3 and 4) runs in its own transaction, prints the
    before and after state, and then ROLLS BACK, so each mutation, query and
    view demonstration runs against the original seed dataset.
  * Task 8 creates the view accepted_paper_schedule (committed) and queries it.

To restore the initial dataset at any time:  python setup_db.py
"""
import decimal
import datetime

from sqlalchemy import text

import queries as Q
from db_config import get_engine, read_sql, run_script

TABLES = [
    "app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
    "conference", "conference_host_institution", "reviewer_pool", "track", "session",
    "paper", "paper_keyword", "authorship", "paper_version", "review",
]


# ------------------------------------------------------------------ helpers
def banner(label):
    print("\n" + "=" * 100)
    print(label)
    print("=" * 100)


def fmt(v):
    if v is None:
        return "NULL"
    if isinstance(v, decimal.Decimal):
        return str(v)
    if isinstance(v, (datetime.date, datetime.time, datetime.datetime)):
        return v.isoformat(sep=" ") if isinstance(v, datetime.datetime) else v.isoformat()
    return str(v)


def print_table(keys, rows, max_width=120):
    keys = list(keys)
    cells = [[fmt(v) for v in r] for r in rows]
    cells = [[c if len(c) <= max_width else c[: max_width - 3] + "..." for c in r] for r in cells]
    widths = [max([len(k)] + [len(r[i]) for r in cells]) for i, k in enumerate(keys)]
    line = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    print(line)
    print("| " + " | ".join(k.ljust(w) for k, w in zip(keys, widths)) + " |")
    print(line)
    for r in cells:
        print("| " + " | ".join(c.ljust(w) for c, w in zip(r, widths)) + " |")
    print(line)
    print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")


def run(conn, sql, params=None, caption=None, show_sql=True):
    """Execute one parameterized statement, print SQL, parameters and result."""
    if caption:
        print(f"\n-- {caption}")
    if show_sql:
        print("SQL:")
        print("    " + sql.strip().replace("\n", "\n    "))
        if params:
            print(f"Parameters: {params}")
    result = conn.execute(text(sql), params or {})
    if result.returns_rows:
        rows = result.fetchall()
        print_table(result.keys(), rows)
        return rows
    print(f"Rows affected: {result.rowcount}")
    return result.rowcount


def table_counts(conn, tables=TABLES, caption="Row count of every table"):
    sql = "\nUNION ALL\n".join(
        f"SELECT '{t}' AS table_name, COUNT(*) AS row_count FROM {t}" for t in tables
    )
    return run(conn, sql, caption=caption)


# ------------------------------------------------------------------ 1 and 2
def task_1_create(engine):
    banner("TASK 1 - CREATE STATEMENTS (sql/schema.sql executed through SQLAlchemy)")
    script = read_sql("schema.sql")
    print("Executing sql/schema.sql (DROP ... IF EXISTS, then CREATE TABLE for 15 tables")
    print("with primary keys, foreign keys, NOT NULL, UNIQUE and CHECK constraints).")
    print("\nSQL (full contents of sql/schema.sql):")
    print(script.rstrip())
    with engine.begin() as conn:
        run_script(conn, script)
    with engine.connect() as conn:
        run(conn, """
SELECT tc.table_name,
       COUNT(*) FILTER (WHERE tc.constraint_type = 'PRIMARY KEY') AS pk,
       COUNT(*) FILTER (WHERE tc.constraint_type = 'FOREIGN KEY') AS fk,
       COUNT(*) FILTER (WHERE tc.constraint_type = 'UNIQUE')      AS uniq,
       COUNT(*) FILTER (WHERE tc.constraint_type = 'CHECK'
                          AND tc.constraint_name NOT LIKE '%_not_null') AS checks
FROM   information_schema.table_constraints tc
WHERE  tc.table_schema = 'public'
GROUP  BY tc.table_name
ORDER  BY tc.table_name""", caption="Created tables and their declared constraints")
        run(conn, """
SELECT conrelid::regclass AS table_name, conname AS constraint_name,
       pg_get_constraintdef(oid) AS definition
FROM   pg_constraint
WHERE  connamespace = 'public'::regnamespace AND contype IN ('c', 'u')
ORDER  BY conrelid::regclass::text, conname""", caption="CHECK and UNIQUE constraints")
        run(conn, """
SELECT indexname, indexdef FROM pg_indexes
WHERE  schemaname = 'public' AND indexname = 'uq_authorship_one_corresponding'""",
            caption="Partial unique index: at most one corresponding author per paper")


def task_2_insert(engine):
    banner("TASK 2 - INSERT STATEMENTS (sql/seed.sql executed through SQLAlchemy)")
    print("Executing sql/seed.sql (INSERT statements for all tables).")
    seed = read_sql("seed.sql")
    print("\nSQL (full contents of sql/seed.sql):")
    print(seed.rstrip())
    with engine.begin() as conn:
        run_script(conn, seed)
    with engine.connect() as conn:
        table_counts(conn)
    print("\nRestore this initial dataset at any time with:  python setup_db.py")


# ------------------------------------------------------------------ 3 Update
def task_3_1(engine):
    banner("TASK 3.1 - Update phone number of Arman Armanov (identified by email)")
    p = Q.DEFAULT_PARAMS["3.1"]
    check = "SELECT user_id, name, surname, email, contact_phone FROM app_user WHERE email = :email"
    with engine.connect() as conn:
        trans = conn.begin()
        run(conn, check, {"email": p["email"]}, caption="BEFORE")
        run(conn, Q.UPDATE_PHONE_BY_EMAIL, p, caption="UPDATE")
        run(conn, check, {"email": p["email"]}, caption="AFTER")
        trans.rollback()
        print("\nTransaction rolled back - seed data restored.")


def task_3_2(engine):
    banner("TASK 3.2 - Extend review deadlines: +7 days if city is Astana, +3 days otherwise (one UPDATE)")
    p = Q.DEFAULT_PARAMS["3.2"]
    check = "SELECT conference_id, acronym, city, review_deadline FROM conference ORDER BY conference_id"
    with engine.connect() as conn:
        trans = conn.begin()
        run(conn, check, caption="BEFORE")
        run(conn, Q.UPDATE_REVIEW_DEADLINES, p, caption="UPDATE (single conditional statement)")
        run(conn, check, caption="AFTER  (Astana: +7 days, other cities: +3 days)")
        trans.rollback()
        print("\nTransaction rolled back - seed data restored.")


# ------------------------------------------------------------------ 4 Delete
def task_4_1(engine):
    banner("TASK 4.1 - Delete withdrawn papers whose corresponding author is Amina Aminova")
    p = Q.DEFAULT_PARAMS["4.1"]
    target = """
SELECT p.paper_id, p.title, p.status, a.is_corresponding
FROM   paper p
JOIN   authorship a ON a.paper_id = p.paper_id
JOIN   app_user   u ON u.user_id = a.author_id
WHERE  u.email = :email
ORDER  BY p.paper_id"""
    dependents = """
SELECT 'authorship' AS child_table, COUNT(*) AS rows_for_papers_6_7 FROM authorship    WHERE paper_id = ANY(:ids)
UNION ALL SELECT 'paper_keyword', COUNT(*) FROM paper_keyword WHERE paper_id = ANY(:ids)
UNION ALL SELECT 'paper_version', COUNT(*) FROM paper_version WHERE paper_id = ANY(:ids)
UNION ALL SELECT 'review',        COUNT(*) FROM review        WHERE paper_id = ANY(:ids)"""
    keep_tables = ["app_user", "conference", "track", "paper", "paper_keyword",
                   "authorship", "paper_version", "review"]
    with engine.connect() as conn:
        trans = conn.begin()
        print("\nPapers linked to Amina (papers 6 and 7: withdrawn and corresponding -> deleted;")
        print("paper 9: accepted, and paper 10: withdrawn but Amina is NOT corresponding -> kept)")
        rows = run(conn, target, {"email": p["email"]}, caption="BEFORE - Amina's papers")
        ids = [r.paper_id for r in rows if r.status == "withdrawn" and r.is_corresponding]
        run(conn, dependents, {"ids": ids}, caption=f"BEFORE - dependent records of papers {ids}")
        table_counts(conn, keep_tables, caption="BEFORE - table row counts")
        run(conn, Q.DELETE_WITHDRAWN_BY_CORRESPONDING_EMAIL, p,
            caption="DELETE (authorship, keywords, versions and reviews removed by ON DELETE CASCADE, same transaction)")
        run(conn, target, {"email": p["email"]}, caption="AFTER - Amina's papers")
        run(conn, dependents, {"ids": ids}, caption=f"AFTER - dependent records of papers {ids}")
        table_counts(conn, keep_tables, caption="AFTER - table row counts (users, conferences, tracks unchanged)")
        trans.rollback()
        print("\nTransaction rolled back - seed data restored.")


def task_4_2(engine):
    banner("TASK 4.2 - Delete empty sessions of conferences held in Astana")
    p = Q.DEFAULT_PARAMS["4.2"]
    check = """
SELECT s.session_id, s.title, c.conference_id, c.city,
       (SELECT COUNT(*) FROM paper p WHERE p.session_id = s.session_id) AS paper_count
FROM   session s
JOIN   conference c ON c.conference_id = s.conference_id
ORDER  BY s.session_id"""
    with engine.connect() as conn:
        trans = conn.begin()
        run(conn, check, caption="BEFORE (sessions 2 and 5 are empty and in Astana)")
        run(conn, Q.DELETE_EMPTY_SESSIONS_IN_CITY, p, caption="DELETE")
        run(conn, check, caption="AFTER (nonempty session 1 and the Almaty session 4 are kept)")
        run(conn, "SELECT conference_id, acronym, city FROM conference ORDER BY conference_id",
            caption="AFTER - all conferences kept")
        trans.rollback()
        print("\nTransaction rolled back - seed data restored.")


# ------------------------------------------------------------------ 5-7 Queries
def run_query(engine, label, sql, params=None, note=None):
    banner(label)
    if note:
        print(note)
    with engine.connect() as conn:
        run(conn, sql, params)


def task_5_6_7(engine):
    P = Q.DEFAULT_PARAMS
    run_query(engine, "TASK 5.1 - Accepted papers with corresponding author, track and conference",
              Q.Q5_1_ACCEPTED_PAPERS, P["5.1"])
    run_query(engine, "TASK 5.2 - Papers whose abstract contains 'machine learning' (case-insensitive)",
              Q.Q5_2_ABSTRACT_PHRASE, P["5.2"])
    run_query(engine, "TASK 5.3 - Versions of a selected paper (paper_id = 1), highest version first",
              Q.Q5_3_PAPER_VERSIONS, P["5.3"])
    run_query(engine, "TASK 5.4 - Reviewers in conference 1's pool with expertise 'Databases' and >= 3 years",
              Q.Q5_4_POOL_REVIEWERS_WITH_EXPERTISE, P["5.4"])
    run_query(engine, "TASK 6.1 - Per track: distinct papers and distinct authors (empty tracks show 0)",
              Q.Q6_1_TRACK_STATS)
    run_query(engine, "TASK 6.2 - Per reviewer: completed reviews and average overall score",
              Q.Q6_2_REVIEWER_STATS)
    run_query(engine, "TASK 6.3 - Per conference: total papers, accepted papers, average review score",
              Q.Q6_3_CONFERENCE_STATS, P["6.3"])
    run_query(engine, "TASK 6.4 - Reviewers with more completed reviews than the average per reviewer",
              Q.Q6_4_ABOVE_AVERAGE_REVIEWERS,
              note="Average includes reviewers with zero reviews (CTE over all reviewers).")
    run_query(engine, "TASK 7 - Acceptance rate per conference (derived attribute)",
              Q.Q7_ACCEPTANCE_RATE, P["7"],
              note="Rate = 100.0 * accepted / (accepted + rejected); NULL when there are none.")


# ------------------------------------------------------------------ 8 View
def task_8_view(engine):
    banner("TASK 8 - VIEW accepted_paper_schedule")
    ddl = read_sql("view.sql")
    print("SQL:")
    print("    " + ddl.strip().replace("\n", "\n    "))
    with engine.begin() as conn:
        run_script(conn, ddl)
    print("View created.")
    with engine.connect() as conn:
        run(conn, Q.Q8_VIEW_SCHEDULE, caption="Query the view")
        run(conn, """
SELECT p.paper_id, p.title, p.session_id
FROM   paper p
WHERE  p.status = 'accepted' AND p.session_id IS NULL""",
            caption="Check: accepted paper(s) without a session - these do NOT appear in the view")
        run(conn, """
SELECT table_name, table_type FROM information_schema.tables
WHERE  table_schema = 'public' AND table_name = 'accepted_paper_schedule'""",
            caption="Check: stored as a VIEW, not as a table")


def verify_seed_restored(engine):
    banner("FINAL CHECK - database still holds the original seed dataset")
    with engine.connect() as conn:
        table_counts(conn)
        run(conn, """
SELECT (SELECT contact_phone FROM app_user WHERE email = 'arman.armanov@example.com') AS arman_phone,
       (SELECT review_deadline FROM conference WHERE conference_id = 1)               AS conf1_review_deadline,
       (SELECT COUNT(*) FROM paper WHERE status = 'withdrawn')                         AS withdrawn_papers,
       (SELECT COUNT(*) FROM session)                                                  AS sessions""")


def main():
    engine = get_engine()
    task_1_create(engine)
    task_2_insert(engine)
    task_3_1(engine)
    task_3_2(engine)
    task_4_1(engine)
    task_4_2(engine)
    task_5_6_7(engine)
    task_8_view(engine)
    verify_seed_restored(engine)


if __name__ == "__main__":
    main()
