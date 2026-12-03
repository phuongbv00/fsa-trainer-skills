"""The topic syllabus document: `<TOPIC>_Syllabus.md`.

The section order is fixed by the export contract — the vendor workbook writes
each section to a hard-coded cell range — so this reads by literal heading and
returns "" for anything missing, letting the verifier name the absent section
rather than guessing at a shape.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from get_fsa_training_done.errors import UsageError

from . import forms
from .forms import Form
from .mdtable import rows_after_header, section

H1 = re.compile(r"^# ([A-Za-z0-9_]+) — (.+)$", re.MULTILINE)
DAYS = re.compile(r"^\*\*Days:\*\* (\d+)$", re.MULTILINE)

#: Literal section headings, in the order the export contract fixes them. The
#: numbered ones are the fresher form's; `forms.SENIOR` numbers its own.
FIELDS_HEADING = "## Syllabus"
OBJECTIVES_HEADING = forms.FRESHER.objectives_heading
OUTLINE_HEADING = forms.FRESHER.outline_heading
TIME_HEADING = forms.FRESHER.time_heading
MATERIALS_HEADING = forms.FRESHER.materials_heading
ASSESSMENT_HEADING = forms.FRESHER.assessment_heading
DELIVERY_HEADING = forms.FRESHER.delivery_heading
AUTHOR_HEADING = "## Author and Rec of Changes"
AUTHORSHIP_HEADING = "### AUTHORSHIP"
CHANGES_HEADING = "### RECORD OF CHANGES"

#: The version field (4 on the fresher form, 3 on the senior one). A new
#: syllabus is version 0.1, with one 'A' change record; each revision raises the
#: last number and adds a record (PRG-S16, PRG-S20). A blank field means 0.1, in
#: the workbook and its file name.
VERSION_FIELD = forms.FRESHER.version_field
DEFAULT_VERSION = "0.1"


def version_key(version: str) -> tuple[int, ...] | None:
    """`0.2` -> (0, 2); None when it is not dot-separated numbers."""
    parts = version.strip().removeprefix("v").removeprefix("V").split(".")
    if not all(part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def bump(version: str) -> str:
    """The next version: the last number raised by one (0.1 -> 0.2, 0.9 -> 0.10)."""
    key = version_key(version)
    if key is None:
        raise ValueError(f"not a version: {version!r}")
    return ".".join(str(n) for n in (*key[:-1], key[-1] + 1))


OUTCOMES_LEAD = "After completing the topic, trainees will be able to:"

#: Sections the export contract has no cell for. Present in a source document,
#: they are silently dropped on export, so they are an error rather than extra.
FORBIDDEN_SECTIONS = ("### Duration", "### Prerequisites")
FORBIDDEN_FOOTER = re.compile(r"Schedule detail:", re.IGNORECASE)

PASS_CRITERIA = "Pass Criteria"


@dataclass(frozen=True)
class Objective:
    name: str
    code: str
    description: str


@dataclass(frozen=True)
class Skill:
    """A skill the senior form's topic builds, from the FSA skill taxonomy."""

    name: str
    level: str
    priority: str
    job_outputs: str


@dataclass(frozen=True)
class LearningOutcome:
    code: str
    outcome: str
    bloom: str
    balance: str


@dataclass(frozen=True)
class OutlineRow:
    """One skill of the senior form's outline, and the units that teach it."""

    skill: str
    units: str


@dataclass(frozen=True)
class TimeRow:
    delivery_type: str
    share: float


@dataclass(frozen=True)
class AssessmentItem:
    item: str
    count: int | None
    #: None when the cell is blank, which is what Pass Criteria requires.
    weight: float | None
    notes: str


@dataclass(frozen=True)
class Author:
    role: str
    name: str
    account: str
    unit: str
    notes: str


@dataclass(frozen=True)
class Change:
    date: str
    changes: str
    action: str
    contents: str
    version: str


