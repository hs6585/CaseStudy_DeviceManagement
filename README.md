# CaseStudy_DeviceManagement

Projekt von **Stefan Höllrigl** und **Pit Boden** (`hs6585` / `pb5050`).  
Hinweis: Die Arbeit wurde gemeinsam am selben Rechner erstellt.

## Setup & Starten

1. Virtuelle Umgebung aktivieren und Abhängigkeiten installieren:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. App mit Streamlit starten:
   ```powershell
   python -m streamlit run ui_main.py
   ```
3. Automatisierte Tests ausführen:
   ```powershell
   python -m unittest discover -v
   ```

## Architektur-Entscheidungen

* **`DatabaseConnector` (Singleton):** Datenbankpfad und Serializer liegen zentral an einer Stelle; die UI greift nie direkt auf `tinydb` zu.
* **`Serializable` (ABC):** Gemeinsame Speicher-, Lade-, Such- und Löschfunktionen sind einmal für alle Datenklassen implementiert.
* **`MaintenancePlan` als eigene Klasse & IDs statt Objektreferenzen:** `Device` bleibt schlank und Verknüpfungen (`user_id`, `device_id`) passen direkt zur JSON-Speicherung.
* **Service-Klassen & UI-State-Machine:** Fachlogik (`ReservationService`, `MaintenanceService`) ist von der Streamlit-Oberfläche (`st.session_state` mit `Enum`-Zuständen) getrennt.

## UML-Klassendiagramm

```mermaid
classDiagram
    class DatabaseConnector {
        -__instance
        +db
        +get_table(table_name)
    }

    class Serializable {
        <<abstract>>
        +db_connector
        +id
        +creation_date
        +last_update
        +store_data()
        +delete()
        +find_all()
        +find_by_attribute(by_attribute, attribute_value)
        +find_all_by_attribute(by_attribute, attribute_value)
        +instantiate_from_dict(data)*
    }

    class User {
        +name
    }

    class Device {
        +device_name
        +managed_by_user_id
        +is_active
        +end_of_life
        +set_managed_by_user_id(user_id)
    }

    class Reservation {
        +user_id
        +device_id
        +start_date
        +end_date
    }

    class WaitingQueue {
        +device_id
        +user_ids
        +enqueue(user_id)
        +dequeue()
    }

    class MaintenancePlan {
        +device_id
        +first_maintenance
        +interval_days
        +cost
    }

    class ReservationService {
        +check_conflict(device_id, start_date, end_date)
        +create_reservation(user_id, device_id, start_date, end_date)
        +delete_reservation(reservation_id)
        +add_to_queue(device_id, user_id)
        +next_in_queue(device_id)
        +get_queue(device_id)
    }

    class MaintenanceService {
        +next_maintenance(first, interval_days, ref, end_of_life)
        +create_or_update_plan(device_id, first_maintenance, interval_days, cost)
        +update_next_maintenance(device_id, new_first_maintenance)
        +get_next_maintenance_for_device(device_id, ref)
        +cost_per_quarter(start_date, end_date)
        +delete_plan(device_id)
    }

    class ui_main {
        <<streamlit>>
        +main()
    }

    Serializable <|-- User
    Serializable <|-- Device
    Serializable <|-- Reservation
    Serializable <|-- WaitingQueue
    Serializable <|-- MaintenancePlan
    Serializable --> DatabaseConnector
    ReservationService ..> User
    ReservationService ..> Device
    ReservationService ..> Reservation
    ReservationService ..> WaitingQueue
    MaintenanceService ..> Device
    MaintenanceService ..> MaintenancePlan
    ui_main ..> User
    ui_main ..> Device
    ui_main ..> Reservation
    ui_main ..> WaitingQueue
    ui_main ..> MaintenancePlan
    ui_main ..> ReservationService
    ui_main ..> MaintenanceService
```
