# Task — Export the vendor workbook

Fill a copy of the customer's form from verified sources: one workbook per
syllabus, and one for the programme curriculum.

## Inputs

| Input | Notes |
|---|---|
| `kind` | `syllabus` (one topic) or `curriculum` (the programme) |
| the syllabus | for `syllabus`: `<TOPIC>_Syllabus.md`; its plan is found beside it |
| `program_dir` | for `curriculum`: the directory holding `<PROGRAM>_TrainingProgramCurriculum.md` and the four programme CSVs, directly or under `curriculum/` |
| `template_path` | optional, **`.xlsx` only** — the skill ships both syllabus forms (fresher and senior) and the curriculum form, so ask only when the user has a revised copy |

## Produces

- `<TOPIC>_Syllabus_v<version>.xlsx` beside the syllabus, `<version>` read from
  the syllabus's Version field — `0.1` when it is blank.
- `<PROGRAM>_TrainingProgramCurriculum_v<version>.xlsx` beside the curriculum,
  `<version>` read from the curriculum's `**Version:**` line — `0.1` when it
  is missing.

## Steps

```bash
FSA program export syllabus --syllabus "<TOPIC>_Syllabus.md"

FSA program export curriculum --program-dir "<program_dir>"
```

- A syllabus goes into the form it is written on: the fresher form for `FR`
  and `CPL` topics, the senior form (Ver 4.0) for `US` and `RS`. The senior
  form's session band holds twenty rows; a longer plan grows it, and the
  summary, the current/future balance, the validations and the filter follow.
- The version suffix is how a reader of the file, out of reach of its source,
  knows which revision they hold. A syllabus and a curriculum both start at
  `0.1`, and each revision raises the last number; name the file with `-o`
  only when the user asks.
- A `.xls` cannot be read: ask the user to save a `.xlsx` copy.
- Export **edits a copy** of the template: the populated sheets are rewritten
  and every other part is copied through, so logo, classification label, print
  setup and formatting survive. It renames the syllabus form's placeholder
  sheets, removes the form's dead identity sheet, and keeps the syllabus
  summary block in its place below a fixed-height session band.
- The curriculum form's tables are short sample bands. Export grows each one to
  fit the programme, moving what sits below it, widens the day calendar, and
  takes each cell's style from what the cell holds — a semester's colour, a
  scheduled day's shading — rather than from the sample row it replaces.
- It verifies first and refuses sources that do not reconcile; `--no-verify`
  overrides, and if you use it say so.
- It cannot invent formatting, and the syllabus band cannot grow: an over-long
  session plan is refused.

## Done when

The workbook opens, its formulas show the same figures as the sources (the
syllabus's Time Allocation, the curriculum's TOTAL row and OST counts) — zeros
mean the numbers went in as text — and its name carries the source's version.

## Hands off to

Nothing.
