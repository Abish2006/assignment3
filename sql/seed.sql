-- =====================================================================
-- Part 1 - Sample data (fictional). Run after schema.sql.
-- Re-running schema.sql + seed.sql restores this exact initial dataset.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Users (12)
--   author only   : 2 Amina, 6 Dana, 9 Madina, 11 Kenji
--   reviewer only : 3 Daniyar, 4 Aigerim, 7 Yerlan, 10 Sanzhar, 12 Gulnara
--   both roles    : 1 Arman, 5 Timur, 8 Laura
-- ---------------------------------------------------------------------
INSERT INTO app_user (user_id, name, surname, email, affiliation, country, contact_phone) VALUES
 ( 1, 'Arman',   'Armanov',    'arman.armanov@example.com',     'Nazarbayev University',                 'Kazakhstan', '+77010000001'),
 ( 2, 'Amina',   'Aminova',    'amina.aminova@example.com',     'Astana IT University',                  'Kazakhstan', '+77010000002'),
 ( 3, 'Daniyar', 'Seitkali',   'daniyar.seitkali@example.com',  'Nazarbayev University',                 'Kazakhstan', '+77010000003'),
 ( 4, 'Aigerim', 'Bekova',     'aigerim.bekova@example.com',    'L.N. Gumilyov Eurasian National University', 'Kazakhstan', '+77010000004'),
 ( 5, 'Timur',   'Nurlanov',   'timur.nurlanov@example.com',    'Kazakh-British Technical University',   'Kazakhstan', '+77010000005'),
 ( 6, 'Dana',    'Omarova',    'dana.omarova@example.com',      'Satbayev University',                   'Kazakhstan', '+77010000006'),
 ( 7, 'Yerlan',  'Kassymov',   'yerlan.kassymov@example.com',   'Al-Farabi Kazakh National University',  'Kazakhstan', '+77010000007'),
 ( 8, 'Laura',   'Smith',      'laura.smith@example.com',       'University of Edinburgh',               'United Kingdom', '+441310000008'),
 ( 9, 'Madina',  'Zhaksylyk',  'madina.zhaksylyk@example.com',  'Astana IT University',                  'Kazakhstan', '+77010000009'),
 (10, 'Sanzhar', 'Abenov',     'sanzhar.abenov@example.com',    'Nazarbayev University',                 'Kazakhstan', '+77010000010'),
 (11, 'Kenji',   'Tanaka',     'kenji.tanaka@example.com',      'University of Tokyo',                   'Japan',      '+81300000011'),
 (12, 'Gulnara', 'Ismailova',  'gulnara.ismailova@example.com', 'Kazakh-British Technical University',   'Kazakhstan', '+77010000012');

INSERT INTO author (user_id, orcid) VALUES
 ( 1, '0000-0001-1111-0001'),
 ( 2, '0000-0001-1111-0002'),
 ( 5, NULL),
 ( 6, '0000-0001-1111-0006'),
 ( 8, '0000-0001-1111-0008'),
 ( 9, NULL),
 (11, '0000-0001-1111-0011');

INSERT INTO author_research_area (author_id, research_area) VALUES
 ( 1, 'Databases'), ( 1, 'Query Optimization'),
 ( 2, 'Data Mining'), ( 2, 'Speech Processing'),
 ( 5, 'Machine Learning'),
 ( 6, 'Databases'),
 ( 8, 'Machine Learning'), ( 8, 'Software Engineering'),
 ( 9, 'Data Mining'),
 (11, 'Machine Learning'), (11, 'Data Privacy');

INSERT INTO reviewer (user_id, years_experience) VALUES
 ( 1,  6),
 ( 3,  8),
 ( 4,  2),
 ( 5,  5),
 ( 7,  4),
 ( 8, 10),
 (10,  3),
 (12, 12);

INSERT INTO reviewer_expertise (reviewer_id, expertise_area) VALUES
 ( 1, 'Databases'), ( 1, 'Query Optimization'),
 ( 3, 'Databases'), ( 3, 'Distributed Systems'),
 ( 4, 'Databases'), ( 4, 'Data Mining'),
 ( 5, 'Machine Learning'),
 ( 7, 'Databases'), ( 7, 'Machine Learning'),
 ( 8, 'Software Engineering'), ( 8, 'Machine Learning'),
 (10, 'Computer Vision'),
 (12, 'Machine Learning'), (12, 'Databases');

