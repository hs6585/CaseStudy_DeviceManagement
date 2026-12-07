from datetime import date, datetime
from typing import Optional

from database import DatabaseConnector
from serializable import Serializable


class Device(Serializable):
    """Geräte-Klasse, die von meiner abstrakten Basisklasse Serializable erbt.

    Dadurch muss ich store_data(), delete(), find_all(), find_by_attribute()
    und find_all_by_attribute() hier nicht mehr selbst implementieren.
    """

    # Ich weise dieser Klasse ihre eigene Tabelle 'devices' über meinen
    # zentralen DatabaseConnector-Singleton zu.
    db_connector = DatabaseConnector().get_table("devices")

    def __init__(
        self,
        device_name: str,
        managed_by_user_id: str,
        is_active: bool = True,
        end_of_life: Optional[date] = None,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        # Ich übergebe device_name als eindeutige id an Serializable, damit ich
        # jedes Gerät eindeutig in der Datenbank identifizieren kann.
        super().__init__(
            id=device_name,
            creation_date=creation_date,
            last_update=last_update,
        )
        # Ich behalte device_name zusätzlich als Attribut, weil ui_device.py und
        # queries.py direkt darauf zugreifen.
        self.device_name = device_name
        # Ich speichere hier nur die User-ID als Verknüpfung (kein ganzes User-Objekt).
        self.managed_by_user_id = managed_by_user_id
        self.is_active = is_active
        # Optionales Ausmusterungsdatum für die spätere Wartungsplanung.
        self.end_of_life = end_of_life

    def __str__(self) -> str:
        return f"Device (Object) {self.device_name} ({self.managed_by_user_id})"

    def set_managed_by_user_id(self, managed_by_user_id: str) -> None:
        """Expects `managed_by_user_id` to be a valid user id that exists in the database."""
        self.managed_by_user_id = managed_by_user_id

    @classmethod
    def instantiate_from_dict(cls, data: dict) -> "Device":
        """Baut aus einem Datenbank-Dictionary wieder ein vollständiges Device-Objekt.

        Alle Attribute, die gespeichert wurden (inkl. is_active, end_of_life und
        Zeitstempeln), setze ich beim Laden wieder sauber zurück.
        """
        return cls(
            device_name=data["device_name"],
            managed_by_user_id=data["managed_by_user_id"],
            is_active=data.get("is_active", True),
            end_of_life=data.get("end_of_life"),
            creation_date=data.get("creation_date"),
            last_update=data.get("last_update"),
        )


if __name__ == "__main__":
    # Kleiner Direkt-Test meiner Device-Klasse mit Vererbung
    loaded_device = Device.find_by_attribute("managed_by_user_id", "two@mci.edu")
    if loaded_device:
        print(f"Loaded Device: {loaded_device}")
    else:
        print("Device not found.")

    devices = Device.find_all()
    print("All devices:")
    for device in devices:
        print(device)
