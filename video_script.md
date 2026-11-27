# Video running order (about 9 minutes). For you only, not part of the ZIP.

Before recording: run `python setup_db.py` so the database holds the original data, open the deployed site in a browser tab, and open `sql/schema.sql` in VS Code. Say each member's name at the start.

## Part 1: Database and sample data (about 2 min)
1. **Show `sql/schema.sql`.** Scroll and point at: primary keys, foreign keys, `UNIQUE (email)`, `UNIQUE (paper_id, author_position)`, `UNIQUE (paper_id, reviewer_id)` on review, the CHECK constraints (status, score 1-5, recommendation, positive positions and versions, years >= 0, dates, times), `ON DELETE CASCADE` from paper to versions. Mention: multivalued attributes are in separate tables (`paper_keyword`, `author_research_area`, `reviewer_expertise`, `conference_host_institution`).
2. **Show `sql/seed.sql`.** Say: 12 users (author-only, reviewer-only, both), 12 papers with all five statuses, 3 conferences (two in Astana), an empty track, a conference with no papers, a reviewer with no reviews, Arman and Amina.
3. **Terminal:** `python setup_db.py` and show the row counts. Say this is how anyone recreates the database.

## Part 2: SQL through Python and SQLAlchemy (about 3.5 min)
Run `python part2_operations.py` and scroll slowly, naming each task as it passes.
- **Task 1 and 2:** DDL printed, then the row count of every table.
- **3.1:** phone changes, identified by email. **3.2:** one UPDATE with CASE, Astana +7 days, others +3. Both shown before and after, then rolled back.
- **4.1:** Amina's two withdrawn papers deleted with their authorship, keywords, versions and reviews (cascade, one transaction). Paper 10 (not corresponding) and paper 9 (accepted) are kept. **4.2:** only the empty Astana sessions (2 and 5) are deleted.
- **5.1-5.4:** simple queries. Mention 5.2 is case-insensitive (ILIKE) and 5.4 returns each reviewer once.
- **6.1-6.4:** aggregates. Mention two points: counts use DISTINCT or separate CTEs so joins don't multiply rows, and 6.4 includes reviewers with zero reviews in the average (average 2.25).
- **7:** acceptance rate, NULL when there are no accepted or rejected papers. **8:** the view `accepted_paper_schedule`, which shows only papers assigned to a session.
- Point at the last section: the database is back to the original seed data.

## Part 3: Deployed web application (about 3.5 min)
Use the public URL, not localhost. Show the URL in the address bar.
1. **Dashboard** with row counts.
2. **Users:** create a user (tick a role, fill the labels), edit them, delete them.
3. **Papers:** open a paper. Add an author, change the corresponding author, add a version, edit a version, edit keywords. Create a new paper and then delete it.
4. **Reviews:** create, edit and delete a review.
5. **Sessions:** create, edit and delete a session.
6. **Rejection 1, self-review:** Reviews -> New, choose paper 1 and reviewer Arman Armanov (he is its author). Show the error message.
7. **Rejection 2, invalid session assignment:** edit paper 2, set a session of the other conference (AMLS) and show the error. Optionally set status to withdrawn on a scheduled paper (paper 1) and show it is rejected.
8. **Conferences and Tracks:** open the read-only lists and say these come from the seed script.

## Closing (about 30 s)
State what is in the ZIP (SQL export, code, README, executive summary, links) and that the README explains how to restore the database and run everything.