@dataclass(frozen=True)
class Syllabus:
    path: Path
    text: str
    code: str
    title: str
    fields: dict[int, str]
    objectives: tuple[Objective, ...]
    outcomes: tuple[str, ...]
    outline: tuple[str, ...]
    days: int
    time_rows: tuple[TimeRow, ...]
    materials: dict[str, str]
    assessments: tuple[AssessmentItem, ...]
    delivery: dict[str, str]
    authors: tuple[Author, ...]
    changes: tuple[Change, ...]

    #: Prose between the Course Objectives heading and its first table.
    objectives_lead: str = ""
    form: Form = forms.FRESHER
    #: The senior form's parts; empty on a fresher syllabus.
    skills: tuple[Skill, ...] = ()
    learning_outcomes: tuple[LearningOutcome, ...] = ()
    outline_rows: tuple[OutlineRow, ...] = ()

    def objectives_intro(self) -> str:
        return self.objectives_lead

    @property
    def version(self) -> str:
        return self.fields.get(self.form.version_field, "")

    def objective_codes(self) -> set[str]:
        """The codes a session may cite: outcome standards, or learning outcomes."""
        if self.form is forms.SENIOR:
            return {outcome.code for outcome in self.learning_outcomes if outcome.code}
        return {objective.code for objective in self.objectives if objective.code}

    def shares(self) -> dict[str, float]:
        return {row.delivery_type: row.share for row in self.time_rows}

    def author(self, role: str) -> Author | None:
        return next((a for a in self.authors if a.role == role), None)


