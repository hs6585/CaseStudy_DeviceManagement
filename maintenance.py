from datetime import date, datetime
from typing import Optional

from database import DatabaseConnector
from serializable import Serializable


class MaintenancePlan(Serializable):
    """Datenmodell für den Wartungsplan eines Geräts (erbt von Serializable).

    Pro Gerät existiert höchstens ein Wartungsplan (device_id dient als ID).
    """

    # Eigene Tabelle 'maintenance_plans' über den zentralen DatabaseConnector-Singleton
    db_connector = DatabaseConnector().get_table("maintenance_plans")

    def __init__(
        self,
        device_id: str,
        first_maintenance: date,
        interval_days: int,
        cost: float,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        # Fachliche Gültigkeit direkt beim Erzeugen prüfen
        if interval_days <= 0:
            raise ValueError("Das Wartungsintervall muss größer als 0 Tage sein.")
        if cost < 0:
            raise ValueError("Die Wartungskosten dürfen nicht negativ sein.")

        # Falls ein datetime-Objekt übergeben wird, auf das reine Datum normalisieren
        if isinstance(first_maintenance, datetime):
            first_maintenance = first_maintenance.date()

        super().__init__(
            id=device_id,
            creation_date=creation_date,
            last_update=last_update,
        )
        self.device_id = device_id
        self.first_maintenance = first_maintenance
        self.interval_days = int(interval_days)
        self.cost = float(cost)

    def __str__(self) -> str:
        return (
            f"MaintenancePlan {self.device_id}: ab {self.first_maintenance}, "
            f"alle {self.interval_days} Tage ({self.cost:.2f} €)"
        )

    @classmethod
    def instantiate_from_dict(cls, data: dict) -> "MaintenancePlan":
        """Erzeugt aus einem TinyDB-Dictionary wieder ein MaintenancePlan-Objekt."""
        return cls(
            device_id=data["device_id"],
            first_maintenance=data["first_maintenance"],
            interval_days=data["interval_days"],
            cost=data["cost"],
            creation_date=data.get("creation_date"),
            last_update=data.get("last_update"),
        )
