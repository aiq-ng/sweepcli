import os
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from sweepcli.analyzers import extract_peaks, plan_chunk_ranges, rank_targets_against_baseline
from sweepcli.app import app
from sweepcli.models import Case, PeakRecord, WidebandCampaign
from sweepcli.storage import load_case, save_case


class PriorityEngineTests(unittest.TestCase):
    def test_plan_chunk_ranges_is_deterministic(self):
        ranges = plan_chunk_ranges(100.0, 180.0, 32.0, 2.0)
        self.assertEqual(ranges[0], (100.0, 132.0))
        self.assertEqual(ranges[-1], (160.0, 180.0))
        for left, right in ranges:
            self.assertGreater(right, left)
        for (_, previous_end), (next_start, _) in zip(ranges, ranges[1:]):
            self.assertLessEqual(next_start, previous_end)

    def test_extract_peaks_detects_and_merges_neighboring_maxima(self):
        df = pd.DataFrame(
            {
                "frequency_mhz": [100.0, 100.1, 100.2, 100.3, 100.4, 100.5, 100.6],
                "power_db": [-90.0, -88.0, -50.0, -87.0, -49.0, -88.0, -90.0],
            }
        )
        peaks = extract_peaks(
            df,
            "chunk-1",
            prominence_db=10.0,
            window_bins=1,
            merge_tolerance_mhz=0.21,
        )
        self.assertEqual(len(peaks), 1)
        self.assertAlmostEqual(peaks[0].frequency_mhz, 100.4, places=3)

    def test_rank_targets_prefers_new_peaks_over_delta_only_peaks(self):
        baseline = WidebandCampaign(
            scan_type="baseline",
            radio="rtlsdr",
            freq_start=100.0,
            freq_end=102.0,
            duration_seconds=5,
            combined_data_path="baseline.csv",
            peak_summary_path="baseline_peaks.csv",
            peaks=[
                PeakRecord(
                    frequency_mhz=100.0,
                    power_db=-65.0,
                    noise_floor_db=-88.0,
                    prominence_db=23.0,
                    chunk_id="a",
                ),
                PeakRecord(
                    frequency_mhz=101.0,
                    power_db=-60.0,
                    noise_floor_db=-86.0,
                    prominence_db=26.0,
                    chunk_id="a",
                ),
            ],
        )
        current = WidebandCampaign(
            scan_type="quick",
            radio="rtlsdr",
            freq_start=100.0,
            freq_end=102.5,
            duration_seconds=5,
            combined_data_path="quick.csv",
            peak_summary_path="quick_peaks.csv",
            peaks=[
                PeakRecord(
                    frequency_mhz=100.02,
                    power_db=-48.0,
                    noise_floor_db=-87.0,
                    prominence_db=39.0,
                    chunk_id="b",
                ),
                PeakRecord(
                    frequency_mhz=102.2,
                    power_db=-52.0,
                    noise_floor_db=-88.0,
                    prominence_db=36.0,
                    chunk_id="b",
                ),
            ],
        )
        targets = rank_targets_against_baseline(baseline, current)
        self.assertEqual(len(targets), 2)
        self.assertFalse(targets[0].present_in_baseline)
        self.assertTrue(targets[1].present_in_baseline)
        self.assertGreater(targets[0].score, targets[1].score)


class PriorityCliTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.previous_home = os.environ.get("SWEEPCLI_HOME")
        os.environ["SWEEPCLI_HOME"] = self.tmpdir.name
        self.runner = CliRunner()

    def tearDown(self):
        if self.previous_home is None:
            os.environ.pop("SWEEPCLI_HOME", None)
        else:
            os.environ["SWEEPCLI_HOME"] = self.previous_home

    def test_baseline_run_with_preset_persists_wideband_campaign(self):
        case = Case(name="case-one", room_name="Lab")
        save_case(case)

        result = self.runner.invoke(
            app,
            ["baseline", "run", "case-one", "--radio", "bladerf", "--preset", "ism", "--duration", "1"],
        )

        self.assertEqual(result.exit_code, 0, result.output)
        loaded = load_case("case-one")
        self.assertEqual(len(loaded.wideband_baselines), 1)
        self.assertTrue(Path(loaded.wideband_baselines[0].peak_summary_path).exists())

    def test_targets_generate_and_list_round_trip(self):
        case = Case(name="case-two", room_name="Office")
        baseline = WidebandCampaign(
            scan_type="baseline",
            radio="rtlsdr",
            freq_start=100.0,
            freq_end=120.0,
            duration_seconds=5,
            combined_data_path="baseline.csv",
            peak_summary_path="baseline_peaks.csv",
            peaks=[
                PeakRecord(
                    frequency_mhz=105.0,
                    power_db=-62.0,
                    noise_floor_db=-88.0,
                    prominence_db=26.0,
                    chunk_id="base",
                ),
            ],
        )
        current = WidebandCampaign(
            scan_type="quick",
            radio="rtlsdr",
            freq_start=100.0,
            freq_end=120.0,
            duration_seconds=5,
            combined_data_path="quick.csv",
            peak_summary_path="quick_peaks.csv",
            peaks=[
                PeakRecord(
                    frequency_mhz=105.02,
                    power_db=-50.0,
                    noise_floor_db=-87.0,
                    prominence_db=37.0,
                    chunk_id="scan",
                ),
                PeakRecord(
                    frequency_mhz=110.0,
                    power_db=-48.0,
                    noise_floor_db=-88.0,
                    prominence_db=40.0,
                    chunk_id="scan",
                ),
            ],
        )
        case.add_wideband_campaign(baseline, baseline=True)
        case.add_wideband_campaign(current, baseline=False)
        save_case(case)

        generate = self.runner.invoke(app, ["targets", "generate", "case-two", "--top", "5"])
        self.assertEqual(generate.exit_code, 0, generate.output)
        self.assertIn("Generated 2 follow-up targets", generate.output)

        loaded = load_case("case-two")
        self.assertEqual(len(loaded.target_sets), 1)
        self.assertTrue(Path(loaded.target_sets[0].target_summary_path).exists())

        listing = self.runner.invoke(app, ["targets", "list", "case-two"])
        self.assertEqual(listing.exit_code, 0, listing.output)
        self.assertIn("Priority Follow-Up Targets", listing.output)

    def test_inspect_remains_targeted(self):
        case = Case(name="case-three", room_name="Room")
        save_case(case)

        result = self.runner.invoke(
            app,
            ["inspect", "run", "case-three", "433.92", "--radio", "bladerf", "--duration", "1"],
        )

        self.assertEqual(result.exit_code, 0, result.output)


if __name__ == "__main__":
    unittest.main()
