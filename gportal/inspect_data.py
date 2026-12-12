"""Inspect HDF5/NetCDF products and export simple bbox subsets / merges."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Sequence

from .bbox import BBox
from .cite import attribution_block, credit_text

SCI_HINT = 'pip install "jaxa-gportal[sci]"'
_QA_NAME_RE = re.compile(
    r"(qa|quality|mask|flag|cloud|valid|confidence|status|bitmask|msk)",
    re.IGNORECASE,
)


class SciDependencyError(RuntimeError):
    """Raised when optional [sci] extras are required but missing."""

    def __init__(self, feature: str = "this command") -> None:
        super().__init__(
            f"{feature} requires optional science dependencies. Install with: {SCI_HINT}"
        )


def _try_import_h5py():
    try:
        import h5py  # type: ignore

        return h5py
    except ImportError:
        return None


def _try_import_netcdf4():
    try:
        import netCDF4  # type: ignore

        return netCDF4
    except ImportError:
        return None


def _try_import_xarray():
    try:
        import xarray as xr  # type: ignore

        return xr
    except ImportError:
        return None


def require_sci(feature: str = "this command"):
    """Return xarray or raise SciDependencyError with exact install hint."""
    xr = _try_import_xarray()
    if xr is None:
        raise SciDependencyError(feature)
    return xr


def inspect_file(path: str | Path) -> dict[str, Any]:
    """Summarize variables/dims/attrs for .h5 / .nc without loading full arrays."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    info: dict[str, Any] = {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "format": suffix.lstrip("."),
        "credit": credit_text("short"),
        "variables": [],
        "groups": [],
        "qa_candidates": [],
        "notes": [],
    }
    if suffix in (".h5", ".hdf5", ".hdf"):
        info = _inspect_h5(path, info)
    elif suffix in (".nc", ".nc4"):
        info = _inspect_nc(path, info)
    else:
        info["notes"].append("Unsupported extension; only .h5/.hdf5/.hdf/.nc/.nc4 handled")
        return info
    info["qa_candidates"] = _qa_candidates_from_vars(info.get("variables") or [])
    if info["qa_candidates"]:
        info["notes"].append(
            "QA-like variables listed in qa_candidates; use "
            "`gportal subset … --qa-var NAME [--qa-mask N|--qa-valid N]`"
        )
    return info


