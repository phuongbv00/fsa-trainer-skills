"""Where each part of a senior syllabus goes in the senior vendor form (Ver 4.0).

Same approach as `syllabus_layout.py`, which maps the fresher form: every fixed
reference was read off the real template, `EXPECTATIONS` re-checks the
load-bearing ones before a write, and nothing touches `styles.xml`.

Two things differ from the fresher form and shape this module:

* **The schedule band grows.** The form's session plan holds twenty sample rows
  with its summary block right below. A plan longer than that gets rows inserted
  above the summary, styled like a plain band row, and every formula this
  module owns is rewritten against the band's new extent — the summary's
  `SUMIF`s, its shares, the current/future balance, the data validations and
  the filter. It owns every formula on the sheet, so none is left pointing at
  the old band.
* **The current/future balance is the form's own formula.** It filters the
  syllabus's learning outcomes by need and sums the minutes of every row citing
  one; `verify` checks the same arithmetic (`PRG-S24`). It is a dynamic-array
  formula, so the cell keeps the template's array attributes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from get_fsa_training_done.errors import GftdError
from get_fsa_training_done.features.common.xlsx import refs
from get_fsa_training_done.features.common.xlsx.package import XlsxPackage
from get_fsa_training_done.features.common.xlsx.sheetxml import Sheet, q

from .. import forms
from ..schedule import SCHEDULE_HEADER
from ..syllabus import PASS_CRITERIA, Syllabus, cell_text
from .probe import Expect
from .syllabus_layout import shared_string

SYLLABUS_SHEET = "<Topic Name>_Syllabus"
SCHEDULE_SHEET = "<Topic Name>_Schedule"
AUTHOR_SHEET = "Author and Rec of Changes"
IDENTITY_SHEET = "DV-IDENTITY-0"

#: Fields 1-6 of the syllabus table, in column C.
FIELD_ROWS = {1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 7}
OBJECTIVES_INTRO = "C8"
SKILL_ROWS = range(11, 16)
OUTCOME_ROWS = range(17, 29)
#: The outline's slots: four rows, a skill-and-units pair on each side.
OUTLINE_ROWS = range(30, 34)
OUTLINE_PAIRS = (("C", "D"), ("E", "F"))
TIME_ROWS = range(34, 42)
MINUTES_CELL = "F34"
#: Each material's first row; the rows after it, up to the next, are cleared.
MATERIAL_ROWS = {"Text book": (42, 43), "References": (44, 46), "Technical requirements": (47, 47)}
ASSESSMENT_ROWS = range(48, 53)
DELIVERY_ROWS = range(53, 60)
RETEST = "Re-Test"

#: The schedule sheet: its sample band and the summary block below it.
FIRST_DATA_ROW = 3
LAST_DATA_ROW = 22
#: A plain band row, whose formatting the inserted rows copy.
PROTOTYPE_ROW = 4
SUMMARY_FIRST_ROW = 24
SCHEDULE_COLUMNS = "ABCDEFGHIJ"
#: CSV column -> schedule column. Trainer (H) has no CSV column and is left blank.
SCHEDULE_MAP = {
    "Unit": "A",
    "Training Unit/Chapter": "B",
    "Session": "C",
    "Content": "D",
    "Learning Objectives": "E",
    "Delivery Type": "F",
    "Duration (mins)": "G",
    "Training Format": "I",
    "Training Materials / Logistics & General Notes": "J",
}

AUTHOR_ROWS = {"Creator": 3, "Reviewer": 4, "Approver": 5}
CHANGE_FIRST_ROW = 10
CHANGE_LAST_ROW = 16
CHANGE_COLUMNS = {"date": "B", "changes": "C", "action": "E", "contents": "F", "version": "G"}

EXPECTATIONS = [
    Expect(SYLLABUS_SHEET, "A2", "1"),
    Expect(SYLLABUS_SHEET, "A8", "7"),
    Expect(SYLLABUS_SHEET, "A29", "8"),
    Expect(SYLLABUS_SHEET, "A34", "9"),
    Expect(SYLLABUS_SHEET, "A42", "10"),
    Expect(SYLLABUS_SHEET, "A48", "11"),
    Expect(SYLLABUS_SHEET, "A53", "12"),
    Expect(SYLLABUS_SHEET, "C16", "LO - Codes"),
    Expect(SCHEDULE_SHEET, "F24", "Concept/Lecture"),
    Expect(SCHEDULE_SHEET, "F32", "Total Time"),
    Expect(SCHEDULE_SHEET, "F34", "Current Needs"),
    Expect(SCHEDULE_SHEET, "F35", "Future Needs"),
    Expect(AUTHOR_SHEET, "B9", "Date"),
    Expect(AUTHOR_SHEET, "G9", "Version"),
]
REQUIRED_SHEETS = [SYLLABUS_SHEET, SCHEDULE_SHEET, AUTHOR_SHEET]

#: The form's current/future formula, with the band's last row, the label cell
#: and the syllabus sheet's name filled in.
BALANCE_FORMULA = (
    "_xlfn.LET(\n"
    "  _xlpm.loText, $E${first}:$E${last},\n"
    "  _xlpm.dur,    $G${first}:$G${last},\n"
    "  _xlpm.loList, _xlfn._xlws.FILTER('{syllabus}'!$C$17:$C$28, "
    "'{syllabus}'!$F$17:$F$28={label}),\n"
    "  SUMPRODUCT(\n"
    "    _xlpm.dur *\n"
    "    --_xlfn.BYROW(_xlpm.loText, _xlfn.LAMBDA(_xlpm.x,\n"
    "      SUM(--ISNUMBER(SEARCH(_xlpm.loList, _xlpm.x))) > 0\n"
    "    ))\n"
    "  )\n"
    ")"
)

PLACEHOLDER = re.compile(r"^<(.*)>$", re.DOTALL)


@dataclass(frozen=True)
class Summary:
    """Where the schedule's summary block sits once the band has grown."""

    last_data_row: int

    @property
    def first(self) -> int:
        return self.last_data_row + 2

    def type_rows(self) -> range:
        return range(self.first, self.first + len(forms.SENIOR_DELIVERY_TYPES))

    @property
    def total(self) -> int:
        return self.first + len(forms.SENIOR_DELIVERY_TYPES)

    @property
    def current(self) -> int:
        return self.total + 2

    @property
    def future(self) -> int:
        return self.current + 1

    @property
    def balance_total(self) -> int:
        return self.future + 1


