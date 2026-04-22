import os
import tempfile
import unittest

from typer.testing import CliRunner

from sweepcli.app import app
from sweepcli.models import (
    Case,
    DirectionFindingAssessment,
    DirectionFindingObservation,
    DirectionFindingSession,
    FloorPlanObject,
    FollowUpTarget,
    TargetSet,
)
from sweepcli.reports import render_html_report
from sweepcli.storage import load_case, save_case


class DirectionFindingModelTests(unittest.TestCase):
    def test_df_models_round_trip_with_case_storage(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            previous_home = os.environ.get("SWEEPCLI_HOME")
            os.environ["SWEEPCLI_HOME"] = tmpdir
            try:
                case = Case(name="df-model", room_name="Lab")
                session = DirectionFindingSession(
                    frequency_mhz=433.92,
                    radio="hackrf",
                    span_mhz=0.5,
                    duration_seconds=5,
                )
                session.add_observation(
                    DirectionFindingObservation(
                        location_label="Doorway",
                        orientation_note="Facing north wall",
                        signal_indication="null",
                        confidence=4,
                    )
                )
                session.conclude(
                    DirectionFindingAssessment(
                        probable_source="North wall clock",
                        confidence=4,
                        summary="Repeatable null from doorway and desk corner.",
                    )
                )
                case.add_df_session(session)
                save_case(case)

                loaded = load_case("df-model")
                self.assertEqual(len(loaded.df_sessions), 1)
                self.assertEqual(loaded.df_sessions[0].assessment.probable_source, "North wall clock")
                self.assertEqual(len(loaded.df_sessions[0].observations), 1)
            finally:
                if previous_home is None:
                    os.environ.pop("SWEEPCLI_HOME", None)
                else:
                    os.environ["SWEEPCLI_HOME"] = previous_home


class DirectionFindingCliTests(unittest.TestCase):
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

    def test_df_start_from_frequency_log_conclude_and_show(self):
        case = Case(name="df-cli", room_name="Office")
        case.add_object(FloorPlanObject(name="Wall clock", x=0.7, y=0.2))
        save_case(case)
        obj_id = case.objects[0].id

        start = self.runner.invoke(
            app,
            ["df", "start", "df-cli", "433.92", "--radio", "hackrf", "--span", "0.5", "--duration", "5"],
        )
        self.assertEqual(start.exit_code, 0, start.output)
        loaded = load_case("df-cli")
        self.assertEqual(len(loaded.df_sessions), 1)
        session_id = loaded.df_sessions[0].id

        log_one = self.runner.invoke(
            app,
            [
                "df",
                "log",
                "df-cli",
                session_id,
                "--location",
                "Doorway",
                "--orientation",
                "Facing north wall",
                "--signal",
                "null",
                "--confidence",
                "4",
                "--object-id",
                obj_id,
            ],
        )
        self.assertEqual(log_one.exit_code, 0, log_one.output)

        conclude = self.runner.invoke(
            app,
            [
                "df",
                "conclude",
                "df-cli",
                session_id,
                "Likely wall clock on north wall",
                "--confidence",
                "4",
                "--summary",
                "Two strong nulls near doorway and desk corner.",
                "--object-id",
                obj_id,
            ],
        )
        self.assertEqual(conclude.exit_code, 0, conclude.output)

        show = self.runner.invoke(app, ["df", "show", "df-cli", session_id])
        self.assertEqual(show.exit_code, 0, show.output)
        self.assertIn("Likely wall clock on north wall", show.output)
        self.assertIn("Observations", show.output)

    def test_df_start_from_target_id(self):
        target = FollowUpTarget(
            frequency_mhz=433.92,
            score=88.0,
            reason="New peak absent from baseline.",
            observed_power_db=-45.0,
            present_in_baseline=False,
            source_peak_id="peak-1",
        )
        target_set = TargetSet(
            baseline_campaign_id="base-1",
            source_campaign_id="scan-1",
            target_summary_path="targets.csv",
            min_score=0.0,
            max_targets=20,
            targets=[target],
        )
        case = Case(name="df-target", room_name="Office")
        case.add_target_set(target_set)
        save_case(case)

        start = self.runner.invoke(
            app,
            ["df", "start", "df-target", "--target-id", target.id, "--radio", "hackrf"],
        )
        self.assertEqual(start.exit_code, 0, start.output)
        loaded = load_case("df-target")
        self.assertEqual(loaded.df_sessions[0].target_id, target.id)
        self.assertEqual(loaded.df_sessions[0].target_score, 88.0)

    def test_df_validation_and_bladerf_gate(self):
        case = Case(name="df-validate", room_name="Office")
        save_case(case)

        missing = self.runner.invoke(app, ["df", "log", "df-validate", "missing-session", "--location", "Desk", "--orientation", "North", "--signal", "null"])
        self.assertNotEqual(missing.exit_code, 0)

        bladerf = self.runner.invoke(app, ["df", "start", "df-validate", "433.92", "--radio", "bladerf"])
        self.assertNotEqual(bladerf.exit_code, 0)
        self.assertIn("bladeRF direction finding is not yet supported", bladerf.output)

    def test_df_list_and_report_include_sessions(self):
        case = Case(name="df-report", room_name="Office")
        session = DirectionFindingSession(
            frequency_mhz=915.0,
            radio="rtlsdr",
            span_mhz=0.5,
            duration_seconds=5,
        )
        session.add_observation(
            DirectionFindingObservation(
                location_label="Desk corner",
                orientation_note="Facing outlet strip",
                signal_indication="stronger",
                confidence=4,
            )
        )
        session.conclude(
            DirectionFindingAssessment(
                probable_source="Desk corner cable run",
                confidence=4,
                summary="Signal strongest at desk corner and weaker by doorway.",
            )
        )
        case.add_df_session(session)
        save_case(case)

        listing = self.runner.invoke(app, ["df", "list", "df-report"])
        self.assertEqual(listing.exit_code, 0, listing.output)
        self.assertIn("Direction-Finding Sessions", listing.output)

        html = render_html_report(load_case("df-report"))
        self.assertIn("Direction Finding", html)
        self.assertIn("Desk corner cable run", html)


if __name__ == "__main__":
    unittest.main()
