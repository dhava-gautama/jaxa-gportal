"""argparse CLI for gportal toolkit."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _load_dotenv() -> None:
    """Minimal .env loader (no dependency). Does not print values."""
    root = Path(__file__).resolve().parents[1]
    env_path = root / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def cmd_search(args: argparse.Namespace) -> int:
    from .bbox import resolve_bbox
    from .csw import DATASET_ALIASES, human_bytes, search

    bbox = resolve_bbox(args.preset, args.bbox)
    result = search(
        dataset=args.dataset,
        start_time=args.start,
        end_time=args.end,
        bbox=bbox,
        count=args.count,
        max_pages=args.max_pages,
        sleep_s=args.sleep,
    )
    summary = result.summary()
    if args.format == "json":
        payload = {
            "summary": summary,
            "records": [r.to_dict() for r in result.records] if args.full else [],
        }
        if not args.full:
            payload["records_omitted"] = (
                "pass --full to include record list; showing summary only"
            )
            # still include compact table fields
            payload["files"] = [
                {
                    "id": r.identifier,
                    "begin": r.begin_position,
                    "size": r.size_bytes,
                    "sftp": r.sftp_path,
                }
                for r in result.records
            ]
        print(json.dumps(payload, indent=2))
    else:
        print("=== G-Portal CSW search ===")
        print(f"datasetId : {summary['query']['datasetId']}")
        print(f"time      : {args.start} → {args.end}")
        print(f"bbox      : {summary['query']['bbox']}")
        print(f"matched   : {summary['number_matched']}")
        print(f"returned  : {summary['file_count']} files")
        print(f"est. size : {summary['total_size_human']} ({summary['total_size_bytes']} bytes)")
        print(f"pages     : {summary['pages_fetched']}")
        print(f"earliest  : {summary['timestamps']['earliest']}")
        print(f"latest    : {summary['timestamps']['latest']}")
        print("---")
        print("NEVER bulk-download without reviewing count/size above.")
        if args.list_aliases:
            pass
        if result.records and not args.quiet:
            print(f"{'identifier':<52} {'begin':<22} {'size':>12}")
            for r in result.records[: args.limit]:
                print(
                    f"{r.identifier:<52} {(r.begin_position or ''):<22} "
                    f"{human_bytes(r.size_bytes or 0):>12}"
                )
            if len(result.records) > args.limit:
                print(f"... ({len(result.records) - args.limit} more)")
        if args.save:
            Path(args.save).write_text(
                json.dumps(
                    {"summary": summary, "records": [r.to_dict() for r in result.records]},
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"saved: {args.save}")
    return 0


def cmd_aliases(_: argparse.Namespace) -> int:
    from .bbox import PRESETS
    from .csw import DATASET_ALIASES

    print("Dataset aliases:")
    for k in sorted(DATASET_ALIASES):
        print(f"  {k:20} → {DATASET_ALIASES[k]}")
    print("\nBBox presets:")
    for k, b in sorted(PRESETS.items()):
        print(f"  {k:20} → {b.to_csw()}")
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    from .bbox import resolve_bbox
    from .csw import search
    from .sftp_download import (
        default_key_path,
        default_output_dir,
        download_records,
    )

    # Always search first and show counts unless --from-json
    if args.from_json:
        data = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        from .csw import ProductRecord

        records = []
        for d in data.get("records") or []:
            records.append(
                ProductRecord(
                    identifier=d.get("identifier") or "",
                    dataset_id=d.get("dataset_id"),
                    begin_position=d.get("begin_position"),
                    end_position=d.get("end_position"),
                    platform=d.get("platform"),
                    sensor=d.get("sensor"),
                    processing_level=d.get("processing_level"),
                    size_bytes=d.get("size_bytes"),
                    data_format=d.get("data_format"),
                    remote_file=d.get("remote_file"),
                    sftp_path=d.get("sftp_path"),
                    local_relpath_hint=d.get("local_relpath_hint"),
                )
            )
        dataset_label = args.dataset_label
        print(f"=== Preview (from JSON) ===\nfiles={len(records)}")
    else:
        bbox = resolve_bbox(args.preset, args.bbox)
        result = search(
            dataset=args.dataset,
            start_time=args.start,
            end_time=args.end,
            bbox=bbox,
            count=args.count,
            max_pages=args.max_pages,
        )
        summary = result.summary()
        print("=== Preview (search) ===")
        print(f"files={summary['file_count']} size≈{summary['total_size_human']}")
        print("Refuse to proceed blindly — review count/size.")
        records = result.records
        dataset_label = args.dataset_label or result.query.get("datasetId")

    if args.limit_files is not None:
        records = records[: args.limit_files]
        print(f"limited to {len(records)} file(s)")

    dry_run = not args.execute
    if dry_run:
        print("Mode: DRY-RUN (pass --execute to download)")
    else:
        print("Mode: EXECUTE download")

    out = Path(args.output) if args.output is not None else default_output_dir()
    key = Path(args.key).expanduser() if args.key else default_key_path()
    report = download_records(
        records,
        output_dir=out,
        username=args.username,
        key_path=key,
        dry_run=dry_run,
        dataset_label=str(dataset_label) if dataset_label else None,
        max_retries=args.retries,
    )
    print(json.dumps(report.summary(), indent=2))
    if args.verbose:
        for it in report.items:
            print(f"  [{it.status}] {it.identifier} → {it.local_path} ({it.detail})")
    if report.manifest_path:
        print(f"manifest: {report.manifest_path}")
    failed = sum(1 for i in report.items if i.status == "failed")
    return 1 if failed and not dry_run else 0


def cmd_inspect(args: argparse.Namespace) -> int:
    from .inspect_data import dump_inspect_json, inspect_file

    info = inspect_file(args.path)
    text = json.dumps(info, indent=2, default=str)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0


def cmd_subset(args: argparse.Namespace) -> int:
    from .bbox import resolve_bbox
    from .inspect_data import SciDependencyError, merge_datasets, subset_to_bbox

    bbox = resolve_bbox(args.preset, args.bbox)
    inputs = list(args.inputs or [])
    if args.path:
        inputs.insert(0, args.path)
    if not inputs:
        print("path or --inputs required", file=sys.stderr)
        return 2

    multi = len(inputs) > 1 or Path(inputs[0]).is_dir()
    if multi:
        if not args.out:
            print("multi-file subset requires --out", file=sys.stderr)
            return 2
        merge_out = Path(args.out)
        if merge_out.suffix.lower() != ".nc":
            merge_out = merge_out.with_suffix(".nc")
        try:
            merged = merge_datasets(
                inputs,
                out_path=merge_out,
                concat_dim=args.concat_dim,
            )
        except SciDependencyError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if not merged.get("ok"):
            print(json.dumps(merged, indent=2, default=str))
            return 1
        source = merged["output"]
        # If no bbox/QA and format is nc, merge alone is enough
        if bbox is None and not args.qa_var and args.format == "nc":
            print(json.dumps(merged, indent=2, default=str))
            return 0
    else:
        source = inputs[0]
        if bbox is None and not args.qa_var:
            print("bbox/--preset or --qa-var required for single-file subset", file=sys.stderr)
            return 2

    try:
        result = subset_to_bbox(
            source,
            bbox,
            variable=args.variable,
            out_path=args.out,
            fmt=args.format,
            qa_var=args.qa_var,
            qa_mask=args.qa_mask,
            qa_valid=args.qa_valid,
        )
    except SciDependencyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


def cmd_merge(args: argparse.Namespace) -> int:
    from .inspect_data import SciDependencyError, merge_datasets

    inputs = list(args.inputs or [])
    if args.path:
        inputs.insert(0, args.path)
    if not inputs:
        print("path or --inputs required", file=sys.stderr)
        return 2
    try:
        result = merge_datasets(
            inputs,
            out_path=args.out,
            concat_dim=args.concat_dim,
            join=args.join,
        )
    except SciDependencyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


def cmd_cite(args: argparse.Namespace) -> int:
    from .cite import attribution_block, credit_text

    if args.block:
        print(
            attribution_block(
                dataset_id=args.dataset_id,
                product=args.product,
                platform=args.platform,
                sensor=args.sensor,
                style=args.style,
            )
        )
    else:
        print(credit_text(args.style))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="gportal",
        description="JAXA G-Portal research toolkit (CSW search + SFTP + inspect)",
    )
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", help="CSW discovery (shows count/size; no download)")
    s.add_argument("--dataset", "-d", required=True, help="Dataset ID or alias")
    s.add_argument("--start", required=True, help="UTC start yyyy-mm-ddThh:mm:ss")
    s.add_argument("--end", required=True, help="UTC end yyyy-mm-ddThh:mm:ss")
    s.add_argument("--bbox", help="min_lon,min_lat,max_lon,max_lat")
    s.add_argument("--preset", help="AOI preset: sunda-strait, banten, indonesia")
    s.add_argument("--count", type=int, default=3000, help="page size (max 3000)")
    s.add_argument("--max-pages", type=int, default=None)
    s.add_argument("--sleep", type=float, default=0.3)
    s.add_argument("--format", choices=("table", "json"), default="table")
    s.add_argument("--full", action="store_true", help="JSON: include raw record dicts")
    s.add_argument("--save", help="Write full JSON results to path")
    s.add_argument("--limit", type=int, default=30, help="table rows to print")
    s.add_argument("--quiet", action="store_true")
    s.add_argument("--list-aliases", action="store_true")
    s.set_defaults(func=cmd_search)

    a = sub.add_parser("aliases", help="List dataset aliases and bbox presets")
    a.set_defaults(func=cmd_aliases)

    d = sub.add_parser(
        "download",
        help="Search + dry-run (default) or --execute SFTP download",
    )
    d.add_argument("--dataset", "-d", help="Dataset ID or alias (unless --from-json)")
    d.add_argument("--start", help="UTC start")
    d.add_argument("--end", help="UTC end")
    d.add_argument("--bbox")
    d.add_argument("--preset")
    d.add_argument("--count", type=int, default=3000)
    d.add_argument("--max-pages", type=int, default=None)
    d.add_argument("--from-json", help="Use records from prior search JSON")
    d.add_argument(
        "--output",
        "-o",
        default=None,
        help="Local output directory (else GPORTAL_OUT_DIR or ./downloads)",
    )
    d.add_argument("--dataset-label", help="Subfolder name under output")
    d.add_argument(
        "--username",
        "-u",
        help="G-Portal account (else GPORTAL_USER / GPORTAL_USERNAME)",
    )
    d.add_argument(
        "--key",
        help="Path to privatekey.key (else GPORTAL_KEY_PATH / GPORTAL_PRIVATE_KEY)",
    )
    d.add_argument(
        "--execute",
        action="store_true",
        help="Actually download (default is dry-run)",
    )
    d.add_argument("--limit-files", type=int, default=None, help="Cap files after search")
    d.add_argument("--retries", type=int, default=4)
    d.add_argument("--verbose", "-v", action="store_true")
    d.set_defaults(func=cmd_download)

    i = sub.add_parser("inspect", help="Inspect .h5/.nc variables")
    i.add_argument("path")
    i.add_argument("--out")
    i.set_defaults(func=cmd_inspect)

    u = sub.add_parser(
        "subset",
        help="Subset gridded product to bbox; optional QA filter / multi-file concat (xarray)",
    )
    u.add_argument("path", nargs="?", default=None, help="Input .nc/.h5 (or directory)")
    u.add_argument(
        "--inputs",
        nargs="+",
        help="Extra files, a directory, or a manifest (.txt/.json) to concat/merge",
    )
    u.add_argument("--bbox")
    u.add_argument("--preset")
    u.add_argument("--variable")
    u.add_argument("--out")
    u.add_argument("--format", choices=("csv", "nc"), default="csv")
    u.add_argument("--qa-var", help="QA / mask / flag variable name")
    u.add_argument(
        "--qa-mask",
        type=lambda s: int(s, 0),
        help="Bitmask: keep pixels where (qa & mask)==0 (0x / decimal)",
    )
    u.add_argument(
        "--qa-valid",
        type=int,
        help="Keep pixels where qa == this value (can combine with --qa-mask)",
    )
    u.add_argument(
        "--concat-dim",
        default="time",
        help="Dimension for multi-file concat (default: time)",
    )
    u.set_defaults(func=cmd_subset)

    m = sub.add_parser(
        "merge",
        help="Merge/concat NetCDF/HDF5 files into one cube (xarray; not a GIS mosaic)",
    )
    m.add_argument("path", nargs="?", default=None, help="File or directory")
    m.add_argument("--inputs", nargs="+", help="Extra files / dir / manifest")
    m.add_argument("--out", required=True, help="Output .nc path")
    m.add_argument("--concat-dim", default="time")
    m.add_argument("--join", choices=("outer", "inner", "left", "right", "exact"), default="outer")
    m.set_defaults(func=cmd_merge)

    c = sub.add_parser("cite", help="Print JAXA/G-Portal credit text")
    c.add_argument("--style", choices=("full", "short"), default="full")
    c.add_argument("--block", action="store_true")
    c.add_argument("--dataset-id")
    c.add_argument("--product")
    c.add_argument("--platform")
    c.add_argument("--sensor")
    c.set_defaults(func=cmd_cite)

    return p


def main(argv: list[str] | None = None) -> int:
    _load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "download" and not args.from_json:
        if not args.dataset or not args.start or not args.end:
            parser.error("download requires --dataset/--start/--end or --from-json")
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 — CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
