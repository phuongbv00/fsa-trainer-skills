"""Topic-level rules: one syllabus and the session plan beside it."""

from __future__ import annotations

import re

from get_fsa_training_done.features.common.findings import Report

from .. import contracts as contracts_mod
from .. import forms
from ..schedule import SCHEDULE_HEADER
from ..syllabus import (
    FORBIDDEN_FOOTER,
    FORBIDDEN_SECTIONS,
    PASS_CRITERIA,
    Syllabus,
    version_key,
)
from . import as_number

#: Rounding slack on a percentage share. The shares are written to two decimal
#: places, so a hundredth either way is presentation, not disagreement.
SHARE_TOLERANCE = 0.011

OBJECTIVE_CODE = re.compile(r"\b[A-Z][A-Z0-9]*-[A-Z]\d+\b")


def check(
    syllabus: Syllabus,
    schedule,
    report: Report,
    *,
    minutes_per_day: int,
    max_sessions_per_chapter: float = 2,
    pass_mark: int | None = None,
    creator: dict | None = None,
    item_patterns: dict[str, str] | None = None,
) -> None:
    where = syllabus.path.name
    if pass_mark is None:
        pass_mark = syllabus.form.pass_mark
    _identity(syllabus, schedule, report, where)
    _form(syllabus, report, where)
    _forbidden_sections(syllabus, report, where)
    _substance(syllabus, report, where)
    if syllabus.form is forms.SENIOR:
        _skills(syllabus, report, where)
        _learning_outcomes(syllabus, report, where)
    _authorship(syllabus, report, where, creator=creator or {})

    if schedule is None:
        return
    if list(schedule.headers) != list(SCHEDULE_HEADER):
        report.error("PRG-S01", schedule.path.name, "header does not match the fixed nine columns")
        return

    rows = schedule.rows
    _rows(syllabus.form, rows, report, schedule.path.name)
    minutes = _minutes(syllabus, rows, report, minutes_per_day)
    _sessions(rows, report, schedule.path.name, minutes_per_day, max_sessions_per_chapter)
    if minutes:
        _shares(syllabus, rows, minutes, report, where)
    _assessments(syllabus, rows, report, where, pass_mark=pass_mark, item_patterns=item_patterns)
    _objectives(syllabus, rows, report, schedule.path.name)
    if syllabus.form is forms.SENIOR:
        _balance(syllabus, rows, report, where)


def _identity(syllabus: Syllabus, schedule, report: Report, where: str) -> None:
    stem = syllabus.path.stem
    from_name = stem[: -len("_Syllabus")] if stem.endswith("_Syllabus") else stem
    if not syllabus.code:
        report.error("PRG-S02", where, "no '# CODE — Title' heading found")
        return
    if syllabus.code != from_name:
        report.error(
            "PRG-S02", where, f"heading says {syllabus.code} but the filename says {from_name}"
        )
    form = syllabus.form
    code_field = syllabus.fields.get(form.code_field)
    if code_field and code_field != syllabus.code:
        report.error(
            "PRG-S02",
            where,
            f"Topic Code field is {code_field} but the heading says {syllabus.code}",
        )
    name_field = syllabus.fields.get(form.name_field)
    if name_field and name_field != syllabus.title:
        report.error(
            "PRG-S02",
            where,
            f"Topic Name field is {name_field!r} but the heading says {syllabus.title!r}",
        )


def _form(syllabus: Syllabus, report: Report, where: str) -> None:
    by_code = forms.for_code(syllabus.code)
    by_text = forms.for_text(syllabus.text)
    if by_code is not None and by_text is not None and by_code is not by_text:
        report.error(
            "PRG-S21",
            where,
            f"{syllabus.code} is a {by_code.key} topic, but the syllabus is written on the "
            f"{by_text.key} form (its Course Objectives heading is {by_text.objectives_heading!r})",
        )