def summary_for(row_count: int) -> Summary:
    return Summary(last_data_row=max(LAST_DATA_ROW, FIRST_DATA_ROW + row_count - 1))


def _clear(sheet: Sheet, *refs_: str) -> None:
    for ref in refs_:
        sheet.clear(ref)


def _put(sheet: Sheet, ref: str, value: str) -> None:
    if value:
        sheet.set_text(ref, cell_text(value))
    else:
        sheet.clear(ref)


def _unbracket(package: XlsxPackage, sheet: Sheet, ref: str) -> None:
    """Drop the `<…>` the form puts round a sample it expects to be replaced."""
    value = shared_string(package, sheet, ref)
    match = PLACEHOLDER.match(value.strip()) if value else None
    if match:
        sheet.set_text(ref, match.group(1))


# -- the schedule sheet ---------------------------------------------------


def write_schedule(package: XlsxPackage, sheet: Sheet, rows: list[dict[str, str]]) -> Summary:
    """Fill the session band, growing it when the plan outruns the sample rows."""
    summary = summary_for(len(rows))
    extra = summary.last_data_row - LAST_DATA_ROW
    prototype = sheet.row_format(PROTOTYPE_ROW)
    if extra:
        sheet.insert_rows(LAST_DATA_ROW + 1, extra)
        for row in range(LAST_DATA_ROW + 1, summary.last_data_row + 1):
            sheet.apply_row_format(prototype, row)

    for row in range(FIRST_DATA_ROW, summary.last_data_row + 1):
        for column in SCHEDULE_COLUMNS:
            sheet.clear(f"{column}{row}")

    for offset, record in enumerate(rows):
        target = FIRST_DATA_ROW + offset
        for header in SCHEDULE_HEADER:
            column = SCHEDULE_MAP.get(header)
            value = (record.get(header) or "").strip()
            if column is None or not value:
                continue
            ref = f"{column}{target}"
            if header == "Duration (mins)":
                try:
                    sheet.set_number(ref, float(value))
                    continue
                except ValueError:
                    pass
            if header == "Unit" and value.isdigit():
                value = f"Unit {value}"
            if header == "Session" and value.replace(".", "", 1).isdigit():
                value = f"Day {float(value):g}"
            sheet.set_text(ref, value)

    keep = [
        merge
        for merge in sheet.merges()
        if not any(
            FIRST_DATA_ROW <= refs.split(end)[1] <= summary.last_data_row
            for end in merge.split(":")
        )
    ]
    sheet.set_merges(keep + _band_merges(rows))

    # The summary's labels are the form's; its formulas are rewritten below on
    # the assumption that they list the delivery types in this order.
    labels = [shared_string(package, sheet, f"F{row}").strip() for row in summary.type_rows()]
    if labels != list(forms.SENIOR_DELIVERY_TYPES):
        raise GftdError(
            "the schedule summary does not list the delivery types the exporter expects",
            hint=f"found {', '.join(labels)}",
        )
    _write_summary(sheet, summary)
    _stretch_validations(sheet, summary.last_data_row)
    sheet.set_auto_filter(f"A2:J{summary.last_data_row}")
    return summary