-- ---------------------------------------------------------------------
-- Conferences (3): two in Astana, one in Almaty.
-- Conference 3 has no papers.
-- ---------------------------------------------------------------------
INSERT INTO conference (conference_id, name, acronym, description, city, country,
                        start_date, end_date, paper_deadline, review_deadline) VALUES
 (1, 'Astana Data Systems Conference 2026', 'ADSC 2026',
     'Annual conference on database systems, query processing and data analytics.',
     'Astana', 'Kazakhstan', '2026-09-14', '2026-09-16', '2026-05-01 23:59:00', '2026-07-01 23:59:00'),
 (2, 'Almaty Machine Learning Summit 2026', 'AMLS 2026',
     'Summit on deep learning and applied machine learning research.',
     'Almaty', 'Kazakhstan', '2026-10-06', '2026-10-08', '2026-06-01 23:59:00', '2026-08-01 23:59:00'),
 (3, 'Central Asian Software Engineering Forum 2026', 'CASEF 2026',
     'Forum on software engineering practice and software testing.',
     'Astana', 'Kazakhstan', '2026-12-02', '2026-12-03', '2026-09-01 23:59:00', '2026-10-15 23:59:00');

INSERT INTO conference_host_institution (conference_id, institution_name) VALUES
 (1, 'Nazarbayev University'), (1, 'Astana IT University'),
 (2, 'Al-Farabi Kazakh National University'), (2, 'Kazakh-British Technical University'),
 (3, 'Astana IT University');

INSERT INTO reviewer_pool (conference_id, reviewer_id) VALUES
 (1, 1), (1, 3), (1, 4), (1, 5),
 (2, 5), (2, 7), (2, 8), (2, 12),
 (3, 8), (3, 10);

-- ---------------------------------------------------------------------
-- Tracks (6). Track 3 (conference 1) and track 6 (conference 3) are empty.
-- ---------------------------------------------------------------------
INSERT INTO track (track_id, conference_id, name, description, research_area, coordinator_id) VALUES
 (1, 1, 'Query Processing',          'Query optimization, execution and indexing.',     'Databases',            3),
 (2, 1, 'Data Mining and Analytics', 'Pattern mining, clustering and analytics.',       'Data Mining',          1),
 (3, 1, 'Data Privacy',              'Privacy-preserving data management.',             'Data Privacy',         4),
 (4, 2, 'Deep Learning',             'Neural architectures and representation learning.','Machine Learning',    12),
 (5, 2, 'Applied Machine Learning',  'Machine learning applications in industry.',      'Machine Learning',     7),
 (6, 3, 'Software Testing',          'Testing, verification and quality assurance.',    'Software Engineering', 8);

-- ---------------------------------------------------------------------
-- Sessions (5). Session 2 (Astana, conf 1), 4 (Almaty, conf 2) and
-- 5 (Astana, conf 3) are empty; sessions 1 and 3 contain papers.
-- ---------------------------------------------------------------------
INSERT INTO session (session_id, conference_id, title, session_date, start_time, end_time, room, chair_id) VALUES
 (1, 1, 'Query Optimization I',     '2026-09-14', '10:00', '11:30', 'Hall A',       3),
 (2, 1, 'Analytics Highlights',     '2026-09-15', '14:00', '15:30', 'Room 204',     5),
 (3, 2, 'Deep Learning Advances',   '2026-10-06', '09:30', '11:00', 'Auditorium 1', 12),
 (4, 2, 'Poster Session',           '2026-10-07', '15:00', '16:30', 'Main Lobby',   7),
 (5, 3, 'Opening Session',          '2026-12-02', '09:00', '10:00', 'Hall B',       10);

