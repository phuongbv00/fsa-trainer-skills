"""The two syllabus forms FSA uses, and how a syllabus picks one.

FSA keeps two vendor forms for a topic syllabus:

* **fresher** — `Template_Import_Syllabus.xlsx`, for the `CPL` and `FR`
  programmes: a technical group, one training audience, objectives as
  outcome-standard codes, a numbered outline.
* **senior** — `Template_Import_Syllabus_Senior.xlsx` (the form's own "Ver
  4.0"), for `UP_SKILL` and `RE_SKILL`: the audience's job profile and rank, the
  skills the topic builds with their level and priority, learning outcomes with
  a Bloom level and a current/future need, an outline per skill, a Self-learning
  delivery type, and a delivery format per session.

The form follows the level the topic code claims (`codes.level_key_for`); a
code that claims none falls back to the shape of the document. Everything that
differs between the two — section numbers, field positions, the closed
vocabularies — lives here, so the parser, the checks, the allocation table and
the exporters read one description rather than each keeping its own.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import codes as codes_mod

#: The delivery types each form's workbook lists, in the row order of its Time
#: Allocation table.
FRESHER_DELIVERY_TYPES = (
    "Concept/Lecture",
    "Assignment/Lab",
    "Guides/Review",
    "Seminar/Workshop",
    "Class Meeting",
    "Test/Quiz",
    "Exam",
)
SENIOR_DELIVERY_TYPES = (
    "Concept/Lecture",
    "Self-learning",
    "Seminar/Workshop",
    "Class Meeting",
    "Assignment/Lab",
    "Guides/Review",
    "Test/Quiz",
    "Exam",
)


@dataclass(frozen=True)
class Form:
    key: str
    #: Level keys (`levels.py`) whose topics use this form.
    levels: tuple[str, ...]
    template: str
    #: Positions in the `| # | Field | Value |` table.
    name_field: int
    code_field: int
    version_field: int
    objectives_heading: str
    outline_heading: str
    time_heading: str
    materials_heading: str
    assessment_heading: str
    delivery_heading: str
    delivery_types: tuple[str, ...]
    #: The Training Format column's closed list.
    training_formats: tuple[str, ...]
    #: Rows the record of changes holds.
    change_rows: int
    #: The Pass Criteria count when `--pass-mark` is not given: the figure the
    #: form's own sample carries.
    pass_mark: int


FRESHER = Form(
    key="fresher",
    levels=("CPL", "FR"),
    template="Template_Import_Syllabus.xlsx",
    name_field=2,
    code_field=3,
    version_field=4,
    objectives_heading="### 6. Course Objectives",
    outline_heading="### 7. Topic Outline",
    time_heading="### 8. Time Allocation",
    materials_heading="### 9. Training Materials & Environments",
    assessment_heading="### 10. Assessment Scheme",
    delivery_heading="### 11. Training Delivery Principles",
    delivery_types=FRESHER_DELIVERY_TYPES,
    training_formats=("Blended",),
    change_rows=5,
    pass_mark=6,
)

SENIOR = Form(
    key="senior",
    levels=("UP_SKILL", "RE_SKILL"),
    template="Template_Import_Syllabus_Senior.xlsx",
    name_field=1,
    code_field=2,
    version_field=3,
    objectives_heading="### 7. Course Objectives",
    outline_heading="### 8. Topic Outline",
    time_heading="### 9. Time Allocation",
    materials_heading="### 10. Training Materials & Environments",
    assessment_heading="### 11. Assessment Scheme",
    delivery_heading="### 12. Training Delivery Principles",
    delivery_types=SENIOR_DELIVERY_TYPES,
    training_formats=("Online", "Offline", "Virtual", "Hybrid"),
    change_rows=7,
    pass_mark=8,
)

FORMS = (FRESHER, SENIOR)
BY_KEY = {form.key: form for form in FORMS}

#: Every delivery type either form accepts.
ALL_DELIVERY_TYPES = tuple(dict.fromkeys(FRESHER_DELIVERY_TYPES + SENIOR_DELIVERY_TYPES))

#: The senior form's closed lists, as its data validations spell them.
SKILL_LEVELS = (
    "Level 1: Basic",
    "Level 2: Intermediate",
    "Level 3: Advanced",
    "Level 4: Expert",
)
SKILL_PRIORITIES = ("Primary", "Secondary")
MAX_SECONDARY_SKILLS = 4
#: Rows the senior form gives learning outcomes and outline skills.
MAX_OUTCOMES = 12
MAX_OUTLINE_ROWS = 8
BLOOM_LEVELS = (
    "B1 – Remember",
    "B2 – Understand",
    "B3 – Apply",
    "B4 – Analyze",
    "B5 – Evaluate",
    "B6 – Create",
)
CURRENT, FUTURE = "Current Needs", "Future Needs"
BALANCES = (CURRENT, FUTURE)
#: The guideline's target share of learning time on current needs, and how far
#: a plan may sit from it before verify says so.
CURRENT_TARGET = 70.0
BALANCE_TOLERANCE = 10.0


def for_code(code: str) -> Form | None:
    """The form a topic code's level calls for, or None when it claims no level."""
    key = codes_mod.level_key_for(code)
    return next((form for form in FORMS if key in form.levels), None)


def for_text(text: str) -> Form | None:
    """The form a document is written in, read off its Course Objectives heading."""
    return next((form for form in FORMS if form.objectives_heading in text), None)


def resolve(code: str, text: str) -> Form:
    """The document's own shape first, then its code, then the fresher form."""
    return for_text(text) or for_code(code) or FRESHER


__all__ = [
    "ALL_DELIVERY_TYPES",
    "BALANCES",
    "BLOOM_LEVELS",
    "BY_KEY",
    "CURRENT",
    "FORMS",
    "FRESHER",
    "FUTURE",
    "MAX_OUTCOMES",
    "MAX_OUTLINE_ROWS",
    "MAX_SECONDARY_SKILLS",
    "SENIOR",
    "SKILL_LEVELS",
    "SKILL_PRIORITIES",
    "Form",
    "for_code",
    "for_text",
    "resolve",
]
