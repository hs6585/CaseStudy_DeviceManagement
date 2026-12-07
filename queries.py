# Ich importiere hier nur noch meinen DatabaseConnector-Singleton statt TinyDB und os,
# damit ich den Datenbankpfad und Serializer nicht mehrfach pflegen muss.
from database import DatabaseConnector


def find_devices() -> list:
    """Find all devices in the database."""
    # Ich hole mir die Tabelle 'devices' zentral über meinen DatabaseConnector-Singleton.
    # Dadurch greife ich auf dieselbe Datenbankverbindung zu wie meine Device-Klasse.
    db_connector = DatabaseConnector().get_table("devices")

    # Ich lese alle Einträge aus der Tabelle 'devices' aus.
    result = db_connector.all()

    # Da all() eine Liste von Dictionaries zurückgibt, extrahiere ich hier nur die Gerätenamen.
    if result:
        result = [x["device_name"] for x in result]

    return result

if __name__ == "__main__":
    print(find_devices())