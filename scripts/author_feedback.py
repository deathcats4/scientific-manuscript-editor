"""Optional local handoff with Scientific Project Viewer. No chat history access."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile


def library(root: Path):
    root = root.resolve(strict=True)
    store = (Path.home() / ".scientific-project-viewer" / "learning-v1").resolve()
    if not root.is_dir() or store.is_relative_to(root):
        raise ValueError("choose a project directory separate from the personal library")
    return store, hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()[:24]


def active(root: Path):
    store, project = library(root)
    for record in sorted((store / "rules").glob("*.json")):
        if record.is_symlink():
            continue
        row = json.loads(record.read_text(encoding="utf8"))
        if row["status"] == "personal" or (row["status"] == "project" and row["project"] == project):
            yield {key: row[key] for key in ("id", "status", "category", "rule", "context")}


def suggest(root: Path, rule: str, category: str, source: str, context: str):
    store, project = library(root)
    if not all(x.strip() and len(x) <= limit for x, limit in
               [(rule, 1200), (source, 200), (context, 500), (category, 24)]):
        raise ValueError("supply a concise author choice, category, origin and limits")
    item = dict(rule=rule.strip(), category=category, context=context.strip(), source=source.strip(),
                project=project, status="candidate", revision=1, history=[])
    key = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:32]
    folder = store / "rules"
    if folder.resolve().parent != store or folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("unsafe library path")
    folder.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    item.update(id=key, updated=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=folder, delete=False) as tmp:
        json.dump(item, tmp, ensure_ascii=False)
    try:
        os.link(tmp.name, folder / (key + ".json"))
    except FileExistsError:
        pass  # Never reopen a retired item, or undo an author edit.
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--active", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--suggest")
    parser.add_argument("--category", choices=["格式", "文风", "文字表达", "论证", "图件", "表格", "引文", "其他"])
    parser.add_argument("--source")
    parser.add_argument("--context")
    args = parser.parse_args()
    if args.check:
        folder, project = library(args.root)
        print(json.dumps(dict(capture=(folder / "rules" / (project + ".enabled")).is_file(),
                              active=list(active(args.root))), ensure_ascii=False))
    elif args.active:
        print(json.dumps(list(active(args.root)), ensure_ascii=False))
    elif not (args.category and args.source and args.context):
        parser.error("--suggest requires --source, --category and --context")
    else:
        print(suggest(args.root, args.suggest, args.category, args.source, args.context))
