"""Resumable SFTP downloader for G-Portal (OpenSSH sftp preferred)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from .csw import ProductRecord, human_bytes


DEFAULT_HOST = os.environ.get("GPORTAL_SFTP_HOST", "sftp.gportal.jaxa.jp")
DEFAULT_PORT = int(os.environ.get("GPORTAL_SFTP_PORT", "22"))


@dataclass
class DownloadItem:
    identifier: str
    sftp_path: str
    local_path: str
    size_bytes: int | None
    status: str  # planned | skipped | downloaded | failed | dry-run
    detail: str = ""


@dataclass
class DownloadReport:
    items: list[DownloadItem] = field(default_factory=list)
    dry_run: bool = True
    manifest_path: str | None = None

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for it in self.items:
            counts[it.status] = counts.get(it.status, 0) + 1
        planned_bytes = sum(i.size_bytes or 0 for i in self.items if i.status in ("planned", "dry-run", "downloaded"))
        return {
            "dry_run": self.dry_run,
            "counts": counts,
            "planned_or_downloaded_bytes": planned_bytes,
            "planned_or_downloaded_human": human_bytes(planned_bytes),
            "manifest_path": self.manifest_path,
        }


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_key_path() -> Path:
    """Resolve SFTP private key path (CLI --key overrides this).

    Order: GPORTAL_KEY_PATH → GPORTAL_PRIVATE_KEY (alias) →
    $HOME/.config/jaxa-gportal/privatekey.key if present → ./privatekey.key
    next to the package checkout.
    """
    for key in ("GPORTAL_KEY_PATH", "GPORTAL_PRIVATE_KEY"):
        env = os.environ.get(key)
        if env:
            return Path(env).expanduser()
    xdg = Path.home() / ".config" / "jaxa-gportal" / "privatekey.key"
    if xdg.is_file():
        return xdg
    return project_root() / "privatekey.key"


def default_output_dir() -> Path:
    """Default download directory: GPORTAL_OUT_DIR or relative ``downloads/``."""
    env = os.environ.get("GPORTAL_OUT_DIR")
    if env:
        return Path(env).expanduser()
    return Path("downloads")


def resolve_username(explicit: str | None = None) -> str:
    user = (
        explicit
        or os.environ.get("GPORTAL_USER")
        or os.environ.get("GPORTAL_USERNAME")
    )
    if not user:
        raise RuntimeError(
            "G-Portal username required. Set GPORTAL_USER or GPORTAL_USERNAME "
            "in the environment or .env (never hardcode; never commit)."
        )
    return user


def disk_free_bytes(path: Path) -> int:
    usage = shutil.disk_usage(path if path.exists() else path.parent)
    return int(usage.free)


def check_free_space(path: Path, needed: int, *, refuse_below: int | None = None) -> tuple[bool, str]:
    """
    Warn/refuse if free space is insufficient.
    refuse_below: absolute free-bytes floor (default ~10 GiB headroom after needed).
    """
    free = disk_free_bytes(path)
    headroom = 10 * 1024**3
    floor = refuse_below if refuse_below is not None else needed + headroom
    msg = f"free={human_bytes(free)} needed≈{human_bytes(needed)} path={path}"
    if free < needed:
        return False, f"INSUFFICIENT SPACE: {msg}"
    if free < floor:
        return False, f"LOW SPACE (refuse): {msg} (want ≥ {human_bytes(floor)} free)"
    if free < needed + 2 * headroom:
        return True, f"WARNING low headroom: {msg}"
    return True, f"OK: {msg}"


def local_path_for(record: ProductRecord, output_dir: Path, dataset_label: str | None = None) -> Path:
    """
    Layout: <output_dir>/<dataset>/<YYYY>/<MM>/...filename
    Prefer CSW path date segments when present.
    """
    label = dataset_label or record.dataset_id or "unknown"
    name = Path(record.sftp_path or record.identifier).name
    yyyy = mm = None
    if record.sftp_path:
        parts = Path(record.sftp_path).parts
        for i, p in enumerate(parts):
            if len(p) == 4 and p.isdigit() and i + 1 < len(parts) and len(parts[i + 1]) == 2:
                yyyy, mm = p, parts[i + 1]
                break
    if yyyy and mm:
        return output_dir / str(label) / yyyy / mm / name
    # fallback from begin_position
    if record.begin_position and len(record.begin_position) >= 7:
        yyyy = record.begin_position[0:4]
        mm = record.begin_position[5:7]
        return output_dir / str(label) / yyyy / mm / name
    return output_dir / str(label) / name


# CSW `size` is often MiB-rounded (e.g. 4 → 4194304); actual SFTP bytes differ.
_MIB = 1024 * 1024


def size_matches_catalog(got: int, expected: int | None) -> bool:
    """True if local size is exact or within one MiB of a catalog estimate."""
    if expected is None or expected <= 0:
        return got > 0
    if got == expected:
        return True
    if got <= 0:
        return False
    return abs(got - expected) < _MIB


def file_seems_complete(local: Path, expected_size: int | None) -> bool:
    if not local.is_file():
        return False
    if local.with_suffix(local.suffix + ".part").exists() or Path(str(local) + ".part").exists():
        return False
    return size_matches_catalog(local.stat().st_size, expected_size)


def _write_batch(commands: Sequence[str], path: Path) -> None:
    path.write_text("\n".join(commands) + "\n", encoding="utf-8")


def _openssh_sftp(
    *,
    username: str,
    key_path: Path,
    host: str,
    port: int,
    batch_file: Path,
    timeout: int = 600,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        "sftp",
        "-oPort=" + str(port),
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=accept-new",
        "-i",
        str(key_path),
        "-b",
        str(batch_file),
        f"{username}@{host}",
    ]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def download_records(
    records: Iterable[ProductRecord],
    *,
    output_dir: Path,
    username: str | None = None,
    key_path: Path | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    dry_run: bool = True,
    dataset_label: str | None = None,
    max_concurrent_hint: int = 1,
    max_retries: int = 4,
    backoff_base: float = 2.0,
    write_manifest: bool = True,
) -> DownloadReport:
    """
    Download (or dry-run) product files.

    dry_run=True by default — preview matched files + disk usage before transfer.
    Resumable: skip complete locals; write to .part then atomic rename.
    """
    _ = max_concurrent_hint  # reserved; OpenSSH batch is sequential by design (polite)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    key = Path(key_path) if key_path else default_key_path()
    report = DownloadReport(dry_run=dry_run)

    planned: list[tuple[ProductRecord, Path]] = []
    for rec in records:
        if not rec.sftp_path:
            report.items.append(
                DownloadItem(
                    identifier=rec.identifier,
                    sftp_path="",
                    local_path="",
                    size_bytes=rec.size_bytes,
                    status="failed",
                    detail="missing sftp_path",
                )
            )
            continue
        dest = local_path_for(rec, output_dir, dataset_label=dataset_label)
        if file_seems_complete(dest, rec.size_bytes):
            report.items.append(
                DownloadItem(
                    identifier=rec.identifier,
                    sftp_path=rec.sftp_path,
                    local_path=str(dest),
                    size_bytes=rec.size_bytes,
                    status="skipped",
                    detail="already present",
                )
            )
            continue
        planned.append((rec, dest))

    need = sum(r.size_bytes or 0 for r, _ in planned)
    ok, space_msg = check_free_space(output_dir, need)
    if dry_run:
        for rec, dest in planned:
            report.items.append(
                DownloadItem(
                    identifier=rec.identifier,
                    sftp_path=rec.sftp_path or "",
                    local_path=str(dest),
                    size_bytes=rec.size_bytes,
                    status="dry-run",
                    detail=space_msg,
                )
            )
        if write_manifest:
            report.manifest_path = str(_write_manifest(report, output_dir))
        return report

    if not ok:
        for rec, dest in planned:
            report.items.append(
                DownloadItem(
                    identifier=rec.identifier,
                    sftp_path=rec.sftp_path or "",
                    local_path=str(dest),
                    size_bytes=rec.size_bytes,
                    status="failed",
                    detail=space_msg,
                )
            )
        if write_manifest:
            report.manifest_path = str(_write_manifest(report, output_dir))
        return report

    if not key.is_file():
        raise FileNotFoundError(f"Private key not found: {key} (contents never logged)")
    # Ensure restrictive perms without reading contents
    mode = key.stat().st_mode & 0o777
    if mode & 0o077:
        os.chmod(key, 0o600)

    user = resolve_username(username)

    for rec, dest in planned:
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = Path(str(dest) + ".part")
        # Remove stale partial
        if part.exists():
            part.unlink()
        attempt = 0
        last_err = ""
        while attempt <= max_retries:
            attempt += 1
            with tempfile.TemporaryDirectory(prefix="gportal-sftp-") as td:
                batch = Path(td) / "batch.lst"
                # get remote local — OpenSSH sftp get
                _write_batch(
                    [
                        f"get {rec.sftp_path} {part}",
                    ],
                    batch,
                )
                try:
                    proc = _openssh_sftp(
                        username=user,
                        key_path=key,
                        host=host,
                        port=port,
                        batch_file=batch,
                    )
                except subprocess.TimeoutExpired:
                    last_err = "sftp timeout"
                    time.sleep(backoff_base**attempt)
                    continue
                except FileNotFoundError:
                    raise RuntimeError("OpenSSH `sftp` not found on PATH") from None

            if proc.returncode == 0 and part.is_file() and part.stat().st_size > 0:
                got = part.stat().st_size
                if not size_matches_catalog(got, rec.size_bytes):
                    # Far from catalog estimate — retry (truncated / wrong file)
                    last_err = (
                        f"size far from catalog got={got} catalog≈{rec.size_bytes}"
                    )
                    part.unlink(missing_ok=True)
                    time.sleep(backoff_base**attempt)
                    continue
                os.replace(part, dest)
                detail = f"attempts={attempt}"
                if rec.size_bytes and got != rec.size_bytes:
                    detail += f"; catalog≈{rec.size_bytes} actual={got}"
                report.items.append(
                    DownloadItem(
                        identifier=rec.identifier,
                        sftp_path=rec.sftp_path or "",
                        local_path=str(dest),
                        size_bytes=got,
                        status="downloaded",
                        detail=detail,
                    )
                )
                break

            # Auth / host-key errors: do not dump stderr if it might contain paths only — sanitize
            err = (proc.stderr or proc.stdout or "").strip()
            last_err = _sanitize_sftp_error(err) or f"exit={proc.returncode}"
            part.unlink(missing_ok=True)
            time.sleep(min(60.0, backoff_base**attempt))
        else:
            report.items.append(
                DownloadItem(
                    identifier=rec.identifier,
                    sftp_path=rec.sftp_path or "",
                    local_path=str(dest),
                    size_bytes=rec.size_bytes,
                    status="failed",
                    detail=last_err,
                )
            )

    if write_manifest:
        report.manifest_path = str(_write_manifest(report, output_dir))
    return report


def _sanitize_sftp_error(text: str) -> str:
    """Keep useful class of error; never echo key material (keys are not in stderr normally)."""
    lower = text.lower()
    if "permission denied" in lower or "authentication" in lower:
        return (
            "SFTP authentication failed (check username, key registration, "
            "~1h activation delay, or re-downloaded key invalidation)"
        )
    if "host key" in lower or "authenticity of host" in lower:
        return "SFTP host-key verification failed (ED25519 host key change?)"
    if "connection refused" in lower or "timed out" in lower or "network" in lower:
        return "SFTP network error: " + text[:200]
    # Truncate raw message
    return text[:300].replace("\n", " | ")


def _write_manifest(report: DownloadReport, output_dir: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = output_dir / f"manifest-{ts}.json"
    payload = {
        "created": ts,
        "summary": report.summary(),
        "items": [asdict(i) for i in report.items],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
