"""`gftd profile` — who is using the skill, asked once and remembered.

The skill writes a person's name into what it produces: a syllabus's creator,
the marker on a FAMS mark sheet. Guessing one — the example account the
references use, or whoever wrote the skill — puts a stranger's name on someone
else's work. So the agent asks the first time, stores the answer here, and
offers it as the default after that.

It lives in the user's config directory rather than the environment cache, so
`gftd env purge` does not forget it, and the agent does not need a memory of
its own: Codex, Copilot and a hosted sandbox all read the same file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ...__about__ import PACKAGE_NAME
from ...errors import UsageError

#: What the skill asks for, in the order it asks.
FIELDS = {
    "name": "full name, as it appears on a document (e.g. Bùi Văn Phương)",
    "account": "FPT account (e.g. PhuongBV3)",
    "unit": "unit (e.g. FSA.LS.N)",
}


def config_dir() -> Path:
    override = os.environ.get("GET_FSA_TRAINING_DONE_CONFIG")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / PACKAGE_NAME
    config = os.environ.get("XDG_CONFIG_HOME")
    root = Path(config).expanduser() if config else Path.home() / ".config"
    return root / PACKAGE_NAME


def path() -> Path:
    return config_dir() / "profile.json"


def load() -> dict[str, str]:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: str(data[key]) for key in FIELDS if str(data.get(key, "")).strip()}


def save(profile: dict[str, str]) -> Path:
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def add_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "profile",
        help="show or set who you are (name, FPT account, unit), remembered for next time",
        description=(
            "The name, FPT account and unit the skill writes as creator or marker. "
            "Asked once, then offered as the default."
        ),
    )
    sub = parser.add_subparsers(dest="profile_command", metavar="<action>")

    show = sub.add_parser("show", help="print the stored profile (the default action)")
    show.add_argument("--json", action="store_true", dest="as_json", help="machine-readable")
    show.set_defaults(func=run_show)

    set_ = sub.add_parser("set", help="store one or more fields")
    for key, help_text in FIELDS.items():
        set_.add_argument(f"--{key}", help=help_text)
    set_.set_defaults(func=run_set)

    clear = sub.add_parser("clear", help="forget the stored profile")
    clear.set_defaults(func=run_clear)

    parser.add_argument("--json", action="store_true", dest="as_json", help="machine-readable")
    parser.set_defaults(func=run_show)


def run_show(args: argparse.Namespace) -> int:
    profile = load()
    missing = [key for key in FIELDS if key not in profile]
    if getattr(args, "as_json", False):
        print(
            json.dumps(
                {"path": str(path()), "profile": profile, "missing": missing},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    for key in FIELDS:
        print(f"{key:8} {profile.get(key, '(not set)')}")
    if missing:
        print(f"\nnot set: {', '.join(missing)} — ask the user, then `gftd profile set`")
    return 0


def run_set(args: argparse.Namespace) -> int:
    given = {
        key: getattr(args, key).strip()
        for key in FIELDS
        if getattr(args, key) is not None and getattr(args, key).strip()
    }
    if not given:
        raise UsageError(
            "nothing to set",
            hint="pass " + ", ".join(f"--{key}" for key in FIELDS),
        )
    profile = {**load(), **given}
    target = save(profile)
    print(f"saved {', '.join(given)} to {target}")
    return 0


def run_clear(args: argparse.Namespace) -> int:
    target = path()
    if target.exists():
        target.unlink()
        print(f"removed {target}")
    else:
        print("no profile stored")
    return 0
