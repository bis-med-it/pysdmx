"""Export synthetic discovery prompts or compare recorded decisions offline."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, NoReturn

CASES = Path(__file__).with_name("cases.json")


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys so later actions cannot hide earlier ones."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    """Reject duplicate keys and non-finite tokens in JSON input."""

    def reject_constant(token: str) -> NoReturn:
        raise ValueError(f"Invalid JSON number: {token}")

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_keys,
        parse_constant=reject_constant,
    )


def compare(expected: dict[str, Any], decisions: object) -> list[str]:
    """Report missing, extra and incorrect decisions by case ID."""
    if not isinstance(decisions, dict):
        raise ValueError("Expected a JSON object keyed by case ID")
    differences = []
    for key in sorted(expected.keys() | decisions.keys()):
        if key not in expected:
            differences.append(f"{key}: unexpected case")
        elif key not in decisions:
            differences.append(f"{key}: missing case")
        elif decisions[key] != expected[key]:
            differences.append(
                f"{key}: expected {expected[key]!r}, got {decisions[key]!r}"
            )
    return differences


def main() -> int:
    """Read the fixture locally and keep expected actions out of prompts."""
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--prompts", action="store_true", help="Print cases without answers"
    )
    choice.add_argument("decisions", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        fixture = read_json(CASES)
        cases = fixture["cases"]
        expected = {case["id"]: case.pop("expected") for case in cases}
        if not expected or len(expected) != len(cases):
            raise ValueError("Expected at least one case and distinct IDs")
        if args.prompts:
            print(json.dumps(fixture, indent=2))
            return 0
        decisions = read_json(args.decisions)
        differences = compare(expected, decisions)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Cannot check decisions: {exc}", file=sys.stderr)
        return 2
    for difference in differences:
        print(difference)
    if not differences:
        print(f"All {len(cases)} case decisions match.")
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main())
