-- Part 2, task 8: one row per paper assigned to a session.
-- Accepted papers without a session do not appear (inner join to session).
CREATE OR REPLACE VIEW accepted_paper_schedule AS
SELECT p.paper_id,
       p.title                              AS paper_title,
       c.conference_id,
       c.acronym                            AS conference_acronym,
       t.name                               AS track_name,
       s.session_id,
       s.title                              AS session_title,
       s.session_date,
       s.start_time,
       s.end_time,
       s.room                               AS room_label,
       ch.name || ' ' || ch.surname         AS chair_full_name,
       ca.name || ' ' || ca.surname         AS corresponding_author_full_name,
       ca.email                             AS corresponding_author_email
FROM paper p
JOIN session    s  ON s.session_id     = p.session_id
JOIN conference c  ON c.conference_id  = s.conference_id
JOIN track      t  ON t.track_id       = p.track_id
JOIN app_user   ch ON ch.user_id       = s.chair_id
LEFT JOIN authorship a  ON a.paper_id  = p.paper_id AND a.is_corresponding
LEFT JOIN app_user   ca ON ca.user_id  = a.author_id;
