"""Optional local handoff with Scientific Project Viewer. No chat history access."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from datetime import datetime, timezone


def library(root: Path):
    root = root.resolve(strict=True)
    store = (Path.home() / ".scientific-project-viewer" / "learning-v1").resolve()
    if not root.is_dir() or store.is_relative_to(root):
        raise ValueError("choose a project directory separate from the personal library")
    return store, hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()[:24]


def records(root: Path):
    store, project = library(root)
    for record in sorted((store / "rules").glob("*.json")):
        if record.is_symlink():
            continue
        row = json.loads(record.read_text(encoding="utf8"))
        if row["status"] == "personal" or row["project"] == project:
            yield row


def active(root: Path):
    for row in records(root):
        if row["status"] in ("personal", "project", "learned"):
            yield {key: row[key] for key in ("id", "status", "category", "rule", "context", "revision")}


def check(root: Path):
    store, project = library(root)
    folder = store / "rules"
    capture = (folder / (project + ".enabled")).is_file()
    result = dict(capture=capture, active=list(active(root)))
    if capture and (folder / (project + ".adaptive")).is_file():
        result["adaptive"] = True
    hints = [{k: r[k] for k in ("id", "revision", "rule", "context", "source", "category")}
             for r in records(root) if r["status"] == "observed"]
    if hints:
        result["style_hints"] = hints
    return result


def suggest(root: Path, rule: str, category: str, source: str, context: str,
            *, signal=None, replace=None, revision=None):
    store, project = library(root)
    if not all(x.strip() and len(x) <= limit for x, limit in
               [(rule, 1200), (source, 200), (context, 500), (category, 24)]):
        raise ValueError("supply a concise author choice, category, origin and limits")
    item = dict(rule=rule.strip(), category=category, context=context.strip(), source=source.strip(),
                project=project, status="candidate", revision=1, history=[])
    folder = store / "rules"
    if folder.resolve().parent != store or folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("unsafe library path")
    if signal:
        if not check(root).get("adaptive"):
            raise ValueError("automatic learning disabled for this project")
        if signal == "retained" and category not in ("文风", "文字表达"):
            raise ValueError("retained passages can guide style only")
        item["status"] = {"correction": "learned", "retained": "observed"}[signal]
        # Repeated feedback, even from a new source, must not revive a retired
        # rule or undo a manual change. Include prior wording in this check.
        for row in records(root):
            if row["project"] != project:
                continue
            for old in [row] + row["history"]:
                if all(item[k] == old[k] for k in ("rule", "category", "context")):
                    if row["id"] != replace or row["status"] == "retired":
                        return row["id"]
    identity = {k: v for k, v in item.items() if k != "source"} if signal else item
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:32]
    folder.mkdir(parents=True, exist_ok=True)
    item.update(id=key, updated=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if replace is not None:
        if signal != "correction" or not re.fullmatch("[0-9a-f]{32}", replace):
            raise ValueError("only a correction can replace an automatic record")
        path = folder / (replace + ".json")
        lock = path.with_suffix(".lock")
        lock.touch(exist_ok=False)
        try:
            if path.is_symlink():
                raise ValueError("invalid record path")
            previous = json.loads(path.read_text(encoding="utf8"))
            if (previous["project"] != project or previous["id"] != replace
                    or previous["status"] not in ("learned", "observed")
                    or previous["revision"] != revision):
                raise ValueError("not a current automatic record in this project")
            if all(previous[k] == item[k] for k in ("rule", "category", "context", "status")):
                return replace
            item.update(id=replace, revision=revision+1, history=previous.pop("history") + [previous])
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=folder, delete=False) as tmp:
                json.dump(item, tmp, ensure_ascii=False)
            try:
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            return replace
        finally:
            lock.unlink(missing_ok=True)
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
    mode.add_argument("--learn")
    parser.add_argument("--signal", choices=["correction", "retained"])
    parser.add_argument("--replace")
    parser.add_argument("--revision", type=int)
    parser.add_argument("--category", choices=["格式", "文风", "文字表达", "论证", "图件", "表格", "引文", "其他"])
    parser.add_argument("--source")
    parser.add_argument("--context")
    args = parser.parse_args()
    if (args.learn is None) != (args.signal is None) or (args.replace is None) != (args.revision is None):
        parser.error("--learn requires --signal; --replace requires --revision")
    if args.replace is not None and args.signal != "correction":
        parser.error("only corrections may replace an automatic record")
    if args.check:
        print(json.dumps(check(args.root), ensure_ascii=False))
    elif args.active:
        print(json.dumps(list(active(args.root)), ensure_ascii=False))
    elif not (args.category and args.source and args.context):
        parser.error("supply --source, --category and --context")
    else:
        try:
            print(suggest(args.root, args.learn if args.signal else args.suggest, args.category, args.source,
                          args.context, signal=args.signal, replace=args.replace, revision=args.revision))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
