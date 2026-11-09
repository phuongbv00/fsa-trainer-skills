"""Filling the vendor curriculum form.

Unlike the syllabus form, this one ships with the skill, so these run against
the real template: the claim is that the five production sheets are written,
their sample bands grow to fit a programme bigger than the sample, and every
other part of the form survives untouched.
"""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
import zipfile

import pytest

from get_fsa_training_done.cli import main
from get_fsa_training_done.errors import UsageError
from get_fsa_training_done.features.common.xlsx import refs
from get_fsa_training_done.features.common.xlsx.package import XlsxPackage
from get_fsa_training_done.features.program.commands.export import (
    CURRICULUM_TEMPLATE,
    versioned,
)
from get_fsa_training_done.features.program.core.xlsx import curriculum_layout as layout
from get_fsa_training_done.features.program.core.xlsx.syllabus_layout import shared_string

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
CURRICULUM = "curriculum/AA_FR_TT_DEMO_TrainingProgramCurriculum.md"


def parts(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def text(package: XlsxPackage, sheet_name: str, ref: str) -> str:
    """A cell's text, whether written inline or kept from the form's string table."""
    return shared_string(package, package.sheet(sheet_name), ref)


def formula(package: XlsxPackage, sheet_name: str, ref: str) -> str | None:
    element = package.sheet(sheet_name).cell(ref, create=False)
    node = element.find(f"{MAIN}f") if element is not None else None
    return node.text if node is not None else None


def export(program_dir, *extra) -> int:
    return main(["program", "export", "curriculum", "--program-dir", str(program_dir), *extra])


@pytest.fixture
def exported(mini):
    assert export(mini) == 0
    return mini / "curriculum" / "AA_FR_TT_DEMO_TrainingProgramCurriculum_v2026.1.xlsx"


def test_the_template_ships_with_the_skill():
    assert CURRICULUM_TEMPLATE.is_file()
    assert set(layout.REQUIRED_SHEETS) <= set(XlsxPackage(CURRICULUM_TEMPLATE).sheet_names())


def test_default_name_carries_the_version(exported):
    assert exported.is_file()


def test_versioned_names():
    assert versioned("X_Syllabus", "2026.4") == "X_Syllabus_v2026.4.xlsx"
    assert versioned("X_Syllabus", "v2026.4") == "X_Syllabus_v2026.4.xlsx"
    assert versioned("X_Syllabus", "") == "X_Syllabus.xlsx"


def test_only_the_populated_sheets_change(exported):
    before, after = parts(CURRICULUM_TEMPLATE), parts(exported)
    template = XlsxPackage(CURRICULUM_TEMPLATE)
    populated = {template.sheet_part(name) for name in layout.REQUIRED_SHEETS}
    identity = template.sheet_part(layout.IDENTITY_SHEET)
    changed = {name for name in before if before[name] != after.get(name)}
    assert changed <= populated | {
        identity,
        "xl/workbook.xml",
        "xl/_rels/workbook.xml.rels",
        "[Content_Types].xml",
    }
    assert identity not in after


def test_introduction(exported):
    package = XlsxPackage(exported)
    assert text(package, "Introduction", "A1") == "Demo Programme — Fresher (TT track)"
    assert text(package, "Introduction", "A3") == "for Roles: Junior Demo Developer"
    assert text(package, "Introduction", "C9") == "AA_FR_TT_FND"
    assert text(package, "Introduction", "C10") == "AA_FR_TT_DBF"
    assert text(package, "Introduction", "B11") == "TOTAL"
    assert formula(package, "Introduction", "D11") == "SUM(D9:D10)"
    assert text(package, "Introduction", "B14") == (
        "Five consecutive training days, one technical half-day each."
    )


def test_numbers_are_numbers(exported):
    """The TOTAL row and the calendar sum these; text sums to zero."""
    sheet = XlsxPackage(exported).sheet("Detailed Schedule")
    for ref in ("D9", "F9", "G9"):
        element = sheet.cell(ref, create=False)
        assert element.get("t") is None, ref
        assert sheet.value_of(ref) in {"4", "8"}


def test_detailed_calendar(exported):
    package = XlsxPackage(exported)
    assert text(package, "Detailed Schedule", "F5") == "Semester 1"
    assert text(package, "Detailed Schedule", "F7") == "D1"
    assert text(package, "Detailed Schedule", "J7") == "D5"
    assert text(package, "Detailed Schedule", "F8") == "Mon"
    assert text(package, "Detailed Schedule", "A8") == "Semester"
    # The template's sixth sample day is cleared: the programme runs five.
    assert text(package, "Detailed Schedule", "K7") == ""
    sheet = package.sheet("Detailed Schedule")
    scheduled = sheet.style_of("F9")
    assert sheet.style_of("H9") != scheduled, "an unscheduled day keeps the plain style"
    assert sheet.style_of("H10") == scheduled


def test_ost_counts_each_module(exported):
    package = XlsxPackage(exported)
    assert text(package, "OST - Module Mapping", "H4") == "AA_FR_TT_FND"
    assert formula(package, "OST - Module Mapping", "H9") == "COUNTA(H5:H6)"
    assert formula(package, "OST - Module Mapping", "I9") == "COUNTA(I5:I6)"
    # The form's spare module columns are emptied, formula and all.
    assert formula(package, "OST - Module Mapping", "J9") is None


def test_master_marks(exported):
    package = XlsxPackage(exported)
    assert text(package, "Master Schedule", "E3") == "Mark"
    assert text(package, "Master Schedule", "B3") == "Semester 1"
    assert text(package, "Master Schedule", "B4") == "", "the semester is written once"
    assert text(package, "Master Schedule", "B8") == "Notes:"


def test_refuses_without_a_version(mini, edit):
    edit(mini, CURRICULUM, "**Version:** 2026.1\n", "")
    with pytest.raises(UsageError, match="declares no version"):
        export(mini)


def test_out_overrides_the_name(mini, tmp_path):
    out = tmp_path / "named.xlsx"
    assert export(mini, "-o", str(out)) == 0
    assert out.is_file()


def test_refuses_a_programme_that_does_not_reconcile(mini, edit, capsys):
    edit(mini, CURRICULUM, "| **20** | **5** |", "| **21** | **5** |")
    assert export(mini) == 1
    assert "nothing was written" in capsys.readouterr().out


# -- a programme bigger than every sample band --------------------------------


def _grow(mini, modules: int) -> None:
    """Rewrite the mini programme with `modules` two-day modules."""
    root = mini / "curriculum"
    codes = [f"AA_FR_TT_M{index:02d}" for index in range(1, modules + 1)]
    days = 2 * modules
    weeks = (days + 6) // 7

    lines = [
        "# Big Programme — Fresher (TT track)",
        "",
        "## Training Program Curriculum",
        "",
        "**For Roles:** Junior Demo Developer",
        "",
        "**Version:** 2026.2",
        "",
        "### 1. The Modules",
        "",
        "Big Programme consists of the following training modules.",
        "",
        "| # | Module Name | Code | Duration (hrs) | Duration (days) | Description |",
        "|---:|---|---|---:|---:|---|",
    ]
    lines += [
        f"| {i} | Module {i} | `{code}` | 8 | 2 | Part {i}. |" for i, code in enumerate(codes, 1)
    ]
    lines += [
        f"| | **TOTAL** | | **{8 * modules}** | **{days}** | |",
        "",
        "### 2. Schedule Design",
        "",
        "Consecutive two-day modules.",
        "",
        "### 3. Mapping",
        "",
        "See the CSV.",
        "",
        "### 4. Topic List",
        "",
        "See the CSV.",
        "",
    ]
    for old in root.glob("AA_FR_TT_DEMO_*"):
        old.unlink()
    (root / "AA_FR_TT_BIG_TrainingProgramCurriculum.md").write_text("\n".join(lines), "utf-8")

    def write(name, header, rows):
        with (root / f"AA_FR_TT_BIG_{name}.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            writer.writerows(rows)

    day_headers = [f"D{d}" for d in range(1, days + 1)]
    detailed = []
    master = []
    for index, code in enumerate(codes):
        semester = "Semester 1" if index < modules // 2 else "Semester 2"
        cells = [""] * days
        cells[2 * index] = cells[2 * index + 1] = "4"
        detailed.append([semester, f"Module {index + 1}", code, "8", "Technical half-day", *cells])
        marks = [""] * weeks
        marks[(2 * index) // 7] = "Mark"
        master.append([semester, f"Module {index + 1}", code, *marks])
    write(
        "DetailedSchedule",
        ["Semester", "Topic", "Module", "Drt (h)", "Session", *day_headers],
        detailed,
    )
    write(
        "MasterSchedule",
        ["Semester", "Topics", "Module", *[f"W{w}" for w in range(1, weeks + 1)]],
        master,
    )
    write(
        "TopicList",
        ["Topic Code", "Topic Name", "Module", "Content Group"],
        [[code, f"Module {i}", f"Module {i}", "Common"] for i, code in enumerate(codes, 1)],
    )
    ost_header = [
        "Code",
        "Evaluation category",
        "Short Description",
        "Description",
        "Detail",
        "Evaluation Method",
        "Training Orientation",
        *codes,
    ]
    ost_rows = [
        [f"PO{i}", "Hard Skill", f"Skill {i}", "Do it.", "Must.", "Quiz", "Practice"]
        + ["x" if j == i % modules else "" for j in range(modules)]
        for i in range(1, modules + 2)
    ]
    write("OSTModuleMapping", ost_header, ost_rows)


@pytest.fixture
def big(mini):
    _grow(mini, 9)
    assert export(mini, "--no-verify") == 0
    return mini / "curriculum" / "AA_FR_TT_BIG_TrainingProgramCurriculum_v2026.2.xlsx"


def test_bands_grow_and_push_what_follows(big):
    package = XlsxPackage(big)
    # Introduction: 9 modules in a 2-row band, TOTAL and sections moved down 7.
    assert text(package, "Introduction", "C17") == "AA_FR_TT_M09"
    assert text(package, "Introduction", "B18") == "TOTAL"
    assert formula(package, "Introduction", "D18") == "SUM(D9:D17)"
    assert text(package, "Introduction", "B20") == "Schedule Design"
    assert "F17:G17" in package.sheet("Introduction").merges()
    # Master: 9 rows in a 5-row band, the notes moved down 4.
    assert text(package, "Master Schedule", "D11") == "AA_FR_TT_M09"
    assert text(package, "Master Schedule", "B12") == "Notes:"
    # OST: 10 standards in a 4-row band, the count row after them, a 9th module column.
    assert text(package, "OST - Module Mapping", "P4") == "AA_FR_TT_M09"
    assert formula(package, "OST - Module Mapping", "P15") == "COUNTA(P5:P14)"
    # Topic list and the filters that cover it.
    assert text(package, "Topic List", "B11") == "AA_FR_TT_M09"
    workbook = package.parts["xl/workbook.xml"].decode()
    assert "'Topic List'!$B$2:$E$11" in workbook
    assert "'OST - Module Mapping'!$A$4:$P$15" in workbook


def test_the_calendar_widens(big):
    package = XlsxPackage(big)
    sheet = package.sheet("Detailed Schedule")
    last = refs.column_letter(layout.DETAILED_FIRST_DAY_COLUMN + 17)
    assert text(package, "Detailed Schedule", f"{last}7") == "D18"
    assert sheet.value_of(f"{last}17") == "4"
    # Day 15 is a Monday again, so its header takes the first Monday's style.
    monday_15 = refs.column_letter(layout.DETAILED_FIRST_DAY_COLUMN + 14)
    assert sheet.style_of(f"{monday_15}8") == sheet.style_of("F8")
    widths = {(int(c.get("min")), int(c.get("max"))) for c in sheet.root.iter(f"{MAIN}col")}
    first = layout.DETAILED_FIRST_DAY_COLUMN
    assert any(low <= first and high >= first + 17 for low, high in widths)


def test_written_sheets_are_well_formed(big):
    """Excel refuses rows or cells out of order, and overlapping merges or
    column runs; it 'repairs' the file and drops what it cannot place."""
    with zipfile.ZipFile(big) as archive:
        for name in archive.namelist():
            if not name.startswith("xl/worksheets/sheet"):
                continue
            root = ET.fromstring(archive.read(name))
            previous_row = 0
            for row in root.iter(f"{MAIN}row"):
                number = int(row.get("r"))
                assert number > previous_row, (name, number)
                previous_row = number
                previous_column = 0
                for cell in row.findall(f"{MAIN}c"):
                    column, cell_row = refs.split(cell.get("r"))
                    assert cell_row == number and column > previous_column, (name, cell.get("r"))
                    previous_column = column
            runs = [(int(c.get("min")), int(c.get("max"))) for c in root.iter(f"{MAIN}col")]
            for left, right in zip(runs, runs[1:], strict=False):
                assert right[0] > left[1], (name, left, right)
            seen: set[str] = set()
            for merge in root.iter(f"{MAIN}mergeCell"):
                cells = set(refs.expand(merge.get("ref")))
                assert not cells & seen, (name, merge.get("ref"))
                seen |= cells
