# Task — Derive the time allocation

Recompute a syllabus's Time Allocation (section 8 on the fresher form, 9 on
the senior) from its session plan. Never type the
percentages.

## Inputs

| Input | Notes |
|---|---|
| the session plan | `<TOPIC>_ScheduleDetail.csv` |
| the syllabus | `<TOPIC>_Syllabus.md` |

## Produces

The syllabus's Time Allocation, rewritten in its form's delivery types and
order.

## Steps

```bash
FSA program derive allocation --schedule "<plan>" --syllabus "<syllabus>" --write
FSA program derive allocation --schedule "<plan>" --syllabus "<syllabus>" --check
```

`--check` writes nothing; exit 1 means the syllabus no longer matches its plan.

## Done when

`--check` exits 0.

## Hands off to

`references/program/tasks/verify.md`.
