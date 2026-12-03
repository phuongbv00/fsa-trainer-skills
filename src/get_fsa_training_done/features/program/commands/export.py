"""`gftd program export` — fill the vendor workbook.

The template is edited, not rebuilt: its sheets are rewritten in place and every
other part of the package is copied through untouched, so the form keeps its
logo, its classification label, its print setup, its validations and its
formatting. Reconstructing the file with a spreadsheet library loses those, and
the pipeline this replaces emitted 17 of the template's 35 parts.

The workbook is verified before it is written. Exporting a programme that does
not reconcile produces a document that looks official and states figures that
disagree with each other, which is worse than no document.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from get_fsa_training_done.errors import GftdError, UsageError
from get_fsa_training_done.features.common.findings import Report
from get_fsa_training_done.features.common.xlsx.package import XlsxPackage

from ..core import csvio, forms, loader
from ..core import syllabus as syllabus_mod
from ..core.checks import program as program_checks
from ..core.checks import topic as topic_checks
from ..core.xlsx import curriculum_layout, senior_layout
from ..core.xlsx import probe as probe_mod
from ..core.xlsx import syllabus_layout as layout

#: The vendor forms, shipped with the skill by the owner's choice so an export
#: needs no input beyond its sources; `--template` still takes a revised copy.
#: A syllabus has two: the fresher form (CPL, FR) and the senior one (UP_SKILL,
#: RE_SKILL), chosen by the syllabus's own form (`core/forms.py`).
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
SYLLABUS_TEMPLATE = TEMPLATES / forms.FRESHER.template
SENIOR_SYLLABUS_TEMPLATE = TEMPLATES / forms.SENIOR.template
SYLLABUS_TEMPLATES = {form.key: TEMPLATES / form.template for form in forms.FORMS}
CURRICULUM_TEMPLATE = TEMPLATES / "Template_Training_Program_Curriculum.xlsx"


def versioned(stem: str, version: str) -> str:
    """`<stem>_v<version>.xlsx` — the version the source document declares.

    The workbook goes to the customer as a file, out of reach of the source it
    was built from; its name is the one place a reader can see which revision
    they hold.
    """
    version = version.strip()
    if version.lower().startswith("v"):
        version = version[1:]
    return f"{stem}_v{version}.xlsx" if version else f"{stem}.xlsx"


def add_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "export",
        help="fill a vendor workbook from the source documents",
        description=(
            "Populate the sheets of a copy of the template, preserving every "
            "other part of the workbook exactly as it was."
        ),
    )
    sub = parser.add_subparsers(dest="export_kind", required=True, metavar="<kind>")

    syllabus = sub.add_parser(
        "syllabus",
        help="one topic's syllabus and session plan",
        description="Write a topic's syllabus, session plan and authorship into the form.",
    )
    syllabus.add_argument(
        "--template",
        help=(
            "a revised .xlsx copy of the form (default: the form shipped with the skill — "
            "the senior form for an UP_SKILL or RE_SKILL topic, the fresher form otherwise)"
        ),
    )
    syllabus.add_argument("--syllabus", required=True, help="the topic's syllabus document")
    syllabus.add_argument("--schedule", help="its ScheduleDetail CSV (default: found alongside)")
    syllabus.add_argument(
        "-o",
        "--out",
        help="output workbook (default: <CODE>_Syllabus_v<version>.xlsx beside the syllabus)",
    )
    syllabus.add_argument(
        "--minutes-per-day",
        type=int,
        default=240,
        help="length of a training day, for the pre-export check (default: 240)",
    )
    syllabus.add_argument(
        "--drop-sheet",
        action="append",
        default=None,
        help=f"sheet to remove (default: {layout.IDENTITY_SHEET})",
    )
    syllabus.add_argument(
        "--pass-mark",
        type=int,
        help="Pass Criteria count for the pre-export check (default: the form's own)",
    )
    syllabus.add_argument(
        "--no-rename-sheets",
        action="store_true",
        help="leave the template's placeholder sheet names alone",
    )
    syllabus.add_argument(
        "--keep-calc-chain",
        action="store_true",
        help="keep xl/calcChain.xml (debugging only; Excel rebuilds it)",
    )
    syllabus.add_argument(
        "--no-verify", action="store_true", help="write even if the sources do not reconcile"
    )
    syllabus.set_defaults(func=run_syllabus)

    curriculum = sub.add_parser(
        "curriculum",
        help="the programme curriculum, schedules, OST mapping and topic list",
        description=(
            "Write the curriculum document and the four programme CSVs into the "
            "Training Program Curriculum form."
        ),
    )
    curriculum.add_argument(
        "--program-dir",
        required=True,
        help="directory holding the curriculum files (directly, or under curriculum/)",
    )
    curriculum.add_argument("--curriculum", help="the curriculum document, if not found by name")
    curriculum.add_argument(
        "--template",
        help="a revised .xlsx copy of the form (default: the form shipped with the skill)",
    )
    curriculum.add_argument(
        "-o",
        "--out",
        help=(
            "output workbook (default: <PROGRAM>_TrainingProgramCurriculum_v<version>.xlsx "
            "beside the curriculum)"
        ),
    )
    curriculum.add_argument(
        "--first-weekday",
        default="mon",
        help="weekday the first day column falls on (default: mon)",
    )
    curriculum.add_argument(
        "--drop-sheet",
        action="append",
        default=None,
        help=f"sheet to remove (default: {curriculum_layout.IDENTITY_SHEET})",
    )
    curriculum.add_argument(
        "--no-verify", action="store_true", help="write even if the sources do not reconcile"
    )
    curriculum.set_defaults(func=run_curriculum)


def run_syllabus(args: argparse.Namespace) -> int:
    syllabus_path = Path(args.syllabus).expanduser()
    syllabus = syllabus_mod.parse(syllabus_path)
    code = syllabus.code or syllabus_path.stem.replace("_Syllabus", "")

    schedule_path = (
        Path(args.schedule).expanduser()
        if args.schedule
        else syllabus_path.with_name(f"{code}_ScheduleDetail.csv")
    )
    schedule_table = csvio.read_table(schedule_path)

    if not args.no_verify:
        report = Report()
        topic_checks.check(
            syllabus,
            schedule_table,
            report,
            minutes_per_day=args.minutes_per_day,
            max_sessions_per_chapter=float("inf"),
            pass_mark=args.pass_mark,
        )
        if not report.ok:
            print(f"FAIL: {syllabus_path.name} does not reconcile with its session plan")
            for finding in report.errors:
                print(f"ERROR: {finding.line()}")
            print("nothing was written; pass --no-verify to export anyway")
            return 1

    rows = schedule_table.rows
    if syllabus.form is forms.SENIOR:
        return _export_senior(args, syllabus, syllabus_path, code, rows)
    if len(rows) > layout.MAX_DATA_ROWS:
        raise GftdError(
            f"{schedule_path.name} has {len(rows)} rows; the template's band holds "
            f"{layout.MAX_DATA_ROWS}",
            hint=(
                "the summary block sits immediately below the band, so more rows would "
                "overwrite it — split the topic or widen the template"
            ),
        )

    template = Path(args.template).expanduser() if args.template else SYLLABUS_TEMPLATE
    package = XlsxPackage(template)
    probe_mod.require(package, layout.REQUIRED_SHEETS, layout.EXPECTATIONS)

    schedule_sheet = package.sheet(layout.SCHEDULE_SHEET)
    syllabus_sheet = package.sheet(layout.SYLLABUS_SHEET)
    author_sheet = package.sheet(layout.AUTHOR_SHEET)

    schedule_name = layout.SCHEDULE_SHEET if args.no_rename_sheets else f"{code}_ScheduleDetail"
    sessions = len({row.get("Session", "") for row in rows if row.get("Session", "").strip()})

    layout.write_schedule(schedule_sheet, rows)
    layout.write_syllabus(
        package,
        syllabus_sheet,
        schedule_sheet,
        syllabus,
        schedule_sheet_name=schedule_name,
        session_count=sessions,
    )
    layout.write_authors(package, author_sheet, syllabus)

    package.write_sheet(layout.SCHEDULE_SHEET, schedule_sheet)
    package.write_sheet(layout.SYLLABUS_SHEET, syllabus_sheet)
    package.write_sheet(layout.AUTHOR_SHEET, author_sheet)

    if not args.no_rename_sheets:
        package.rename_sheet(layout.SCHEDULE_SHEET, schedule_name)
        package.rename_sheet(layout.SYLLABUS_SHEET, f"{code}_Syllabus")

    for name in args.drop_sheet if args.drop_sheet is not None else [layout.IDENTITY_SHEET]:
        package.drop_sheet(name)

    package.force_full_recalc()
    if not args.keep_calc_chain:
        package.drop_calc_chain()

    out = _output(args, syllabus, syllabus_path, template)
    package.save(out)

    kept = len(package.parts)
    print(
        f"PASS: wrote {out} ({len(rows)} session rows, {sessions} sessions, "
        f"{kept} workbook parts preserved)"
    )
    return 0


def _output(args: argparse.Namespace, syllabus, syllabus_path: Path, template: Path) -> Path:
    out = (
        Path(args.out).expanduser()
        if args.out
        else syllabus_path.with_name(versioned(syllabus_path.stem, syllabus.version))
    )
    if out.resolve() == template.resolve():
        raise UsageError("refusing to overwrite the template; pass -o for the output")
    return out


def _export_senior(args, syllabus, syllabus_path: Path, code: str, rows) -> int:
    """The senior form: its own sheets, a band that grows, the balance formula."""
    template = Path(args.template).expanduser() if args.template else SENIOR_SYLLABUS_TEMPLATE
    package = XlsxPackage(template)
    probe_mod.require(package, senior_layout.REQUIRED_SHEETS, senior_layout.EXPECTATIONS)

    schedule_sheet = package.sheet(senior_layout.SCHEDULE_SHEET)
    syllabus_sheet = package.sheet(senior_layout.SYLLABUS_SHEET)
    author_sheet = package.sheet(senior_layout.AUTHOR_SHEET)
    schedule_name = senior_layout.SCHEDULE_SHEET if args.no_rename_sheets else f"{code}_Schedule"
    minutes = sum(float(row.get("Duration (mins)") or 0) for row in rows)
    sessions = len({row.get("Session", "") for row in rows if row.get("Session", "").strip()})

    summary = senior_layout.write_schedule(package, schedule_sheet, rows)
    senior_layout.write_syllabus(
        package,
        syllabus_sheet,
        syllabus,
        schedule_sheet_name=schedule_name,
        summary=summary,
        minutes=minutes,
    )
    senior_layout.write_authors(author_sheet, syllabus)

    package.write_sheet(senior_layout.SCHEDULE_SHEET, schedule_sheet)
    package.write_sheet(senior_layout.SYLLABUS_SHEET, syllabus_sheet)
    package.write_sheet(senior_layout.AUTHOR_SHEET, author_sheet)
    package.set_filter_range(senior_layout.SCHEDULE_SHEET, f"A2:J{summary.last_data_row}")

    if not args.no_rename_sheets:
        package.rename_sheet(senior_layout.SCHEDULE_SHEET, schedule_name)
        package.rename_sheet(senior_layout.SYLLABUS_SHEET, f"{code}_Syllabus")

    for name in args.drop_sheet if args.drop_sheet is not None else [senior_layout.IDENTITY_SHEET]:
        package.drop_sheet(name)

    # The form ships in manual calculation; left so, its shares and balance show
    # the template's sample figures until someone presses F9.
    package.automatic_calculation()
    package.force_full_recalc()
    if not args.keep_calc_chain:
        package.drop_calc_chain()

    out = _output(args, syllabus, syllabus_path, template)
    package.save(out)
    grown = summary.last_data_row - senior_layout.LAST_DATA_ROW
    print(
        f"PASS: wrote {out} (senior form, {len(rows)} session rows, {sessions} days"
        + (f", band grown by {grown} rows" if grown else "")
        + f", {len(package.parts)} workbook parts preserved)"
    )
    return 0


def run_curriculum(args: argparse.Namespace) -> int:
    bundle = loader.load(
        Path(args.program_dir),
        curriculum=Path(args.curriculum).expanduser() if args.curriculum else None,
    )
    program = bundle.program
    missing = [
        name
        for name in bundle.missing
        if not name.endswith(("_Syllabus.md", "_ScheduleDetail.csv"))
    ]
    if missing:
        raise UsageError(
            "the programme is missing " + ", ".join(missing),
            hint="the form has a sheet for each of the four programme CSVs",
        )

    if not args.no_verify:
        report = Report()
        program_checks.check(program, bundle.tables, report, first_weekday=args.first_weekday)
        if not report.ok:
            print(f"FAIL: {program.path.name} does not reconcile with its schedules")
            for finding in report.errors:
                print(f"ERROR: {finding.line()}")
            print("nothing was written; pass --no-verify to export anyway")
            return 1

    template = Path(args.template).expanduser() if args.template else CURRICULUM_TEMPLATE
    package = XlsxPackage(template)
    probe_mod.require(package, curriculum_layout.REQUIRED_SHEETS, curriculum_layout.EXPECTATIONS)

    curriculum_layout.write(
        package,
        curriculum_layout.Sources(
            program=program,
            master=bundle.tables["master"],
            detailed=bundle.tables["detailed"],
            ost=bundle.tables["ost"],
            topics=bundle.tables["topic_list"],
            first_weekday=args.first_weekday,
            sections=curriculum_layout.sections(program.text),
        ),
    )
    for name in (
        args.drop_sheet if args.drop_sheet is not None else [curriculum_layout.IDENTITY_SHEET]
    ):
        package.drop_sheet(name)
    package.force_full_recalc()
    package.drop_calc_chain()

    stem = program.path.name[: -len(".md")]
    out = (
        Path(args.out).expanduser()
        if args.out
        else program.path.with_name(versioned(stem, program.version))
    )
    if out.resolve() == template.resolve():
        raise UsageError("refusing to overwrite the template; pass -o for the output")
    package.save(out)
    print(
        f"PASS: wrote {out} ({len(program.modules)} modules, "
        f"{len(bundle.tables['detailed'].headers) - 5} day columns, "
        f"{len(bundle.tables['ost'].rows)} outcome standards, "
        f"{len(package.parts)} workbook parts preserved)"
    )
    return 0
