"""Create the schema, load the seed data and create the view.

Usage:   python setup_db.py
Running it again restores the initial dataset (all tables are dropped first).
"""
from sqlalchemy import text

from db_config import get_engine, reset_database

TABLES = [
    "app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
    "conference", "conference_host_institution", "reviewer_pool", "track", "session",
    "paper", "paper_keyword", "authorship", "paper_version", "review",
]

if __name__ == "__main__":
    engine = get_engine()
    reset_database(engine)
    with engine.connect() as conn:
        for t in TABLES:
            n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
            print(f"{t:<30}{n:>5}")
    print("Database restored to the initial seed dataset.")
