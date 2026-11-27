"""Part 3 - Administrative web application (Flask + SQLAlchemy Core, PostgreSQL).

Run locally:
    export DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/confdb
    flask --app app run            # or: gunicorn app:app

On first start, if the tables do not exist yet, the schema, seed data and view
are created automatically. To restore the initial seed dataset run: python setup_db.py

Web CRUD: users, papers (with authorship, keywords, versions), reviews, sessions.
Conferences and tracks are read-only (loaded by the seed script).

Required application checks (see README):
  1. Self-review prevention  -> save_review(), author_add()
  2. Session-assignment check -> check_session_assignment(), used when saving a
     paper (status / track / session) and when changing a session's conference
     (save_session).
"""
import datetime
import os

from flask import Flask, flash, redirect, render_template, request, url_for
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db_config import get_engine, read_sql, reset_database, run_script

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret-key")
engine = get_engine()

STATUSES = ["submitted", "under review", "accepted", "rejected", "withdrawn"]


class ValidationError(Exception):
    """Raised by application-level checks; the surrounding transaction rolls back."""


# --------------------------------------------------------------------------- db helpers
def rows(sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).mappings().all()


def first(sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).mappings().first()


def ensure_database():
    """Create schema + seed + view on first start (empty database)."""
    with engine.connect() as conn:
        has_tables = conn.execute(text("SELECT to_regclass('public.app_user') IS NOT NULL")).scalar()
        has_view = conn.execute(text("SELECT to_regclass('public.accepted_paper_schedule') IS NOT NULL")).scalar()
    if not has_tables:
        reset_database(engine)
    elif not has_view:
        with engine.begin() as conn:
            run_script(conn, read_sql("view.sql"))


CONSTRAINT_MESSAGES = {
    "uq_app_user_email": "This email address is already registered.",
    "uq_author_orcid": "This ORCID is already used by another author.",
    "uq_conference_acronym": "Another conference already uses this acronym.",
    "ck_conference_dates": "The conference end date cannot be earlier than its start date.",
    "ck_session_times": "The session end time must be later than its start time.",
    "ck_reviewer_years_nonnegative": "Years of reviewing experience cannot be negative.",
    "ck_paper_status": "Invalid paper status.",
    "ck_review_score": "The overall score must be an integer from 1 to 5.",
    "ck_review_recommendation": "The recommendation must be accept or reject.",
    "ck_authorship_position_positive": "The author position must be a positive integer.",
    "ck_version_no_positive": "The version number must be a positive integer.",
    "uq_authorship_position": "Another author of this paper already has that position.",
    "pk_authorship": "This user is already an author of this paper.",
    "uq_authorship_one_corresponding": "A paper can have only one corresponding author.",
    "uq_review_paper_reviewer": "This reviewer has already submitted a review for this paper.",
    "pk_paper_version": "This version number already exists for this paper.",
    "fk_track_coordinator_in_pool": "A track coordinator must belong to the reviewer pool of the track's "
                                    "conference (a coordinator cannot be removed from that pool).",
    "fk_session_chair_in_pool": "A session chair must belong to the reviewer pool of the session's "
                                "conference (a chair cannot be removed from that pool).",
    "fk_authorship_author": "This user is still an author of one or more papers.",
    "fk_review_reviewer": "This reviewer still has completed reviews.",
    "fk_track_coordinator": "This reviewer still coordinates one or more tracks.",
    "fk_session_chair": "This reviewer still chairs one or more sessions.",
    "fk_track_conference": "The conference still has tracks; delete them first.",
    "fk_session_conference": "The conference still has sessions; delete them first.",
    "fk_paper_track": "The track still contains papers; move or delete them first.",
}


def db_error_message(e):
    orig = getattr(e, "orig", None)
    diag = getattr(orig, "diag", None)
    name = getattr(diag, "constraint_name", None)
    if name in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[name]
    primary = getattr(diag, "message_primary", None) or str(orig or e).splitlines()[0]
    return f"The database rejected the change: {primary}"


def report_error(e):
    flash(str(e) if isinstance(e, ValidationError) else db_error_message(e), "error")


# --------------------------------------------------------------------------- form helpers
def f_str(name, label=None, required=False):
    v = (request.form.get(name) or "").strip()
    if required and not v:
        raise ValidationError(f"{label or name} is required.")
    return v or None


def f_int(name, label=None, required=False):
    v = f_str(name, label, required)
    if v is None:
        return None
    try:
        return int(v)
    except ValueError:
        raise ValidationError(f"{label or name} must be an integer.")


def f_labels(name):
    """Multivalued labels entered one per line -> ordered, de-duplicated list."""
    seen, out = set(), []
    for line in (request.form.get(name) or "").splitlines():
        v = line.strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out