-- ---------------------------------------------------------------------
-- Papers (12) - all five statuses (under review: 4; submitted: 5).
-- Accepted with session: 1 (session 1), 8, 9 (session 3). Accepted without session: 2.
-- Withdrawn: 6 and 7 (Amina corresponding), 10 (Amina co-author, NOT corresponding).
-- ---------------------------------------------------------------------
INSERT INTO paper (paper_id, track_id, title, abstract, submission_date, status, session_id) VALUES
 ( 1, 1, 'Adaptive Join Ordering with Learned Cost Models',
         'We replace hand-tuned cost formulas with Machine Learning models that predict join costs and adapt the join order at run time.',
         '2026-04-10', 'accepted', 1),
 ( 2, 1, 'Index Selection for Hybrid Transactional and Analytical Workloads',
         'An index advisor that balances update cost and analytical query speed in hybrid workloads.',
         '2026-04-15', 'accepted', NULL),
 ( 3, 2, 'Mining Frequent Patterns in Streaming Data',
         'A sliding-window algorithm for approximate frequent itemset mining over data streams.',
         '2026-04-18', 'rejected', NULL),
 ( 4, 2, 'Scalable Clustering of Customer Transactions',
         'A distributed density-based clustering method for retail transaction histories.',
         '2026-04-20', 'under review', NULL),
 ( 5, 1, 'Privacy-Preserving Query Answering over Encrypted Tables',
         'Query answering on encrypted relational data with bounded information leakage.',
         '2026-04-28', 'submitted', NULL),
 ( 6, 1, 'Cardinality Estimation Revisited',
         'An empirical study of cardinality estimation errors in open-source optimizers.',
         '2026-04-05', 'withdrawn', NULL),
 ( 7, 2, 'Explainable Anomaly Detection in Sensor Logs',
         'Rule-based explanations for anomalies detected in industrial sensor logs.',
         '2026-04-12', 'withdrawn', NULL),
 ( 8, 4, 'Transformer Compression for Edge Devices',
         'We study pruning and quantization to deploy machine learning models based on transformers on low-power edge devices.',
         '2026-05-20', 'accepted', 3),
 ( 9, 4, 'Self-Supervised Pretraining for Kazakh Speech Recognition',
         'Self-supervised acoustic pretraining that reduces labelled data needs for Kazakh speech recognition.',
         '2026-05-22', 'accepted', 3),
 (10, 5, 'Federated Learning for Hospital Records',
         'Federated training across hospitals without sharing raw patient records.',
         '2026-05-25', 'withdrawn', NULL),
 (11, 5, 'AutoML Pipelines for Tabular Data',
         'An automated MACHINE LEARNING pipeline search for small tabular datasets.',
         '2026-05-28', 'rejected', NULL),
 (12, 4, 'Graph Neural Networks for Traffic Forecasting',
         'Spatio-temporal graph neural networks for city-scale traffic prediction.',
         '2026-05-30', 'rejected', NULL);

INSERT INTO paper_keyword (paper_id, keyword) VALUES
 ( 1, 'join ordering'), ( 1, 'cost models'), ( 1, 'machine learning'),
 ( 2, 'index selection'), ( 2, 'HTAP'),
 ( 3, 'frequent patterns'), ( 3, 'data streams'),
 ( 4, 'clustering'),
 ( 5, 'encryption'), ( 5, 'query answering'),
 ( 6, 'cardinality estimation'),
 ( 7, 'anomaly detection'), ( 7, 'explainability'),
 ( 8, 'transformers'), ( 8, 'model compression'),
 ( 9, 'speech recognition'), ( 9, 'self-supervised learning'),
 (10, 'federated learning'), (10, 'healthcare'),
 (11, 'AutoML'),
 (12, 'graph neural networks'), (12, 'traffic forecasting');

-- Exactly one corresponding author per paper; positions start at 1.
INSERT INTO authorship (paper_id, author_id, author_position, is_corresponding) VALUES
 ( 1,  1, 1, TRUE ), ( 1,  6, 2, FALSE),
 ( 2,  6, 1, TRUE ), ( 2,  9, 2, FALSE),
 ( 3,  9, 1, TRUE ),
 ( 4,  5, 1, TRUE ), ( 4, 11, 2, FALSE),
 ( 5, 11, 1, TRUE ),
 ( 6,  2, 1, TRUE ), ( 6,  6, 2, FALSE),
 ( 7,  2, 1, TRUE ),
 ( 8,  8, 1, TRUE ), ( 8,  5, 2, FALSE), ( 8, 11, 3, FALSE),
 ( 9,  2, 1, TRUE ), ( 9,  9, 2, FALSE),
 (10,  8, 1, TRUE ), (10,  2, 2, FALSE),
 (11,  5, 1, TRUE ),
 (12, 11, 1, TRUE ), (12,  8, 2, FALSE);

