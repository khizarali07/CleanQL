"""Run a CleanQL pipeline after its Bison parser has produced a plan."""
import codecs
import csv
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARSER = ROOT / "build" / "dataclean-parser.exe"
NULLS = {"", "null", "na", "nan"}
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
OPERATORS = {
    ">": lambda value, target: value > target,
    "<": lambda value, target: value < target,
    ">=": lambda value, target: value >= target,
    "<=": lambda value, target: value <= target,
    "==": lambda value, target: value == target,
    "!=": lambda value, target: value != target,
}


def number(value):
    try:
        result = float(value.strip())
        return result if math.isfinite(result) else None
    except (ValueError, AttributeError):
        return None


def valid_type(value, kind):
    text = value.strip()
    if text.lower() in NULLS:
        return True
    if kind == "INTEGER":
        return re.fullmatch(r"[+-]?[0-9]+", text) is not None
    if kind == "DECIMAL" and DECIMAL.fullmatch(text):
        try:
            return math.isfinite(float(text))
        except ValueError:
            return False
    return False


def csv_encoding(source):
    """Choose UTF-8 when the file supports it; otherwise use Latin-1."""
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "latin-1"


def read_header(source, encoding):
    with source.open("r", encoding=encoding, newline="") as stream:
        try:
            return next(csv.reader(stream, strict=True))
        except StopIteration:
            raise ValueError("input CSV is empty") from None


