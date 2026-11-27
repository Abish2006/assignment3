"""SQL for Part 2 tasks 3-8 (parameterized, executed through SQLAlchemy text()).

Shared by part2_operations.py and the web application's Reports page.
All filtering, joins and aggregation happen in the database.
"""

# ---------------------------------------------------------------- 3 Update
UPDATE_PHONE_BY_EMAIL = """
UPDATE app_user
SET    contact_phone = :phone
WHERE  email = :email
"""

UPDATE_REVIEW_DEADLINES = """
UPDATE conference
SET    review_deadline = review_deadline +
       CASE WHEN city = :city
            THEN make_interval(days => :city_days)
            ELSE make_interval(days => :other_days)
       END
"""

# ---------------------------------------------------------------- 4 Delete
DELETE_WITHDRAWN_BY_CORRESPONDING_EMAIL = """
DELETE FROM paper p
WHERE  p.status = :status
  AND  EXISTS (SELECT 1
               FROM   authorship a
               JOIN   app_user   u ON u.user_id = a.author_id
               WHERE  a.paper_id = p.paper_id
                 AND  a.is_corresponding
                 AND  u.email = :email)
RETURNING p.paper_id, p.title
"""

DELETE_EMPTY_SESSIONS_IN_CITY = """
DELETE FROM session s
WHERE  s.conference_id IN (SELECT c.conference_id
                           FROM   conference c
                           WHERE  c.city = :city)
  AND  NOT EXISTS (SELECT 1 FROM paper p WHERE p.session_id = s.session_id)
RETURNING s.session_id, s.conference_id, s.title
"""

# ---------------------------------------------------------------- 5 Simple queries
Q5_1_ACCEPTED_PAPERS = """
SELECT p.paper_id,
       p.title,
       u.name || ' ' || u.surname AS corresponding_author,
       u.email                    AS corresponding_email,
       t.name                     AS track_name,
       c.conference_id,
       c.acronym
FROM   paper      p
JOIN   track      t ON t.track_id = p.track_id
JOIN   conference c ON c.conference_id = t.conference_id
JOIN   authorship a ON a.paper_id = p.paper_id AND a.is_corresponding
JOIN   app_user   u ON u.user_id = a.author_id
WHERE  p.status = :status
ORDER  BY p.paper_id
"""

Q5_2_ABSTRACT_PHRASE = """
SELECT p.paper_id, p.title
FROM   paper p
WHERE  p.abstract ILIKE :pattern
ORDER  BY p.paper_id
"""

Q5_3_PAPER_VERSIONS = """
SELECT v.version_no, v.file_location, v.uploaded_at
FROM   paper_version v
WHERE  v.paper_id = :paper_id
ORDER  BY v.version_no DESC
"""

Q5_4_POOL_REVIEWERS_WITH_EXPERTISE = """
SELECT u.user_id                  AS reviewer_id,
       u.name || ' ' || u.surname AS full_name,
       u.email
FROM   reviewer_pool rp
JOIN   reviewer      r ON r.user_id = rp.reviewer_id
JOIN   app_user      u ON u.user_id = r.user_id
WHERE  rp.conference_id = :conference_id
  AND  r.years_experience >= :min_years
  AND  EXISTS (SELECT 1
               FROM   reviewer_expertise e
               WHERE  e.reviewer_id = r.user_id
                 AND  e.expertise_area = :expertise)
ORDER  BY u.user_id
"""

# ---------------------------------------------------------------- 6 Complex queries
Q6_1_TRACK_STATS = """
SELECT t.track_id,
       t.name                       AS track_name,
       t.conference_id,
       COUNT(DISTINCT p.paper_id)   AS paper_count,
       COUNT(DISTINCT a.author_id)  AS author_count
FROM   track t
LEFT   JOIN paper      p ON p.track_id = t.track_id
LEFT   JOIN authorship a ON a.paper_id = p.paper_id
GROUP  BY t.track_id, t.name, t.conference_id
ORDER  BY t.track_id
"""

