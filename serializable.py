from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Optional
from tinydb import Query


class Serializable(ABC):
    """Abstrakte Basisklasse (ABC) für alle Objekte, die ich in TinyDB speichere.

    Ich lagere hier die gesamte Speicher-, Lade-, Such- und Lösch-Logik einmal
    zentral aus, damit ich sie nicht in Device, User, Reservation und
    MaintenancePlan immer wieder neu schreiben muss.
    Da die Klasse abstrakt ist (ABC), kann ich kein direktes Serializable-Objekt
    erzeugen, sondern nur Unterklassen davon.
    """

    # Jede Unterklasse muss dieses Klassenattribut mit ihrer eigenen Tabelle
    # überschreiben, z.B.: db_connector = DatabaseConnector().get_table("devices")
    db_connector = None

    def __init__(
        self,
        id: str,
        creation_date: Optional[datetime] = None,
        last_update: Optional[datetime] = None,
    ) -> None:
        # Eindeutige ID, über die ich jedes Objekt in seiner Tabelle wiederfinde.
        self.id = id
        # Zeitstempel als echte datetime-Objekte (werden durch serializer.py gespeichert).
        # Wenn ich ein Objekt neu erstelle, setze ich das aktuelle Datum/Uhrzeit.
        now = datetime.now()
        self.creation_date = creation_date if creation_date is not None else now
        self.last_update = last_update if last_update is not None else now
        # Interne TinyDB-Document-ID (falls aus der DB geladen); wird nicht mitgespeichert.
        self._doc_id: Optional[int] = None

    def __repr__(self) -> str:
        # Ich nutze meine __str__-Darstellung auch für Listenausgaben und Debugging.
        return self.__str__()

    def to_dict(self) -> dict:
        """Wandelt mein Objekt in ein Dictionary für TinyDB um.

        Private Hilfsattribute (die mit '_' beginnen, wie '_doc_id') filtere ich
        heraus, damit sie nicht in der database.json landen.
        """
        return {
            key: value
            for key, value in self.__dict__.items()
            if not key.startswith("_")
        }

    def store_data(self) -> None:
        """Speichert oder aktualisiert dieses Objekt in seiner TinyDB-Tabelle."""
        # Ich aktualisiere bei jedem Speichervorgang den Zeitstempel der letzten Änderung.
        self.last_update = datetime.now()
        data = self.to_dict()

        # Ich prüfe zuerst über die eindeutige ID, ob der Eintrag schon existiert.
        entry_query = Query()
        result = self.db_connector.search(entry_query.id == self.id)

        if result:
            # Eintrag existiert bereits -> ich überschreibe ihn über seine doc_id.
            self.db_connector.update(data, doc_ids=[result[0].doc_id])
            self._doc_id = result[0].doc_id
        elif self._doc_id is not None:
            # Fallback für ältere Einträge in der database.json, die noch kein 'id'-Feld hatten:
            # Ich aktualisiere den geladenen Datensatz direkt über seine gemerkte doc_id.
            self.db_connector.update(data, doc_ids=[self._doc_id])
        else:
            # Komplett neuer Eintrag -> ich füge ihn neu ein und merke mir die doc_id.
            self._doc_id = self.db_connector.insert(data)

    def delete(self) -> bool:
        """Löscht dieses Objekt aus seiner TinyDB-Tabelle.

        Gibt True zurück, wenn ein Eintrag gelöscht wurde, sonst False.
        """
        entry_query = Query()
        result = self.db_connector.search(entry_query.id == self.id)

        if result:
            self.db_connector.remove(doc_ids=[result[0].doc_id])
            return True
        if self._doc_id is not None:
            self.db_connector.remove(doc_ids=[self._doc_id])
            return True
        return False

    @classmethod
    @abstractmethod
    def instantiate_from_dict(cls, data: dict) -> "Serializable":
        """Erzeugt aus einem Datenbank-Dictionary wieder ein echtes Objekt.

        Diese Methode ist abstrakt: Jede Unterklasse (Device, User, ...) muss sie
        selbst implementieren, weil nur sie ihre eigenen Attribute kennt.
        """
        pass

    @classmethod
    def _from_document(cls, doc: dict) -> "Serializable":
        """Hilfsmethode: Baut ein Objekt aus einem TinyDB-Dokument und merkt sich die doc_id."""
        obj = cls.instantiate_from_dict(doc)
        # TinyDB-Dokumente tragen ihre interne doc_id als Attribut; für normale dicts ist es None.
        obj._doc_id = getattr(doc, "doc_id", None)
        return obj

    @classmethod
    def find_all(cls) -> list:
        """Lädt alle Einträge der Tabelle und gibt sie immer als Liste von Objekten zurück."""
        return [cls._from_document(doc) for doc in cls.db_connector.all()]

    @classmethod
    def find_by_attribute(cls, by_attribute: str, attribute_value: Any) -> Optional["Serializable"]:
        """Sucht genau ein Objekt anhand eines Attributs.

        Gibt immer entweder ein einzelnes Objekt oder None zurück (nie eine Liste).
        """
        entry_query = Query()
        result = cls.db_connector.search(entry_query[by_attribute] == attribute_value)
        if not result:
            return None
        return cls._from_document(result[0])

    @classmethod
    def find_all_by_attribute(cls, by_attribute: str, attribute_value: Any) -> list:
        """Sucht alle passenden Objekte zu einem Attribut (z.B. alle Reservierungen eines Geräts).

        Gibt immer eine Liste zurück (leer, wenn nichts gefunden wurde).
        """
        entry_query = Query()
        result = cls.db_connector.search(entry_query[by_attribute] == attribute_value)
        return [cls._from_document(doc) for doc in result]
