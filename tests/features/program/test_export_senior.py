"""Filling the senior syllabus form (Ver 4.0), for UP_SKILL and RE_SKILL topics.

The senior form is chosen by the syllabus itself — its code's level, then the
shape of the document — so `export syllabus` needs no flag to reach it. These
run against the form shipped with the skill.
"""

from __future__ import annotations

import re
import zipfile

import pytest

from get_fsa_training_done.cli import main
from get_fsa_training_done.features.common.xlsx.package import XlsxPackage
from get_fsa_training_done.features.program.commands.export import SENIOR_SYLLABUS_TEMPLATE
from get_fsa_training_done.features.program.core import forms
from get_fsa_training_done.features.program.core.xlsx import senior_layout

SQL = "curriculum/syllabi/AA_US_TT_SQL_Syllabus.md"
SQL_PLAN = "curriculum/syllabi/AA_US_TT_SQL_ScheduleDetail.csv"
SYLLABUS_SHEET = "AA_US_TT_SQL_Syllabus"
SCHEDULE_SHEET = "AA_US_TT_SQL_Schedule"


def export(upskill, *extra: str) -> int:
    return main(["program", "export", "syllabus", "--syllabus", str(upskill / SQL), *extra])


@pytest.fixture
def exported(upskill):
    assert export(upskill) == 0
    out = (upskill / SQL).with_name("AA_US_TT_SQL_Syllabus_v0.1.xlsx")
    assert out.is_file()
    return XlsxPackage(out), out


def text(package, sheet, ref):
    return package.sheet(sheet).value_of(ref)


def formula(package, sheet, ref):
    element = package.sheet(sheet).cell(ref, create=False)
    node = element.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}f")
    return node.text if node is not None else None


def test_the_form_follows_the_level_in_the_code():
    assert forms.for_code("AA_US_TT_SQL") is forms.SENIOR
    assert forms.for_code("AA_RS_TT_SQL") is forms.SENIOR
    assert forms.for_code("AA_FR_TT_SQL") is forms.FRESHER
    assert forms.for_code("AA_CPL_TT_SQL") is forms.FRESHER
    assert forms.for_code("AA_XX_TT_SQL") is None


def test_the_senior_form_ships_with_the_skill():
    assert SENIOR_SYLLABUS_TEMPLATE.is_file()
    package = XlsxPackage(SENIOR_SYLLABUS_TEMPLATE)
    names = package.sheet_names()
    assert senior_layout.SYLLABUS_SHEET in names
    assert senior_layout.SCHEDULE_SHEET in names


def test_sheets_are_named_after_the_topic(exported):
    package, _ = exported
    names = package.sheet_names()
    assert SYLLABUS_SHEET in names and SCHEDULE_SHEET in names
    assert senior_layout.IDENTITY_SHEET not in names
    assert "Guidelines and Explanation" in names


def test_the_syllabus_sheet_carries_the_senior_parts(exported):
    package, _ = exported
    assert text(package, SYLLABUS_SHEET, "C3") == "AA_US_TT_SQL"
    assert text(package, SYLLABUS_SHEET, "C4") == "0.1"
    assert text(package, SYLLABUS_SHEET, "E11") == "Primary"
    assert text(package, SYLLABUS_SHEET, "C17") == "SQL-K1"
    assert text(package, SYLLABUS_SHEET, "F20") == "Future Needs"
    # `<br>` in a Markdown cell is a line break in the workbook.
    assert "\nUnit 3" in text(package, SYLLABUS_SHEET, "D30")
    # The form's eight sample outcome rows past ours are cleared.
    assert text(package, SYLLABUS_SHEET, "C21") is None
    assert text(package, SYLLABUS_SHEET, "F34") == "720 minutes"
    assert formula(package, SYLLABUS_SHEET, "D35") == f"'{SCHEDULE_SHEET}'!H25"
    assert text(package, SYLLABUS_SHEET, "D56") == "1"


def test_the_schedule_reads_days_and_units(exported):
    package, _ = exported
    assert text(package, SCHEDULE_SHEET, "A3") == "Unit 1"
    assert text(package, SCHEDULE_SHEET, "C3") == "Day 1"
    assert text(package, SCHEDULE_SHEET, "F3") == "Self-learning"
    assert text(package, SCHEDULE_SHEET, "G3") == "30"
    assert text(package, SCHEDULE_SHEET, "I3") == "Online"
    # The template's sample rows below the plan are gone.
    assert text(package, SCHEDULE_SHEET, "D21") is None