-- 17 versions; paper 8 has a gap (versions 1 and 3).
INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, note) VALUES
 ( 1, 1, '/papers/P0001/v1.pdf', '2026-04-10 09:15:00', NULL),
 ( 1, 2, '/papers/P0001/v2.pdf', '2026-04-25 18:40:00', 'Fixed typos and added related work.'),
 ( 1, 3, '/papers/P0001/v3.pdf', '2026-07-20 11:05:00', 'Camera-ready version.'),
 ( 2, 1, '/papers/P0002/v1.pdf', '2026-04-15 14:00:00', NULL),
 ( 3, 1, '/papers/P0003/v1.pdf', '2026-04-18 10:30:00', NULL),
 ( 4, 1, '/papers/P0004/v1.pdf', '2026-04-20 16:20:00', NULL),
 ( 4, 2, '/papers/P0004/v2.pdf', '2026-04-30 08:45:00', 'Added scalability experiments.'),
 ( 5, 1, '/papers/P0005/v1.pdf', '2026-04-28 22:10:00', NULL),
 ( 6, 1, '/papers/P0006/v1.pdf', '2026-04-05 12:00:00', NULL),
 ( 6, 2, '/papers/P0006/v2.pdf', '2026-04-29 12:30:00', 'Extended benchmark.'),
 ( 7, 1, '/papers/P0007/v1.pdf', '2026-04-12 17:45:00', NULL),
 ( 8, 1, '/papers/P0008/v1.pdf', '2026-05-20 09:00:00', NULL),
 ( 8, 3, '/papers/P0008/v3.pdf', '2026-08-20 13:00:00', 'Camera-ready version.'),
 ( 9, 1, '/papers/P0009/v1.pdf', '2026-05-22 15:30:00', NULL),
 (10, 1, '/papers/P0010/v1.pdf', '2026-05-25 11:11:00', NULL),
 (11, 1, '/papers/P0011/v1.pdf', '2026-05-28 19:00:00', NULL),
 (12, 1, '/papers/P0012/v1.pdf', '2026-05-30 07:50:00', NULL);

-- 18 completed reviews. No reviewer reviews own paper.
-- Review counts: Daniyar(3)=4, Yerlan(7)=3, Gulnara(12)=3, Arman(1)=2, Aigerim(4)=2,
--                Timur(5)=2, Laura(8)=2, Sanzhar(10)=0.
INSERT INTO review (review_id, paper_id, reviewer_id, overall_score, recommendation,
                    comments_for_authors, confidential_comments, submitted_on) VALUES
 ( 1,  1,  3, 5, 'accept', 'Strong idea and convincing experiments.', NULL, '2026-06-10'),
 ( 2,  1,  4, 4, 'accept', 'Good paper; clarify the training cost.', NULL, '2026-06-12'),
 ( 3,  1,  5, 4, 'accept', 'Solid contribution.', 'Could be a best-paper candidate.', '2026-06-15'),
 ( 4,  2,  3, 4, 'accept', 'Practical and well evaluated.', NULL, '2026-06-11'),
 ( 5,  2,  1, 5, 'accept', 'Clear writing and useful tool.', NULL, '2026-06-18'),
 ( 6,  3,  3, 2, 'reject', 'Limited novelty compared to prior sliding-window work.', NULL, '2026-06-14'),
 ( 7,  3,  4, 1, 'reject', 'Evaluation is too small.', 'Possible overlap with a 2024 paper.', '2026-06-20'),
 ( 8,  4,  3, 3, 'accept', 'Promising but needs more baselines.', NULL, '2026-06-25'),
 ( 9,  6,  1, 3, 'accept', 'Interesting study; extend the benchmark.', NULL, '2026-06-05'),
 (10,  7,  5, 2, 'reject', 'Explanations are not evaluated with users.', NULL, '2026-06-08'),
 (11,  8, 12, 5, 'accept', 'Excellent engineering and analysis.', NULL, '2026-07-10'),
 (12,  8,  7, 4, 'accept', 'Good results on real devices.', NULL, '2026-07-12'),
 (13,  9, 12, 4, 'accept', 'Valuable for low-resource languages.', NULL, '2026-07-11'),
 (14,  9,  8, 5, 'accept', 'Very well written.', NULL, '2026-07-14'),
 (15, 10,  7, 3, 'accept', 'Reasonable, but privacy analysis is thin.', NULL, '2026-07-05'),
 (16, 11, 12, 2, 'reject', 'Search space is too narrow.', NULL, '2026-07-15'),
 (17, 11,  8, 1, 'reject', 'Results are not reproducible.', 'Code link is broken.', '2026-07-18'),
 (18, 12,  7, 2, 'reject', 'Needs comparison with more GNN baselines.', NULL, '2026-07-20');

-- Move identity sequences past the explicit IDs so new rows get fresh IDs.
SELECT setval(pg_get_serial_sequence('app_user',   'user_id'),       (SELECT MAX(user_id)       FROM app_user));
SELECT setval(pg_get_serial_sequence('conference', 'conference_id'), (SELECT MAX(conference_id) FROM conference));
SELECT setval(pg_get_serial_sequence('track',      'track_id'),      (SELECT MAX(track_id)      FROM track));
SELECT setval(pg_get_serial_sequence('session',    'session_id'),    (SELECT MAX(session_id)    FROM session));
SELECT setval(pg_get_serial_sequence('paper',      'paper_id'),      (SELECT MAX(paper_id)      FROM paper));
SELECT setval(pg_get_serial_sequence('review',     'review_id'),     (SELECT MAX(review_id)     FROM review));