def form_value(v):
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%dT%H:%M")
    if isinstance(v, datetime.time):
        return v.strftime("%H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    return v


def posted_values(fields):
    vals = {}
    for f in fields:
        if f["type"] == "checklist":
            vals[f["name"]] = request.form.getlist(f["name"])
        elif f["type"] == "checkbox":
            vals[f["name"]] = bool(request.form.get(f["name"]))
        else:
            vals[f["name"]] = request.form.get(f["name"], "")
    return vals


def F(name, label, type="text", required=False, options=None, help=None, **extra):
    d = {"name": name, "label": label, "type": type, "required": required,
         "options": options or [], "help": help}
    d.update(extra)
    return d


def render_form(title, fields, values, cancel_url, status=200):
    return render_template("form.html", title=title, fields=fields, values=values,
                           cancel_url=cancel_url), status


def reviewer_options():
    return [(r["user_id"], f'{r["full_name"]} (#{r["user_id"]})') for r in rows(
        """SELECT r.user_id, u.name || ' ' || u.surname AS full_name
           FROM reviewer r JOIN app_user u ON u.user_id = r.user_id ORDER BY u.surname, u.name""")]


def author_options():
    return [(r["user_id"], f'{r["full_name"]} (#{r["user_id"]})') for r in rows(
        """SELECT a.user_id, u.name || ' ' || u.surname AS full_name
           FROM author a JOIN app_user u ON u.user_id = a.user_id ORDER BY u.surname, u.name""")]


def conference_options():
    return [(r["conference_id"], r["acronym"]) for r in
            rows("SELECT conference_id, acronym FROM conference ORDER BY conference_id")]


def track_options():
    return [(r["track_id"], f'{r["acronym"]} / {r["name"]}') for r in rows(
        """SELECT t.track_id, t.name, c.acronym FROM track t
           JOIN conference c ON c.conference_id = t.conference_id ORDER BY c.conference_id, t.track_id""")]


def session_options():
    return [(r["session_id"], f'{r["acronym"]} / #{r["session_id"]} {r["title"]} ({r["session_date"]})')
            for r in rows("""SELECT s.session_id, s.title, s.session_date, c.acronym FROM session s
                             JOIN conference c ON c.conference_id = s.conference_id
                             ORDER BY c.conference_id, s.session_date, s.start_time""")]


def paper_options():
    return [(r["paper_id"], f'#{r["paper_id"]} {r["title"]} [{r["status"]}]')
            for r in rows("SELECT paper_id, title, status FROM paper ORDER BY paper_id")]


# --------------------------------------------------------------------------- application checks
def check_session_assignment(conn, status, track_id, session_id):
    """Required check 2: a scheduled paper must be accepted, and its track and
    session must belong to the same conference."""
    if session_id is None:
        return
    if status != "accepted":
        raise ValidationError(
            f"Only accepted papers can be assigned to a session (status is '{status}'). "
            "Clear the session first, or keep the status 'accepted'.")
    r = conn.execute(text("""
        SELECT t.conference_id AS track_conf, s.conference_id AS session_conf
        FROM track t, session s WHERE t.track_id = :t AND s.session_id = :s"""),
        {"t": track_id, "s": session_id}).mappings().first()
    if r is None:
        raise ValidationError("Unknown track or session.")
    if r["track_conf"] != r["session_conf"]:
        raise ValidationError(
            f"The paper's track belongs to conference {r['track_conf']} but the session belongs to "
            f"conference {r['session_conf']}. A paper can only be scheduled in a session of its own conference.")


def check_not_self_review(conn, paper_id, reviewer_id):
    """Required check 1: a reviewer may not review a paper they authored."""
    authored = conn.execute(text(
        "SELECT 1 FROM authorship WHERE paper_id = :p AND author_id = :r"),
        {"p": paper_id, "r": reviewer_id}).first()
    if authored:
        raise ValidationError("Self-review rejected: this reviewer is an author of the paper.")


def check_in_pool(conn, conference_id, reviewer_id, role):
    ok = conn.execute(text(
        "SELECT 1 FROM reviewer_pool WHERE conference_id = :c AND reviewer_id = :r"),
        {"c": conference_id, "r": reviewer_id}).first()
    if not ok:
        raise ValidationError(f"The {role} must belong to the reviewer pool of conference {conference_id}.")


# --------------------------------------------------------------------------- dashboard
TABLES = ["app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
          "conference", "conference_host_institution", "reviewer_pool", "track", "session",
          "paper", "paper_keyword", "authorship", "paper_version", "review"]


@app.route("/")
def index():
    sql = " UNION ALL ".join(f"SELECT '{t}' AS table_name, COUNT(*) AS row_count FROM {t}" for t in TABLES)
    return render_template("index.html", counts=rows(sql))


# --------------------------------------------------------------------------- users
def user_fields():
    return [
        F("name", "Name", required=True), F("surname", "Surname", required=True),
        F("email", "Email", "email", required=True), F("affiliation", "Affiliation", required=True),
        F("country", "Country", required=True), F("contact_phone", "Contact phone", required=True),
        F("is_author", "Author role", "checkbox"),
        F("orcid", "ORCID (optional, authors only)"),
        F("research_areas", "Research areas (authors, one per line)", "labels"),
        F("is_reviewer", "Reviewer role", "checkbox"),
        F("years_experience", "Years of reviewing experience (reviewers)", "number", min=0),
        F("expertise_areas", "Expertise areas (reviewers, one per line)", "labels"),
    ]


@app.route("/users")
def users():
    data = rows("""
        SELECT u.user_id, u.name || ' ' || u.surname AS full_name, u.email, u.affiliation, u.country,
               u.contact_phone,
               CONCAT_WS(', ', CASE WHEN a.user_id IS NOT NULL THEN 'author' END,
                               CASE WHEN r.user_id IS NOT NULL THEN 'reviewer' END) AS roles,
               (SELECT string_agg(research_area, '; ' ORDER BY research_area)
                FROM author_research_area x WHERE x.author_id = u.user_id) AS research_areas,
               (SELECT string_agg(expertise_area, '; ' ORDER BY expertise_area)
                FROM reviewer_expertise x WHERE x.reviewer_id = u.user_id) AS expertise,
               r.years_experience
        FROM app_user u
        LEFT JOIN author a ON a.user_id = u.user_id
        LEFT JOIN reviewer r ON r.user_id = u.user_id
        ORDER BY u.user_id""")
    cols = [("user_id", "ID"), ("full_name", "Name"), ("email", "Email"), ("affiliation", "Affiliation"),
            ("country", "Country"), ("contact_phone", "Phone"), ("roles", "Roles"),
            ("research_areas", "Research areas"), ("expertise", "Expertise"), ("years_experience", "Years")]
    return render_template("list.html", title="Users", columns=cols, rows=data, id_key="user_id",
                           new_url=url_for("user_new"), edit_endpoint="user_edit",
                           delete_endpoint="user_delete")


def load_user_values(uid):
    u = first("""SELECT u.*, a.user_id IS NOT NULL AS is_author, a.orcid,
                        r.user_id IS NOT NULL AS is_reviewer, r.years_experience
                 FROM app_user u LEFT JOIN author a ON a.user_id = u.user_id
                 LEFT JOIN reviewer r ON r.user_id = u.user_id WHERE u.user_id = :id""", id=uid)
    if u is None:
        return None
    v = dict(u)
    v["research_areas"] = "\n".join(r["research_area"] for r in rows(
        "SELECT research_area FROM author_research_area WHERE author_id = :id ORDER BY 1", id=uid))
    v["expertise_areas"] = "\n".join(r["expertise_area"] for r in rows(
        "SELECT expertise_area FROM reviewer_expertise WHERE reviewer_id = :id ORDER BY 1", id=uid))
    return v


def save_user(uid=None):
    p = {k: f_str(k, lbl, True) for k, lbl in [("name", "Name"), ("surname", "Surname"), ("email", "Email"),
                                                ("affiliation", "Affiliation"), ("country", "Country"),
                                                ("contact_phone", "Contact phone")]}
    is_author, is_reviewer = bool(request.form.get("is_author")), bool(request.form.get("is_reviewer"))
    if not (is_author or is_reviewer):
        raise ValidationError("Every user must be an author, a reviewer, or both.")
    areas, expertise = f_labels("research_areas"), f_labels("expertise_areas")
    orcid = f_str("orcid")
    years = f_int("years_experience", "Years of reviewing experience")
    if is_author and not areas:
        raise ValidationError("An author needs at least one research area.")
    if is_reviewer and not expertise:
        raise ValidationError("A reviewer needs at least one expertise area.")
    if is_reviewer and years is None:
        raise ValidationError("A reviewer needs the number of years of reviewing experience.")

    with engine.begin() as conn:
        if uid is None:
            uid = conn.execute(text("""
                INSERT INTO app_user (name, surname, email, affiliation, country, contact_phone)
                VALUES (:name, :surname, :email, :affiliation, :country, :contact_phone)
                RETURNING user_id"""), p).scalar_one()
        else:
            conn.execute(text("""
                UPDATE app_user SET name = :name, surname = :surname, email = :email,
                       affiliation = :affiliation, country = :country, contact_phone = :contact_phone
                WHERE user_id = :id"""), {**p, "id": uid})
        if is_author:
            conn.execute(text("""INSERT INTO author (user_id, orcid) VALUES (:id, :orcid)
                                 ON CONFLICT (user_id) DO UPDATE SET orcid = EXCLUDED.orcid"""),
                         {"id": uid, "orcid": orcid})
            conn.execute(text("DELETE FROM author_research_area WHERE author_id = :id"), {"id": uid})
            for a in areas:
                conn.execute(text("INSERT INTO author_research_area VALUES (:id, :a)"), {"id": uid, "a": a})
        else:
            conn.execute(text("DELETE FROM author WHERE user_id = :id"), {"id": uid})
        if is_reviewer:
            conn.execute(text("""INSERT INTO reviewer (user_id, years_experience) VALUES (:id, :y)
                                 ON CONFLICT (user_id) DO UPDATE SET years_experience = EXCLUDED.years_experience"""),
                         {"id": uid, "y": years})
            conn.execute(text("DELETE FROM reviewer_expertise WHERE reviewer_id = :id"), {"id": uid})
            for x in expertise:
                conn.execute(text("INSERT INTO reviewer_expertise VALUES (:id, :x)"), {"id": uid, "x": x})
        else:
            conn.execute(text("DELETE FROM reviewer WHERE user_id = :id"), {"id": uid})
    return uid


@app.route("/users/new", methods=["GET", "POST"])
def user_new():
    fields = user_fields()
    if request.method == "POST":
        try:
            save_user()
            flash("User created.", "success")
            return redirect(url_for("users"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form("New user", fields, posted_values(fields), url_for("users"), 400)
    return render_form("New user", fields, {"is_author": True}, url_for("users"))


@app.route("/users/<int:uid>/edit", methods=["GET", "POST"])
def user_edit(uid):
    fields = user_fields()
    if request.method == "POST":
        try:
            save_user(uid)
            flash("User updated.", "success")
            return redirect(url_for("users"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form(f"Edit user #{uid}", fields, posted_values(fields), url_for("users"), 400)
    v = load_user_values(uid)
    if v is None:
        flash("User not found.", "error")
        return redirect(url_for("users"))
    return render_form(f"Edit user #{uid}", fields, {k: form_value(x) for k, x in v.items()}, url_for("users"))


@app.post("/users/<int:uid>/delete")
def user_delete(uid):
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM app_user WHERE user_id = :id"), {"id": uid})
        flash(f"User #{uid} deleted.", "success")
    except DBAPIError as e:
        report_error(e)
    return redirect(url_for("users"))


# --------------------------------------------------------------------------- conferences and tracks (read-only)
# Conferences, tracks, reviewer pools, host institutions and area labels are loaded by the
# seed script (sql/seed.sql). The web app only lists them and uses them in selection lists.
@app.route("/conferences")
def conferences():
    data = rows("""
        SELECT c.conference_id, c.acronym, c.name, c.city, c.country, c.start_date, c.end_date,
               c.paper_deadline, c.review_deadline,
               (SELECT string_agg(institution_name, '; ' ORDER BY institution_name)
                FROM conference_host_institution h WHERE h.conference_id = c.conference_id) AS hosts,
               (SELECT string_agg(u.name || ' ' || u.surname, '; ' ORDER BY u.surname)
                FROM reviewer_pool rp JOIN app_user u ON u.user_id = rp.reviewer_id
                WHERE rp.conference_id = c.conference_id) AS reviewer_pool
        FROM conference c ORDER BY c.conference_id""")
    cols = [("conference_id", "ID"), ("acronym", "Acronym"), ("name", "Name"), ("city", "City"),
            ("country", "Country"), ("start_date", "Start"), ("end_date", "End"),
            ("paper_deadline", "Paper deadline"), ("review_deadline", "Review deadline"),
            ("hosts", "Host institutions"), ("reviewer_pool", "Reviewer pool")]
    return render_template("list.html", title="Conferences (read-only)", columns=cols, rows=data)


@app.route("/tracks")
def tracks():
    data = rows("""
        SELECT t.track_id, c.acronym, t.name, t.research_area,
               u.name || ' ' || u.surname AS coordinator,
               (SELECT COUNT(*) FROM paper p WHERE p.track_id = t.track_id) AS papers
        FROM track t JOIN conference c ON c.conference_id = t.conference_id
        JOIN app_user u ON u.user_id = t.coordinator_id ORDER BY t.track_id""")
    cols = [("track_id", "ID"), ("acronym", "Conference"), ("name", "Name"),
            ("research_area", "Research area"), ("coordinator", "Coordinator"), ("papers", "Papers")]
    return render_template("list.html", title="Tracks (read-only)", columns=cols, rows=data)


# --------------------------------------------------------------------------- sessions
def session_fields():
    return [
        F("conference_id", "Conference", "select", True, conference_options()),
        F("title", "Title", required=True), F("session_date", "Date", "date", required=True),
        F("start_time", "Start time", "time", required=True), F("end_time", "End time", "time", required=True),
        F("room", "Room label", required=True),
        F("chair_id", "Chair", "select", True, reviewer_options(),
          help="Must be in the reviewer pool of the selected conference."),
    ]


@app.route("/sessions")
def sessions():
    data = rows("""
        SELECT s.session_id, c.acronym, s.title, s.session_date, s.start_time, s.end_time, s.room,
               u.name || ' ' || u.surname AS chair,
               (SELECT string_agg('#' || p.paper_id, ', ' ORDER BY p.paper_id)
                FROM paper p WHERE p.session_id = s.session_id) AS papers
        FROM session s JOIN conference c ON c.conference_id = s.conference_id
        JOIN app_user u ON u.user_id = s.chair_id
        ORDER BY c.conference_id, s.session_date, s.start_time""")
    cols = [("session_id", "ID"), ("acronym", "Conference"), ("title", "Title"), ("session_date", "Date"),
            ("start_time", "Start"), ("end_time", "End"), ("room", "Room"), ("chair", "Chair"),
            ("papers", "Papers")]
    return render_template("list.html", title="Sessions", columns=cols, rows=data, id_key="session_id",
                           new_url=url_for("session_new"), edit_endpoint="session_edit",
                           delete_endpoint="session_delete")


def save_session(sid=None):
    p = {"conference_id": f_int("conference_id", "Conference", True), "title": f_str("title", "Title", True),
         "session_date": f_str("session_date", "Date", True), "start_time": f_str("start_time", "Start time", True),
         "end_time": f_str("end_time", "End time", True), "room": f_str("room", "Room", True),
         "chair_id": f_int("chair_id", "Chair", True)}
    if p["end_time"] <= p["start_time"]:
        raise ValidationError("The session end time must be later than its start time.")
    with engine.begin() as conn:
        check_in_pool(conn, p["conference_id"], p["chair_id"], "chair")
        if sid is None:
            conn.execute(text("""INSERT INTO session (conference_id, title, session_date, start_time, end_time,
                                                      room, chair_id)
                                 VALUES (:conference_id, :title, :session_date, :start_time, :end_time,
                                         :room, :chair_id)"""), p)
        else:
            # Check 2: changing the session's conference must not break assignments
            bad = [r[0] for r in conn.execute(text("""
                SELECT p.paper_id FROM paper p JOIN track t ON t.track_id = p.track_id
                WHERE p.session_id = :sid AND t.conference_id <> :cid"""),
                {"sid": sid, "cid": p["conference_id"]})]
            if bad:
                raise ValidationError(
                    f"Cannot move this session to conference {p['conference_id']}: assigned paper(s) {bad} "
                    "belong to tracks of another conference. Unassign them first.")
            conn.execute(text("""UPDATE session SET conference_id = :conference_id, title = :title,
                                 session_date = :session_date, start_time = :start_time, end_time = :end_time,
                                 room = :room, chair_id = :chair_id WHERE session_id = :id"""), {**p, "id": sid})


@app.route("/sessions/new", methods=["GET", "POST"])
def session_new():
    fields = session_fields()
    if request.method == "POST":
        try:
            save_session()
            flash("Session created.", "success")
            return redirect(url_for("sessions"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form("New session", fields, posted_values(fields), url_for("sessions"), 400)
    return render_form("New session", fields, {}, url_for("sessions"))


@app.route("/sessions/<int:sid>/edit", methods=["GET", "POST"])
def session_edit(sid):
    fields = session_fields()
    if request.method == "POST":
        try:
            save_session(sid)
            flash("Session updated.", "success")
            return redirect(url_for("sessions"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form(f"Edit session #{sid}", fields, posted_values(fields), url_for("sessions"), 400)
    s = first("SELECT * FROM session WHERE session_id = :id", id=sid)
    if s is None:
        flash("Session not found.", "error")
        return redirect(url_for("sessions"))
    return render_form(f"Edit session #{sid}", fields, {k: form_value(x) for k, x in dict(s).items()},
                       url_for("sessions"))


@app.post("/sessions/<int:sid>/delete")
def session_delete(sid):
    try:
        with engine.begin() as conn:
            n = conn.execute(text("SELECT COUNT(*) FROM paper WHERE session_id = :id"), {"id": sid}).scalar()
            conn.execute(text("DELETE FROM session WHERE session_id = :id"), {"id": sid})
        flash(f"Session #{sid} deleted" + (f"; {n} paper(s) unassigned." if n else "."), "success")
    except DBAPIError as e:
        report_error(e)
    return redirect(url_for("sessions"))


# --------------------------------------------------------------------------- papers
def paper_fields(new):
    fields = [
        F("track_id", "Track", "select", True, track_options()),
        F("title", "Title", required=True), F("abstract", "Abstract", "textarea", required=True),
        F("submission_date", "Submission date", "date", required=True),
        F("status", "Status", "select", True, [(s, s) for s in STATUSES]),
        F("session_id", "Session (accepted papers only)", "select", False, session_options(),
          help="Only accepted papers may be scheduled, and only in a session of the track's conference."),
        F("keywords", "Keywords (one per line)", "labels", required=True),
    ]
    if new:
        fields += [
            F("corresponding_author_id", "Corresponding author (position 1)", "select", True, author_options()),
            F("file_location", "File location of version 1", required=True,
              placeholder="/papers/P0013/v1.pdf"),
            F("note", "Version note (optional)"),
        ]
    return fields


@app.route("/papers")
def papers():
    data = rows("""
        SELECT p.paper_id, p.title, p.status, c.acronym, t.name AS track, p.session_id,
               u.name || ' ' || u.surname AS corresponding_author,
               (SELECT MAX(version_no) FROM paper_version v WHERE v.paper_id = p.paper_id) AS current_version,
               (SELECT COUNT(*) FROM review r WHERE r.paper_id = p.paper_id) AS reviews
        FROM paper p JOIN track t ON t.track_id = p.track_id
        JOIN conference c ON c.conference_id = t.conference_id
        LEFT JOIN authorship a ON a.paper_id = p.paper_id AND a.is_corresponding
        LEFT JOIN app_user u ON u.user_id = a.author_id
        ORDER BY p.paper_id""")
    cols = [("paper_id", "ID"), ("title", "Title"), ("status", "Status"), ("acronym", "Conference"),
            ("track", "Track"), ("session_id", "Session"), ("corresponding_author", "Corresponding author"),
            ("current_version", "Current version"), ("reviews", "Reviews")]
    return render_template("list.html", title="Papers", columns=cols, rows=data, id_key="paper_id",
                           new_url=url_for("paper_new"), view_endpoint="paper_detail",
                           edit_endpoint="paper_edit", delete_endpoint="paper_delete")


@app.route("/papers/new", methods=["GET", "POST"])
def paper_new():
    fields = paper_fields(True)
    if request.method == "POST":
        try:
            p = {"track_id": f_int("track_id", "Track", True), "title": f_str("title", "Title", True),
                 "abstract": f_str("abstract", "Abstract", True),
                 "submission_date": f_str("submission_date", "Submission date", True),
                 "status": f_str("status", "Status", True), "session_id": f_int("session_id")}
            keywords = f_labels("keywords")
            if not keywords:
                raise ValidationError("A paper needs at least one keyword.")
            author_id = f_int("corresponding_author_id", "Corresponding author", True)
            file_location = f_str("file_location", "File location", True)
            with engine.begin() as conn:
                check_session_assignment(conn, p["status"], p["track_id"], p["session_id"])
                pid = conn.execute(text("""
                    INSERT INTO paper (track_id, title, abstract, submission_date, status, session_id)
                    VALUES (:track_id, :title, :abstract, :submission_date, :status, :session_id)
                    RETURNING paper_id"""), p).scalar_one()
                for k in keywords:
                    conn.execute(text("INSERT INTO paper_keyword VALUES (:p, :k)"), {"p": pid, "k": k})
                conn.execute(text("""INSERT INTO authorship (paper_id, author_id, author_position, is_corresponding)
                                     VALUES (:p, :a, 1, TRUE)"""), {"p": pid, "a": author_id})
                conn.execute(text("""INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, note)
                                     VALUES (:p, 1, :f, LOCALTIMESTAMP(0), :n)"""),
                             {"p": pid, "f": file_location, "n": f_str("note")})
            flash(f"Paper #{pid} created with its first author and version 1.", "success")
            return redirect(url_for("paper_detail", id=pid))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form("New paper", fields, posted_values(fields), url_for("papers"), 400)
    return render_form("New paper", fields, {"status": "submitted",
                                            "submission_date": datetime.date.today().isoformat()},
                       url_for("papers"))


@app.route("/papers/<int:id>/edit", methods=["GET", "POST"])
def paper_edit(id):
    fields = paper_fields(False)
    title = f"Edit paper #{id}"
    if request.method == "POST":
        try:
            p = {"id": id, "track_id": f_int("track_id", "Track", True), "title": f_str("title", "Title", True),
                 "abstract": f_str("abstract", "Abstract", True),
                 "submission_date": f_str("submission_date", "Submission date", True),
                 "status": f_str("status", "Status", True), "session_id": f_int("session_id")}
            keywords = f_labels("keywords")
            if not keywords:
                raise ValidationError("A paper needs at least one keyword.")
            with engine.begin() as conn:
                # Check 2 runs on every change of status, track or session
                check_session_assignment(conn, p["status"], p["track_id"], p["session_id"])
                conn.execute(text("""
                    UPDATE paper SET track_id = :track_id, title = :title, abstract = :abstract,
                           submission_date = :submission_date, status = :status, session_id = :session_id
                    WHERE paper_id = :id"""), p)
                conn.execute(text("DELETE FROM paper_keyword WHERE paper_id = :id"), {"id": id})
                for k in keywords:
                    conn.execute(text("INSERT INTO paper_keyword VALUES (:p, :k)"), {"p": id, "k": k})
            flash("Paper updated.", "success")
            return redirect(url_for("paper_detail", id=id))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form(title, fields, posted_values(fields), url_for("paper_detail", id=id), 400)
    p = first("SELECT * FROM paper WHERE paper_id = :id", id=id)
    if p is None:
        flash("Paper not found.", "error")
        return redirect(url_for("papers"))
    v = {k: form_value(x) for k, x in dict(p).items()}
    v["keywords"] = "\n".join(r["keyword"] for r in rows(
        "SELECT keyword FROM paper_keyword WHERE paper_id = :id ORDER BY keyword", id=id))
    return render_form(title, fields, v, url_for("paper_detail", id=id))


@app.post("/papers/<int:id>/delete")
def paper_delete(id):
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM paper WHERE paper_id = :id"), {"id": id})
        flash(f"Paper #{id} deleted with its authorships, keywords, versions and reviews.", "success")
    except DBAPIError as e:
        report_error(e)
    return redirect(url_for("papers"))


@app.route("/papers/<int:id>")
def paper_detail(id):
    paper = first("""
        SELECT p.*, t.name AS track_name, c.conference_id, c.acronym, s.title AS session_title
        FROM paper p JOIN track t ON t.track_id = p.track_id
        JOIN conference c ON c.conference_id = t.conference_id
        LEFT JOIN session s ON s.session_id = p.session_id WHERE p.paper_id = :id""", id=id)
    if paper is None:
        flash("Paper not found.", "error")
        return redirect(url_for("papers"))
    authors = rows("""SELECT a.author_id, a.author_position, a.is_corresponding,
                             u.name || ' ' || u.surname AS full_name, u.email
                      FROM authorship a JOIN app_user u ON u.user_id = a.author_id
                      WHERE a.paper_id = :id ORDER BY a.author_position""", id=id)
    versions = rows("""SELECT version_no, file_location, uploaded_at, note FROM paper_version
                       WHERE paper_id = :id ORDER BY version_no DESC""", id=id)
    reviews = rows("""SELECT r.review_id, u.name || ' ' || u.surname AS reviewer, r.overall_score,
                             r.recommendation, r.submitted_on
                      FROM review r JOIN app_user u ON u.user_id = r.reviewer_id
                      WHERE r.paper_id = :id ORDER BY r.review_id""", id=id)
    keywords = [r["keyword"] for r in rows(
        "SELECT keyword FROM paper_keyword WHERE paper_id = :id ORDER BY keyword", id=id)]
    next_pos = max([a["author_position"] for a in authors], default=0) + 1
    next_ver = max([v["version_no"] for v in versions], default=0) + 1
    return render_template("paper_detail.html", paper=paper, authors=authors, versions=versions,
                           reviews=reviews, keywords=keywords, author_options=author_options(),
                           next_pos=next_pos, next_ver=next_ver,
                           now=datetime.datetime.now().strftime("%Y-%m-%dT%H:%M"))


# ---- authorship (changing a paper's authors re-runs the self-review check)
@app.post("/papers/<int:id>/authors/add")
def author_add(id):
    try:
        author_id = f_int("author_id", "Author", True)
        position = f_int("author_position", "Position", True)
        corresponding = bool(request.form.get("is_corresponding"))
        with engine.begin() as conn:
            # Check 1: adding an author who already reviewed this paper would create a self-review
            reviewed = conn.execute(text("SELECT 1 FROM review WHERE paper_id = :p AND reviewer_id = :a"),
                                    {"p": id, "a": author_id}).first()
            if reviewed:
                raise ValidationError("Rejected: this user has already reviewed the paper, so they cannot "
                                      "become one of its authors (self-review).")
            if corresponding:
                conn.execute(text("UPDATE authorship SET is_corresponding = FALSE WHERE paper_id = :p"), {"p": id})
            conn.execute(text("""INSERT INTO authorship (paper_id, author_id, author_position, is_corresponding)
                                 VALUES (:p, :a, :pos, :c)"""),
                         {"p": id, "a": author_id, "pos": position, "c": corresponding})
        flash("Author added.", "success")
    except (ValidationError, DBAPIError) as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


@app.post("/papers/<int:id>/authors/<int:aid>/position")
def author_position(id, aid):
    try:
        pos = f_int("author_position", "Position", True)
        with engine.begin() as conn:
            conn.execute(text("UPDATE authorship SET author_position = :pos WHERE paper_id = :p AND author_id = :a"),
                         {"pos": pos, "p": id, "a": aid})
        flash("Author position updated.", "success")
    except (ValidationError, DBAPIError) as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


@app.post("/papers/<int:id>/authors/<int:aid>/corresponding")
def author_corresponding(id, aid):
    try:
        with engine.begin() as conn:
            conn.execute(text("UPDATE authorship SET is_corresponding = FALSE WHERE paper_id = :p"), {"p": id})
            conn.execute(text("UPDATE authorship SET is_corresponding = TRUE WHERE paper_id = :p AND author_id = :a"),
                         {"p": id, "a": aid})
        flash("Corresponding author changed.", "success")
    except DBAPIError as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


@app.post("/papers/<int:id>/authors/<int:aid>/remove")
def author_remove(id, aid):
    try:
        with engine.begin() as conn:
            row = conn.execute(text("SELECT is_corresponding FROM authorship WHERE paper_id = :p AND author_id = :a"),
                               {"p": id, "a": aid}).first()
            total = conn.execute(text("SELECT COUNT(*) FROM authorship WHERE paper_id = :p"), {"p": id}).scalar()
            if row is None:
                raise ValidationError("This user is not an author of the paper.")
            if total <= 1:
                raise ValidationError("A paper must have at least one author.")
            if row[0]:
                raise ValidationError("Designate another corresponding author before removing this one.")
            conn.execute(text("DELETE FROM authorship WHERE paper_id = :p AND author_id = :a"), {"p": id, "a": aid})
        flash("Author removed.", "success")
    except (ValidationError, DBAPIError) as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


# ---- versions
@app.post("/papers/<int:id>/versions/add")
def version_add(id):
    try:
        p = {"p": id, "v": f_int("version_no", "Version number", True),
             "f": f_str("file_location", "File location", True),
             "u": f_str("uploaded_at", "Upload date and time", True), "n": f_str("note")}
        with engine.begin() as conn:
            conn.execute(text("""INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, note)
                                 VALUES (:p, :v, :f, :u, :n)"""), p)
        flash(f"Version {p['v']} added.", "success")
    except (ValidationError, DBAPIError) as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


@app.route("/papers/<int:id>/versions/<int:v>/edit", methods=["GET", "POST"])
def version_edit(id, v):
    """Update a version's file location, upload time and note (version_no is part of the key)."""
    fields = [
        F("version_no", "Version number (fixed: part of the key)", "number", readonly=True),
        F("file_location", "File location", required=True),
        F("uploaded_at", "Upload date and time", "datetime-local", required=True),
        F("note", "Note (optional)", "textarea"),
    ]
    title = f"Edit version {v} of paper #{id}"
    back = url_for("paper_detail", id=id)
    if request.method == "POST":
        try:
            p = {"p": id, "v": v, "f": f_str("file_location", "File location", True),
                 "u": f_str("uploaded_at", "Upload date and time", True), "n": f_str("note")}
            with engine.begin() as conn:
                n = conn.execute(text("""UPDATE paper_version SET file_location = :f, uploaded_at = :u, note = :n
                                         WHERE paper_id = :p AND version_no = :v"""), p).rowcount
                if n == 0:
                    raise ValidationError("This version does not exist.")
            flash(f"Version {v} updated.", "success")
            return redirect(back)
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            vals = posted_values(fields)
            vals["version_no"] = v
            return render_form(title, fields, vals, back, 400)
    row = first("SELECT * FROM paper_version WHERE paper_id = :p AND version_no = :v", p=id, v=v)
    if row is None:
        flash("Version not found.", "error")
        return redirect(back)
    return render_form(title, fields, {k: form_value(x) for k, x in dict(row).items()}, back)


@app.post("/papers/<int:id>/versions/<int:v>/delete")
def version_delete(id, v):
    try:
        with engine.begin() as conn:
            total = conn.execute(text("SELECT COUNT(*) FROM paper_version WHERE paper_id = :p"), {"p": id}).scalar()
            if total <= 1:
                raise ValidationError("A paper must keep at least one version.")
            conn.execute(text("DELETE FROM paper_version WHERE paper_id = :p AND version_no = :v"), {"p": id, "v": v})
        flash(f"Version {v} deleted.", "success")
    except (ValidationError, DBAPIError) as e:
        report_error(e)
    return redirect(url_for("paper_detail", id=id))


# --------------------------------------------------------------------------- reviews
def review_fields():
    return [
        F("paper_id", "Paper", "select", True, paper_options()),
        F("reviewer_id", "Reviewer", "select", True, reviewer_options(),
          help="A reviewer cannot review a paper they authored, and can review each paper once."),
        F("overall_score", "Overall score (1-5)", "number", True, min=1, max=5),
        F("recommendation", "Recommendation", "select", True, [("accept", "accept"), ("reject", "reject")]),
        F("comments_for_authors", "Comments for the authors", "textarea", True),
        F("confidential_comments", "Confidential comments (optional)", "textarea"),
        F("submitted_on", "Review submission date", "date", True),
    ]


@app.route("/reviews")
def reviews():
    data = rows("""
        SELECT r.review_id, r.paper_id, p.title, u.name || ' ' || u.surname AS reviewer,
               r.overall_score, r.recommendation, r.submitted_on
        FROM review r JOIN paper p ON p.paper_id = r.paper_id
        JOIN app_user u ON u.user_id = r.reviewer_id ORDER BY r.review_id""")
    cols = [("review_id", "ID"), ("paper_id", "Paper"), ("title", "Title"), ("reviewer", "Reviewer"),
            ("overall_score", "Score"), ("recommendation", "Recommendation"), ("submitted_on", "Submitted")]
    return render_template("list.html", title="Reviews (completed)", columns=cols, rows=data, id_key="review_id",
                           new_url=url_for("review_new"), edit_endpoint="review_edit",
                           delete_endpoint="review_delete")


def save_review(rid=None):
    p = {"paper_id": f_int("paper_id", "Paper", True), "reviewer_id": f_int("reviewer_id", "Reviewer", True),
         "overall_score": f_int("overall_score", "Overall score", True),
         "recommendation": f_str("recommendation", "Recommendation", True),
         "comments_for_authors": f_str("comments_for_authors", "Comments for the authors", True),
         "confidential_comments": f_str("confidential_comments"),
         "submitted_on": f_str("submitted_on", "Review submission date", True)}
    with engine.begin() as conn:
        check_not_self_review(conn, p["paper_id"], p["reviewer_id"])     # required check 1
        if rid is None:
            conn.execute(text("""
                INSERT INTO review (paper_id, reviewer_id, overall_score, recommendation, comments_for_authors,
                                    confidential_comments, submitted_on)
                VALUES (:paper_id, :reviewer_id, :overall_score, :recommendation, :comments_for_authors,
                        :confidential_comments, :submitted_on)"""), p)
        else:
            conn.execute(text("""
                UPDATE review SET paper_id = :paper_id, reviewer_id = :reviewer_id, overall_score = :overall_score,
                       recommendation = :recommendation, comments_for_authors = :comments_for_authors,
                       confidential_comments = :confidential_comments, submitted_on = :submitted_on
                WHERE review_id = :id"""), {**p, "id": rid})


@app.route("/reviews/new", methods=["GET", "POST"])
def review_new():
    fields = review_fields()
    if request.method == "POST":
        try:
            save_review()
            flash("Review saved.", "success")
            return redirect(url_for("reviews"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form("New review", fields, posted_values(fields), url_for("reviews"), 400)
    return render_form("New review", fields, {"paper_id": request.args.get("paper_id"),
                                             "submitted_on": datetime.date.today().isoformat()},
                       url_for("reviews"))


@app.route("/reviews/<int:rid>/edit", methods=["GET", "POST"])
def review_edit(rid):
    fields = review_fields()
    if request.method == "POST":
        try:
            save_review(rid)
            flash("Review updated.", "success")
            return redirect(url_for("reviews"))
        except (ValidationError, DBAPIError) as e:
            report_error(e)
            return render_form(f"Edit review #{rid}", fields, posted_values(fields), url_for("reviews"), 400)
    r = first("SELECT * FROM review WHERE review_id = :id", id=rid)
    if r is None:
        flash("Review not found.", "error")
        return redirect(url_for("reviews"))
    return render_form(f"Edit review #{rid}", fields, {k: form_value(x) for k, x in dict(r).items()},
                       url_for("reviews"))


@app.post("/reviews/<int:rid>/delete")
def review_delete(rid):
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM review WHERE review_id = :id"), {"id": rid})
        flash(f"Review #{rid} deleted.", "success")
    except DBAPIError as e:
        report_error(e)
    return redirect(url_for("reviews"))


@app.context_processor
def template_helpers():
    def record_url(endpoint, value):
        """url_for() for a route with a single integer argument, whatever its name."""
        rule = next(app.url_map.iter_rules(endpoint))
        return url_for(endpoint, **{next(iter(rule.arguments)): value})
    return {"record_url": record_url}


@app.template_filter("cell")
def cell(v):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.time):
        return v.strftime("%H:%M")
    return v


ensure_database()

if __name__ == "__main__":
    app.run(debug=True)