def _qa_candidates_from_vars(variables: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for v in variables:
        name = str(v.get("name") or "")
        attrs = v.get("attrs") or {}
        attr_blob = " ".join(f"{k} {attrs[k]}" for k in attrs)
        if _QA_NAME_RE.search(name) or _QA_NAME_RE.search(attr_blob):
            out.append(
                {
                    "name": name,
                    "shape": v.get("shape"),
                    "dtype": v.get("dtype"),
                    "hint": "possible QA / mask / flag / cloud variable",
                }
            )
    return out


def _attr_dict(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        keys = list(obj.attrs.keys())
    except Exception:
        return out
    for k in keys:
        try:
            v = obj.attrs[k]
            if hasattr(v, "tolist"):
                v = v.tolist()
            elif isinstance(v, bytes):
                v = v.decode("utf-8", errors="replace")
            out[str(k)] = v
        except Exception:
            out[str(k)] = "<unreadable>"
    return out


def _inspect_h5(path: Path, info: dict[str, Any]) -> dict[str, Any]:
    h5py = _try_import_h5py()
    if h5py is None:
        info["notes"].append(f"h5py not installed; {SCI_HINT}")
        return info

    def walk(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Dataset):
            scale = None
            fill = None
            attrs = _attr_dict(obj)
            for key in ("scale_factor", "SCALE_FACTOR", "Slope", "slope"):
                if key in attrs:
                    scale = attrs[key]
                    break
            for key in (
                "missing_value",
                "MISSING_VALUE",
                "_FillValue",
                "fill_value",
                "ErrorSlug",
            ):
                if key in attrs:
                    fill = attrs[key]
                    break
            info["variables"].append(
                {
                    "name": name,
                    "shape": list(obj.shape),
                    "dtype": str(obj.dtype),
                    "scale_factor": scale,
                    "missing": fill,
                    "attrs": {k: attrs[k] for k in list(attrs)[:20]},
                }
            )
        elif isinstance(obj, h5py.Group):
            info["groups"].append(name or "/")

    with h5py.File(path, "r") as f:
        info["groups"].append("/")
        f.visititems(walk)
    return info


def _inspect_nc(path: Path, info: dict[str, Any]) -> dict[str, Any]:
    netCDF4 = _try_import_netcdf4()
    if netCDF4 is None:
        xr = _try_import_xarray()
        if xr is None:
            info["notes"].append(f"netCDF4 or xarray required for .nc inspect; {SCI_HINT}")
            return info
        ds = xr.open_dataset(path)
        try:
            for name, da in ds.data_vars.items():
                info["variables"].append(
                    {
                        "name": name,
                        "dims": list(da.dims),
                        "shape": list(da.shape),
                        "dtype": str(da.dtype),
                        "attrs": {k: _jsonable(v) for k, v in list(da.attrs.items())[:20]},
                    }
                )
        finally:
            ds.close()
        return info

    with netCDF4.Dataset(path, "r") as ds:
        for name, var in ds.variables.items():
            attrs = {k: _jsonable(var.getncattr(k)) for k in var.ncattrs()}
            info["variables"].append(
                {
                    "name": name,
                    "dims": list(var.dimensions),
                    "shape": list(var.shape),
                    "dtype": str(var.dtype),
                    "scale_factor": attrs.get("scale_factor"),
                    "missing": attrs.get("_FillValue", attrs.get("missing_value")),
                    "attrs": {k: attrs[k] for k in list(attrs)[:20]},
                }
            )
    return info


def _jsonable(v: Any) -> Any:
    if hasattr(v, "tolist"):
        return v.tolist()
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v


def _find_lon_lat(ds: Any) -> tuple[str, str] | None:
    lon_names = [c for c in ds.coords if str(c).lower() in ("lon", "longitude", "x")]
    lat_names = [c for c in ds.coords if str(c).lower() in ("lat", "latitude", "y")]
    if lon_names and lat_names:
        return str(lon_names[0]), str(lat_names[0])
    # also allow data_vars used as coords
    lon_vars = [c for c in ds.variables if str(c).lower() in ("lon", "longitude")]
    lat_vars = [c for c in ds.variables if str(c).lower() in ("lat", "latitude")]
    if lon_vars and lat_vars:
        return str(lon_vars[0]), str(lat_vars[0])
    return None


def _attach_cf_georef(ds: Any) -> Any:
    """Preserve/attach CF-ish lat/lon + EPSG:4326 metadata on the dataset."""
    ds = ds.copy()
    ds.attrs.setdefault("Conventions", "CF-1.8")
    ds.attrs["geospatial_crs"] = "EPSG:4326"
    ds.attrs.setdefault("gportal_credit", credit_text("full"))

    pair = _find_lon_lat(ds)
    if pair:
        lon, lat = pair
        if lon in ds.coords or lon in ds:
            obj = ds[lon] if lon in ds else ds.coords[lon]
            obj.attrs.setdefault("standard_name", "longitude")
            obj.attrs.setdefault("units", "degrees_east")
            obj.attrs.setdefault("axis", "X")
        if lat in ds.coords or lat in ds:
            obj = ds[lat] if lat in ds else ds.coords[lat]
            obj.attrs.setdefault("standard_name", "latitude")
            obj.attrs.setdefault("units", "degrees_north")
            obj.attrs.setdefault("axis", "Y")

    # CF grid_mapping variable when lon/lat present
    if pair and "crs" not in ds:
        ds = ds.assign_coords(
            crs=(
                (),
                0,
                {
                    "grid_mapping_name": "latitude_longitude",
                    "epsg_code": "EPSG:4326",
                    "semi_major_axis": 6378137.0,
                    "inverse_flattening": 298.257223563,
                    "longitude_of_prime_meridian": 0.0,
                },
            )
        )
        for name in list(ds.data_vars):
            if name == "crs":
                continue
            ds[name].attrs.setdefault("grid_mapping", "crs")
    return ds


def _apply_qa_filter(
    ds: Any,
    *,
    qa_var: str | None,
    qa_mask: int | None,
    qa_valid: int | None,
) -> Any:
    if not qa_var:
        return ds
    if qa_var not in ds and qa_var not in ds.coords:
        raise ValueError(
            f"QA variable {qa_var!r} not found. Available: {list(ds.data_vars) + list(ds.coords)}"
        )
    qa = ds[qa_var] if qa_var in ds else ds.coords[qa_var]
    if qa_mask is not None:
        # Keep pixels where (qa & mask) == 0 (bits clear) — common "bad bit" style.
        # If both mask and valid given, require bits clear AND exact valid value.
        keep = (qa.astype("uint64") & int(qa_mask)) == 0
        if qa_valid is not None:
            keep = keep & (qa == qa_valid)
    elif qa_valid is not None:
        keep = qa == qa_valid
    else:
        raise ValueError("When using --qa-var, pass --qa-mask and/or --qa-valid")

    return ds.where(keep)


def subset_to_bbox(
    path: str | Path,
    bbox: BBox | None = None,
    *,
    variable: str | None = None,
    out_path: str | Path | None = None,
    fmt: str = "csv",
    qa_var: str | None = None,
    qa_mask: int | None = None,
    qa_valid: int | None = None,
) -> dict[str, Any]:
    """
    Clip a 2D lon/lat gridded variable to bbox and export CSV or NetCDF.

    Best-effort: requires xarray (+ netCDF4 for nc write). For complex HDF5
    structures without CF coords, returns a structured note instead of guessing.
    Optional QA bitmask / valid-flag filtering via ``qa_var`` / ``qa_mask`` / ``qa_valid``.
    """
    path = Path(path)
    try:
        xr = require_sci("subset")
    except SciDependencyError as exc:
        return {"ok": False, "error": str(exc), "hint": SCI_HINT}

    out: dict[str, Any] = {
        "source": str(path),
        "bbox": bbox.to_csw() if bbox else None,
        "credit": attribution_block(style="full"),
    }

    try:
        ds = xr.open_dataset(path)
    except Exception as exc:
        out["ok"] = False
        out["error"] = (
            f"Could not open as xarray Dataset ({exc}). "
            "Inspect with `gportal inspect` and subset manually if structure is non-CF."
        )
        return out

    try:
        if bbox is not None:
            pair = _find_lon_lat(ds)
            if not pair:
                out["ok"] = False
                out["error"] = "No lon/lat coordinates found; cannot auto-subset"
                out["coords"] = list(ds.coords)
                out["qa_candidates"] = _qa_candidates_from_vars(
                    [
                        {
                            "name": n,
                            "shape": list(da.shape),
                            "dtype": str(da.dtype),
                            "attrs": dict(da.attrs),
                        }
                        for n, da in ds.data_vars.items()
                    ]
                )
                return out
            lon, lat = pair
            # Handle descending latitude grids
            lat_coord = ds[lat] if lat in ds else ds.coords[lat]
            lat_vals = lat_coord.values
            if getattr(lat_vals, "size", 0) > 1 and float(lat_vals[0]) > float(lat_vals[-1]):
                lat_slice = slice(bbox.max_lat, bbox.min_lat)
            else:
                lat_slice = slice(bbox.min_lat, bbox.max_lat)
            subset = ds.sel({lon: slice(bbox.min_lon, bbox.max_lon), lat: lat_slice})
        else:
            subset = ds

        try:
            subset = _apply_qa_filter(
                subset, qa_var=qa_var, qa_mask=qa_mask, qa_valid=qa_valid
            )
        except ValueError as exc:
            out["ok"] = False
            out["error"] = str(exc)
            return out

        if variable:
            if variable not in subset:
                out["ok"] = False
                out["error"] = f"variable {variable!r} not in dataset"
                out["variables"] = list(subset.data_vars)
                return out
            # Keep optional QA var alongside the selected variable when present
            keep_vars = [variable]
            if qa_var and qa_var in subset.data_vars and qa_var != variable:
                keep_vars.append(qa_var)
            subset = subset[keep_vars]

        if out_path is None:
            tag = "subset"
            if bbox is not None:
                tag = f"subset_{bbox.min_lon}_{bbox.min_lat}_{bbox.max_lon}_{bbox.max_lat}"
            out_path = path.with_name(f"{path.stem}_{tag}")
        out_path = Path(out_path)
        if fmt == "nc":
            if out_path.suffix != ".nc":
                out_path = out_path.with_suffix(".nc")
            subset = _attach_cf_georef(subset)
            subset.to_netcdf(out_path)
            out["output"] = str(out_path)
            out["crs"] = "EPSG:4326"
        else:
            if out_path.suffix != ".csv":
                out_path = out_path.with_suffix(".csv")
            df = subset.to_dataframe().reset_index()
            df.to_csv(out_path, index=False)
            credit_path = out_path.with_suffix(".credit.txt")
            credit_path.write_text(attribution_block(style="full") + "\n", encoding="utf-8")
            out["output"] = str(out_path)
            out["credit_file"] = str(credit_path)
        out["ok"] = True
        if qa_var:
            out["qa"] = {"var": qa_var, "mask": qa_mask, "valid": qa_valid}
        return out
    finally:
        ds.close()


def _collect_input_files(
    inputs: Sequence[str | Path] | str | Path,
) -> list[Path]:
    """Expand a path, directory, or manifest (.txt/.json list) into file paths."""
    if isinstance(inputs, (str, Path)):
        items: list[str | Path] = [inputs]
    else:
        items = list(inputs)

    files: list[Path] = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            for ext in ("*.nc", "*.nc4", "*.h5", "*.hdf5", "*.hdf"):
                files.extend(sorted(p.glob(ext)))
            continue
        if not p.is_file():
            raise FileNotFoundError(p)
        if p.suffix.lower() in (".txt", ".lst"):
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    files.append(Path(line))
            continue
        if p.suffix.lower() == ".json":
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, list):
                files.extend(Path(x) for x in data)
            elif isinstance(data, dict) and "files" in data:
                files.extend(Path(x) for x in data["files"])
            else:
                raise ValueError(f"manifest {p} must be a JSON list or {{'files': [...]}}")
            continue
        files.append(p)

    # de-dupe preserve order
    seen: set[str] = set()
    out: list[Path] = []
    for f in files:
        key = str(f.resolve()) if f.exists() else str(f)
        if key not in seen:
            seen.add(key)
            out.append(f)
    if not out:
        raise FileNotFoundError("No input files found for merge/subset")
    return out


def merge_datasets(
    inputs: Sequence[str | Path] | str | Path,
    *,
    out_path: str | Path,
    concat_dim: str = "time",
    join: str = "outer",
    engine: str | None = None,
) -> dict[str, Any]:
    """
    Concatenate or merge multiple NetCDF/HDF5 files into one analysis-ready cube.

    Simple xarray concat/merge — not a GIS mosaic engine.
    """
    try:
        xr = require_sci("merge")
    except SciDependencyError as exc:
        return {"ok": False, "error": str(exc), "hint": SCI_HINT}

    paths = _collect_input_files(inputs)
    out_path = Path(out_path)
    if out_path.suffix != ".nc":
        out_path = out_path.with_suffix(".nc")

    datasets = []
    try:
        for p in paths:
            kwargs: dict[str, Any] = {}
            if engine:
                kwargs["engine"] = engine
            datasets.append(xr.open_dataset(p, **kwargs))

        # Prefer concat along concat_dim when present; else merge by coords
        has_dim = all(concat_dim in ds.dims or concat_dim in ds.coords for ds in datasets)
        if has_dim and len(datasets) > 1:
            combined = xr.concat(datasets, dim=concat_dim, join=join)  # type: ignore[arg-type]
            method = f"concat:{concat_dim}"
        elif len(datasets) == 1:
            combined = datasets[0]
            method = "single"
        else:
            combined = xr.merge(datasets, join=join)  # type: ignore[arg-type]
            method = f"merge:{join}"

        combined = _attach_cf_georef(combined)
        combined.attrs["gportal_merge_sources"] = ",".join(str(p) for p in paths)
        combined.to_netcdf(out_path)
        return {
            "ok": True,
            "output": str(out_path),
            "method": method,
            "n_inputs": len(paths),
            "inputs": [str(p) for p in paths],
            "crs": "EPSG:4326",
            "credit": attribution_block(style="full"),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "hint": SCI_HINT, "inputs": [str(p) for p in paths]}
    finally:
        for ds in datasets:
            try:
                ds.close()
            except Exception:
                pass


def dump_inspect_json(path: str | Path, out: str | Path | None = None) -> str:
    info = inspect_file(path)
    text = json.dumps(info, indent=2, default=str)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    return text
