"""CSW OpenSearch client for JAXA G-Portal."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator

from . import CSW_URL
from .bbox import BBox

# Friendly aliases → datasetId (or range). See references/datasets.md.
DATASET_ALIASES: dict[str, str] = {
    # GCOM-C / SGLI
    "gcom-c": "10001000+10999999",
    "sgli": "10001000+10999999",
    "gcom-c-sst": "10002002",
    "sgli-sst": "10002002",
    "sgli-sst-l2": "10002002",
    "sgli-sst-l3": "10003026",
    "ocean-color": "10002001",
    "sgli-chla": "10002001",
    "sgli-chla-l2": "10002001",
    "sgli-chla-l3": "10003020",
    "sgli-nwlr": "10002000",
    # GCOM-W / AMSR2
    "gcom-w": "11001000+11999999",
    "gcom-w1": "11001000+11999999",
    "amsr2": "11001000+11999999",
    "gcom-w-sst": "11002004",
    "amsr2-sst": "11002004",
    "amsr2-sst-l2": "11002004",
    "amsr2-sst-l3": "11003006",
    "wind": "11002005",
    "amsr2-ssw": "11002005",
    "soil-moisture": "11002008",
    "amsr2-smc": "11002008",
    "amsr2-prc": "11002002",
    # AMSR3 / GOSAT-GW
    "amsr3": "31001000+31999999",
    "gosat-gw": "31001000+31999999",
    "amsr3-sst": "31002003",
    "amsr3-ssw": "31002004",
    "amsr3-smc": "31002008",
    "amsr3-prc": "31002002",
    # Precipitation / GSMaP / GPM
    "gsmap": "14003000",
    "precip": "14003000",
    "gsmap-monthly": "14003004",
    "gpm": "12001000+12999999",
    # EarthCARE (concrete IDs live-verified 2026-12; range kept for discovery)
    "earthcare": "16001000+16999999",
    "earthcare-cpr-l1b": "16001000",
    "earthcare-cpr-nom": "16001000",
    "earthcare-cpr-eco": "16002000",
    "earthcare-cpr-cloud": "16002001",
    "earthcare-atlid-cla": "16012000",
    "earthcare-msi-cloud": "16022000",
    "earthcare-ac-cloud": "16042000",
    "earthcare-acm-cloud": "16052000",
    # ALOS / ALOS-2 (ScanSAR WD* = Open&Free eligible; SM/SPT = paid)
    "alos": "26004000+26999999",
    "alos-2": "27004000+27999999",
    "alos2": "27004000+27999999",
    "alos2-scansar": "27004010",
    "alos2-scansar-wd1": "27004010",
    "alos2-scansar-wd1-hh": "27004009",
    "alos2-scansar-wd1-hhhv": "27004010",
    "alos2-scansar-wd2": "27004014",
}


@dataclass
class ProductRecord:
    identifier: str
    dataset_id: str | None
    begin_position: str | None
    end_position: str | None
    platform: str | None
    sensor: str | None
    processing_level: str | None
    size_bytes: int | None
    data_format: str | None
    remote_file: str | None  # host:path or path from CSW
    sftp_path: str | None
    local_relpath_hint: str | None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("raw", None)
        return d


@dataclass
class SearchResult:
    records: list[ProductRecord]
    number_matched: int | None
    pages_fetched: int
    query: dict[str, Any]

    @property
    def file_count(self) -> int:
        return len(self.records)

    @property
    def total_size_bytes(self) -> int:
        return sum(r.size_bytes or 0 for r in self.records)

    def summary(self) -> dict[str, Any]:
        return {
            "file_count": self.file_count,
            "number_matched": self.number_matched,
            "total_size_bytes": self.total_size_bytes,
            "total_size_human": human_bytes(self.total_size_bytes),
            "pages_fetched": self.pages_fetched,
            "query": self.query,
            "timestamps": {
                "earliest": min(
                    (r.begin_position for r in self.records if r.begin_position),
                    default=None,
                ),
                "latest": max(
                    (r.end_position for r in self.records if r.end_position),
                    default=None,
                ),
            },
        }


def human_bytes(n: int) -> str:
    x = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(x) < 1024.0:
            return f"{x:.2f} {unit}"
        x /= 1024.0
    return f"{x:.2f} PiB"


def resolve_dataset_id(dataset: str) -> str:
    """Accept numeric ID, range, or friendly alias."""
    key = dataset.strip().lower().replace("_", "-").replace(" ", "-")
    if key in DATASET_ALIASES:
        return DATASET_ALIASES[key]
    # bare integer or already a range/list
    return dataset.strip()


def linkage_to_sftp_path(linkage: str) -> str:
    """
    Map CSW product path to SFTP path.

    make_filelist.sh: standard/ → /product/Standard/
    GeoJSON often: product.gportal.jaxa.jp:/products/Standard/...
    """
    s = linkage.strip()
    if "://" in s:
        # unexpected URL — keep path component
        s = s.split("://", 1)[1]
        if "/" in s:
            s = s.split("/", 1)[1]
    elif ":" in s and not s.startswith("/"):
        # host:path (GeoJSON fileName style)
        s = s.split(":", 1)[1]
    s = s.lstrip("/")
    low = s.lower()
    if low.startswith("products/standard/"):
        rest = s[len("products/standard/") :]  # length matches case-insensitive prefix
        # Prefer canonical casing from sample script
        s = "product/Standard/" + rest
    elif low.startswith("product/standard/"):
        rest = s[len("product/standard/") :]
        s = "product/Standard/" + rest
    elif low.startswith("standard/"):
        s = "product/Standard/" + s[len("standard/") :]
    if not s.startswith("/"):
        s = "/" + s
    return s


def _local_relpath_from_sftp(sftp_path: str) -> str | None:
    """Derive <dataset-ish>/<YYYY>/<MM>/... from SFTP path when possible."""
    parts = [p for p in sftp_path.strip("/").split("/") if p]
    # Expect .../YYYY/MM/DD/file or .../YYYY/MM/file
    for i, p in enumerate(parts):
        if len(p) == 4 and p.isdigit() and i + 1 < len(parts):
            # use a few path segments before date as dataset folder
            head = parts[max(0, i - 2) : i]
            date_parts = parts[i:]
            return "/".join(head + date_parts)
    if parts:
        return parts[-1]
    return None


def _parse_size(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(str(val).strip())
    except ValueError:
        return None


def parse_geojson_feature(feat: dict[str, Any]) -> ProductRecord:
    props = feat.get("properties") or {}
    product = props.get("product") or {}
    gpp = props.get("gpp") or {}
    remote = product.get("fileName") or product.get("filename")
    sftp = linkage_to_sftp_path(remote) if remote else None
    return ProductRecord(
        identifier=str(props.get("identifier") or ""),
        dataset_id=str(gpp["datasetId"]) if gpp.get("datasetId") not in (None, "") else None,
        begin_position=props.get("beginPosition"),
        end_position=props.get("endPosition"),
        platform=props.get("platformShortName"),
        sensor=props.get("instrumentShortName"),
        processing_level=props.get("processingLevel"),
        size_bytes=_parse_size(product.get("size")),
        data_format=product.get("DataFormatType"),
        remote_file=remote,
        sftp_path=sftp,
        local_relpath_hint=_local_relpath_from_sftp(sftp) if sftp else None,
        raw=feat,
    )


def build_csw_url(
    *,
    base_url: str = CSW_URL,
    dataset_id: str,
    start_time: str,
    end_time: str,
    bbox: BBox | None = None,
    count: int = 3000,
    start_index: int = 1,
    output_format: str = "application/json",
    extra: dict[str, str] | None = None,
) -> str:
    if count < 1 or count > 3000:
        raise ValueError("count must be 1..3000")
    params: dict[str, str] = {
        "service": "CSW",
        "version": "3.0.0",
        "request": "GetRecords",
        "outputFormat": output_format,
        "count": str(count),
        "startIndex": str(start_index),
        "startTime": start_time,
        "endTime": end_time,
        "datasetId": dataset_id,
    }
    if bbox is not None:
        params["bbox"] = bbox.to_csw()
    if extra:
        params.update(extra)
    return f"{base_url.rstrip('/')}?{urllib.parse.urlencode(params)}"


def _http_get(url: str, timeout: float = 120.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "jaxa-gportal/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def iter_csw_pages(
    *,
    dataset_id: str,
    start_time: str,
    end_time: str,
    bbox: BBox | None = None,
    count: int = 3000,
    base_url: str = CSW_URL,
    max_pages: int | None = None,
    sleep_s: float = 0.3,
) -> Iterator[tuple[list[ProductRecord], int | None, int]]:
    """Yield (records, numberMatched, next_start_index_or_0)."""
    start_index = 1
    page = 0
    number_matched: int | None = None
    while True:
        page += 1
        if max_pages is not None and page > max_pages:
            break
        url = build_csw_url(
            base_url=base_url,
            dataset_id=dataset_id,
            start_time=start_time,
            end_time=end_time,
            bbox=bbox,
            count=count,
            start_index=start_index,
        )
        try:
            raw = _http_get(url)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"CSW HTTP {exc.code} for startIndex={start_index}") from exc
        text = raw.decode("utf-8", errors="replace")
        if "Time-out" in text or "Timeout" in text:
            raise RuntimeError("CSW search timed out; narrow time range or bbox")
        data = json.loads(text)
        features = data.get("features") or []
        records = [parse_geojson_feature(f) for f in features]
        # GeoJSON may not expose numberOfRecordsMatched; fall back to len
        meta = data.get("numberOfRecordsMatched") or data.get("numberMatched")
        if meta is not None:
            number_matched = int(meta)
        elif page == 1 and number_matched is None:
            number_matched = len(records) if len(records) < count else None
        next_index = data.get("nextRecord")
        if next_index is None:
            # Heuristic: if fewer than count, done
            next_start = 0 if len(records) < count else start_index + len(records)
        else:
            next_start = int(next_index)
        yield records, number_matched, next_start
        if next_start == 0 or not records:
            break
        start_index = next_start
        if sleep_s > 0:
            time.sleep(sleep_s)


def search(
    *,
    dataset: str,
    start_time: str,
    end_time: str,
    bbox: BBox | None = None,
    count: int = 3000,
    base_url: str = CSW_URL,
    max_pages: int | None = None,
    sleep_s: float = 0.3,
) -> SearchResult:
    dataset_id = resolve_dataset_id(dataset)
    all_records: list[ProductRecord] = []
    matched: int | None = None
    pages = 0
    for records, number_matched, _next in iter_csw_pages(
        dataset_id=dataset_id,
        start_time=start_time,
        end_time=end_time,
        bbox=bbox,
        count=count,
        base_url=base_url,
        max_pages=max_pages,
        sleep_s=sleep_s,
    ):
        pages += 1
        matched = number_matched if number_matched is not None else matched
        all_records.extend(records)
    return SearchResult(
        records=all_records,
        number_matched=matched if matched is not None else len(all_records),
        pages_fetched=pages,
        query={
            "dataset": dataset,
            "datasetId": dataset_id,
            "startTime": start_time,
            "endTime": end_time,
            "bbox": bbox.to_csw() if bbox else None,
            "count": count,
            "base_url": base_url,
        },
    )
