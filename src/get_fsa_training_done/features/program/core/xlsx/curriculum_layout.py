"""Where each part of a programme goes in the vendor curriculum form.

The form — `Template_Training Program Curriculum`, shipped with the skill as a
`.xlsx` under `features/program/templates/` — holds five production sheets, each
a header and a short *sample band* of placeholder rows sized for a toy
programme. A real programme has more modules than the band, more days than the
calendar, and more weeks than the master schedule, so this writer does three
things the syllabus writer never needs:

* **it grows a band**: rows below a table (the TOTAL row, the notes, the OST
  count row, the sections of the Introduction) move down to make room, with
  their merges;
* **it reads formatting off the samples rather than copying a row blindly**:
  the sample rows carry *sample* shading — a coloured semester span, a shaded
  scheduled day — so each written cell takes the style its own content calls
  for, captured from the template before anything is written;
* **it widens the calendar** by repeating the first sample week's weekday
  styles, and stretches the narrow day-column run to cover every day.

Every fixed reference below was read off the form and is re-checked by
`EXPECTATIONS` before a write. Nothing touches `styles.xml`: every style index
written is one the template already uses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from get_fsa_training_done.errors import GftdError
from get_fsa_training_done.features.common.xlsx import refs
from get_fsa_training_done.features.common.xlsx.package import XlsxPackage
from get_fsa_training_done.features.common.xlsx.sheetxml import Sheet

from ..checks import weekday_index
from ..csvio import Table
from ..program import Program
from .probe import Expect

INTRO_SHEET = "Introduction"
MASTER_SHEET = "Master Schedule"
OST_SHEET = "OST - Module Mapping"
DETAILED_SHEET = "Detailed Schedule"
TOPIC_SHEET = "Topic List"
IDENTITY_SHEET = "DV-IDENTITY-0"

REQUIRED_SHEETS = [INTRO_SHEET, MASTER_SHEET, OST_SHEET, DETAILED_SHEET, TOPIC_SHEET]

EXPECTATIONS = [
    Expect(INTRO_SHEET, "B5", "The Modules"),
    Expect(INTRO_SHEET, "B8", "Module Name"),
    Expect(INTRO_SHEET, "B11", "TOTAL"),
    Expect(INTRO_SHEET, "B13", "Schedule Design"),
    Expect(INTRO_SHEET, "B16", "Mapping"),
    Expect(INTRO_SHEET, "B19", "Topic List"),
    Expect(MASTER_SHEET, "B2", "Semester"),
    Expect(MASTER_SHEET, "E2", "W1"),
    Expect(MASTER_SHEET, "B8", "Notes:"),
    Expect(OST_SHEET, "A4", "Code"),
    Expect(OST_SHEET, "H3", "Mapping to Training Modules"),
    Expect(DETAILED_SHEET, "E5", "Semester>"),
    Expect(DETAILED_SHEET, "E7", "Day>"),
    Expect(DETAILED_SHEET, "B8", "Topic"),
    Expect(DETAILED_SHEET, "F7", "D1"),
    Expect(TOPIC_SHEET, "B2", "Topic Code"),
]

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class Band:
    """A table: its header row, its sample rows, and the row after them."""

    header_row: int
    first_row: int
    sample_rows: int

    @property
    def next_row(self) -> int:
        return self.first_row + self.sample_rows

    def extra(self, count: int) -> int:
        """Rows to insert so `count` rows fit."""
        return max(0, count - self.sample_rows)


INTRO = Band(header_row=8, first_row=9, sample_rows=2)
MASTER = Band(header_row=2, first_row=3, sample_rows=5)
OST = Band(header_row=4, first_row=5, sample_rows=4)
DETAILED = Band(header_row=8, first_row=9, sample_rows=4)
TOPICS = Band(header_row=2, first_row=3, sample_rows=3)

#: Introduction, relative to the TOTAL row: (number, heading) row and body row
#: of sections 2-4.
INTRO_SECTION_OFFSETS = ((2, 3), (5, 6), (8, 9))
MASTER_FIRST_WEEK_COLUMN = 5  # E
OST_FIRST_MODULE_COLUMN = 8  # H
DETAILED_FIRST_DAY_COLUMN = 6  # F
DETAILED_HEADER_ROWS = (5, 6, 7, 8)


@dataclass
class Sources:
    program: Program
    master: Table
    detailed: Table
    ost: Table
    topics: Table
    first_weekday: str = "mon"
    sections: dict[int, tuple[str, str]] = field(default_factory=dict)


# -- reading the curriculum document ------------------------------------------


def sections(text: str) -> dict[int, tuple[str, str]]:
    """`### N. Title` -> (title, first paragraph), backticks dropped."""
    found: dict[int, tuple[str, str]] = {}
    blocks = re.split(r"^### (\d+)\. (.+)$", text, flags=re.MULTILINE)
    for index in range(1, len(blocks) - 2, 3):
        number, title, body = int(blocks[index]), blocks[index + 1].strip(), blocks[index + 2]
        paragraph = ""
        for chunk in re.split(r"\n\s*\n", body.strip()):
            chunk = chunk.strip()
            if chunk and not chunk.startswith("|") and not chunk.startswith("#"):
                paragraph = " ".join(line.strip() for line in chunk.splitlines())
                break
        found[number] = (title, paragraph.replace("`", ""))
    return found


# -- small helpers -------------------------------------------------------------


def _put(sheet: Sheet, ref: str, value: str) -> None:
    """Write a CSV cell: a number as a number, text as text, blank as nothing."""
    value = (value or "").strip()
    if not value:
        sheet.clear(ref)
        return
    try:
        number = float(value)
    except ValueError:
        sheet.set_text(ref, value)
        return
    sheet.set_number(ref, number)


def _clear_row_values(sheet: Sheet, row: int, first: int, last: int) -> None:
    for column in range(first, last + 1):
        sheet.clear(refs.cell(column, row))


def _last_column(sheet: Sheet, row: int) -> int:
    columns = [refs.split(ref)[0] for ref in sheet.refs_present() if refs.split(ref)[1] == row]
    return max(columns, default=1)


def _drop_band_merges(sheet: Sheet, first: int, last: int) -> list[str]:
    return [
        merge for merge in sheet.merges() if not first <= refs.split(merge.split(":")[0])[1] <= last
    ]


def _number_of(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _day_columns(table: Table) -> list[str]:
    return [header for header in table.headers if re.fullmatch(r"D\d+", header)]


def _week_columns(table: Table) -> list[str]:
    return [header for header in table.headers if re.fullmatch(r"W\d+", header)]


def _semester_weeks(detailed: Table) -> dict[str, tuple[int, int]]:
    """Semester -> (first week, last week) its modules are scheduled in."""
    days = _day_columns(detailed)
    spans: dict[str, list[int]] = {}
    for row in detailed.rows:
        semester = row.get("Semester", "")
        for day in days:
            if _number_of(row.get(day, "")):
                week = (int(day[1:]) - 1) // 7 + 1
                spans.setdefault(semester, []).append(week)
    return {semester: (min(weeks), max(weeks)) for semester, weeks in spans.items() if weeks}


def _first_of_group(rows: list[dict[str, str]], column: str) -> list[bool]:
    seen: set[str] = set()
    flags = []
    for row in rows:
        value = row.get(column, "")
        flags.append(value not in seen)
        seen.add(value)
    return flags


# -- the sheets ----------------------------------------------------------------


def write_introduction(sheet: Sheet, program: Program, parts: dict[int, tuple[str, str]]) -> None:
    modules = program.modules
    band = INTRO
    extra = band.extra(len(modules))
    prototype = sheet.row_format(band.first_row)
    total_row_format = sheet.row_format(band.next_row)
    sheet.insert_rows(band.next_row, extra)
    last_band_row = band.next_row - 1 + extra

    sheet.set_text("A1", program.title)
    sheet.set_text("A3", f"for Roles: {program.role}")
    if parts.get(1, ("", ""))[1]:
        sheet.set_text("B6", parts[1][1])
    sheet.set_text("E8", "Duration\n(days)")

    for row in range(band.first_row, last_band_row + 1):
        sheet.apply_row_format(prototype, row)
    for offset, module in enumerate(modules):
        row = band.first_row + offset
        sheet.set_number(f"A{row}", module.number)
        sheet.set_text(f"B{row}", module.name)
        sheet.set_text(f"C{row}", module.code)
        sheet.set_number(f"D{row}", module.hours)
        sheet.set_number(f"E{row}", module.days)
        if module.description:
            sheet.set_text(f"F{row}", module.description)

    merges = _drop_band_merges(sheet, band.first_row, last_band_row)
    merges += [f"F{band.first_row + i}:G{band.first_row + i}" for i in range(len(modules))]
    sheet.set_merges(merges)

    total = last_band_row + 1
    sheet.apply_row_format(total_row_format, total)
    sheet.set_text(f"B{total}", "TOTAL")
    last_module_row = band.first_row + max(len(modules), 1) - 1
    sheet.set_formula(f"D{total}", f"SUM(D{band.first_row}:D{last_module_row})")
    sheet.set_formula(f"E{total}", f"SUM(E{band.first_row}:E{last_module_row})")

    for number, (heading_offset, body_offset) in zip((2, 3, 4), INTRO_SECTION_OFFSETS, strict=True):
        title, body = parts.get(number, ("", ""))
        if title:
            sheet.set_text(f"B{total + heading_offset}", title)
        if body:
            sheet.set_text(f"B{total + body_offset}", body)


def write_master(sheet: Sheet, master: Table, detailed: Table) -> None:
    band = MASTER
    rows = master.rows
    weeks = _week_columns(master)
    first_week = MASTER_FIRST_WEEK_COLUMN

    # Template formatting, read before anything is written.
    first_of_semester = sheet.row_format(band.first_row)
    later_in_semester = sheet.row_format(band.first_row + 1)
    blank_row = sheet.row_format(band.next_row - 1)
    header_style = sheet.style_of(refs.cell(first_week, band.header_row))
    semester_styles = [
        style
        for style in (
            sheet.style_of(refs.cell(first_week, band.first_row)),
            sheet.style_of(refs.cell(first_week + 4, band.first_row + 2)),
        )
        if style
    ]
    template_last_header = _last_column(sheet, band.header_row)

    extra = band.extra(len(rows))
    sheet.insert_rows(band.next_row, extra)
    last_band_row = band.next_row - 1 + extra

    _clear_row_values(sheet, band.header_row, 2, max(template_last_header, 4 + len(weeks)))
    for offset, header in enumerate(master.headers):
        ref = refs.cell(2 + offset, band.header_row)
        sheet.set_text(ref, header)
        if offset >= 3:
            sheet.set_style(ref, header_style)

    spans = _semester_weeks(detailed)
    semesters = list(dict.fromkeys(row.get("Semester", "") for row in rows))
    firsts = _first_of_group(rows, "Semester")
    for offset in range(last_band_row - band.first_row + 1):
        row = band.first_row + offset
        if offset >= len(rows):
            sheet.apply_row_format(blank_row, row)
            continue
        record = rows[offset]
        sheet.apply_row_format(first_of_semester if firsts[offset] else later_in_semester, row)
        semester = record.get("Semester", "")
        if firsts[offset]:
            sheet.set_text(f"B{row}", semester)
        sheet.set_text(f"C{row}", record.get("Topics", ""))
        sheet.set_text(f"D{row}", record.get("Module", ""))
        index = semesters.index(semester)
        colour = semester_styles[index % len(semester_styles)] if semester_styles else None
        span = spans.get(semester)
        for week_offset, week in enumerate(weeks):
            ref = refs.cell(first_week + week_offset, row)
            number = int(week[1:])
            in_span = span is not None and span[0] <= number <= span[1]
            sheet.set_style(ref, colour if in_span else sheet.row_style(row))
            _put(sheet, ref, record.get(week, ""))


def write_ost(sheet: Sheet, ost: Table) -> None:
    band = OST
    rows = ost.rows
    modules = ost.headers[OST_FIRST_MODULE_COLUMN - 1 :]
    first_module = OST_FIRST_MODULE_COLUMN
    last_column = first_module + len(modules) - 1

    prototype = sheet.row_format(band.first_row)
    count_format = sheet.row_format(band.next_row)
    header_style = sheet.style_of(refs.cell(first_module, band.header_row))
    group_style = sheet.style_of(refs.cell(first_module + 1, band.header_row - 1))
    mark_style = sheet.style_of(refs.cell(first_module, band.first_row))
    count_style = sheet.style_of(refs.cell(first_module, band.next_row))
    template_last = _last_column(sheet, band.header_row)

    extra = band.extra(len(rows))
    sheet.insert_rows(band.next_row, extra)
    last_band_row = band.next_row - 1 + extra
    count_row = last_band_row + 1

    _clear_row_values(sheet, band.header_row, 1, max(template_last, last_column))
    for offset, header in enumerate(ost.headers):
        ref = refs.cell(1 + offset, band.header_row)
        sheet.set_text(ref, header)
        if offset + 1 > template_last:
            sheet.set_style(ref, header_style)
    for column in range(template_last + 1, last_column + 1):
        sheet.set_style(refs.cell(column, band.header_row - 1), group_style)

    for offset in range(last_band_row - band.first_row + 1):
        row = band.first_row + offset
        sheet.apply_row_format(prototype, row)
        if offset >= len(rows):
            continue
        for index, header in enumerate(ost.headers):
            ref = refs.cell(1 + index, row)
            if 1 + index > template_last:
                sheet.set_style(ref, mark_style)
            _put(sheet, ref, rows[offset].get(header, ""))

    sheet.apply_row_format(count_format, count_row)
    last_data_row = band.first_row + max(len(rows), 1) - 1
    for column in range(first_module, last_column + 1):
        letter = refs.column_letter(column)
        ref = f"{letter}{count_row}"
        sheet.set_style(ref, count_style)
        sheet.set_formula(ref, f"COUNTA({letter}{band.first_row}:{letter}{last_data_row})")
    sheet.set_auto_filter(f"A{band.header_row}:{refs.column_letter(last_column)}{count_row}")


def write_detailed(
    sheet: Sheet, detailed: Table, *, first_weekday: str, schedule_note: str
) -> None:
    band = DETAILED
    rows = detailed.rows
    days = _day_columns(detailed)
    first_day = DETAILED_FIRST_DAY_COLUMN
    last_day = first_day + len(days) - 1
    start = weekday_index(first_weekday)

    # Formatting by weekday, read off the template's sample weeks. The first
    # sample week's data row shades its scheduled cells; the second week's
    # cells are the unscheduled look of each weekday.
    def weekday_of(column: int) -> int:
        return (start + column - first_day) % 7

    # The form's own calendar starts on a Monday, whatever the programme's does.
    template_columns = {day: first_day + day for day in range(7)}
    header_styles = {
        row: {
            day: sheet.style_of(refs.cell(column, row)) for day, column in template_columns.items()
        }
        for row in DETAILED_HEADER_ROWS
    }
    base_styles = {
        day: sheet.style_of(refs.cell(column + 7, band.first_row))
        for day, column in template_columns.items()
    }
    scheduled_style = sheet.style_of(refs.cell(first_day, band.first_row))
    first_of_semester = sheet.row_format(band.first_row)
    later_semester_label = sheet.style_of(f"A{band.first_row + 1}")
    template_last = max(_last_column(sheet, row) for row in DETAILED_HEADER_ROWS)

    extra = band.extra(len(rows))
    sheet.insert_rows(band.next_row, extra)
    last_band_row = band.next_row - 1 + extra

    if schedule_note:
        sheet.set_text("B2", schedule_note)
        sheet.clear("B3")

    for row in DETAILED_HEADER_ROWS:
        _clear_row_values(sheet, row, first_day, max(template_last, last_day))
        for column in range(first_day, last_day + 1):
            sheet.set_style(refs.cell(column, row), header_styles[row][weekday_of(column)])
    sheet.set_text("E5", "Semester>")
    sheet.set_text("E6", "Week>")
    sheet.set_text("E7", "Day>")
    for offset, header in enumerate(detailed.headers[: first_day - 1]):
        sheet.set_text(refs.cell(1 + offset, band.header_row), header)

    semester_start: dict[str, int] = {}
    for record in rows:
        for day in days:
            if _number_of(record.get(day, "")):
                semester = record.get("Semester", "")
                semester_start[semester] = min(semester_start.get(semester, 10**9), int(day[1:]))
                break
    for semester, day in semester_start.items():
        sheet.set_text(refs.cell(first_day + day - 1, 5), semester)
    for index, day in enumerate(days):
        column = first_day + index
        if index % 7 == 0:
            sheet.set_text(refs.cell(column, 6), f"W{index // 7 + 1}")
        sheet.set_text(refs.cell(column, 7), day)
        sheet.set_text(refs.cell(column, band.header_row), WEEKDAYS[weekday_of(column)])

    firsts = _first_of_group(rows, "Semester")
    for offset in range(last_band_row - band.first_row + 1):
        row = band.first_row + offset
        sheet.apply_row_format(first_of_semester, row)
        _clear_row_values(sheet, row, first_day, max(template_last, last_day))
        if offset >= len(rows):
            sheet.set_style(f"A{row}", later_semester_label)
            continue
        record = rows[offset]
        if firsts[offset]:
            sheet.set_text(f"A{row}", record.get("Semester", ""))
        else:
            sheet.set_style(f"A{row}", later_semester_label)
        for index, header in enumerate(detailed.headers[1 : first_day - 1], start=2):
            _put(sheet, refs.cell(index, row), record.get(header, ""))
        for index, day in enumerate(days):
            column = first_day + index
            ref = refs.cell(column, row)
            value = record.get(day, "")
            scheduled = _number_of(value)
            sheet.set_style(ref, scheduled_style if scheduled else base_styles[weekday_of(column)])
            _put(sheet, ref, value)

    sheet.extend_column_width(first_day, last_day)


def write_topics(sheet: Sheet, topics: Table, program: Program) -> None:
    band = TOPICS
    rows = topics.rows
    prototype = sheet.row_format(band.first_row)
    extra = band.extra(len(rows))
    sheet.insert_rows(band.next_row, extra)
    last_band_row = band.next_row - 1 + extra

    sheet.set_text("A1", f"List of All Topics in {program.title}")
    for offset, header in enumerate(topics.headers):
        sheet.set_text(refs.cell(2 + offset, band.header_row), header)
    for offset in range(last_band_row - band.first_row + 1):
        row = band.first_row + offset
        sheet.apply_row_format(prototype, row)
        if offset >= len(rows):
            continue
        for index, header in enumerate(topics.headers):
            _put(sheet, refs.cell(2 + index, row), rows[offset].get(header, ""))
    last = band.first_row + max(len(rows), 1) - 1
    sheet.set_auto_filter(f"B{band.header_row}:{refs.column_letter(1 + len(topics.headers))}{last}")


def filter_ranges(sources: Sources) -> dict[str, str]:
    """The data range each filtered sheet's `_FilterDatabase` should cover."""
    ost_rows = max(len(sources.ost.rows), OST.sample_rows)
    ost_last_column = refs.column_letter(len(sources.ost.headers))
    topic_last = TOPICS.first_row + max(len(sources.topics.rows), 1) - 1
    return {
        OST_SHEET: f"A{OST.header_row}:{ost_last_column}{OST.first_row + ost_rows}",
        TOPIC_SHEET: (
            f"B{TOPICS.header_row}:{refs.column_letter(1 + len(sources.topics.headers))}"
            f"{topic_last}"
        ),
    }