def test_the_record_of_changes_uses_the_senior_columns(exported):
    package, _ = exported
    sheet = "Author and Rec of Changes"
    assert text(package, sheet, "E10") == "A"
    assert text(package, sheet, "G10") == "0.1"


def test_the_workbook_recalculates_on_open(exported):
    _, out = exported
    with zipfile.ZipFile(out) as archive:
        workbook = archive.read("xl/workbook.xml").decode()
    assert 'fullCalcOnLoad="1"' in workbook
    assert 'calcMode="manual"' not in workbook


def test_a_long_plan_grows_the_band(upskill):
    """Thirty rows into a twenty-row band: the summary moves down ten rows and
    every formula, validation and filter follows it."""
    plan = upskill / SQL_PLAN
    header, *_ = plan.read_text(encoding="utf-8").splitlines()
    rows = [
        f"{day},Chapter {day},{day},Activity {n},SQL-K1,Concept/Lecture,24,Offline,notes"
        for day in (1, 2, 3)
        for n in range(10)
    ]
    plan.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    assert export(upskill, "--no-verify") == 0
    package = XlsxPackage((upskill / SQL).with_name("AA_US_TT_SQL_Syllabus_v0.1.xlsx"))

    assert text(package, SCHEDULE_SHEET, "D32") == "Activity 9"
    schedule = package.sheet(SCHEDULE_SHEET)
    assert senior_layout.shared_string(package, schedule, "F34") == "Concept/Lecture"
    assert formula(package, SCHEDULE_SHEET, "G34") == "SUMIF(F$3:F$32,F34,G$3:G$32)"
    assert formula(package, SCHEDULE_SHEET, "H34") == "G34/$G$42"
    assert formula(package, SCHEDULE_SHEET, "G42") == "SUM(G34:G41)"
    balance = formula(package, SCHEDULE_SHEET, "G44")
    assert "$E$3:$E$32" in balance and f"'{SYLLABUS_SHEET}'!$F$17:$F$28=F44" in balance
    assert formula(package, SYLLABUS_SHEET, "D34") == f"'{SCHEDULE_SHEET}'!H34"

    sheet = package.sheet(SCHEDULE_SHEET)
    xml = sheet.to_bytes().decode()
    assert 'sqref="F3:F32"' in xml and 'sqref="I3:I32"' in xml
    assert '<autoFilter ref="A2:J32"' in xml
    with zipfile.ZipFile(package.path) as archive:
        workbook = archive.read("xl/workbook.xml").decode()
    assert f"'{SCHEDULE_SHEET}'!$A$2:$J$32" in workbook


def test_the_fresher_form_is_still_the_default_for_fr(mini):
    syllabus = mini / "curriculum/syllabi/AA_FR_TT_DBF_Syllabus.md"
    assert main(["program", "export", "syllabus", "--syllabus", str(syllabus)]) == 0
    package = XlsxPackage(syllabus.with_name("AA_FR_TT_DBF_Syllabus_v0.1.xlsx"))
    assert "AA_FR_TT_DBF_ScheduleDetail" in package.sheet_names()


@pytest.mark.parametrize("which", ["senior", "fresher"])
def test_rewritten_parts_keep_their_namespace_prefixes(upskill, mini, which):
    """`mc:Ignorable` names prefixes; renamed (`ns2:`) or undeclared, Office
    reports the file as damaged."""
    if which == "senior":
        assert export(upskill) == 0
        out = (upskill / SQL).with_name("AA_US_TT_SQL_Syllabus_v0.1.xlsx")
    else:
        syllabus = mini / "curriculum/syllabi/AA_FR_TT_DBF_Syllabus.md"
        assert main(["program", "export", "syllabus", "--syllabus", str(syllabus)]) == 0
        out = syllabus.with_name("AA_FR_TT_DBF_Syllabus_v0.1.xlsx")
    with zipfile.ZipFile(out) as archive:
        for name in archive.namelist():
            if not name.startswith("xl/") and name != "[Content_Types].xml":
                continue
            if not name.endswith((".xml", ".rels")):
                continue
            body = archive.read(name).decode("utf-8")
            assert not re.search(r"<ns\d+:|\sns\d+:", body), name
            ignorable = re.search(r'mc:Ignorable="([^"]*)"', body)
            declared = set(re.findall(r"xmlns:(\w+)=", body))
            if ignorable:
                assert set(ignorable.group(1).split()) <= declared, name
