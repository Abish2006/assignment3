"""Smoke tests for the web application and its required application checks.

Runs against the database in DATABASE_URL and RESETS it to the seed data.
Usage:  python tests/test_webapp.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text  # noqa: E402

import app as webapp  # noqa: E402
from db_config import reset_database  # noqa: E402

client = webapp.app.test_client()
engine = webapp.engine
passed = 0


def scalar(sql, **p):
    with engine.connect() as c:
        return c.execute(text(sql), p).scalar()


def check(name, cond):
    global passed
    if not cond:
        raise AssertionError(name)
    passed += 1
    print(f"PASS  {name}")


def post(url, data):
    return client.post(url, data=data, follow_redirects=True)


reset_database(engine)

# ---- every page renders
for url in ["/", "/users", "/users/new", "/users/1/edit", "/conferences", "/tracks", "/sessions",
            "/sessions/new", "/sessions/1/edit", "/papers", "/papers/new", "/papers/1",
            "/papers/1/edit", "/reviews", "/reviews/new", "/reviews/1/edit"]:
    r = client.get(url)
    check(f"GET {url} -> 200", r.status_code == 200)

review = {"overall_score": "4", "recommendation": "accept", "comments_for_authors": "ok",
          "confidential_comments": "", "submitted_on": "2026-07-01"}

# ---- Required check 1: self-review prevention
r = post("/reviews/new", {**review, "paper_id": "1", "reviewer_id": "1"})   # Arman authored paper 1
check("Self-review rejected when saving a review", b"Self-review rejected" in r.data
      and scalar("SELECT COUNT(*) FROM review WHERE paper_id=1 AND reviewer_id=1") == 0)
r = post("/reviews/1/edit", {**review, "paper_id": "1", "reviewer_id": "1"})
check("Self-review rejected when editing a review", b"Self-review rejected" in r.data)
r = post("/papers/1/authors/add", {"author_id": "5", "author_position": "3"})  # Timur reviewed paper 1
check("Adding an author who reviewed the paper is rejected", b"self-review" in r.data
      and scalar("SELECT COUNT(*) FROM authorship WHERE paper_id=1 AND author_id=5") == 0)
r = post("/reviews/new", {**review, "paper_id": "5", "reviewer_id": "3"})
check("Valid review is saved", scalar("SELECT COUNT(*) FROM review WHERE paper_id=5 AND reviewer_id=3") == 1)
r = post("/reviews/new", {**review, "paper_id": "5", "reviewer_id": "3"})
check("Second review by same reviewer rejected (UNIQUE)", b"already submitted a review" in r.data)
r = post("/reviews/new", {**review, "paper_id": "4", "reviewer_id": "4", "overall_score": "7"})
check("Score outside 1..5 rejected (CHECK)", b"integer from 1 to 5" in r.data)

# ---- Required check 2: session assignment
paper2 = {"track_id": "1", "title": "Index Selection for Hybrid Transactional and Analytical Workloads",
          "abstract": "x", "submission_date": "2026-04-15", "status": "accepted", "keywords": "HTAP"}
r = post("/papers/2/edit", {**paper2, "session_id": "3"})                    # session of conference 2
check("Assigning paper to a session of another conference rejected",
      b"only be scheduled in a session of its own conference" in r.data
      and scalar("SELECT session_id FROM paper WHERE paper_id=2") is None)
r = post("/papers/2/edit", {**paper2, "session_id": "1"})
check("Assigning accepted paper to a session of its conference succeeds",
      scalar("SELECT session_id FROM paper WHERE paper_id=2") == 1)
r = post("/papers/2/edit", {**paper2, "status": "withdrawn", "session_id": "1"})
check("Changing status of a scheduled paper away from accepted rejected",
      b"Only accepted papers" in r.data and scalar("SELECT status FROM paper WHERE paper_id=2") == "accepted")
r = post("/papers/2/edit", {**paper2, "track_id": "4", "session_id": "1"})  # track of conference 2
check("Changing track of a scheduled paper to another conference rejected",
      b"own conference" in r.data and scalar("SELECT track_id FROM paper WHERE paper_id=2") == 1)
r = post("/sessions/1/edit", {"conference_id": "2", "title": "Query Optimization I", "session_date": "2026-09-14",
                              "start_time": "10:00", "end_time": "11:30", "room": "Hall A", "chair_id": "5"})
check("Moving a session with assigned papers to another conference rejected",
      b"Cannot move this session" in r.data and scalar("SELECT conference_id FROM session WHERE session_id=1") == 1)

# ---- other rules
r = post("/users/new", {"name": "N", "surname": "S", "email": "n@example.com", "affiliation": "A",
                        "country": "KZ", "contact_phone": "1"})
check("User without a role rejected", b"author, a reviewer, or both" in r.data)
r = post("/users/new", {"name": "N", "surname": "S", "email": "arman.armanov@example.com", "affiliation": "A",
                        "country": "KZ", "contact_phone": "1", "is_author": "1", "research_areas": "Databases"})
check("Duplicate email rejected (UNIQUE)", b"already registered" in r.data)
r = post("/users/new", {"name": "New", "surname": "Person", "email": "new.person@example.com", "affiliation": "A",
                        "country": "KZ", "contact_phone": "1", "is_reviewer": "1", "years_experience": "2",
                        "expertise_areas": "Databases\nData Mining"})
check("New reviewer created with two expertise labels",
      scalar("SELECT COUNT(*) FROM reviewer_expertise x JOIN app_user u ON u.user_id=x.reviewer_id "
             "WHERE u.email='new.person@example.com'") == 2)
r = post("/sessions/new", {"conference_id": "3", "title": "Chair outside pool", "session_date": "2026-12-02",
                           "start_time": "11:00", "end_time": "12:00", "room": "R", "chair_id": "3"})
check("Session chair outside the conference pool rejected", b"must belong to the reviewer pool" in r.data)
r = post("/papers/new", {"track_id": "3", "title": "New Paper", "abstract": "about machine learning",
                         "submission_date": "2026-04-30", "status": "submitted", "keywords": "privacy",
                         "corresponding_author_id": "6", "file_location": "/papers/P0013/v1.pdf"})
pid = scalar("SELECT paper_id FROM paper WHERE title='New Paper'")
check("New paper created with author, keyword and version 1",
      pid is not None and scalar("SELECT COUNT(*) FROM authorship WHERE paper_id=:p AND is_corresponding", p=pid) == 1
      and scalar("SELECT COUNT(*) FROM paper_version WHERE paper_id=:p", p=pid) == 1)
r = post(f"/papers/{pid}/versions/add", {"version_no": "3", "file_location": "/papers/P0013/v3.pdf",
                                          "uploaded_at": "2026-05-02T10:00", "note": ""})
check("Version with a gap added", scalar("SELECT MAX(version_no) FROM paper_version WHERE paper_id=:p", p=pid) == 3)
check(f"GET /papers/{pid}/versions/3/edit -> 200", client.get(f"/papers/{pid}/versions/3/edit").status_code == 200)
r = post(f"/papers/{pid}/versions/3/edit", {"file_location": "/papers/P0013/v3-final.pdf",
                                             "uploaded_at": "2026-05-03T11:30", "note": "Final"})
check("Version file location and note updated",
      scalar("SELECT file_location FROM paper_version WHERE paper_id=:p AND version_no=3", p=pid)
      == "/papers/P0013/v3-final.pdf"
      and scalar("SELECT note FROM paper_version WHERE paper_id=:p AND version_no=3", p=pid) == "Final")
r = post(f"/papers/{pid}/versions/99/edit", {"file_location": "x", "uploaded_at": "2026-05-03T11:30", "note": ""})
check("Editing a non-existent version is rejected", b"does not exist" in r.data)
r = post(f"/papers/{pid}/authors/6/remove", {})
check("Removing the only author rejected", b"at least one author" in r.data)
r = post(f"/papers/{pid}/authors/add", {"author_id": "9", "author_position": "1"})
check("Duplicate author position rejected (UNIQUE)", b"already has that position" in r.data)
r = post(f"/papers/{pid}/authors/add", {"author_id": "9", "author_position": "2", "is_corresponding": "1"})
check("New corresponding author replaces the old one",
      scalar("SELECT author_id FROM authorship WHERE paper_id=:p AND is_corresponding", p=pid) == 9)
r = post(f"/papers/{pid}/delete", {})
check("Deleting a paper cascades to versions/authorship",
      scalar("SELECT COUNT(*) FROM paper_version WHERE paper_id=:p", p=pid) == 0
      and scalar("SELECT COUNT(*) FROM authorship WHERE paper_id=:p", p=pid) == 0)
r = post("/sessions/new", {"conference_id": "1", "title": "Bad", "session_date": "2026-09-15",
                           "start_time": "12:00", "end_time": "11:00", "room": "R", "chair_id": "3"})
check("Session ending before it starts rejected", b"end time must be later" in r.data)

reset_database(engine)
check("Seed data restored after the tests", scalar("SELECT COUNT(*) FROM review") == 18
      and scalar("SELECT COUNT(*) FROM app_user") == 12)

print(f"\nAll {passed} checks passed.")
