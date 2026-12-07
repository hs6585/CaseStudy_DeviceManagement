from datetime import datetime
from typing import Optional

from database import DatabaseConnector
from serializable import Serializable


class User(Serializable):
    """Nutzer-Klasse, die von meiner abstrakten Basisklasse Serializable erbt.

    Alle Datenbank-Operationen (store_data, delete, find_all, find_by_attribute,
    find_all_by_attribute) erbt User automatisch von Serializable.
    """

    # Ich verbinde die User-Klasse mit ihrer eigenen Tabelle 'users'
    # über meinen zentralen DatabaseConnector-Singleton.
    db_connector = DatabaseConnector().get_table("users")

    def __init__(
        self,
        id: str,
        name: str,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        """Create a new user based on the given name and id."""
        # Ich initialisiere die Basis-Attribute (id, creation_date, last_update)
        # über meine Elternklasse Serializable.
        super().__init__(
            id=id,
            creation_date=creation_date,
            last_update=last_update,
        )
        self.name = name

    def __str__(self) -> str:
        return f"User {self.id} - {self.name}"

    @classmethod
    def instantiate_from_dict(cls, data: dict) -> "User":
        """Baut aus einem Datenbank-Dictionary wieder ein vollständiges User-Objekt."""
        return cls(
            id=data["id"],
            name=data["name"],
            creation_date=data.get("creation_date"),
            last_update=data.get("last_update"),
        )
