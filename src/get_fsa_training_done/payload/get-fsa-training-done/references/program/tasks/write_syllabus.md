# Task — Write a topic's syllabus and session plan

One module's syllabus and the session plan it is derived from.

## Inputs

| Input | Notes |
|---|---|
| `program_dir` | with its curriculum, for the length of a training day |
| the module | its code, name and days from the module table |
| `creator`, `account`, `unit` | for the authorship block: the user's, from `references/common/tasks/identify_user.md` — asked the first time, the stored profile after that; never an example account |
| assessment scheme | confirm it; the default is below |

## Produces

`syllabi/<TOPIC>_Syllabus.md` and `syllabi/<TOPIC>_ScheduleDetail.csv`.

## Steps

### 0. Which form

FSA has two syllabus forms, and the topic code's level picks one (`PRG-S21`):

| Level segment | Form | Worked example |
|---|---|---|
| `FR`, `CPL` | fresher — `Template_Import_Syllabus.xlsx` | `references/program/examples/mini/` |
| `US` (UP_SKILL), `RS` (RE_SKILL) | senior, the form's "Ver 4.0" — `Template_Import_Syllabus_Senior.xlsx` | `references/program/examples/upskill/` |

Both ship with the skill, and export picks the one the syllabus is written on.
Copy the example for the form; the two differ in sections, field order and
vocabularies, so a syllabus is never converted by renumbering headings.

### 1. The session plan comes first

Header in `references/program/schemas.md`, the same for both forms. Per row:
unit and chapter, session (one training day; the senior form shows it as
`Day N`), what happens, objective codes, delivery type, minutes, training
format, and the file that serves it. The verifier holds:

- total minutes = the topic's days × the training day;
- no session longer than a training day; a session in exactly one chapter;
- every objective code is defined in the syllabus;
- delivery types and training formats come from the form's list in
  `references/program/schemas.md` — never an invented label such as
  "C Concept + Lab". The fresher form is `Blended` throughout; the senior form
  takes `Online`, `Offline`, `Virtual` or `Hybrid` per row, and adds
  `Self-learning` for study without a trainer.

Name the serving file in the materials column even before it exists: that is
how the material and assessment features know what to produce. Use their file
names (`01_Relational_Modelling.deck.html` for a lecture's slides, and
`dbf_lecture_note.html` — one note per module, named by every lecture row it
condenses — `dbf_lab_01.html`, `dbf_quiz_01.csv`, `dbf_practice_exam_01.md`).

### 2. The syllabus around it

The section order is fixed: the workbook writes each section to a fixed cell
range. Follow the example for the form. Add no section the template
lacks (no Duration, no Prerequisites — they are dropped on export, so the
verifier treats them as errors).

- **Standalone.** A syllabus can be reused by another programme, so it says
  nothing about the programme around it or an earlier version, and states its
  own days and objectives.
- **Course objectives are yours.** Write the topic's learning outcomes; the
  template's sample rows are format, not content.
- **Version `0.1`.** A new syllabus is version `0.1`: the Version field
  (field 4 on the fresher form, 3 on the senior) and its one change record
  (`Create new`, `A`) both say so. A blank Version is read as `0.1`.
- **Revising one bumps it.** Any edit to an existing syllabus or its session
  plan raises the last number of the version (`0.1` → `0.2`, `0.9` → `0.10`):
  add a record of changes row — date, what changed, `M` (or `D` for a
  removal), the section or session it touched, the new version — and set
  the Version field to the same version. Never edit the `A` row or reuse a
  version; `verify` holds both (`PRG-S16`, `PRG-S20`). The fresher form has
  five rows of history and the senior seven, so one revision more is refused:
  ask the user which records to fold together.

On the **senior form**, Course Objectives is two tables, and the outline is
organised by skill:

- **Skills** — `| Skill | Level | Priority | Job Outputs |`. The skill name
  comes from the FSA skill taxonomy; the level is one of `Level 1: Basic`,
  `Level 2: Intermediate`, `Level 3: Advanced`, `Level 4: Expert`; exactly one
  `Primary` and at most four `Secondary` (`PRG-S22`). Job outputs are what the
  trainee produces at work with the skill — current, and future — separated by
  `<br>`.
- **Learning outcomes** — `| Code | Learning Outcome | Bloom Level | Balance |`,
  at most twelve (`PRG-S23`). The code reads like `SQL-K1`, so sessions and
  materials can cite it; the outcome is a verb and its content, the verb at
  the Bloom level (`B1 – Remember` … `B6 – Create`, with the en dash); the
  balance is `Current Needs` or `Future Needs`. About 70% of the time spent on
  outcomes serves current needs (`PRG-S24`).
- **Topic Outline** — `| Skill | Units |`, one row per skill in the skills
  table and no other (`PRG-S25`), its units separated by `<br>`.
- **Audience** is three fields: job profile, job rank, and a description of who
  the topic is for.
- **Re-Test** carries the number of retakes; the workbook puts it beside the
  sentence.

### 3. Derive the Time Allocation

```bash
FSA program derive allocation --schedule "syllabi/<TOPIC>_ScheduleDetail.csv" \
  --syllabus "syllabi/<TOPIC>_Syllabus.md" --write
```

### 4. The assessment scheme

Weights sum to 100; `Pass Criteria` is last, with a count and no weight; every
item's count equals the occurrences the session plan delivers (an item plus its
ordinal: a long assignment across kickoff and acceptance rows is one; `Quiz 1`
and `Quiz 2` are two).

| Module | Default scheme |
|---|---|
| a taught module | Quiz 10% (one or more, MCQ or written), Assignment 20% (one long, or several short in a foundations module), Final Theory Exam 30%, Final Practice Exam 40% |
| a project module | Sprint Review ×3 60%, Final Review 40%; no quiz or exam |
| pass mark | 6 on the fresher form, 8 on the senior form — each form's own sample (`--pass-mark` when the programme differs) |

A project module works in sprints: requirements, design and code all grow each
sprint, and each sprint review grades that increment. Its chapters group the
sprints as one unit ("Sprint 1-3") followed by the final review —
`references/program/examples/capstone/` is the worked example, verified with
`--max-sessions-per-chapter inf`.

## Done when

`FSA program verify --program-dir "<program_dir>" --topic "<TOPIC>"` passes.

## Hands off to

The material and assessment features, for the files the session plan names.
