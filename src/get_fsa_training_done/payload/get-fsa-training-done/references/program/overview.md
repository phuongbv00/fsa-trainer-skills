# Programme — overview

Authors the structure of a training programme, checks that every artifact
reconciles against the others, and exports the vendor workbooks.

Read this before any program workflow or task: it holds the commands and the
rules every one of them assumes. Each task lists its own inputs.

## What this feature does not own

It declares assessment **slots** — that a quiz exists, what it weighs, and the
filename that will serve it — and never the instrument itself.

| Artifact | Feature |
|---|---|
| questions, briefs, rubrics, import files, grading | the assessment feature |
| slide decks, the lecture note, lab and demo guides | the material feature |
| modules, schedules, syllabi, session plans, workbooks | this one |

A session's `Training Materials` cell names the file another feature produces.
When a finding is really about a missing instrument or a missing lecture note,
say so and name the feature that owns it rather than writing the file here.

## Never invent a programme constant

The module count, the hour and day totals, the minutes per training day, and
the number of week and day columns are all *derived* from the sources. If one
cannot be derived, the sources disagree — report that rather than picking a
number. Policy is different: the pass mark, the first weekday, the creator and
the assessment weights are confirmed with the user, and passed as flags where
`verify` checks them. The creator comes from
`references/common/tasks/identify_user.md`, never from an example.

Before writing anything, echo the resolved **absolute** paths, every output
filename, and the derived totals. Wait for an explicit go-ahead.

## Commands

| Command | Does |
|---|---|
| `FSA program verify --program-dir DIR` | reconcile every artifact; findings carry rule ids |
| `FSA program derive allocation --schedule CSV --syllabus MD --write` | recompute the Time Allocation from the session plan |
| `FSA program derive skeleton --curriculum MD --out-dir DIR` | write the four CSV skeletons from the module table |
| `FSA program export syllabus --syllabus MD [--template T.xlsx] [-o OUT]` | fill the vendor workbook — the fresher form, or the senior form for an UP_SKILL or RE_SKILL topic |

## Standing rules

- **Derived tables are never typed by hand.** The time-allocation shares come
  from the session plan, and the schedule column skeletons from the module
  table. Writing either by hand guarantees they drift.
- **Report measurements, not impressions.** "1200 of 1200 minutes across 5 days"
  is a measurement; "about right" is not.
- **Two syllabus forms.** A `FR` or `CPL` topic is written on the fresher
  form, an `US` (UP_SKILL) or `RS` (RE_SKILL) topic on the senior one; the code's
  level decides, and `references/program/tasks/write_syllabus.md` says how they
  differ.
- **The vendor template is the customer's property.** The skill ships every
  form, so ask for a path only when the user has a revised copy; never copy
  one into a programme's repository, and never ship one with a programme.
- **Assessment instruments and teaching materials belong to the other features.**
  A session row names the file that serves it; producing that file is
  the assessment feature's or the material feature's job, not this one's.

## Report back

List every file written with its full path, the derived totals, and the
`FSA program verify` result with its rule ids.
