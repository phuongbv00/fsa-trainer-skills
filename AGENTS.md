# AGENTS.md

Guidance for coding agents (Codex, Claude Code, and others) working in this repository.

## What this is

`get-fsa-training-done` ships **one agent skill** and the CLI behind it, and the two must stay in sync:

- **The skill** — installed as `get-fsa-training-done`, defined in `src/get_fsa_training_done/skill.py`, with its payload at `src/get_fsa_training_done/payload/get-fsa-training-done/`. It has three **features** dividing one job: `program` (curriculum, schedules, syllabi, vendor workbooks), `material` (slide decks, the module's lecture note, lab guides and worksheets — HTML on the FSA template, exported to `.pptx` and `.pdf`), and `assessment` (quizzes, assignments, exams, capstones, grading).
- **The CLI** — `get-fsa-training-done`, with the alias `gftd`. Lifecycle commands (`install`, `update`, `uninstall`, `status`, `doctor`, `env`, `pack`, `profile`) act on the one skill; each feature's worker commands live under its namespace: `gftd <namespace> <verb>` (e.g. `gftd assessment render`).

The project was renamed from an earlier package that shipped three separate skills. The rename was a clean break, and `tests/test_consistency.py` keeps the old names out of every tracked file.

## How the three features relate

A programme's `<TOPIC>_ScheduleDetail.csv` has a `Training Materials / Logistics & General Notes` column, and **that column is the manifest binding the three**. A row says a session exists, runs 90 minutes, serves objective `FEF-K1`, and will be served by a file called `fef_lab_01.html`.

- `program` declares the **slot** — that it exists, what it weighs, what will fill it.
- `material` produces `fef_lab_01.html`; `assessment` produces `dbf_quiz_01.csv`.

No feature authors another's artifact. Each verifies its own half of the manifest and, when a finding is really about someone else's file, names the feature that owns it. Keep that boundary when adding checks: `program verify` reports a missing *slot*, `material coverage` reports a missing *material*, and neither writes the other's file.

## Commands

```bash
pip install -e .                          # dev install
pytest                                    # run all tests
pytest tests/features/assessment/test_emit.py -q   # one file
ruff check . && ruff format --check .     # lint (CI enforces both)
python scripts/sync_version.py --check    # version consistency gate
for g in scripts/*/gen_*.py; do python "$g" --check; done   # generated references
```

When iterating on worker commands locally, `gftd --no-venv <cmd>` (or `GET_FSA_TRAINING_DONE_NO_VENV=1`) runs in the current interpreter instead of re-execing into the managed venv.

If `pytest` fails on a symbol that exists in `src/`, a stale non-editable install in site-packages is shadowing the checkout — re-run `pip install -e .` (or `PYTHONPATH=src pytest`).

Release only when asked, never as part of an ordinary commit: the steps are in the README's **Releasing** section.

## Architecture

### Layout

```
src/get_fsa_training_done/
  cli.py  skill.py  errors.py  __about__.py
  lifecycle/   commands/ install/ platforms/ envmgr/ skillmeta.py   — puts the skill on disk
  features/    program/ material/ assessment/ common/                — the worker namespaces
  payload/get-fsa-training-done/                                     — what is installed
```

### CLI: lifecycle vs feature workers

- **Lifecycle** commands run in whatever interpreter invoked them — they must work before any environment exists — and act on `skill.SKILL`; there is no `--skill`.
- **Where the skill goes** — one real copy per scope in `.agents/skills` (`~/.agents/skills` or `<project>/.agents/skills`), which Codex and Copilot read directly; every other agent gets a symlink into it, or a copy where symlinks are refused (`lifecycle/commands/deploy.py`). Locations earlier releases wrote to are each platform's `legacy_*` fields, and `update` moves an install out of them. `uninstall` is all or nothing: it takes no `--platform`/`--scope`, because the agents share one copy.
- **Who the user is** — `profile` stores the user's name, FPT account and unit in their config directory (`lifecycle/commands/profile.py`), outside the env cache, so every agent reads the same answer. Nothing writes a creator or marker the user has not given or confirmed: the payload asks once (`references/common/tasks/identify_user.md`) and offers the stored value after that; an example account such as `PhuongBV3` is never a default.
- **Hosted (cloud) agents** — Claude Managed Agents and the like — take the skill as an upload: `pack` writes the payload as a reproducible zip — one folder, `SKILL.md` at its root — and checks the Skills API's limits (`lifecycle/commands/pack.py`); each GitHub release attaches it. The sandbox installs the CLI with the payload's `scripts/setup.sh` — at the payload's `VERSION`, into a virtualenv of its own, then the workers' venv — which SKILL.md runs when it cannot find the CLI (asking first on a user's own machine), so the environment must reach PyPI. `hosted/` holds the agent setups users copy — the Managed Agents `agent.md` (system prompt, `ant apply` format) and `environment.yaml`, and the Copilot Studio instructions; `tests/test_hosted.py` holds them to the payload and to each other.
- **Feature workers** — `features/__init__.py` lists `FEATURES`; each feature package exports `NAMESPACE`, `add_parsers(subparsers)` and optionally `doctor_extra()`. Workers re-exec via `lifecycle/envmgr/reexec` into a managed virtualenv keyed by `SKILL.dep_group`, bootstrapped on first use. The package is never installed into the venv — its parent dir goes on `PYTHONPATH`. The **package** declares zero runtime dependencies; the libraries the workers need (`xhtml2pdf`, `py7zr`, `python-pptx`) are declared in `lifecycle/envmgr/requirements/core.txt` and pre-warmed by `install`.
- **No feature shells out to an external binary**, with two optional, allow-listed exceptions (`BINARY_ALLOWLIST` in `tests/test_consistency.py`): a `.rar` extractor in `grade preprocess`, because `.rar` has no pure-Python reader, and Docker in `features/assessment/core/sandbox.py`, because running code that is not ours — an exam's seed script, a submission's tests — needs a container. The sandbox's safety rules (no network for the run, read-only root filesystem and dependency volume, size-bounded tmpfs scratch, CPU/memory/pids/time limits, init files and command passed as arguments, forced cleanup, and a prefetch that refuses anything able to run project code online) live in that module, not in a workflow. A submitted `.git` is read only between commits with external diff, textconv, fsmonitor and hooks off (`references/assessment/tasks/grade/preprocess.md`).

Each feature owns its `core/`, `commands/` and `README.md`; `features/common/` holds only what more than one feature reads (the finding shape, the level table, `xlsx/` — the workbook editor that `program export` and `assessment grade export fams practice` share — and `render/` — the `xhtml2pdf` driver and the embedded fonts that `assessment render` and `material export` share). Detailed per-feature documentation belongs in that `README.md`, not the root one.

### The payload: tasks and workflows

```
SKILL.md                          router: per feature, a Workflows table and a Tasks table
references/common/                style.md, language_vn.md, tasks/ shared by every feature
references/<feature>/overview.md  naming, standing rules, report-back for that feature
references/<feature>/tasks/       one step each
references/<feature>/workflows/   ordered lists of tasks with per-type parameters
```

A **task** has a fixed contract — `# Task — <name>`, then `## Inputs`, `## Produces`, `## Steps`, `## Done when`, `## Hands off to` — and lists its own inputs so it can run alone when the user asks for one step. A **workflow** sequences tasks and never re-explains one. `tests/test_consistency.py` enforces the contract, that SKILL.md links every task and workflow file, that every backticked `references/...` path exists, and that every `FSA <word>` code span is a lifecycle command or a feature namespace. Put a new rule in the task it governs, not in a workflow.

Writing rules that apply to every feature (plain words, digits, tone, the example account `PhuongBV3`, the Vietnamese conventions) live once in `references/common/`.

### Generated files — never edit by hand

- `references/assessment/levels.md` ← `features/common/levels.py`, by `scripts/assessment/gen_levels_md.py`.
- `references/program/rules.md` ← `features/program/core/rules.py`, and `references/program/schemas.md` ← `core/schemas.py` + `core/schedule.py`, by `scripts/program/`.
- `references/material/structure.md` ← `features/material/core/grammar.py` + `core/rules.py`, by `scripts/material/gen_structure_md.py`.
- `references/material/layouts.md` and `features/material/theme/layouts.css` ← `features/material/core/layouts.py`, by `scripts/material/gen_layouts.py`.
- The version is canonical in `src/get_fsa_training_done/__about__.py`; `scripts/sync_version.py` propagates it to the payload's `VERSION`.

Every `scripts/<feature>/gen_*.py` is covered by one globbed gate in `tests/test_consistency.py` and one loop in CI.

### Feature contract (program)

**No programme constant is ever hardcoded.** The reference pipeline this replaces carried seven modules, 280 hours, 70 days, a 240-minute training day, `W1..W14` and `D1..D96` as literals. All of them derive: the module table gives the codes and totals, `total_hours × 60 / total_days` gives the length of a training day, and the CSV headers give the calendar's width. When a figure cannot be derived the sources disagree — that is a finding, not a number to choose. Genuine policy (pass mark, first weekday, chapter span, creator, item patterns) is a flag instead.

Derived tables are never typed by hand: `derive allocation` computes a syllabus's §8 from its session plan and `derive skeleton` writes the CSV headers and row order from the module table. The rulebook lives once, in `core/rules.py`. An assessment item is matched to the sessions delivering it by **occurrence** — the item plus its ordinal — so a long assignment spread over several rows counts as one and `Quiz 1`/`Quiz 2` count as two; a project module's `Sprint Review` ×3 and `Final Review` are matched the same way (`examples/capstone/`).

`export` **edits** a copy of the vendor workbook with `zipfile` + `xml.etree` rather than rebuilding it: populated sheets are rewritten and every other part is copied byte-identically, so the writer never touches `styles.xml`. The vendor templates are the customer's property and `.xlsx` only. **The forms are committed as a deliberate exception**, chosen by the owner like the material theme, so an export needs no input beyond its sources: `features/program/templates/Template_Import_Syllabus.xlsx` (the fresher syllabus form), `Template_Import_Syllabus_Senior.xlsx` (the senior one, its "Ver 4.0") and `Template_Training_Program_Curriculum.xlsx` — the vendor `.xls` saved as `.xlsx`. `--template` takes a revised copy of any. **A syllabus has two forms**, described once in `core/forms.py`: `FR` and `CPL` topics use the fresher form, `US` (UP_SKILL) and `RS` (RE_SKILL) the senior one — skills with level and priority, learning outcomes with a Bloom level and a current or future need, an outline per skill, `Self-learning`, and a training format per row (`PRG-S21`–`PRG-S25`). The topic code's level picks the form, then the document's own shape; the parser, the checks, `derive allocation` and the exporter all read the form rather than keep their own section numbers. The fresher form's session band is fixed and an over-long plan is refused; the senior form's band grows (`core/xlsx/senior_layout.py`), and every formula on its schedule sheet is the writer's own. Writing a part back keeps its namespace prefixes and root declarations (`features/common/xlsx/xmlns.py`), since `mc:Ignorable` names them. The curriculum form's tables are sample bands the writer grows (`core/xlsx/curriculum_layout.py`), moving what follows and taking each cell's style from what it holds. An exported workbook is named `<stem>_v<version>.xlsx` after the version its source declares — the syllabus's Version field, the curriculum's `**Version:**` line. A syllabus that gives none is `0.1`, and each revision raises it with a record of changes row (`PRG-S16`, `PRG-S20`); a curriculum that gives none is `0.1` too, and each revision raises its `**Version:**` line.

### Feature contract (material)

Material is **HTML on the FSA theme**, one file per artifact, and the HTML is the single source of truth: `export pptx` and `export pdf` derive the files handed out, which are never edited by hand. In order of how much a trainee learns from them: the slide deck (`NN_Topic.deck.html`, one per lesson), the lecture note (`<subject>_lecture_note.html`, **one per module** — the module map and study routine, then the condensed theory a trainee revises from before a theory exam or an interview, handed out as HTML and `.pdf` only), the lab guide.

**Outline first.** Every task that creates a document opens on `references/material/tasks/propose_outline.md`: the outline is shown and explicitly approved before any file is written or overwritten. `tests/features/material/test_consistency.py` holds each writing task, the standing rules and both workflows to it; keep that gate as the first step of any new writing task.

The theme is read from the FSA Training Materials template by `scripts/material/build_theme.py`, run by hand once per template version: it writes `features/material/theme/fsa_base.pptx` (master and mapped layouts, no slides, images recompressed, the embedded Microsoft fonts dropped) and the backgrounds under `theme/img/`. **Committing this theme is a deliberate exception** to "a customer's template is never committed", chosen by the owner so the skill is self-contained; the program feature's syllabus and curriculum forms are committed on the same terms. `fsa.css`, `deck.js` and `doc.js` are hand-written; `layouts.css` is generated.

`core/layouts.py` is the single source for a deck's shape: each `data-layout` is a template layout and each `data-slot` one of its placeholders, with its box, type size and limits. The stylesheet, the deck rules (`MAT-S*`), the generated `layouts.md` and the exporter all read it, and `tests/features/material/test_layouts.py` holds it to `fsa_base.pptx`. `export pptx` adds slides to a copy of the template from its own layouts, so an exported deck *is* the template. `export pdf` draws a deck with reportlab (an HTML-to-PDF converter cannot pin a slot to a position) and doubles as the overflow check (`MAT-X02`); a long-form document goes through `features/common/render/pdf.py`. `MAT-S11` measures how much of a white content slide its content fills with the same layout code, and `MAT-S12` asks each section for an illustration. An SVG illustration is drawn to PNG for both exports by `core/svg.py` — svglib, reportlab and pypdfium2, all wheels, no external binary — with its fonts forced to the embedded DejaVu so Vietnamese survives; `MAT-X04` names what svglib cannot draw, and `MAT-S13` a drawing not made for its slot's shape or with text below 12pt there. Trainees are handed the slides, the lecture note and the labs as PDFs, never a `.pptx`: `material handout` copies exactly those and refuses a PDF older than its HTML (`MAT-X06`).

The parts a long-form document carries live once, in `core/grammar.py`, and `structure.md` is generated from it — prose describing a rule the checker does not enforce would calibrate the model to a constraint nothing holds it to. That is why the learning rules are rules: answers to every question (`MAT-D25`), each objective tested (`MAT-D26`), enough review questions for the module (`MAT-D09`), one lecture note per module (`MAT-D32`), a check slide per section (`MAT-S07`), speaker notes (`MAT-S06`), and why diagram conventions are rules (`MAT-D19` cardinality in words, `MAT-D20` theme colours).

Every word the skill writes into a document on the author's behalf — slide defaults, theme labels, a PDF's session line, the syllabus map's heading — comes from `core/i18n.py` in the language `<html lang>` declares; the stylesheet's labels and the script words are generated from it into `layouts.css`. Add a language there, never as a string in CSS, JS or an exporter.

`material coverage` reads a programme's `ScheduleDetail` **by column name, tolerating any superset**, and deliberately does not enforce that CSV's schema — that is `program verify`'s job.

### Feature contract (assessment)

Platform import files are always *derived* from the master CSV (`assessment emit`), and `assessment verify` checks master ↔ import consistency. A capstone's sprint pack is derived from the spec's sprint table by `assessment sprint-kit`, so the gate wording lives once per language in `core/sprintkit.py`. A quiz or theory exam has two forms; `verify` tells them apart by the files given (`--master` vs `--brief`/`--rubric`), and `--answer-template` checks a written exam's answer sheet, including that it never repeats the questions. Instructor rubrics stay English because `verify` and the grading pipeline parse their headings. Calibration is keyed by **level** (`CPL`, `FR`, `UP_SKILL`/`RE_SKILL` with bands) in `features/common/levels.py`; drift is a **warning, never an error**.

Marks reach FAMS in one of its two import forms, each a reusable block: the **theory mark template** (`grade export fams theory`, `core/grading/fams_theory.py`) — one final mark per trainee per test — for quizzes and the theory exam, and the **practice mark template** (`grade export fams practice`, `fams_practice.py`) — a mark per task over the weights — for the assignments and the practice exam. What both enforce (the template decides the class, the roster's account, never a blank mark) lives once in `fams.py`; a new assessment type picks a form, never a third writer.

Grading never runs learner code on the host; a rubric's behaviour check runs through `assessment sandbox`. Retake policy (`grade merge-retake`: cap 6, keep higher, voided retakes) is flags with defaults, never constants.

## Tests

An autouse fixture in `tests/conftest.py` redirects `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `COPILOT_HOME`, `ANTIGRAVITY_HOME`, `GET_FSA_TRAINING_DONE_AGENTS_HOME` (the shared `~/.agents`), `GET_FSA_TRAINING_DONE_HOME`, `XDG_CACHE_HOME`, and the profile's `GET_FSA_TRAINING_DONE_CONFIG` and `XDG_CONFIG_HOME` into a tmp dir — install tests create and delete skill folders, and this keeps them off the developer's real `~/.claude`. Keep any new test that touches install paths or the env cache under that isolation. Lifecycle tests live in `tests/lifecycle/`, feature tests in `tests/features/<namespace>/`, and payload-wide gates in `tests/test_consistency.py`. `assessment`'s canonical fixtures live in `tests/fixtures/assessment/` and CI byte-compares `emit` output against them; the sandbox's Docker test is skipped when Docker or the postgres image is absent.
