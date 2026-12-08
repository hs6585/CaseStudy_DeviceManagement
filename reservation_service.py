from datetime import datetime
from typing import Optional

from devices import Device
from reservations import Reservation, WaitingQueue
from users import User


class ReservationService:
    """Service-Klasse für die klassenübergreifende Reservierungslogik.

    Bündelt alle Prüfungen zwischen User, Device, Reservation und WaitingQueue,
    damit die UI später keine Fachregeln enthalten muss.
    """

    @classmethod
    def check_conflict(
        cls,
        device_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> bool:
        """Prüft, ob sich der Zeitraum mit bestehenden Reservierungen des Geräts überschneidet.

        Zwei Zeiträume überschneiden sich genau dann, wenn jeder beginnt, bevor
        der andere endet (start_neu < ende_alt and start_alt < ende_neu).
        Dadurch wird auch der Fall erkannt, dass eine neue Reservierung eine bestehende
        komplett umschließt, während nahtlose Übergänge (z.B. 12:00 Ende, 12:00 Start)
        erlaubt bleiben.
        """
        existing_reservations = Reservation.find_all_by_attribute("device_id", device_id)
        for reservation in existing_reservations:
            if start_date < reservation.end_date and reservation.start_date < end_date:
                return True
        return False

    @classmethod
    def _validate_user_and_device(cls, user_id: str, device_id: str) -> None:
        """Stellt sicher, dass sowohl Nutzer als auch Gerät in der Datenbank existieren."""
        if User.find_by_attribute("id", user_id) is None:
            raise ValueError(f"Nutzer '{user_id}' existiert nicht in der Datenbank.")
        if Device.find_by_attribute("device_name", device_id) is None:
            raise ValueError(f"Gerät '{device_id}' existiert nicht in der Datenbank.")

    @classmethod
    def create_reservation(
        cls,
        user_id: str,
        device_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> Reservation:
        """Legt eine neue Reservierung an, sofern Nutzer, Gerät und Zeitraum gültig sind."""
        if end_date <= start_date:
            raise ValueError("Das Enddatum muss nach dem Startdatum liegen.")

        cls._validate_user_and_device(user_id, device_id)

        if cls.check_conflict(device_id, start_date, end_date):
            raise ValueError(
                f"Gerät '{device_id}' ist im gewählten Zeitraum bereits reserviert."
            )

        reservation = Reservation(
            user_id=user_id,
            device_id=device_id,
            start_date=start_date,
            end_date=end_date,
        )
        reservation.store_data()
        return reservation

    @classmethod
    def delete_reservation(cls, reservation_id: str) -> bool:
        """Entfernt eine Reservierung anhand ihrer ID. Gibt True bei Erfolg zurück."""
        reservation = Reservation.find_by_attribute("id", reservation_id)
        if reservation is None:
            return False
        return reservation.delete()

    @classmethod
    def add_to_queue(cls, device_id: str, user_id: str) -> WaitingQueue:
        """Trägt einen Nutzer am Ende der Warteschlange für ein Gerät ein."""
        cls._validate_user_and_device(user_id, device_id)

        queue = WaitingQueue.find_by_attribute("device_id", device_id)
        if queue is None:
            queue = WaitingQueue(device_id=device_id)

        queue.enqueue(user_id)
        queue.store_data()
        return queue

    @classmethod
    def next_in_queue(cls, device_id: str) -> Optional[str]:
        """Entnimmt und speichert den nächsten wartenden Nutzer für ein Gerät (FIFO)."""
        queue = WaitingQueue.find_by_attribute("device_id", device_id)
        if queue is None:
            return None

        next_user = queue.dequeue()
        queue.store_data()
        return next_user

    @classmethod
    def get_queue(cls, device_id: str) -> list[str]:
        """Gibt die aktuelle Warteschlange eines Geräts als Liste von User-IDs zurück."""
        queue = WaitingQueue.find_by_attribute("device_id", device_id)
        return list(queue.user_ids) if queue is not None else []
