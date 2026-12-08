import os
import tempfile
import unittest
from datetime import datetime

from tinydb import TinyDB

from database import DatabaseConnector
from devices import Device
from reservation_service import ReservationService
from reservations import Reservation, WaitingQueue
from serializer import serializer
from users import User


class TestReservationSystem(unittest.TestCase):
    """Testsuite für Konfliktprüfung, Reservierungen, Warteschlange und Singleton.

    Alle Tests laufen gegen eine temporäre TinyDB-Datei, damit die produktive
    database.json nicht mit Testdaten verändert wird.
    """

    def setUp(self) -> None:
        # Temporäres Verzeichnis + eigene Testdatenbank für jeden Testfall anlegen
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = os.path.join(self.temp_dir.name, "test_database.json")
        self.test_db = TinyDB(self.test_db_path, storage=serializer)

        # Originale Tabellen-Verbindungen sichern, um sie nach dem Test wiederherzustellen
        self._orig_connectors = {
            Device: Device.db_connector,
            User: User.db_connector,
            Reservation: Reservation.db_connector,
            WaitingQueue: WaitingQueue.db_connector,
        }

        # Klassen auf die temporären Test-Tabellen umleiten
        Device.db_connector = self.test_db.table("devices")
        User.db_connector = self.test_db.table("users")
        Reservation.db_connector = self.test_db.table("reservations")
        WaitingQueue.db_connector = self.test_db.table("waiting_queues")

        # Basisdaten (Geräte und Nutzer) für die Tests anlegen
        User("one@mci.edu", "User One").store_data()
        User("two@mci.edu", "User Two").store_data()
        User("three@mci.edu", "User Three").store_data()
        Device("Device1", "one@mci.edu").store_data()
        Device("Device2", "two@mci.edu").store_data()

    def tearDown(self) -> None:
        # Originale Tabellen-Verbindungen wiederherstellen und Testdatei aufräumen
        for cls, connector in self._orig_connectors.items():
            cls.db_connector = connector
        self.test_db.close()
        self.temp_dir.cleanup()

    @staticmethod
    def _t(hour: int) -> datetime:
        """Hilfsfunktion für kompakte Test-Zeitpunkte am selben Tag."""
        return datetime(2027, 1, 11, hour, 0)

    def test_database_connector_is_singleton(self) -> None:
        """Stellt sicher, dass DatabaseConnector immer dieselbe Instanz liefert."""
        self.assertIs(DatabaseConnector(), DatabaseConnector())

    def test_check_conflict_five_cases(self) -> None:
        """Prüft alle fünf Zeitstrahl-Fälle gegen eine bestehende Reservierung (10:00–12:00)."""
        ReservationService.create_reservation(
            "one@mci.edu", "Device1", self._t(10), self._t(12)
        )

        # 1. davor (08:00–09:00): keine Überschneidung
        self.assertFalse(
            ReservationService.check_conflict("Device1", self._t(8), self._t(9))
        )
        # 2. ragt hinein (09:00–11:00): Überschneidung
        self.assertTrue(
            ReservationService.check_conflict("Device1", self._t(9), self._t(11))
        )
        # 3. liegt innen (10:00–11:00): Überschneidung
        self.assertTrue(
            ReservationService.check_conflict("Device1", self._t(10), self._t(11))
        )
        # 4. umschließt (09:00–13:00): Überschneidung (kritischer Fall!)
        self.assertTrue(
            ReservationService.check_conflict("Device1", self._t(9), self._t(13))
        )
        # 5. direkt danach (12:00–14:00): nahtloser Übergang erlaubt
        self.assertFalse(
            ReservationService.check_conflict("Device1", self._t(12), self._t(14))
        )

    def test_conflict_only_applies_to_same_device(self) -> None:
        """Parallele Reservierungen auf verschiedenen Geräten dürfen sich nicht blockieren."""
        ReservationService.create_reservation(
            "one@mci.edu", "Device1", self._t(10), self._t(12)
        )
        self.assertFalse(
            ReservationService.check_conflict("Device2", self._t(10), self._t(12))
        )

    def test_create_and_delete_reservation(self) -> None:
        """Reservierung wird gespeichert und kann über ihre ID wieder entfernt werden."""
        created = ReservationService.create_reservation(
            "one@mci.edu", "Device1", self._t(14), self._t(16)
        )
        all_res = Reservation.find_all()
        self.assertEqual(len(all_res), 1)
        self.assertEqual(all_res[0].id, created.id)

        self.assertTrue(ReservationService.delete_reservation(created.id))
        self.assertEqual(Reservation.find_all(), [])
        self.assertFalse(ReservationService.delete_reservation("unbekannte-id"))

    def test_invalid_timerange_raises_value_error(self) -> None:
        """Endzeit vor oder gleich Startzeit muss einen ValueError auslösen."""
        with self.assertRaises(ValueError):
            ReservationService.create_reservation(
                "one@mci.edu", "Device1", self._t(12), self._t(10)
            )
        with self.assertRaises(ValueError):
            ReservationService.create_reservation(
                "one@mci.edu", "Device1", self._t(12), self._t(12)
            )

    def test_unknown_user_or_device_raises_value_error(self) -> None:
        """Reservierung für unbekannte Nutzer oder Geräte muss abgelehnt werden."""
        with self.assertRaises(ValueError):
            ReservationService.create_reservation(
                "unknown@mci.edu", "Device1", self._t(10), self._t(12)
            )
        with self.assertRaises(ValueError):
            ReservationService.create_reservation(
                "one@mci.edu", "UnknownDevice", self._t(10), self._t(12)
            )

    def test_overlapping_reservation_raises_value_error(self) -> None:
        """Eine sich überschneidende Reservierung darf nicht gespeichert werden."""
        ReservationService.create_reservation(
            "one@mci.edu", "Device1", self._t(10), self._t(12)
        )
        with self.assertRaises(ValueError):
            ReservationService.create_reservation(
                "two@mci.edu", "Device1", self._t(9), self._t(13)
            )

    def test_waiting_queue_fifo(self) -> None:
        """Warteschlange je Gerät arbeitet streng nach first-come-first-serve (FIFO)."""
        ReservationService.add_to_queue("Device1", "one@mci.edu")
        ReservationService.add_to_queue("Device1", "two@mci.edu")
        ReservationService.add_to_queue("Device1", "three@mci.edu")

        # Doppeltes Eintragen desselben Nutzers verändert die Reihenfolge nicht
        ReservationService.add_to_queue("Device1", "two@mci.edu")

        self.assertEqual(
            ReservationService.get_queue("Device1"),
            ["one@mci.edu", "two@mci.edu", "three@mci.edu"],
        )
        self.assertEqual(ReservationService.next_in_queue("Device1"), "one@mci.edu")
        self.assertEqual(ReservationService.next_in_queue("Device1"), "two@mci.edu")
        self.assertEqual(ReservationService.next_in_queue("Device1"), "three@mci.edu")
        self.assertIsNone(ReservationService.next_in_queue("Device1"))


if __name__ == "__main__":
    unittest.main()
