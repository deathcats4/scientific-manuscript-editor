#!/usr/bin/env python3
"""Read-only scan for mechanical manuscript residue.

The scanner reports locations for review. It does not rewrite files or decide
whether a unit form is scientifically correct.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


TEXT_EXTENSIONS = {".md", ".txt", ".tex", ".rst", ".csv", ".tsv"}
LOCAL_PATH = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home|mnt|tmp)/)[^<>\r\n\t ]+"
)
EQ_RESIDUE = re.compile(r"^\s*>\s*Eq\.\s*(?:\(\s*)?\d+", re.IGNORECASE)
DASH_RUN = re.compile(r"—+|--+")


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    column: int
    kind: str
    detail: str


def iter_paths(inputs: list[str]) -> list[Path]:
    paths: set[Path] = set()
    for value in inputs or ["."]:
        candidate = Path(value)
        if candidate.is_file():
            paths.add(candidate)
        elif candidate.is_dir():
            paths.update(
                path
                for path in candidate.rglob("*")
                if path.is_file() and path.suffix.lower() in TEXT_EXTENSIONS
            )
    return sorted(paths)


def read_text(path: Path) -> tuple[str, bool]:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig"), False
    except UnicodeDecodeError:
        return data.decode("utf-8-sig", errors="replace"), True


def add_line_finding(
    findings: list[Finding], path: Path, line_number: int, kind: str, detail: str, column: int = 1
) -> None:
    findings.append(Finding(str(path), line_number, column, kind, detail))


def scan_file(path: Path, unit_groups: list[tuple[str, ...]], count_dashes: bool) -> list[Finding]:
    text, decode_error = read_text(path)
    findings: list[Finding] = []
    if decode_error:
        add_line_finding(findings, path, 1, "encoding", "file is not valid UTF-8")

    lines = text.splitlines()
    for line_number, line in enumerate(lines, start=1):
        for match in LOCAL_PATH.finditer(line):
            add_line_finding(
                findings,
                path,
                line_number,
                "local-path",
                match.group(0),
                match.start() + 1,
            )
        replacement = line.find("\ufffd")
        if replacement >= 0:
            add_line_finding(findings, path, line_number, "encoding", "replacement character U+FFFD", replacement + 1)
        equation = EQ_RESIDUE.search(line)
        if equation:
            add_line_finding(findings, path, line_number, "equation-residue", equation.group(0).strip(), equation.start() + 1)
        if count_dashes:
            runs = DASH_RUN.findall(line)
            if runs:
                add_line_finding(
                    findings,
                    path,
                    line_number,
                    "dash-count",
                    f"{len(runs)} run(s), {sum(len(run) for run in runs)} character(s)",
                    line.find(runs[0]) + 1,
                )

    for label, variants in unit_groups:
        matches = []
        for variant in variants:
            pattern = re.compile(re.escape(variant))
            matches.extend((match, variant) for match in pattern.finditer(text))
        present = {variant for _, variant in matches}
        if len(present) < 2:
            continue
        for match, variant in sorted(matches, key=lambda item: item[0].start()):
            line_number = text.count("\n", 0, match.start()) + 1
            line_start = text.rfind("\n", 0, match.start()) + 1
            add_line_finding(
                findings,
                path,
                line_number,
                f"unit-variant:{label}",
                f"{variant!r}; variants present: {', '.join(sorted(present))}",
                match.start() - line_start + 1,
            )
    return findings


def parse_unit_groups(values: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    groups = []
    for value in values:
        variants = tuple(item for item in value.split("|") if item)
        if len(variants) >= 2:
            groups.append((value, variants))
    return groups


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="text files or directories to scan, default: current directory")
    parser.add_argument("--count-dashes", action="store_true", help="report em-dash and double-hyphen runs")
    parser.add_argument(
        "--unit-variants",
        action="append",
        default=[],
        metavar="A|B|C",
        help="report a group when two or more supplied unit spellings occur, repeatable",
    )
    parser.add_argument("--json", action="store_true", help="write findings as JSON")
    args = parser.parse_args()

    findings: list[Finding] = []
    for path in iter_paths(args.paths):
        findings.extend(scan_file(path, parse_unit_groups(args.unit_variants), args.count_dashes))

    if args.json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item.path}:{item.line}:{item.column}: {item.kind}: {item.detail}")
        print(f"{len(findings)} finding(s) in {len(iter_paths(args.paths))} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
