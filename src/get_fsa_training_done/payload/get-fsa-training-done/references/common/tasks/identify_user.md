# Task — Identify the user

Find out who the user is before their name goes into anything: a syllabus's
creator, a FAMS mark sheet's marker. Ask once, remember the answer, and offer
it as the default every time after.

## Inputs

| Input | Notes |
|---|---|
| the fields needed | `name`, `account` (FPT account), `unit` — only those the next step writes |

## Produces

The user's `name`, `account` and `unit`, confirmed, and stored by
`FSA profile set` for next time.

## Steps

1. Read what is stored:

   ```bash
   FSA profile --json
   ```

2. **A field that is stored** is the default: state it in the plan you echo
   ("Creator: Bùi Văn Phương, PhuongBV3, FSA.LS.N") so the user can correct it,
   and use it without asking again.
3. **A field in `missing`** is asked for, in one question with the others
   missing. Never fill it in yourself: not `PhuongBV3` or any example from the
   references, not the skill author, not a name from the git config or a file
   you happened to read. An example account in a reference is a placeholder,
   never a person.
4. Store the answer as soon as it is given, then go on:

   ```bash
   FSA profile set --name "<full name>" --account "<FPT account>" --unit "<unit>"
   ```

5. When the user says the document is someone else's — a colleague's syllabus,
   another marker's sheet — use the name they give for that document only, and
   do not overwrite the stored profile.

## Done when

Every field the next step writes has a value the user gave or confirmed, and
`FSA profile --json` lists none of them as missing.

## Hands off to

The task that asked: `references/program/tasks/write_syllabus.md` for the
authorship block, `references/assessment/tasks/grade/export_fams_practice.md`
for the marker.
