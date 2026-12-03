# AA_US_TT_SQL — SQL Performance

## Syllabus

| # | Field | Value |
|---|---|---|
| 1 | **Topic Name** | SQL Performance |
| 2 | **Topic Code** | `AA_US_TT_SQL` |
| 3 | **Version** | 0.1 |
| 4 | **Target Training Audience Job Profile** | Software engineers |
| 5 | **Target Training Audience Job Rank** | Junior level, moving to mid |
| 6 | **Target Training Audience Description** | Engineers who write SQL every day and now own the performance of the queries they ship |

### 7. Course Objectives

This topic takes engineers who can write correct SQL to writing SQL that stays fast on production data, and to proving it.

| Skill | Level | Priority | Job Outputs |
|---|---|---|---|
| SQL (Programming Language) | Level 2: Intermediate | Primary | Current: reports and queries that return the right rows on production-sized data<br>Future: query reviews for the team's changes |
| PostgreSQL | Level 2: Intermediate | Secondary | Current: an index or rewrite backed by a before-and-after plan<br>Future: a partitioning proposal for a growing table |

| Code | Learning Outcome | Bloom Level | Balance |
|---|---|---|---|
| SQL-K1 | Write joins, grouping and window queries that answer a reporting question correctly | B3 – Apply | Current Needs |
| SQL-K2 | Rewrite a slow query into an equivalent faster one and show the two agree | B3 – Apply | Current Needs |
| SQL-K3 | Read an EXPLAIN ANALYZE plan to find the bottleneck and choose an index for it | B4 – Analyze | Current Needs |
| SQL-K4 | Judge when partitioning or a read replica is worth its cost | B5 – Evaluate | Future Needs |

### 8. Topic Outline

| Skill | Units |
|---|---|
| SQL (Programming Language) | Unit 1 – Query design<br>Unit 3 – Review and assessment |
| PostgreSQL | Unit 2 – Performance and safe change |

### 9. Time Allocation

**Days:** 3

| Delivery Type | Share |
|---|---:|
| Concept/Lecture | 16.67% |
| Self-learning | 4.17% |
| Seminar/Workshop | 8.33% |
| Class Meeting | 0.00% |
| Assignment/Lab | 33.33% |
| Guides/Review | 4.17% |
| Test/Quiz | 8.33% |
| Exam | 25.00% |
| **Total** | **100.00%** |

### 10. Training Materials & Environments

| Item | Value |
|---|---|
| Text book | N/A |
| References | PostgreSQL documentation: Performance Tips and Using EXPLAIN |
| Technical requirements | PostgreSQL 16 with a production-shaped sample database, psql or pgAdmin |

### 11. Assessment Scheme

| Item | Count | Weight | Notes |
|---|---:|---:|---|
| Quiz | 2 | 15% | One on query semantics, one on performance trade-offs |
| Assignment | 1 | 25% | Rewrite and tune three slow reports, with plans as evidence |
| Final Theory Exam | 1 | 20% | Open-ended, individual |
| Final Practice Exam | 1 | 40% | Diagnose and fix a slow workload on a fresh instance |
| **Pass Criteria** | **8** | | **Topic GPA ≥ 8/10.** |

### 12. Training Delivery Principles

| Item | Value |
|---|---|
| **Trainees** | Engineers nominated by their project, already writing SQL in their daily work |
| **Trainer** | Trainer and mentor with production PostgreSQL experience, evaluated by FSA |
| **Training** | Hands-on on a production-shaped database; a mentor answers questions during the labs |
| **Re-Test** | Each trainee may retake a failed final exam **1** time |
| **Marking** | Trainer marks the assignment and both final exams |
| **Waiver Criteria** | Pass an equivalent query-tuning screening |
| **Others** | A tuning claim without a before-and-after plan does not satisfy a criterion |

## Author and Rec of Changes

### AUTHORSHIP

| Role | Name | Account | Unit | Notes |
|---|---|---|---|---|
| Creator | Demo Author | DemoA | FSA.LS.N | |
| Reviewer | | | | |
| Approver | | | | |

### RECORD OF CHANGES

\*A - Added · M - Modified · D - Deleted

| Date | Changes | A*, M, D | Contents | Version |
|---|---|:---:|---|---:|
| 21/08/2026 | Create new | A | Create syllabus | 0.1 |