def _skills(syllabus: Syllabus, report: Report, where: str) -> None:
    skills = syllabus.skills
    if not skills:
        report.error("PRG-S22", where, "no skills table in Course Objectives")
        return
    primary = [skill.name for skill in skills if skill.priority == "Primary"]
    secondary = [skill.name for skill in skills if skill.priority == "Secondary"]
    if len(primary) != 1:
        report.error("PRG-S22", where, f"{len(primary)} primary skills; a topic has exactly one")
    if len(secondary) > forms.MAX_SECONDARY_SKILLS:
        report.error(
            "PRG-S22",
            where,
            f"{len(secondary)} secondary skills; the limit is {forms.MAX_SECONDARY_SKILLS}",
        )
    for skill in skills:
        if skill.priority not in forms.SKILL_PRIORITIES:
            report.error(
                "PRG-S22",
                where,
                f"{skill.name}: priority {skill.priority!r} is not Primary or Secondary",
            )
        if skill.level not in forms.SKILL_LEVELS:
            report.error(
                "PRG-S22",
                where,
                f"{skill.name}: level {skill.level!r} is not one of "
                + ", ".join(forms.SKILL_LEVELS),
            )
        if not skill.job_outputs.strip():
            report.error("PRG-S22", where, f"{skill.name}: no job outputs")

    names = {skill.name for skill in skills}
    outlined = [row.skill for row in syllabus.outline_rows]
    if len(outlined) > forms.MAX_OUTLINE_ROWS:
        report.error(
            "PRG-S25",
            where,
            f"{len(outlined)} outline rows; the form holds {forms.MAX_OUTLINE_ROWS}",
        )
    for name in outlined:
        if name not in names:
            report.error("PRG-S25", where, f"outline skill {name!r} is not in the skills table")
    for name in sorted(names - set(outlined)):
        report.error("PRG-S25", where, f"skill {name!r} has no units in the topic outline")
    for row in syllabus.outline_rows:
        if not row.units.strip():
            report.error("PRG-S25", where, f"outline skill {row.skill!r} lists no units")


def _learning_outcomes(syllabus: Syllabus, report: Report, where: str) -> None:
    outcomes = syllabus.learning_outcomes
    if not outcomes:
        report.error("PRG-S23", where, "no learning outcomes table in Course Objectives")
        return
    if len(outcomes) > forms.MAX_OUTCOMES:
        report.error(
            "PRG-S23",
            where,
            f"{len(outcomes)} learning outcomes; the form holds {forms.MAX_OUTCOMES}",
        )
    seen: set[str] = set()
    for outcome in outcomes:
        if not OBJECTIVE_CODE.fullmatch(outcome.code):
            report.error(
                "PRG-S23",
                where,
                f"code {outcome.code!r} does not read like DBF-K1, so no session can cite it",
            )
        if outcome.code in seen:
            report.error("PRG-S23", where, f"code {outcome.code} is defined twice")
        seen.add(outcome.code)
        if outcome.bloom not in forms.BLOOM_LEVELS:
            report.error(
                "PRG-S23",
                where,
                f"{outcome.code}: Bloom level {outcome.bloom!r} is not one of "
                + ", ".join(forms.BLOOM_LEVELS),
            )
        if outcome.balance not in forms.BALANCES:
            report.error(
                "PRG-S23",
                where,
                f"{outcome.code}: balance {outcome.balance!r} is not "
                + " or ".join(forms.BALANCES),
            )


def _balance(syllabus: Syllabus, rows, report: Report, where: str) -> None:
    """Current against future learning time, as the form's own formula sums it.

    A row counts toward a need when it cites any outcome serving it, so a row
    citing one of each counts toward both — that is what the workbook computes.
    """
    by_code = {outcome.code: outcome.balance for outcome in syllabus.learning_outcomes}
    minutes = {forms.CURRENT: 0.0, forms.FUTURE: 0.0}
    for row in rows:
        duration = as_number(row.get("Duration (mins)", "")) or 0
        needs = {
            by_code.get(code) for code in OBJECTIVE_CODE.findall(row.get("Learning Objectives", ""))
        }
        for need in minutes:
            if need in needs:
                minutes[need] += duration
    total = sum(minutes.values())
    if not total:
        return
    current = minutes[forms.CURRENT] / total * 100
    if abs(current - forms.CURRENT_TARGET) > forms.BALANCE_TOLERANCE:
        report.warn(
            "PRG-S24",
            where,
            f"{current:.0f}% of the time on outcomes goes to current needs; the guideline "
            f"is {forms.CURRENT_TARGET:.0f}% current, {100 - forms.CURRENT_TARGET:.0f}% future",
        )


def _forbidden_sections(syllabus: Syllabus, report: Report, where: str) -> None:
    for heading in FORBIDDEN_SECTIONS:
        if heading in syllabus.text:
            report.error(
                "PRG-S15",
                where,
                f"{heading} has no cell in the workbook and is dropped on export",
            )
    if FORBIDDEN_FOOTER.search(syllabus.text):
        report.error("PRG-S15", where, "the 'Schedule detail:' footer has no cell in the workbook")


