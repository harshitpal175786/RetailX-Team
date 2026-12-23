"""Data-quality checkpoint for closed batch replays and schema changes."""
import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from python.ingestion.load_raw import entity_for, parse_records


def inspect_file(path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        entity = entity_for(path.name)
    except ValueError:
        entity = "unknown"
    error = None
    try:
        if entity == "unknown":
            error = "UNKNOWN_ENTITY"
            text = raw.decode("utf-8-sig")
            if path.suffix.lower() == ".csv":
                reader = csv.reader(io.StringIO(text, newline=""), strict=True)
                next(reader, None)
                count = sum(1 for _ in reader)
            else:
                count = len(text.splitlines())
        else:
            schema_error, rows = parse_records(entity, raw)
            count = len(rows)
            if schema_error:
                error = "SCHEMA_DRIFT"
            elif any(r[3] for r in rows):
                error = "PARSE_ERROR"
    except (UnicodeError, csv.Error):
        count, error = None, "UNREADABLE_SOURCE"
    return {"entity": entity, "filename": path.name, "file_id": digest,
            "source_count": count, "schema_error": error}


def inventory(root):
    path = Path(root)
    if not path.exists():
        raise ValueError("Input does not exist")
    files = [path] if path.is_file() else sorted(
        p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in (".csv", ".jsonl"))
    if not files:
        raise ValueError("No input files")
    return sorted((inspect_file(p) for p in files), key=lambda r: (r["entity"], r["filename"], r["file_id"]))


def evaluate(baseline, batch_id, entries):
    """Classify incoming files only. No database writes occur here."""
    closed = batch_id == baseline["batch_id"]
    known = {(e["entity"], e["filename"]): e for e in baseline["files"]}
    hashes = {(e["entity"], e["file_id"]) for e in baseline["files"]}
    seen = set()
    decisions = []
    for entry in entries:
        key = (entry["entity"], entry["file_id"])
        name = (entry["entity"], entry["filename"])
        reason = entry["schema_error"]
        if not reason and key in seen:
            reason = "DUPLICATE_FILE"
        if not reason and closed:
            if name in known and known[name]["file_id"] != entry["file_id"]:
                reason = "FILE_CHANGED"
            elif key in hashes:
                reason = "DUPLICATE_BATCH"
            else:
                reason = "CLOSED_BATCH"
        elif not reason:
            if key in hashes:
                reason = "DUPLICATE_FILE"
            elif name in known and known[name]["file_id"] != entry["file_id"]:
                reason = "FILE_CHANGED"
        seen.add(key)
        decisions.append({**entry, "decision": "QUARANTINE" if reason else "READY_FOR_ORACLE",
                          "reason_code": reason})
    unreadable = any(e["source_count"] is None for e in decisions)
    source = None if unreadable else sum(e["source_count"] for e in decisions)
    quarantined = sum(e["source_count"] or 0 for e in decisions if e["decision"] == "QUARANTINE")
    pending = sum(e["source_count"] or 0 for e in decisions if e["decision"] == "READY_FOR_ORACLE")
    return {"batch_id": batch_id, "baseline_batch_id": baseline["batch_id"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "HOLD" if any(e["decision"] == "QUARANTINE" for e in decisions) else "READY_FOR_ORACLE",
            "source_count": source, "accepted_count": 0, "rejected_count": 0,
            "quarantined_count": None if unreadable else quarantined,
            "pending_oracle_count": None if unreadable else pending,
            "difference": None if unreadable else source - quarantined - pending,
            "files": decisions}


def write_new(path, value):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2)
        out.write("\n")


def quarantine_files(root, entries, destination):
    """Copy held source bytes without changing or removing the original."""
    root = Path(root)
    paths = [root] if root.is_file() else list(root.rglob("*"))
    for entry in entries:
        if entry["decision"] != "QUARANTINE":
            continue
        matches = [p for p in paths if p.is_file() and p.name == entry["filename"]
                   and hashlib.sha256(p.read_bytes()).hexdigest() == entry["file_id"]]
        if not matches:
            raise ValueError("Source changed during checkpoint")
        content = matches[0].read_bytes()
        target = Path(destination) / entry["file_id"] / entry["filename"]
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open("xb") as out:
                out.write(content)
        except FileExistsError:
            if hashlib.sha256(target.read_bytes()).hexdigest() != entry["file_id"]:
                raise ValueError("Existing quarantine copy differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    snapshot = sub.add_parser("snapshot", help="Record a known committed batch's source identity")
    snapshot.add_argument("--root", required=True)
    snapshot.add_argument("--batch", required=True)
    snapshot.add_argument("--output", required=True)
    check = sub.add_parser("check", help="Evaluate incoming data without changing Oracle")
    check.add_argument("--root", required=True)
    check.add_argument("--batch", required=True)
    check.add_argument("--baseline", required=True)
    check.add_argument("--output", required=True)
    check.add_argument("--quarantine-dir", help="Optionally copy held files to a separate directory")
    args = parser.parse_args()
    entries = inventory(args.root)
    if args.command == "snapshot":
        if any(e["schema_error"] for e in entries):
            raise ValueError("Cannot snapshot files with schema or parse errors")
        write_new(args.output, {"batch_id": args.batch, "files": entries})
        print(json.dumps({"event": "baseline_recorded", "files": len(entries)}))
        return 0
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    report = evaluate(baseline, args.batch, entries)
    if args.quarantine_dir:
        quarantine_files(args.root, report["files"], args.quarantine_dir)
    write_new(args.output, report)
    print(json.dumps({k: v for k, v in report.items() if k != "files"}))
    return 2 if report["status"] == "HOLD" else 0


if __name__ == "__main__":
    raise SystemExit(main())
