-- Verifies that the sample data satisfies every Assignment 1 business rule.
-- Every violation count must be 0.
SELECT 'user is neither author nor reviewer' AS rule, COUNT(*) AS violations
FROM app_user u
WHERE NOT EXISTS (SELECT 1 FROM author a WHERE a.user_id = u.user_id)
  AND NOT EXISTS (SELECT 1 FROM reviewer r WHERE r.user_id = u.user_id)
UNION ALL
SELECT 'author without research area', COUNT(*) FROM author a
WHERE NOT EXISTS (SELECT 1 FROM author_research_area x WHERE x.author_id = a.user_id)
UNION ALL
SELECT 'reviewer without expertise area', COUNT(*) FROM reviewer r
WHERE NOT EXISTS (SELECT 1 FROM reviewer_expertise x WHERE x.reviewer_id = r.user_id)
UNION ALL
SELECT 'conference without host institution', COUNT(*) FROM conference c
WHERE NOT EXISTS (SELECT 1 FROM conference_host_institution x WHERE x.conference_id = c.conference_id)
UNION ALL
SELECT 'conference without track', COUNT(*) FROM conference c
WHERE NOT EXISTS (SELECT 1 FROM track t WHERE t.conference_id = c.conference_id)
UNION ALL
SELECT 'conference with empty reviewer pool', COUNT(*) FROM conference c
WHERE NOT EXISTS (SELECT 1 FROM reviewer_pool x WHERE x.conference_id = c.conference_id)
UNION ALL
SELECT 'paper without author', COUNT(*) FROM paper p
WHERE NOT EXISTS (SELECT 1 FROM authorship a WHERE a.paper_id = p.paper_id)
UNION ALL
SELECT 'paper without exactly one corresponding author', COUNT(*) FROM paper p
WHERE (SELECT COUNT(*) FROM authorship a WHERE a.paper_id = p.paper_id AND a.is_corresponding) <> 1
UNION ALL
SELECT 'paper without version', COUNT(*) FROM paper p
WHERE NOT EXISTS (SELECT 1 FROM paper_version v WHERE v.paper_id = p.paper_id)
UNION ALL
SELECT 'paper without keyword', COUNT(*) FROM paper p
WHERE NOT EXISTS (SELECT 1 FROM paper_keyword k WHERE k.paper_id = p.paper_id)
UNION ALL
SELECT 'self-review', COUNT(*) FROM review rv
JOIN authorship a ON a.paper_id = rv.paper_id AND a.author_id = rv.reviewer_id
UNION ALL
SELECT 'scheduled paper not accepted', COUNT(*) FROM paper p
WHERE p.session_id IS NOT NULL AND p.status <> 'accepted'
UNION ALL
SELECT 'paper track and session in different conferences', COUNT(*) FROM paper p
JOIN track t ON t.track_id = p.track_id
JOIN session s ON s.session_id = p.session_id
WHERE t.conference_id <> s.conference_id
UNION ALL
SELECT 'coordinator not in conference pool', COUNT(*) FROM track t
WHERE NOT EXISTS (SELECT 1 FROM reviewer_pool x WHERE x.conference_id = t.conference_id AND x.reviewer_id = t.coordinator_id)
UNION ALL
SELECT 'chair not in conference pool', COUNT(*) FROM session s
WHERE NOT EXISTS (SELECT 1 FROM reviewer_pool x WHERE x.conference_id = s.conference_id AND x.reviewer_id = s.chair_id);