def run(script):
    script = script.resolve()
    with tempfile.TemporaryDirectory(prefix="dataclean-") as temp:
        plan_path = Path(temp) / "plan.json"
        parsed = subprocess.run([str(PARSER), str(script), str(plan_path)], text=True, capture_output=True)
        if parsed.returncode:
            sys.stderr.write(parsed.stderr)
            return parsed.returncode
        steps = json.loads(plan_path.read_text(encoding="utf-8"))
    loads = [step for step in steps if step["kind"] == "load"]
    exports = [step for step in steps if step["kind"] == "export"]
    if len(loads) != 1 or len(exports) != 1 or steps[0]["kind"] != "load" or steps[-1]["kind"] != "export":
        raise ValueError("a pipeline must start with one LOAD and end with one EXPORT TO")
    needs_rejects = any(step["kind"] in {"remove_nulls", "validate"} for step in steps)
    rejects_path = exports[0].get("rejects")
    if needs_rejects and not rejects_path:
        raise ValueError("REMOVE NULLS and VALIDATE require REJECTS TO in EXPORT TO")
    source = (script.parent / loads[0]["a"]).resolve()
    destination = (script.parent / exports[0]["a"]).resolve()
    reject_destination = (script.parent / rejects_path).resolve() if rejects_path else None
    paths = [source, destination] + ([reject_destination] if reject_destination else [])
    if len({os.path.normcase(str(path)) for path in paths}) != len(paths):
        raise ValueError("input, output, and rejects paths must be different")
    encoding = csv_encoding(source)
    header = read_header(source, encoding)
    if not header or any(not name.strip() for name in header):
        raise ValueError("CSV header contains an empty column name")
    if len(set(header)) != len(header):
        raise ValueError("CSV header contains duplicate column names")
    input_header = header.copy()
    used_names = set(input_header)
    reject_fields = []
    for name in ("_cleanql_source_row", "_cleanql_column", "_cleanql_value",
                 "_cleanql_expected_type", "_cleanql_reason"):
        while name in used_names:
            name = "_" + name
        reject_fields.append(name)
        used_names.add(name)
    prepared = []
    for step in steps:
        kind = step["kind"]
        if kind in {"load", "export"}:
            continue
        column = step["a"]
        if column not in header:
            raise ValueError(f"column {column!r} is not in the CSV header")
        index = header.index(column)
        item = {"kind": kind, "column": column, "index": index}
        if kind == "filter":
            item["op"] = step["op"]
            item["target"] = float(step["b"])
            if not math.isfinite(item["target"]):
                raise ValueError("filter threshold must be a finite number")
        elif kind == "validate":
            value_type = step["b"]
            if value_type not in {"INTEGER", "DECIMAL"}:
                raise ValueError(f"unsupported type {value_type!r}")
            item["type"] = value_type
        elif kind == "rename":
            new_name = step["b"]
            if new_name in header:
                raise ValueError(f"column {new_name!r} already exists")
            item["new_name"] = new_name
            header[index] = new_name
        prepared.append(item)

    stats = [{"quarantined": 0, "kept": 0, "filtered": 0} for _ in prepared]
    outputs = [(destination, header)]
    if reject_destination:
        outputs.append((reject_destination, reject_fields + input_header))
    for path, _ in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)

    temporary_files = []
    try:
        writers = []
        with ExitStack() as stack:
            for path, output_header in outputs:
                fd, temporary = tempfile.mkstemp(prefix=path.stem + "-", suffix=".tmp", dir=path.parent)
                temporary_files.append((temporary, path))
                stream = stack.enter_context(os.fdopen(fd, "w", encoding="utf-8", newline=""))
                writer = csv.writer(stream)
                writer.writerow(output_header)
                writers.append(writer)

            clean_writer = writers[0]
            reject_writer = writers[1] if reject_destination else None
            original_count = clean_count = rejected_count = 0
            with source.open("r", encoding=encoding, newline="") as stream:
                reader = csv.reader(stream, strict=True)
                next(reader)
                for source_row, row in enumerate(reader, start=1):
                    if not row:
                        continue
                    original_count += 1
                    if len(row) != len(input_header):
                        raise ValueError("CSV field count does not match the header")

                    keep = True
                    for position, item in enumerate(prepared):
                        kind = item["kind"]
                        value = row[item["index"]]
                        if kind == "remove_nulls" and value.strip().lower() in NULLS:
                            if reject_writer:
                                reject_writer.writerow([source_row, item["column"], value,
                                                        "NON_NULL", "missing value", *row])
                            stats[position]["quarantined"] += 1
                            rejected_count += 1
                            keep = False
                            break
                        if kind == "validate" and not valid_type(value, item["type"]):
                            if reject_writer:
                                reject_writer.writerow([source_row, item["column"], value,
                                                        item["type"], f"not a valid {item['type'].lower()}", *row])
                            stats[position]["quarantined"] += 1
                            rejected_count += 1
                            keep = False
                            break
                        if kind == "filter":
                            number_value = number(value)
                            if number_value is None or not OPERATORS[item["op"]](number_value, item["target"]):
                                stats[position]["filtered"] += 1
                                keep = False
                                break
                            stats[position]["kept"] += 1

                    if keep:
                        clean_writer.writerow(row)
                        clean_count += 1

        for temporary, path in temporary_files:
            os.replace(temporary, path)
    except BaseException:
        for temporary, _ in temporary_files:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
        raise

    for position, item in enumerate(prepared):
        kind = item["kind"]
        if kind == "remove_nulls":
            print(f"Quarantined {stats[position]['quarantined']} rows with missing {item['column']} values.")
        elif kind == "validate":
            print(f"Quarantined {stats[position]['quarantined']} rows with invalid {item['type'].lower()} values in {item['column']}.")
        elif kind == "filter":
            print(f"Kept {stats[position]['kept']} rows where {item['column']} {item['op']} {item['target']:g}; "
                  f"removed {stats[position]['filtered']}.")
        elif kind == "rename":
            print(f"Renamed {item['column']} to {item['new_name']}.")

    if reject_destination:
        print(f"Finished: {clean_count} of {original_count} rows written to {destination}; "
              f"{rejected_count} rows quarantined in {reject_destination}.")
    else:
        print(f"Finished: {clean_count} of {original_count} rows written to {destination}.")
    return 0


def main():
    if len(sys.argv) != 2:
        print("Usage: python dataclean.py <pipeline.dc>", file=sys.stderr)
        return 2
    try:
        return run(Path(sys.argv[1]))
    except (OSError, csv.Error, ValueError, json.JSONDecodeError) as error:
        print(f"CleanQL error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
