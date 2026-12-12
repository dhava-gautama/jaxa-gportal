"""Minimal edge-case tests: bbox, path parsing, resume/skip logic."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gportal.bbox import BBoxError, parse_bbox, resolve_bbox, validate_bbox  # noqa: E402
from gportal.csw import linkage_to_sftp_path  # noqa: E402
from gportal.sftp_download import (  # noqa: E402
    file_seems_complete,
    local_path_for,
    size_matches_catalog,
)
from gportal.csw import ProductRecord  # noqa: E402


class TestBBox(unittest.TestCase):
    def test_valid(self):
        b = validate_bbox(105, -7, 106.5, -5.5)
        self.assertEqual(b.to_csw(), "105.0,-7.0,106.5,-5.5")

    def test_lon_out_of_range(self):
        with self.assertRaises(BBoxError):
            validate_bbox(-181, 0, 10, 10)

    def test_lat_out_of_range(self):
        with self.assertRaises(BBoxError):
            validate_bbox(0, -91, 10, 10)

    def test_min_gt_max(self):
        with self.assertRaises(BBoxError):
            parse_bbox("10,0,5,5")

    def test_preset_sunda(self):
        b = resolve_bbox("sunda-strait", None)
        assert b is not None
        self.assertLess(b.min_lon, b.max_lon)
        self.assertTrue(-90 <= b.min_lat <= 90)


class TestPathParsing(unittest.TestCase):
    def test_geojson_style(self):
        remote = (
            "product.gportal.jaxa.jp:/products/Standard/GCOM-C/GCOM-C.SGLI/"
            "L2.LAND.RSRF/3/2026/10/01/file.h5"
        )
        p = linkage_to_sftp_path(remote)
        self.assertTrue(p.startswith("/product/Standard/"))
        self.assertTrue(p.endswith("file.h5"))
        self.assertIn("/2026/10/01/", p)

    def test_sample_script_style(self):
        p = linkage_to_sftp_path("standard/GCOM-W/foo/2024/01/bar.h5")
        self.assertEqual(p, "/product/Standard/GCOM-W/foo/2024/01/bar.h5")


class TestResumeSkip(unittest.TestCase):
    def test_skip_complete(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "a.h5"
            path.write_bytes(b"x" * 100)
            self.assertTrue(file_seems_complete(path, 100))
            # CSW MiB-rounding: 4 MiB catalog vs slightly smaller real file
            path.write_bytes(b"y" * 4_031_567)
            self.assertTrue(file_seems_complete(path, 4_194_304))
            self.assertTrue(size_matches_catalog(4_031_567, 4_194_304))
            self.assertFalse(size_matches_catalog(100, 4_194_304))

    def test_local_layout(self):
        rec = ProductRecord(
            identifier="ID",
            dataset_id="10002002",
            begin_position="2026-10-01T00:00:00Z",
            end_position=None,
            platform="GCOM-C",
            sensor="SGLI",
            processing_level="L2",
            size_bytes=10,
            data_format="HDF5",
            remote_file=None,
            sftp_path="/product/Standard/GCOM-C/X/3/2026/10/01/f.h5",
            local_relpath_hint=None,
        )
        with tempfile.TemporaryDirectory() as td:
            dest = local_path_for(rec, Path(td), dataset_label="10002002")
            self.assertEqual(dest, Path(td) / "10002002" / "2026" / "10" / "f.h5")


if __name__ == "__main__":
    unittest.main()
