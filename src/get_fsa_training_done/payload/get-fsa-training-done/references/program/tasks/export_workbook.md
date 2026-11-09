# Task — Export the vendor workbook

Fill a copy of the customer's form from verified sources: one workbook per
syllabus, and one for the programme curriculum.

## Inputs

| Input | Notes |
|---|---|
| `kind` | `syllabus` (one topic) or `curriculum` (the programme) |
| the syllabus | for `syllabus`: `<TOPIC>_Syllabus.md`; its plan is found beside it |
| `program_dir` | for `curriculum`: the directory holding `<PROGRAM>_TrainingProgramCurriculum.md` and the four programme CSVs, directly or under `curriculum/` |
| `template_path` | for `syllabus`: the vendor syllabus form, **`.xlsx` only**; ask for it — it is the customer's property and never shipped. For `curriculum`: optional — the skill ships the curriculum form, so ask only when the user has a revised copy |

## Produces

- `<TOPIC>_Syllabus_v<version>.xlsx` beside the syllabus, `<version>` read from
  the syllabus's field 4.
- `<PROGRAM>_TrainingProgramCurriculum_v<version>.xlsx` beside the curriculum,
  `<version>` read from the curriculum's `**Version:**` line.

## Steps

```bash
FSA program export syllabus --template "<Template_Import_Syllabus.xlsx>" \
  --syllabus "<TOPIC>_Syllabus.md"

FSA program export curriculum --program-dir "<program_dir>"
```

- The version suffix is how a reader of the file, out of reach of its source,
  knows which revision they hold. A curriculum without a `**Version:**` line is
  refused: add one under `**For Roles:**`, or name the file with `-o`.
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