def write(package: XlsxPackage, sources: Sources) -> None:
    """Populate the five production sheets in place."""
    if len(sources.ost.headers) < OST_FIRST_MODULE_COLUMN:
        raise GftdError(
            f"{sources.ost.path.name} has {len(sources.ost.headers)} columns; the form's "
            f"module columns start at column {OST_FIRST_MODULE_COLUMN}"
        )
    parts = sources.sections

    intro = package.sheet(INTRO_SHEET)
    write_introduction(intro, sources.program, parts)
    package.write_sheet(INTRO_SHEET, intro)

    master = package.sheet(MASTER_SHEET)
    write_master(master, sources.master, sources.detailed)
    package.write_sheet(MASTER_SHEET, master)

    ost = package.sheet(OST_SHEET)
    write_ost(ost, sources.ost)
    package.write_sheet(OST_SHEET, ost)

    detailed = package.sheet(DETAILED_SHEET)
    write_detailed(
        detailed,
        sources.detailed,
        first_weekday=sources.first_weekday,
        schedule_note=parts.get(2, ("", ""))[1],
    )
    package.write_sheet(DETAILED_SHEET, detailed)

    topics = package.sheet(TOPIC_SHEET)
    write_topics(topics, sources.topics, sources.program)
    package.write_sheet(TOPIC_SHEET, topics)

    for name, range_ref in filter_ranges(sources).items():
        package.set_filter_range(name, range_ref)


__all__ = [
    "DETAILED_SHEET",
    "EXPECTATIONS",
    "IDENTITY_SHEET",
    "INTRO_SHEET",
    "MASTER_SHEET",
    "OST_SHEET",
    "REQUIRED_SHEETS",
    "Sources",
    "TOPIC_SHEET",
    "sections",
    "write",
]