def _substance(syllabus: Syllabus, report: Report, where: str) -> None:
    if not syllabus.objectives and not syllabus.learning_outcomes:
        report.error("PRG-S18", where, "no course objectives")
    if not syllabus.outline:
        report.error("PRG-S18", where, "no topic outline")


def _changes(syllabus: Syllabus, report: Report, where: str) -> None:
    changes = syllabus.changes
    if not changes:
        report.error("PRG-S16", where, "no change record; a new syllabus has one 'A' record")
        return
    actions = [change.action for change in changes]
    if actions[0] != "A" or "A" in actions[1:]:
        report.error(
            "PRG-S16",
            where,
            f"the first record must be the only 'A', found {', '.join(actions)}",
        )
    for change in changes[1:]:
        if change.action not in ("M", "D"):
            report.error("PRG-S16", where, f"record action {change.action!r} is not M or D")
    rows = syllabus.form.change_rows
    if len(changes) > rows:
        report.error("PRG-S16", where, f"{len(changes)} change records; the form holds {rows}")
    previous = None
    for change in changes:
        key = version_key(change.version)
        if key is None:
            report.error("PRG-S16", where, f"version {change.version!r} is not a number like 0.2")
            return
        if previous is not None and key <= previous[1]:
            report.error(
                "PRG-S16",
                where,
                f"record {change.version} does not raise the version above {previous[0]}",
            )
        previous = (change.version, key)
    declared = syllabus.version
    if version_key(declared) != previous[1]:
        report.error(
            "PRG-S20",
            where,
            f"field {syllabus.form.version_field} (Version) says {declared}, but the latest "
            f"change record is {previous[0]}",
        )


def _authorship(syllabus: Syllabus, report: Report, where: str, *, creator: dict) -> None:
    _changes(syllabus, report, where)
    declared = syllabus.author("Creator")
    expected_name = creator.get("name")
    if expected_name and (declared is None or declared.name != expected_name):
        report.warn(
            "PRG-S17",
            where,
            f"creator is {declared.name if declared else 'absent'!r}, expected {expected_name!r}",
        )


def _rows(form: forms.Form, rows: list[dict[str, str]], report: Report, where: str) -> None:
    for index, row in enumerate(rows, start=2):
        delivery = row.get("Delivery Type", "")
        if delivery not in form.delivery_types:
            report.error(
                "PRG-S03",
                where,
                f"row {index}: delivery type {delivery!r} is not on the {form.key} form",
            )
        if row.get("Training Format", "") not in form.training_formats:
            report.error(
                "PRG-S03",
                where,
                f"row {index}: training format is {row.get('Training Format', '')!r}; the "
                f"{form.key} form takes " + " or ".join(repr(f) for f in form.training_formats),
            )
        if as_number(row.get("Session", "")) is None:
            report.error("PRG-S04", where, f"row {index}: session is not a number")
        if as_number(row.get("Duration (mins)", "")) is None:
            report.error("PRG-S04", where, f"row {index}: duration is not a number")


def _minutes(syllabus: Syllabus, rows, report: Report, minutes_per_day: int) -> float:
    total = sum(as_number(row.get("Duration (mins)", "")) or 0 for row in rows)
    expected = syllabus.days * minutes_per_day
    if total != expected:
        report.error(
            "PRG-S05",
            syllabus.path.name,
            f"session plan totals {total:g} minutes but {syllabus.days} days at "
            f"{minutes_per_day} minutes is {expected}",
        )
    return total


