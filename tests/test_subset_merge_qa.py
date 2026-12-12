"""Lean tests: path/env resolution, QA bitmask filter, multi-file merge."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gportal.bbox import BBox  # noqa: E402
from gportal.sftp_download import default_key_path, default_output_dir  # noqa: E402


def _has_sci() -> bool:
    try:
        import h5py  # noqa: F401
        import netCDF4  # noqa: F401
        import xarray  # noqa: F401

        return True
    except ImportError:
        return False


class TestEnvPathResolution(unittest.TestCase):
    def test_output_dir_env(self):
        with mock.patch.dict(os.environ, {"GPORTAL_OUT_DIR": "/tmp/gportal-out-test"}, clear=False):
            self.assertEqual(default_output_dir(), Path("/tmp/gportal-out-test"))

    def test_output_dir_default_relative(self):
        env = {k: v for k, v in os.environ.items() if k != "GPORTAL_OUT_DIR"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(default_output_dir(), Path("downloads"))

    def test_key_path_env_preferred(self):
        with mock.patch.dict(
            os.environ,
            {"GPORTAL_KEY_PATH": "~/.config/jaxa-gportal/dummy.key"},
            clear=False,
        ):
            # expanduser applied by default_key_path
            got = default_key_path()
            self.assertTrue(str(got).endswith("dummy.key"))
            self.assertFalse(str(got).startswith("~"))


@unittest.skipUnless(_has_sci(), "jaxa-gportal[sci] not installed")
class TestQAAndMerge(unittest.TestCase):
    def _write_grid(self, path: Path, *, time_val: float, qa_center: int = 0) -> None:
        import numpy as np
        import xarray as xr

        lon = np.array([105.0, 105.5, 106.0])
        lat = np.array([-6.5, -6.0, -5.5])
        data = np.arange(9, dtype="float32").reshape(3, 3)
        qa = np.zeros((3, 3), dtype="uint8")
        qa[1, 1] = qa_center  # center pixel QA
        ds = xr.Dataset(
            {
                "sst": (("lat", "lon"), data),
                "QA": (("lat", "lon"), qa),
            },
            coords={
                "lon": ("lon", lon),
                "lat": ("lat", lat),
                "time": time_val,
            },
        )
        ds["sst"].attrs["units"] = "K"
        ds.to_netcdf(path)

    def test_inspect_lists_qa_candidates(self):
        from gportal.inspect_data import inspect_file

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "one.nc"
            self._write_grid(path, time_val=1.0, qa_center=2)
            info = inspect_file(path)
            names = [c["name"] for c in info.get("qa_candidates") or []]
            self.assertIn("QA", names)

    def test_qa_bitmask_filters_center(self):
        from gportal.inspect_data import subset_to_bbox

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "one.nc"
            out = Path(td) / "out.nc"
            self._write_grid(path, time_val=1.0, qa_center=0b0010)  # bit1 set
            bbox = BBox(104.9, -6.6, 106.1, -5.4)
            result = subset_to_bbox(
                path,
                bbox,
                variable="sst",
                out_path=out,
                fmt="nc",
                qa_var="QA",
                qa_mask=0b0010,
            )
            self.assertTrue(result.get("ok"), result)
            import xarray as xr
            import numpy as np

            ds = xr.open_dataset(out)
            try:
                self.assertEqual(ds.attrs.get("geospatial_crs"), "EPSG:4326")
                # center should be masked (NaN); corners remain
                center = float(ds["sst"].sel(lat=-6.0, lon=105.5).values)
                self.assertTrue(np.isnan(center), center)
                corner = float(ds["sst"].sel(lat=-6.5, lon=105.0).values)
                self.assertFalse(np.isnan(corner))
            finally:
                ds.close()

    def test_merge_concat_time(self):
        from gportal.inspect_data import merge_datasets

        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a.nc"
            b = Path(td) / "b.nc"
            out = Path(td) / "cube.nc"
            self._write_grid(a, time_val=10.0)
            self._write_grid(b, time_val=20.0)
            result = merge_datasets([a, b], out_path=out, concat_dim="time")
            self.assertTrue(result.get("ok"), result)
            import xarray as xr

            ds = xr.open_dataset(out)
            try:
                self.assertIn("time", ds.dims)
                self.assertEqual(int(ds.sizes["time"]), 2)
                self.assertEqual(ds.attrs.get("geospatial_crs"), "EPSG:4326")
            finally:
                ds.close()

    def test_sci_hint_message(self):
        from gportal.inspect_data import SCI_HINT, SciDependencyError

        err = SciDependencyError("subset")
        self.assertIn(SCI_HINT, str(err))
        self.assertEqual(SCI_HINT, 'pip install "jaxa-gportal[sci]"')


if __name__ == "__main__":
    unittest.main()