Q6_2_REVIEWER_STATS = """
SELECT r.user_id                        AS reviewer_id,
       u.name || ' ' || u.surname       AS full_name,
       COUNT(rv.review_id)              AS review_count,
       ROUND(AVG(rv.overall_score), 2)  AS avg_overall_score
FROM   reviewer r
JOIN   app_user u  ON u.user_id = r.user_id
LEFT   JOIN review rv ON rv.reviewer_id = r.user_id
GROUP  BY r.user_id, u.name, u.surname
ORDER  BY r.user_id
"""

# Paper counts and review averages are aggregated separately so that a
# paper with several reviews is counted once.
Q6_3_CONFERENCE_STATS = """
WITH paper_stats AS (
    SELECT t.conference_id,
           COUNT(*)                                     AS total_papers,
           COUNT(*) FILTER (WHERE p.status = :accepted) AS accepted_papers
    FROM   paper p
    JOIN   track t ON t.track_id = p.track_id
    GROUP  BY t.conference_id
),
review_stats AS (
    SELECT t.conference_id,
           AVG(rv.overall_score) AS avg_score
    FROM   review rv
    JOIN   paper  p ON p.paper_id = rv.paper_id
    JOIN   track  t ON t.track_id = p.track_id
    GROUP  BY t.conference_id
)
SELECT c.conference_id,
       c.acronym,
       COALESCE(ps.total_papers, 0)    AS total_papers,
       COALESCE(ps.accepted_papers, 0) AS accepted_papers,
       ROUND(rs.avg_score, 2)          AS avg_overall_score
FROM   conference c
LEFT   JOIN paper_stats  ps ON ps.conference_id = c.conference_id
LEFT   JOIN review_stats rs ON rs.conference_id = c.conference_id
ORDER  BY c.conference_id
"""

Q6_4_ABOVE_AVERAGE_REVIEWERS = """
WITH per_reviewer AS (
    SELECT r.user_id, COUNT(rv.review_id) AS review_count
    FROM   reviewer r
    LEFT   JOIN review rv ON rv.reviewer_id = r.user_id
    GROUP  BY r.user_id
),
overall AS (
    SELECT AVG(review_count) AS avg_reviews FROM per_reviewer
)
SELECT pr.user_id                  AS reviewer_id,
       u.name || ' ' || u.surname  AS full_name,
       pr.review_count,
       ROUND(o.avg_reviews, 2)     AS overall_avg_reviews
FROM   per_reviewer pr
CROSS  JOIN overall o
JOIN   app_user u ON u.user_id = pr.user_id
WHERE  pr.review_count > o.avg_reviews
ORDER  BY pr.review_count DESC, pr.user_id
"""

# ---------------------------------------------------------------- 7 Derived attribute
Q7_ACCEPTANCE_RATE = """
SELECT c.conference_id,
       c.acronym,
       COUNT(p.paper_id) FILTER (WHERE p.status = :accepted) AS accepted_count,
       COUNT(p.paper_id) FILTER (WHERE p.status = :rejected) AS rejected_count,
       ROUND(100.0 * COUNT(p.paper_id) FILTER (WHERE p.status = :accepted)
             / NULLIF(COUNT(p.paper_id) FILTER (WHERE p.status IN (:accepted, :rejected)), 0),
             2) AS acceptance_rate_pct
FROM   conference c
LEFT   JOIN track t ON t.conference_id = c.conference_id
LEFT   JOIN paper p ON p.track_id = t.track_id
GROUP  BY c.conference_id, c.acronym
ORDER  BY c.conference_id
"""

# ---------------------------------------------------------------- 8 View
Q8_VIEW_SCHEDULE = """
SELECT *
FROM   accepted_paper_schedule
ORDER  BY conference_id, session_date, start_time, session_id, paper_id
"""

# Parameter values used for the demonstration (documented in README)
DEFAULT_PARAMS = {
    "3.1": {"phone": "+77773414141", "email": "arman.armanov@example.com"},
    "3.2": {"city": "Astana", "city_days": 7, "other_days": 3},
    "4.1": {"status": "withdrawn", "email": "amina.aminova@example.com"},
    "4.2": {"city": "Astana"},
    "5.1": {"status": "accepted"},
    "5.2": {"pattern": "%machine learning%"},
    "5.3": {"paper_id": 1},
    "5.4": {"conference_id": 1, "min_years": 3, "expertise": "Databases"},
    "6.3": {"accepted": "accepted"},
    "7":   {"accepted": "accepted", "rejected": "rejected"},
}