def _sessions(
    rows, report: Report, where: str, minutes_per_day: int, max_per_chapter: float
) -> None:
    by_session: dict[float, float] = {}
    chapters_by_session: dict[float, set[tuple[str, str]]] = {}
    sessions_by_chapter: dict[tuple[str, str], set[float]] = {}

    for row in rows:
        session = as_number(row.get("Session", ""))
        if session is None:
            continue
        duration = as_number(row.get("Duration (mins)", "")) or 0
        chapter = (row.get("Unit", ""), row.get("Training Unit/Chapter", ""))
        by_session[session] = by_session.get(session, 0) + duration
        chapters_by_session.setdefault(session, set()).add(chapter)
        sessions_by_chapter.setdefault(chapter, set()).add(session)

    for session, minutes in sorted(by_session.items()):
        if minutes > minutes_per_day:
            report.error(
                "PRG-S06",
                where,
                f"session {session:g} runs {minutes:g} minutes; "
                f"a training day is {minutes_per_day}",
            )
    for session, chapters in sorted(chapters_by_session.items()):
        if len(chapters) != 1:
            names = ", ".join(sorted(name for _, name in chapters))
            report.error(
                "PRG-S07", where, f"session {session:g} spans {len(chapters)} chapters: {names}"
            )
    for chapter, sessions in sessions_by_chapter.items():
        if len(sessions) > max_per_chapter:
            report.warn(
                "PRG-S08",
                where,
                f"{chapter[1]!r} spans {len(sessions)} sessions; the limit is {max_per_chapter:g}",
            )


def _shares(syllabus: Syllabus, rows, total: float, report: Report, where: str) -> None:
    declared = syllabus.shares()
    for delivery_type in syllabus.form.delivery_types:
        minutes = sum(
            as_number(row.get("Duration (mins)", "")) or 0
            for row in rows
            if row.get("Delivery Type", "") == delivery_type
        )
        expected = round(minutes / total * 100, 2)
        actual = declared.get(delivery_type)
        if actual is None:
            report.error("PRG-S09", where, f"Time Allocation has no row for {delivery_type!r}")
        elif abs(actual - expected) > SHARE_TOLERANCE:
            report.error(
                "PRG-S09",
                where,
                f"{delivery_type}: says {actual:.2f}% but the session plan gives "
                f"{expected:.2f}% ({minutes:g} of {total:g} minutes)",
            )


def _assessments(
    syllabus: Syllabus,
    rows,
    report: Report,
    where: str,
    *,
    pass_mark: int,
    item_patterns: dict[str, str] | None,
) -> None:
    items = list(syllabus.assessments)
    if not items:
        report.error("PRG-S10", where, "no assessment scheme")
        return

    if items[-1].item != PASS_CRITERIA:
        report.error(
            "PRG-S11", where, f"last row is {items[-1].item!r}, expected {PASS_CRITERIA!r}"
        )
    else:
        criteria = items[-1]
        if criteria.weight is not None:
            report.error("PRG-S11", where, f"{PASS_CRITERIA} carries a weight; it must be blank")
        if criteria.count != pass_mark:
            report.error(
                "PRG-S11",
                where,
                f"{PASS_CRITERIA} count is {criteria.count}, expected {pass_mark}",
            )

    scored = [item for item in items if item.item != PASS_CRITERIA]
    weights = [item.weight or 0 for item in scored]
    if scored and round(sum(weights), 6) != 100:
        report.error(
            "PRG-S10",
            where,
            f"weights sum to {sum(weights):g}%, not 100% "
            f"({', '.join(f'{i.item} {i.weight or 0:g}' for i in scored)})",
        )

    table = contracts_mod.registry(item_patterns)
    quiz_rows = []
    for item in scored:
        contract = table.get(item.item)
        if contract is None:
            report.warn(
                "PRG-S14",
                where,
                f"{item.item!r} has no row pattern, so its count of {item.count} is not checked",
            )
            continue
        counted = contracts_mod.count_occurrences(contract, rows)
        if item.count != counted:
            report.error(
                "PRG-S12",
                where,
                f"{item.item}: the scheme says {item.count} but the session plan delivers "
                f"{counted}",
            )
        if item.item == "Quiz":
            quiz_rows = [
                row
                for row in rows
                if contract.matches(row.get("Content", ""), row.get("Delivery Type", ""))
            ]

    if quiz_rows:
        units = {row.get("Unit", "") for row in quiz_rows}
        if len(units) < min(len(quiz_rows), 2):
            report.warn(
                "PRG-S13",
                where,
                f"{len(quiz_rows)} quizzes sit in {len(units)} chapter(s); spread them wider",
            )


def _objectives(syllabus: Syllabus, rows, report: Report, where: str) -> None:
    defined = syllabus.objective_codes()
    if not defined:
        return
    for index, row in enumerate(rows, start=2):
        cited = OBJECTIVE_CODE.findall(row.get("Learning Objectives", ""))
        for code in cited:
            if code not in defined:
                report.warn(
                    "PRG-S19",
                    where,
                    f"row {index} cites {code}, which the syllabus does not define",
                )


__all__ = ["SHARE_TOLERANCE", "check"]
