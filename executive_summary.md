# CSCI 341 Assignment 3: Executive Summary
**Research Conference and Paper Review Management System**

| Member | Student ID | Contribution |
|---|---|---|
| [FILL IN: full name] | [FILL IN] | [FILL IN: e.g. schema, seed data, Part 2 queries, web app, deployment, video] |
| [FILL IN if a group] | [FILL IN] | [FILL IN] |

**Stack:** PostgreSQL, Python 3, SQLAlchemy 2.x, Flask. Deployed on [FILL IN: hosting provider]. Details, keys and assumptions are in `README.md`.

## Completed work
- **Part 1, database and sample data.** 15 tables plus the view `accepted_paper_schedule`, with primary keys, foreign keys, NOT NULL, UNIQUE and CHECK constraints (status, score 1-5, recommendation, positive positions and versions, non-negative experience, date and time order). Multivalued attributes are in separate tables. Composite foreign keys keep track coordinators and session chairs inside their conference's reviewer pool. Seed data: 12 users, 12 papers, 17 versions, 18 reviews and 3 conferences (two in Astana), covering every case in the assignment. `sql/check_business_rules.sql` shows 0 violations of the Assignment 1 rules.
- **Part 2, SQL through Python and SQLAlchemy.** `part2_operations.py` runs tasks 1-8 with bound parameters, prints each SQL statement and its result, shows before/after for updates and deletes and then rolls back, so every task runs on the original seed data.
- **Part 3, web application.** Flask app with full CRUD for users (author and reviewer profiles), papers (keywords, authorship, versions), reviews and sessions. Both required application checks are enforced (self-review prevention; session-assignment validation), related changes run in transactions, and failures show clear messages. Conferences and tracks are read-only lists.
- **Verification.** `tests/test_webapp.py` exercises the CRUD paths, the database constraints and both application checks.

## Optional business rules
Enforced by the database: coordinator and chair in the conference pool, at most one corresponding author per paper. Enforced by the web app: every user has a role, every paper has at least one author, version and keyword and exactly one corresponding author, every conference has a host institution and a pool. Not enforced automatically: a conference must have at least one track (holds in the sample data).

## Incomplete or non-working requirements
[FILL IN after final testing. Write "None" only if every item above was checked on the deployed site.]

## Links
Application URL, video URL and any demo credentials are in `links.txt`.
