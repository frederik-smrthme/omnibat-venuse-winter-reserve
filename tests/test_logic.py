"""Run with python -m unittest discover -s tests."""
import importlib.util
import pathlib
import sys
import types
import unittest
from datetime import date, datetime

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "venus_winter_reserve"
package = types.ModuleType("venus_winter_reserve")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
for name in ("const", "logic"):
    spec = importlib.util.spec_from_file_location(f"venus_winter_reserve.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

from venus_winter_reserve.logic import (  # noqa: E402
    applied_limit,
    evening_update,
    forecast_bonus,
    is_sunny,
    should_evaluate,
    sun_flags,
    target_limit,
)

TODAY = date(2026, 12, 14)


class SunTests(unittest.TestCase):
    def test_cloud_cover_wins_over_condition(self):
        self.assertTrue(is_sunny({"cloud_coverage": 40, "condition": "cloudy"}, 60))
        self.assertFalse(is_sunny({"cloud_coverage": 80, "condition": "sunny"}, 60))

    def test_condition_fallback(self):
        self.assertTrue(is_sunny({"condition": "partlycloudy"}, 60))
        self.assertFalse(is_sunny({"condition": "rainy"}, 60))
        self.assertFalse(is_sunny({"cloud_coverage": None, "condition": "fog"}, 60))

    def test_flags_and_missing_days(self):
        days = [
            (TODAY, {"condition": "sunny"}),
            (date(2026, 12, 15), {"condition": "cloudy"}),
            (date(2026, 12, 16), {"condition": "sunny"}),
        ]
        self.assertEqual(sun_flags(days, TODAY, 60), (False, True))
        self.assertEqual(sun_flags([], TODAY, 60), (False, False))


class EveningTests(unittest.TestCase):
    def test_up_without_full_charge_capped(self):
        self.assertEqual(evening_update(12, False, False, 5, 10, 60), 17)
        self.assertEqual(evening_update(58, False, False, 5, 10, 60), 60)

    def test_lowered_max_pulls_limit_down(self):
        self.assertEqual(evening_update(60, False, False, 5, 10, 40), 40)

    def test_down_after_full_charge(self):
        self.assertEqual(evening_update(40, True, False, 5, 10, 60), 30)
        self.assertEqual(evening_update(15, True, False, 5, 10, 60), 12)

    def test_reset_after_full_charge(self):
        self.assertEqual(evening_update(55, True, True, 5, 10, 60), 12)
        self.assertEqual(evening_update(55, False, True, 5, 10, 60), 60)


class TargetTests(unittest.TestCase):
    def test_bonus(self):
        self.assertEqual(forecast_bonus(5, True, True), 10)
        self.assertEqual(forecast_bonus(5, False, True), 5)
        self.assertEqual(forecast_bonus(5, False, False), 0)

    def test_target_floor(self):
        self.assertEqual(target_limit(40, 10), 30)
        self.assertEqual(target_limit(15, 10), 12)

    def test_never_above_soc(self):
        self.assertEqual(applied_limit(50, 33.7), 33)
        self.assertEqual(applied_limit(50, 80), 50)

    def test_never_below_hardware_floor(self):
        self.assertEqual(applied_limit(30, 8), 12)
        self.assertEqual(applied_limit(12, 50, entity_min=15), 15)

    def test_entity_max(self):
        self.assertEqual(applied_limit(60, 90, entity_max=50), 50)


class EvaluateTests(unittest.TestCase):
    def test_once_after_sunset(self):
        sunset = datetime(2026, 12, 14, 16, 30)
        self.assertFalse(should_evaluate(datetime(2026, 12, 14, 16, 0), sunset, None))
        self.assertTrue(should_evaluate(datetime(2026, 12, 14, 16, 35), sunset, None))
        self.assertFalse(should_evaluate(datetime(2026, 12, 14, 20, 0), sunset, TODAY))
        self.assertTrue(should_evaluate(datetime(2026, 12, 14, 20, 0), sunset, date(2026, 12, 12)))

    def test_no_sunset_fallback(self):
        self.assertFalse(should_evaluate(datetime(2026, 12, 14, 17, 0), None, None))
        self.assertTrue(should_evaluate(datetime(2026, 12, 14, 18, 0), None, None))


if __name__ == "__main__":
    unittest.main()