def _number(value: str) -> float | None:
    text = value.replace("%", "").replace(",", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def cell_text(value: str) -> str:
    """A Markdown cell as the workbook shows it: `<br>` is a line break."""
    return re.sub(r"\s*<br\s*/?>\s*", "\n", value).strip()


def parse(path: Path) -> Syllabus:
    if not path.is_file():
        raise UsageError(f"syllabus not found: {path}")
    text = path.read_text(encoding="utf-8")

    heading = H1.search(text)
    code = heading.group(1) if heading else path.stem.removesuffix("_Syllabus")
    form = forms.resolve(code, text)

    fields_text = section(text, FIELDS_HEADING, form.objectives_heading)
    fields = {
        int(row[0]): row[2]
        for row in rows_after_header(fields_text, ["#", "Field", "Value"])
        if len(row) >= 3 and row[0].isdigit()
    }
    if not fields.get(form.version_field, "").strip():
        fields[form.version_field] = DEFAULT_VERSION

    objectives_text = section(text, form.objectives_heading, form.outline_heading)
    objectives_lead = objectives_text.split("\n|")[0].strip() if "|" in objectives_text else ""
    if objectives_lead.startswith("|"):
        objectives_lead = ""
    objectives: tuple[Objective, ...] = ()
    outcomes: tuple[str, ...] = ()
    skills: tuple[Skill, ...] = ()
    learning_outcomes: tuple[LearningOutcome, ...] = ()
    outline_rows: tuple[OutlineRow, ...] = ()

    outline_text = section(text, form.outline_heading, form.time_heading)
    if form is forms.SENIOR:
        skills = tuple(
            Skill(name=row[0], level=row[1], priority=row[2], job_outputs=row[3])
            for row in _table(objectives_text, ["Skill", "Level", "Priority", "Job Outputs"])
            if len(row) >= 4 and row[0]
        )
        learning_outcomes = tuple(
            LearningOutcome(code=row[0], outcome=row[1], bloom=row[2], balance=row[3])
            for row in _table(
                objectives_text, ["Code", "Learning Outcome", "Bloom Level", "Balance"]
            )
            if len(row) >= 4 and row[0]
        )
        outline_rows = tuple(
            OutlineRow(skill=row[0], units=row[1])
            for row in _table(outline_text, ["Skill", "Units"])
            if len(row) >= 2 and row[0]
        )
        outline = tuple(row.skill for row in outline_rows)
    else:
        objectives = tuple(
            Objective(name=row[0], code=row[1], description=row[2])
            for row in rows_after_header(objectives_text, ["Name", "Code", "Description"])
            if len(row) >= 3 and row[0]
        )
        if OUTCOMES_LEAD in objectives_text:
            tail = objectives_text[objectives_text.index(OUTCOMES_LEAD) :]
            outcomes = tuple(
                line[2:].strip() for line in tail.splitlines() if line.startswith("- ")
            )
        outline = tuple(
            match.group(1).strip()
            for match in (re.match(r"^\d+\.\s+(.+)$", line) for line in outline_text.splitlines())
            if match
        )

    time_text = section(text, form.time_heading, form.materials_heading)
    days_match = DAYS.search(time_text)
    time_rows = tuple(
        TimeRow(delivery_type=row[0], share=_number(row[1]) or 0.0)
        for row in rows_after_header(time_text, ["Delivery Type", "Share"])
        if len(row) >= 2 and row[0] in form.delivery_types
    )

    materials_text = section(text, form.materials_heading, form.assessment_heading)
    materials = {
        row[0]: row[1]
        for row in rows_after_header(materials_text, ["Item", "Value"])
        if len(row) >= 2 and row[0]
    }

    assessment_text = section(text, form.assessment_heading, form.delivery_heading)
    assessments = tuple(
        AssessmentItem(
            item=row[0],
            count=int(_number(row[1])) if _number(row[1]) is not None else None,
            weight=_number(row[2]),
            notes=row[3] if len(row) > 3 else "",
        )
        for row in rows_after_header(assessment_text, ["Item", "Count", "Weight", "Notes"])
        if len(row) >= 3 and row[0]
    )

    delivery_text = section(text, form.delivery_heading, AUTHOR_HEADING)
    delivery = {
        row[0]: row[1]
        for row in rows_after_header(delivery_text, ["Item", "Value"])
        if len(row) >= 2 and row[0]
    }

    author_text = section(text, AUTHORSHIP_HEADING, CHANGES_HEADING)
    authors = tuple(
        Author(role=row[0], name=row[1], account=row[2], unit=row[3], notes=row[4])
        for row in rows_after_header(author_text, ["Role", "Name", "Account", "Unit", "Notes"])
        if len(row) >= 5 and row[0]
    )

    changes_text = section(text, CHANGES_HEADING, None)
    changes = tuple(
        Change(date=row[0], changes=row[1], action=row[2], contents=row[3], version=row[4])
        # "A*, M, D" carries a literal asterisk, and the preamble line above the
        # table is `\*A - Added ...` — neither is a table row, and neither may
        # be mistaken for one.
        for row in rows_after_header(changes_text, ["Date", "Changes", "A*, M, D"])
        if len(row) >= 5 and row[0]
    )

    return Syllabus(
        path=path,
        text=text,
        code=heading.group(1) if heading else "",
        title=heading.group(2).strip() if heading else "",
        fields=fields,
        objectives=objectives,
        objectives_lead=objectives_lead,
        outcomes=outcomes,
        outline=outline,
        days=int(days_match.group(1)) if days_match else 0,
        time_rows=time_rows,
        materials=materials,
        assessments=assessments,
        delivery=delivery,
        authors=authors,
        changes=changes,
        form=form,
        skills=skills,
        learning_outcomes=learning_outcomes,
        outline_rows=outline_rows,
    )


def _table(text: str, header: list[str]) -> list[list[str]]:
    """The rows of the table under `header`, stopping at the next table.

    The senior form's objectives section holds two tables back to back, and
    `rows_after_header` alone would read the second one's rows into the first.
    """
    rows = rows_after_header(text, header)
    for index, row in enumerate(rows):
        if row and row[0] in {"Skill", "Code"} and row[: len(header)] != header:
            return rows[:index]
    return rows


__all__ = [
    "FORBIDDEN_FOOTER",
    "FORBIDDEN_SECTIONS",
    "PASS_CRITERIA",
    "AssessmentItem",
    "Author",
    "Change",
    "LearningOutcome",
    "Objective",
    "OutlineRow",
    "Skill",
    "Syllabus",
    "TimeRow",
    "cell_text",
    "parse",
]