def _band_merges(rows: list[dict[str, str]]) -> list[str]:
    """Merge the Unit, Chapter and Day columns over contiguous runs."""
    merges: list[str] = []
    for columns, key in ((("A", "B"), ("Unit", "Training Unit/Chapter")), (("C",), ("Session",))):
        start = 0
        while start < len(rows):
            end = start
            while end + 1 < len(rows) and all(
                rows[end + 1].get(name, "") == rows[start].get(name, "") for name in key
            ):
                end += 1
            if end > start:
                for column in columns:
                    merges.append(
                        f"{column}{FIRST_DATA_ROW + start}:{column}{FIRST_DATA_ROW + end}"
                    )
            start = end + 1
    return merges


def _write_summary(sheet: Sheet, summary: Summary) -> None:
    first, last = FIRST_DATA_ROW, summary.last_data_row
    for row in summary.type_rows():
        sheet.set_formula(f"G{row}", f"SUMIF(F${first}:F${last},F{row},G${first}:G${last})")
        sheet.set_formula(f"H{row}", f"G{row}/$G${summary.total}")
    top, bottom = summary.first, summary.total - 1
    sheet.set_formula(f"G{summary.total}", f"SUM(G{top}:G{bottom})")
    sheet.set_formula(f"H{summary.total}", f"SUM(H{top}:H{bottom})")

    for row in (summary.current, summary.future):
        _set_array_formula(
            sheet,
            f"G{row}",
            BALANCE_FORMULA.format(
                first=first, last=last, label=f"F{row}", syllabus=SYLLABUS_SHEET
            ),
        )
        sheet.set_formula(f"H{row}", f"G{row}/G{summary.balance_total}")
    sheet.set_formula(f"G{summary.balance_total}", f"SUM(G{summary.current}:G{summary.future})")
    sheet.set_formula(
        f"H{summary.balance_total}", f"G{summary.balance_total}/G{summary.balance_total}"
    )


def _set_array_formula(sheet: Sheet, ref: str, formula: str) -> None:
    """A dynamic-array formula: the cell keeps the template's `cm` attribute."""
    element = sheet.cell(ref)
    sheet.clear(ref)
    node = element.makeelement(q("f"), {"t": "array", "ref": ref})
    node.text = formula
    element.append(node)


def _stretch_validations(sheet: Sheet, last_row: int) -> None:
    """Point the band's list validations at the whole band."""
    node = sheet.root.find(q("dataValidations"))
    if node is None:
        return
    for validation in node.findall(q("dataValidation")):
        ranges = []
        for part in validation.get("sqref", "").split():
            if ":" not in part:
                ranges.append(part)
                continue
            start, end = part.split(":")
            (c1, r1), (c2, r2) = refs.split(start), refs.split(end)
            if r1 == FIRST_DATA_ROW and r2 == LAST_DATA_ROW:
                r2 = last_row
            ranges.append(f"{refs.cell(c1, r1)}:{refs.cell(c2, r2)}")
        validation.set("sqref", " ".join(ranges))


# -- the syllabus sheet ---------------------------------------------------


