import os
import tempfile
import unittest
from datetime import date

from tinydb import TinyDB

from devices import Device
from maintenance import MaintenancePlan
from maintenance_service import MaintenanceService
from serializer import serializer


class TestMaintenanceSystem(unittest.TestCase):
    """Testsuite für Wartungspläne, next_maintenance, end_of_life und Quartalskosten."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = os.path.join(self.temp_dir.name, "test_database.json")
        self.test_db = TinyDB(self.test_db_path, storage=serializer)

        self._orig_connectors = {
            Device: Device.db_connector,
            MaintenancePlan: MaintenancePlan.db_connector,
        }

        Device.db_connector = self.test_db.table("devices")
        MaintenancePlan.db_connector = self.test_db.table("maintenance_plans")

        # Beispielgeräte aus der Vorlesung anlegen
        Device("Laser-Cutter", "one@mci.edu").store_data()
        Device("3D-Drucker", "two@mci.edu").store_data()

    def tearDown(self) -> None:
        for cls, connector in self._orig_connectors.items():
            cls.db_connector = connector
        self.test_db.close()
        self.temp_dir.cleanup()

    def test_next_maintenance_on_and_after_first_date(self) -> None:
        """Prüft die O(1)-Berechnung für Stichtag vor, am und nach der ersten Wartung."""
        first = date(2026, 1, 15)
        # Vor der ersten Wartung -> erste Wartung selbst
        self.assertEqual(
            MaintenanceService.next_maintenance(first, 90, date(2026, 1, 1)),
            date(2026, 1, 15),
        )
        # Direkt am ersten Termin -> genau dieser Termin
        self.assertEqual(
            MaintenanceService.next_maintenance(first, 90, date(2026, 1, 15)),
            date(2026, 1, 15),
        )
        # Beispiel aus Folie 21: 15.01.2026 + k*90 Tage ab 07.12.2026 -> 10.01.2027
        self.assertEqual(
            MaintenanceService.next_maintenance(first, 90, date(2026, 12, 7)),
            date(2027, 1, 10),
        )

    def test_next_maintenance_respects_end_of_life(self) -> None:
        """Nach dem end_of_life-Datum darf keine Wartung mehr geplant werden."""
        result = MaintenanceService.next_maintenance(
            first=date(2026, 1, 15),
            interval_days=90,
            ref=date(2026, 12, 7),
            end_of_life=date(2026, 12, 31),
        )
        self.assertIsNone(result)

    def test_invalid_interval_or_cost_raises_value_error(self) -> None:
        """Intervall <= 0 und negative Kosten müssen einen ValueError auslösen."""
        with self.assertRaises(ValueError):
            MaintenanceService.next_maintenance(date(2026, 1, 1), 0, date(2026, 2, 1))
        with self.assertRaises(ValueError):
            MaintenanceService.create_or_update_plan(
                "Laser-Cutter", date(2026, 1, 15), 0, 120.0
            )
        with self.assertRaises(ValueError):
            MaintenanceService.create_or_update_plan(
                "Laser-Cutter", date(2026, 1, 15), 90, -10.0
            )

    def test_unknown_device_raises_value_error(self) -> None:
        """Wartungsplan für ein nicht existierendes Gerät muss abgelehnt werden."""
        with self.assertRaises(ValueError):
            MaintenanceService.create_or_update_plan(
                "Unbekannt", date(2026, 1, 15), 90, 100.0
            )

    def test_admin_can_override_next_maintenance_date(self) -> None:
        """Ändert der Administrator den Termin, zählt das Intervall ab dem neuen Termin."""
        MaintenanceService.create_or_update_plan(
            "Laser-Cutter", date(2026, 1, 15), 90, 120.0
        )
        MaintenanceService.update_next_maintenance("Laser-Cutter", date(2027, 2, 1))

        next_date = MaintenanceService.get_next_maintenance_for_device(
            "Laser-Cutter", ref=date(2027, 2, 10)
        )
        # 2027-02-01 + 90 Tage = 2027-05-02
        self.assertEqual(next_date, date(2027, 5, 2))

    def test_cost_per_quarter_matches_lecture_example_and_eol(self) -> None:
        """Prüft die Quartalskosten-Berechnung inkl. Berücksichtigung von end_of_life."""
        MaintenanceService.create_or_update_plan(
            "Laser-Cutter", date(2026, 1, 15), 90, 120.0
        )
        MaintenanceService.create_or_update_plan(
            "3D-Drucker", date(2026, 11, 1), 30, 40.0
        )

        costs = MaintenanceService.cost_per_quarter(
            date(2027, 1, 1), date(2027, 12, 31)
        )
        self.assertEqual(
            costs,
            {(2027, 1): 240.0, (2027, 2): 240.0, (2027, 3): 240.0, (2027, 4): 240.0},
        )

        # 3D-Drucker ab 01.04.2027 ausmustern -> ab Q2 entfallen dessen Kosten
        printer = Device.find_by_attribute("device_name", "3D-Drucker")
        printer.end_of_life = date(2027, 3, 31)
        printer.store_data()

        costs_with_eol = MaintenanceService.cost_per_quarter(
            date(2027, 1, 1), date(2027, 12, 31)
        )
        self.assertEqual(
            costs_with_eol,
            {(2027, 1): 240.0, (2027, 2): 120.0, (2027, 3): 120.0, (2027, 4): 120.0},
        )


if __name__ == "__main__":
    unittest.main()
