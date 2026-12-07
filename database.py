import os
from tinydb import TinyDB
from tinydb.table import Table
from serializer import serializer


class DatabaseConnector:
    """Zentrale Datenbank-Klasse nach dem Singleton-Pattern.

    -->Wie es in Vorlesung am 07.12.2026 behandelt wurde

    Ich stelle damit sicher, dass in meiner gesamten Anwendung nur eine einzige
    Datenbankverbindung auf die Datei 'database.json' existiert. Pfad und
    Serializer sind so nur noch an dieser einen Stelle definiert.
    """

    # Klassenattribut, in dem ich mir die einzige erzeugte Instanz merke.
    # Solange noch kein DatabaseConnector() aufgerufen wurde, ist der Wert None.
    __instance = None

    def __new__(cls):
        # __new__ wird in Python noch vor __init__ aufgerufen, sobald ich
        # DatabaseConnector() aufrufe. Hier prüfe ich, ob schon eine Instanz existiert.
        if cls.__instance is None:
            # Es gibt noch keine Instanz -> ich erzeuge genau einmal ein neues Objekt
            # über die Basisklasse (object).
            cls.__instance = super().__new__(cls)

            # Ich ermittle den absoluten Pfad zur 'database.json' im selben Ordner
            # wie diese Datei, damit der Zugriff immer klappt (egal von wo ich starte).
            db_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "database.json",
            )

            # Ich öffne die TinyDB-Verbindung genau einmal und übergebe meinen
            # konfigurierten Serializer aus serializer.py (für Date, Time, DateTime).
            cls.__instance.db = TinyDB(db_path, storage=serializer)

        # Ab dem zweiten Aufruf gebe ich einfach immer dieselbe Instanz zurück.
        return cls.__instance

    def get_table(self, table_name: str) -> Table:
        """Gibt mir die gewünschte Tabelle aus meiner zentralen TinyDB-Instanz zurück.

        Beispiel: DatabaseConnector().get_table("devices")
        """
        # Ich greife auf das einmalig erzeugte db-Objekt zu und wähle die Tabelle aus.
        return self.db.table(table_name)