def write_syllabus(
    package: XlsxPackage,
    sheet: Sheet,
    syllabus: Syllabus,
    *,
    schedule_sheet_name: str,
    summary: Summary,
    minutes: float,
) -> None:
    for number, row in FIELD_ROWS.items():
        _put(sheet, f"C{row}", syllabus.fields.get(number, ""))
    _put(sheet, OBJECTIVES_INTRO, syllabus.objectives_intro())

    for offset, row in enumerate(SKILL_ROWS):
        skill = syllabus.skills[offset] if offset < len(syllabus.skills) else None
        for column, value in zip(
            "CDEF",
            (skill.name, skill.level, skill.priority, skill.job_outputs) if skill else ("",) * 4,
            strict=True,
        ):
            _put(sheet, f"{column}{row}", value)

    outcomes = syllabus.learning_outcomes
    for offset, row in enumerate(OUTCOME_ROWS):
        outcome = outcomes[offset] if offset < len(outcomes) else None
        for column, value in zip(
            "CDEF",
            (outcome.code, outcome.outcome, outcome.bloom, outcome.balance)
            if outcome
            else ("",) * 4,
            strict=True,
        ):
            _put(sheet, f"{column}{row}", value)

    slots = [(pair, row) for pair in OUTLINE_PAIRS for row in OUTLINE_ROWS]
    for index, ((skill_column, units_column), row) in enumerate(slots):
        entry = syllabus.outline_rows[index] if index < len(syllabus.outline_rows) else None
        _put(sheet, f"{skill_column}{row}", entry.skill if entry else "")
        _put(sheet, f"{units_column}{row}", entry.units if entry else "")
    # The right-hand pair's header only makes sense with a skill under it.
    if len(syllabus.outline_rows) <= len(OUTLINE_ROWS):
        _clear(sheet, "E29", "F29")

    by_label = {shared_string(package, sheet, f"C{row}").strip(): row for row in TIME_ROWS}
    for offset, delivery_type in enumerate(forms.SENIOR_DELIVERY_TYPES):
        row = by_label.get(delivery_type)
        if row is None:
            continue
        sheet.set_formula(f"D{row}", f"'{schedule_sheet_name}'!H{summary.first + offset}")
        _unbracket(package, sheet, f"E{row}")
    sheet.set_text(MINUTES_CELL, f"{minutes:g} minutes")

    for label, (first, last) in MATERIAL_ROWS.items():
        _put(sheet, f"D{first}", syllabus.materials.get(label, ""))
        for row in range(first + 1, last + 1):
            sheet.clear(f"D{row}")

    items = syllabus.assessments
    if len(items) > len(ASSESSMENT_ROWS):
        raise GftdError(
            f"{syllabus.path.name} has {len(items)} assessment rows; the form holds "
            f"{len(ASSESSMENT_ROWS)}",
            hint="fold items together so the scheme fits, Pass Criteria last",
        )
    for offset, row in enumerate(ASSESSMENT_ROWS):
        item = items[offset] if offset < len(items) else None
        if item is None:
            _clear(sheet, *(f"{column}{row}" for column in "CDEF"))
            continue
        sheet.set_text(f"C{row}", item.item)
        if item.count is not None:
            sheet.set_number(f"D{row}", item.count)
        else:
            sheet.clear(f"D{row}")
        if item.item == PASS_CRITERIA:
            # E:F is one merged cell on this row: the criteria's wording.
            _put(sheet, f"E{row}", item.notes)
            sheet.clear(f"F{row}")
            continue
        if item.weight is not None:
            sheet.set_number(f"E{row}", item.weight)
        else:
            sheet.clear(f"E{row}")
        _put(sheet, f"F{row}", item.notes)

    for row in DELIVERY_ROWS:
        label = shared_string(package, sheet, f"C{row}").strip()
        value = syllabus.delivery.get(label, "")
        if label == RETEST:
            # The count in D, the policy in words beside it.
            count = re.search(r"\d+", value)
            if count:
                sheet.set_number(f"D{row}", int(count.group(0)))
            else:
                sheet.clear(f"D{row}")
            _put(sheet, f"E{row}", value)
            continue
        _put(sheet, f"D{row}", value)


def write_authors(sheet: Sheet, syllabus: Syllabus) -> None:
    for role, row in AUTHOR_ROWS.items():
        author = syllabus.author(role)
        values = (author.name, author.account, author.unit, author.notes) if author else ("",) * 4
        for column, value in zip("CDEF", values, strict=True):
            _put(sheet, f"{column}{row}", value)

    for offset, row in enumerate(range(CHANGE_FIRST_ROW, CHANGE_LAST_ROW + 1)):
        change = syllabus.changes[offset] if offset < len(syllabus.changes) else None
        for name, column in CHANGE_COLUMNS.items():
            _put(sheet, f"{column}{row}", getattr(change, name) if change else "")


__all__ = [
    "AUTHOR_SHEET",
    "EXPECTATIONS",
    "IDENTITY_SHEET",
    "REQUIRED_SHEETS",
    "SCHEDULE_SHEET",
    "SYLLABUS_SHEET",
    "Summary",
    "summary_for",
    "write_authors",
    "write_schedule",
    "write_syllabus",
]
