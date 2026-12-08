from collections import deque
from datetime import datetime
from typing import Optional
import uuid

from database import DatabaseConnector
from serializable import Serializable


class Reservation(Serializable):
    """Datenmodell für eine Geräte-Reservierung (erbt von Serializable).

    Verknüpfungen zu Nutzer und Gerät werden lose über ihre IDs gespeichert,
    während Start- und Endzeitpunkt als echte datetime-Objekte vorliegen.
    """

    # Eigene Tabelle in der zentralen database.json über den Singleton
    db_connector = DatabaseConnector().get_table("reservations")

    def __init__(
        self,
        user_id: str,
        device_id: str,
        start_date: datetime,
        end_date: datetime,
        id: Optional[str] = None,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        # Ungültige Zeiträume sofort beim Erstellen abfangen
        if end_date <= start_date:
            raise ValueError("Das Enddatum muss nach dem Startdatum liegen.")

        # Eindeutige Reservierungs-ID generieren, falls keine übergeben wurde
        reservation_id = id if id is not None else str(uuid.uuid4())
        super().__init__(
            id=reservation_id,
            creation_date=creation_date,
            last_update=last_update,
        )

        self.user_id = user_id
        self.device_id = device_id
        self.start_date = start_date
        self.end_date = end_date

    def __str__(self) -> str:
        return (
            f"Reservation {self.id}: {self.device_id} "
            f"({self.user_id}, {self.start_date} bis {self.end_date})"
        )

    @classmethod
    def instantiate_from_dict(cls, data: dict) -> "Reservation":
        """Erzeugt aus einem gespeicherten TinyDB-Dictionary wieder eine Reservation."""
        return cls(
            user_id=data["user_id"],
            device_id=data["device_id"],
            start_date=data["start_date"],
            end_date=data["end_date"],
            id=data["id"],
            creation_date=data.get("creation_date"),
            last_update=data.get("last_update"),
        )


class WaitingQueue(Serializable):
    """Warteschlange je Gerät nach dem Prinzip first-come-first-serve (FIFO).

    Für Operationen am Anfang der Schlange wird collections.deque genutzt (O(1)).
    Für die Speicherung in TinyDB wird die Warteschlange als normale Liste abgelegt.
    """

    db_connector = DatabaseConnector().get_table("waiting_queues")

    def __init__(
        self,
        device_id: str,
        user_ids: Optional[list[str]] = None,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        # Jedes Gerät besitzt genau eine Warteschlange, daher dient device_id als ID
        super().__init__(
            id=device_id,
            creation_date=creation_date,
            last_update=last_update,
        )
        self.device_id = device_id
        # Kopie als Liste anlegen, damit TinyDB die Daten direkt als JSON speichern kann
        self.user_ids: list[str] = list(user_ids) if user_ids else []

    def __str__(self) -> str:
        return f"WaitingQueue {self.device_id}: {self.user_ids}"

    def enqueue(self, user_id: str) -> None:
        """Reiht einen Nutzer hinten in die Warteschlange ein (ohne Duplikate)."""
        queue = deque(self.user_ids)
        if user_id not in queue:
            queue.append(user_id)
        self.user_ids = list(queue)

    def dequeue(self) -> Optional[str]:
        """Entnimmt den vordersten wartenden Nutzer in O(1) oder gibt None zurück."""
        queue = deque(self.user_ids)
        if not queue:
            return None
        next_user = queue.popleft()
        self.user_ids = list(queue)
        return next_user

    @classmethod
    def instantiate_from_dict(cls, data: dict) -> "WaitingQueue":
        """Erzeugt aus einem TinyDB-Dictionary wieder ein WaitingQueue-Objekt."""
        return cls(
            device_id=data["device_id"],
            user_ids=data.get("user_ids", []),
            creation_date=data.get("creation_date"),
            last_update=data.get("last_update"),
        )
