from datetime import date, datetime, time, timedelta
from enum import Enum
import pandas as pd
import streamlit as st

from devices import Device
from maintenance import MaintenancePlan
from maintenance_service import MaintenanceService
from reservation_service import ReservationService
from reservations import Reservation, WaitingQueue
from users import User


class Section(str, Enum):
    """Hauptbereiche der Anwendung (Navigation)."""

    DEVICES = "Geräte"
    USERS = "Nutzer"
    RESERVATIONS = "Reservierungen & Warteschlange"
    MAINTENANCE = "Wartung & Kosten"


class ViewMode(str, Enum):
    """Zustände der UI-State-Machine innerhalb eines Bereichs."""

    LIST = "Liste"
    CREATE = "Anlegen"
    EDIT = "Bearbeiten"


def init_state() -> None:
    """Initialisiert und normalisiert alle Schlüssel in st.session_state.

    Werte werden als Strings gespeichert, damit Streamlit-Neuladevorgänge keine
    Enum-Klassenkonflikte im session_state auslösen.
    """
    valid_sections = [s.value for s in Section]
    current_section = getattr(
        st.session_state.get("active_section"),
        "value",
        st.session_state.get("active_section"),
    )
    if current_section not in valid_sections:
        st.session_state.active_section = Section.DEVICES.value
    else:
        st.session_state.active_section = current_section

    valid_modes = [m.value for m in ViewMode]
    current_mode = getattr(
        st.session_state.get("view_mode"),
        "value",
        st.session_state.get("view_mode"),
    )
    if current_mode not in valid_modes:
        st.session_state.view_mode = ViewMode.LIST.value
    else:
        st.session_state.view_mode = current_mode

    if "selected_item_id" not in st.session_state:
        st.session_state.selected_item_id = None
    if "conflict_context" not in st.session_state:
        st.session_state.conflict_context = None


def switch_view(mode: ViewMode, item_id: str | None = None) -> None:
    """Wechselt den Zustand der State Machine und setzt optional die ausgewählte ID."""
    st.session_state.view_mode = mode.value
    st.session_state.selected_item_id = item_id
    st.session_state.conflict_context = None
    st.rerun()


def get_users_by_id() -> dict[str, User]:
    """Lädt alle Nutzer als Mapping von ID auf User-Objekt für die Anzeige."""
    return {user.id: user for user in User.find_all()}


def format_user_label(user_id: str, users_by_id: dict[str, User]) -> str:
    """Formatiert einen Nutzer immer mit dem Namen zuerst: 'Name (ID/Mail)'."""
    user = users_by_id.get(user_id)
    return f"{user.name} ({user.id})" if user is not None else user_id


def render_devices_section() -> None:
    """Ansicht für die Geräteverwaltung (Liste, Anlegen, Bearbeiten)."""
    st.header("Geräteverwaltung")
    mode: ViewMode = st.session_state.view_mode

    if mode == ViewMode.LIST:
        if st.button("Neues Gerät anlegen", type="primary"):
            switch_view(ViewMode.CREATE)

        devices = Device.find_all()
        if not devices:
            st.info("Noch keine Geräte in der Datenbank vorhanden.")
            return

        users_by_id = get_users_by_id()
        for device in devices:
            col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
            col1.write(f"**{device.device_name}**")
            col2.write(
                f"Verantwortlich: {format_user_label(device.managed_by_user_id, users_by_id)}"
            )
            status_text = "Aktiv" if device.is_active else "Inaktiv"
            eol_text = f" | EOL: {device.end_of_life}" if device.end_of_life else ""
            col3.write(f"{status_text}{eol_text}")
            if col4.button("Bearbeiten", key=f"edit_dev_{device.id}"):
                switch_view(ViewMode.EDIT, device.id)

    elif mode == ViewMode.CREATE:
        st.subheader("Neues Gerät anlegen")
        users = User.find_all()
        user_ids = [u.id for u in users]

        # Ein Gerät darf erst angelegt werden, wenn mindestens ein gültiger Nutzer existiert
        if not user_ids:
            st.warning(
                "Es muss zuerst mindestens ein Nutzer unter 'Nutzer' angelegt werden, "
                "bevor ein Gerät erstellt werden kann."
            )
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        with st.form("create_device_form"):
            users_by_id = {u.id: u for u in users}
            device_name = st.text_input("Gerätename (eindeutige ID)")
            managed_by = st.selectbox(
                "Verantwortlicher Nutzer",
                options=user_ids,
                format_func=lambda uid: format_user_label(uid, users_by_id),
            )
            is_active = st.checkbox("Gerät ist aktiv", value=True)
            has_eol = st.checkbox("End-of-Life-Datum festlegen", value=False)
            eol_date = st.date_input("End-of-Life-Datum", value=date.today())

            col_save, col_cancel = st.columns(2)
            submitted = col_save.form_submit_button("Speichern", type="primary")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if submitted:
                clean_name = device_name.strip()
                if not clean_name:
                    st.error("Der Gerätename darf nicht leer sein.")
                elif Device.find_by_attribute("device_name", clean_name) is not None:
                    st.error(f"Ein Gerät mit dem Namen '{clean_name}' existiert bereits.")
                else:
                    new_device = Device(
                        device_name=clean_name,
                        managed_by_user_id=managed_by,
                        is_active=is_active,
                        end_of_life=eol_date if has_eol else None,
                    )
                    new_device.store_data()
                    st.success(f"Gerät '{clean_name}' wurde gespeichert.")
                    switch_view(ViewMode.LIST)

    elif mode == ViewMode.EDIT:
        device = Device.find_by_attribute("device_name", st.session_state.selected_item_id)
        if device is None:
            st.error("Ausgewähltes Gerät wurde nicht gefunden.")
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        users_by_id = get_users_by_id()
        user_ids = list(users_by_id.keys())
        if not user_ids:
            st.warning(
                "Es existiert noch kein Nutzer in der Datenbank. Bitte zuerst unter "
                "'Nutzer' mindestens einen Nutzer anlegen."
            )
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        default_idx = (
            user_ids.index(device.managed_by_user_id)
            if device.managed_by_user_id in user_ids
            else 0
        )

        st.subheader(f"Gerät bearbeiten: {device.device_name}")
        with st.form("edit_device_form"):
            managed_by = st.selectbox(
                "Geräte-Verantwortlicher",
                options=user_ids,
                index=default_idx,
                format_func=lambda uid: format_user_label(uid, users_by_id),
            )
            is_active = st.checkbox("Gerät ist aktiv", value=device.is_active)
            has_eol = st.checkbox(
                "End-of-Life-Datum festlegen", value=device.end_of_life is not None
            )
            eol_date = st.date_input(
                "End-of-Life-Datum",
                value=device.end_of_life if device.end_of_life else date.today(),
            )

            col_save, col_delete, col_cancel = st.columns(3)
            submitted = col_save.form_submit_button("Speichern", type="primary")
            deleted = col_delete.form_submit_button("Gerät löschen")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if deleted:
                # Zugehörige Reservierungen, Warteschlange und Wartungsplan mit entfernen,
                # damit keine verwaisten Einträge in der Datenbank zurückbleiben.
                for res in Reservation.find_all_by_attribute(
                    "device_id", device.device_name
                ):
                    res.delete()
                queue = WaitingQueue.find_by_attribute("device_id", device.device_name)
                if queue is not None:
                    queue.delete()
                MaintenanceService.delete_plan(device.device_name)
                device.delete()
                switch_view(ViewMode.LIST)
            if submitted:
                device.set_managed_by_user_id(managed_by)
                device.is_active = is_active
                device.end_of_life = eol_date if has_eol else None
                device.store_data()
                switch_view(ViewMode.LIST)


def render_users_section() -> None:
    """Ansicht für die Nutzerverwaltung (Liste, Anlegen, Bearbeiten)."""
    st.header("Nutzerverwaltung")
    mode: ViewMode = st.session_state.view_mode

    if mode == ViewMode.LIST:
        if st.button("Neuen Nutzer anlegen", type="primary"):
            switch_view(ViewMode.CREATE)

        users = User.find_all()
        if not users:
            st.info("Noch keine Nutzer in der Datenbank vorhanden.")
            return

        for user in users:
            col1, col2, col3 = st.columns([2, 3, 1])
            col1.write(f"**{user.name}**")
            col2.write(user.id)
            if col3.button("Bearbeiten", key=f"edit_usr_{user.id}"):
                switch_view(ViewMode.EDIT, user.id)

    elif mode == ViewMode.CREATE:
        st.subheader("Neuen Nutzer anlegen")
        with st.form("create_user_form"):
            name = st.text_input("Name")
            user_id = st.text_input("Nutzer-ID (z.B. E-Mail-Adresse)")

            col_save, col_cancel = st.columns(2)
            submitted = col_save.form_submit_button("Speichern", type="primary")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if submitted:
                clean_id = user_id.strip()
                clean_name = name.strip()
                if not clean_id or not clean_name:
                    st.error("Nutzer-ID und Name dürfen nicht leer sein.")
                elif User.find_by_attribute("id", clean_id) is not None:
                    st.error(f"Ein Nutzer mit der ID '{clean_id}' existiert bereits.")
                else:
                    User(id=clean_id, name=clean_name).store_data()
                    switch_view(ViewMode.LIST)

    elif mode == ViewMode.EDIT:
        user = User.find_by_attribute("id", st.session_state.selected_item_id)
        if user is None:
            st.error("Ausgewählter Nutzer wurde nicht gefunden.")
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        st.subheader(f"Nutzer bearbeiten: {user.name} ({user.id})")
        with st.form("edit_user_form"):
            name = st.text_input("Name", value=user.name)
            col_save, col_delete, col_cancel = st.columns(3)
            submitted = col_save.form_submit_button("Speichern", type="primary")
            deleted = col_delete.form_submit_button("Nutzer löschen")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if deleted:
                assigned_devices = Device.find_all_by_attribute(
                    "managed_by_user_id", user.id
                )
                user_reservations = Reservation.find_all_by_attribute("user_id", user.id)
                if assigned_devices or user_reservations:
                    reasons = []
                    if assigned_devices:
                        dev_names = ", ".join(d.device_name for d in assigned_devices)
                        reasons.append(f"Geräte ({dev_names})")
                    if user_reservations:
                        reasons.append(f"{len(user_reservations)} Reservierung(en)")
                    st.error(
                        f"Nutzer '{user.name}' kann nicht gelöscht werden, da noch folgende "
                        f"Zuordnungen bestehen: {' und '.join(reasons)}."
                    )
                else:
                    user.delete()
                    switch_view(ViewMode.LIST)
            if submitted:
                if not name.strip():
                    st.error("Der Name darf nicht leer sein.")
                else:
                    user.name = name.strip()
                    user.store_data()
                    switch_view(ViewMode.LIST)


def render_reservations_section() -> None:
    """Ansicht für Reservierungen und Warteschlangen (Liste & Anlegen)."""
    st.header("Reservierungen & Warteschlange")
    mode: ViewMode = st.session_state.view_mode

    if mode == ViewMode.LIST:
        if st.button("Neue Reservierung anlegen", type="primary"):
            switch_view(ViewMode.CREATE)

        st.subheader("Aktuelle Reservierungen")
        users_by_id = get_users_by_id()
        reservations = Reservation.find_all()
        if not reservations:
            st.info("Derzeit liegen keine Reservierungen vor.")
        else:
            for res in reservations:
                col1, col2, col3, col4 = st.columns([2, 2, 3, 1])
                col1.write(f"**{res.device_id}**")
                col2.write(format_user_label(res.user_id, users_by_id))
                col3.write(
                    f"{res.start_date.strftime('%d.%m.%Y %H:%M')} – "
                    f"{res.end_date.strftime('%d.%m.%Y %H:%M')}"
                )
                if col4.button("Entfernen", key=f"del_res_{res.id}"):
                    ReservationService.delete_reservation(res.id)
                    st.rerun()

        st.divider()
        st.subheader("Warteschlangen je Gerät (first-come-first-serve)")
        devices = Device.find_all()
        if not devices:
            st.info("Keine Geräte vorhanden.")
        else:
            for dev in devices:
                queue = ReservationService.get_queue(dev.device_name)
                col1, col2, col3 = st.columns([2, 4, 2])
                col1.write(f"**{dev.device_name}**")
                col2.write(
                    ", ".join(format_user_label(uid, users_by_id) for uid in queue)
                    if queue
                    else "Warteschlange leer"
                )
                if queue and col3.button(
                    "Nächsten aufrufen", key=f"pop_q_{dev.device_name}"
                ):
                    next_user = ReservationService.next_in_queue(dev.device_name)
                    st.success(
                        f"Nächster Nutzer für {dev.device_name}: "
                        f"{format_user_label(next_user, users_by_id)}"
                    )
                    st.rerun()

    elif mode == ViewMode.CREATE:
        st.subheader("Neue Reservierung anlegen")
        users = User.find_all()
        devices = Device.find_all()

        if not users or not devices:
            st.warning(
                "Für eine Reservierung müssen mindestens ein Nutzer und ein Gerät existieren."
            )
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        with st.form("create_reservation_form"):
            users_by_id = {u.id: u for u in users}
            selected_user = st.selectbox(
                "Nutzer",
                options=[u.id for u in users],
                format_func=lambda uid: format_user_label(uid, users_by_id),
            )
            selected_device = st.selectbox(
                "Gerät", options=[d.device_name for d in devices]
            )

            col_s1, col_s2 = st.columns(2)
            start_d = col_s1.date_input("Startdatum", value=date.today())
            start_t = col_s2.time_input("Startzeit", value=time(9, 0))

            col_e1, col_e2 = st.columns(2)
            end_d = col_e1.date_input("Enddatum", value=date.today())
            end_t = col_e2.time_input(
                "Endzeit", value=(datetime.combine(date.today(), time(9, 0)) + timedelta(hours=2)).time()
            )

            col_save, col_cancel = st.columns(2)
            submitted = col_save.form_submit_button("Reservieren", type="primary")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if submitted:
                start_dt = datetime.combine(start_d, start_t)
                end_dt = datetime.combine(end_d, end_t)
                try:
                    ReservationService.create_reservation(
                        user_id=selected_user,
                        device_id=selected_device,
                        start_date=start_dt,
                        end_date=end_dt,
                    )
                    switch_view(ViewMode.LIST)
                except ValueError as err:
                    # Fehler aus der Business Logic direkt als verständliche UI-Meldung anzeigen
                    st.error(str(err))
                    if "bereits reserviert" in str(err):
                        st.session_state.conflict_context = (
                            selected_device,
                            selected_user,
                        )

        # Bei Belegt-Konflikt direkt anbieten, sich in die Warteschlange einzureihen
        if st.session_state.conflict_context is not None:
            dev_id, usr_id = st.session_state.conflict_context
            users_by_id = get_users_by_id()
            if st.button(
                f"Nutzer '{format_user_label(usr_id, users_by_id)}' in Warteschlange für '{dev_id}' eintragen"
            ):
                ReservationService.add_to_queue(dev_id, usr_id)
                st.session_state.conflict_context = None
                switch_view(ViewMode.LIST)


def render_maintenance_section() -> None:
    """Ansicht für Wartungspläne, nächsten Termin und Quartalskosten."""
    st.header("Wartungsmanagement & Quartalskosten")
    mode: ViewMode = st.session_state.view_mode

    if mode == ViewMode.LIST:
        if st.button("Wartungsplan anlegen / bearbeiten", type="primary"):
            switch_view(ViewMode.CREATE)

        st.subheader("Aktive Wartungspläne")
        plans = MaintenancePlan.find_all()
        if not plans:
            st.info("Noch keine Wartungspläne hinterlegt.")
        else:
            for plan in plans:
                next_date = MaintenanceService.get_next_maintenance_for_device(
                    plan.device_id
                )
                next_label = (
                    next_date.strftime("%d.%m.%Y")
                    if next_date is not None
                    else "Keine weitere Wartung (End-of-Life erreicht)"
                )
                col1, col2, col3, col4, col5 = st.columns([2, 2, 2, 1, 1])
                col1.write(f"**{plan.device_id}**")
                col2.write(f"Intervall: {plan.interval_days} Tage | {plan.cost:.2f} €")
                col3.write(f"Nächste Wartung: **{next_label}**")
                if col4.button("Termin ändern", key=f"edit_mnt_{plan.device_id}"):
                    switch_view(ViewMode.EDIT, plan.device_id)
                if col5.button("Löschen", key=f"del_mnt_{plan.device_id}"):
                    MaintenanceService.delete_plan(plan.device_id)
                    st.rerun()

        st.divider()
        st.subheader("Wartungskosten pro Quartal")
        col_q1, col_q2 = st.columns(2)
        q_start = col_q1.date_input(
            "Auswertungs-Start", value=date(date.today().year, 1, 1), key="mnt_q_start"
        )
        q_end = col_q2.date_input(
            "Auswertungs-Ende", value=date(date.today().year, 12, 31), key="mnt_q_end"
        )
        try:
            costs = MaintenanceService.cost_per_quarter(q_start, q_end)
            if not costs:
                st.info("Keine Wartungskosten im gewählten Zeitraum.")
            else:
                df = pd.DataFrame(
                    [
                        {"Jahr": year, "Quartal": f"Q{quarter}", "Kosten (€)": amount}
                        for (year, quarter), amount in costs.items()
                    ]
                )
                st.dataframe(df, width="stretch", hide_index=True)
        except ValueError as err:
            st.error(str(err))

    elif mode == ViewMode.CREATE:
        st.subheader("Wartungsplan anlegen oder aktualisieren")
        devices = Device.find_all()
        if not devices:
            st.warning("Es muss zuerst mindestens ein Gerät existieren.")
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        with st.form("maintenance_plan_form"):
            device_id = st.selectbox("Gerät", options=[d.device_name for d in devices])
            first_date = st.date_input("Erster Wartungstermin", value=date.today())
            interval_days = st.number_input(
                "Intervall (Tage)", min_value=1, value=90, step=1
            )
            cost = st.number_input(
                "Kosten pro Wartung (€)", min_value=0.0, value=100.0, step=10.0
            )

            col_save, col_cancel = st.columns(2)
            submitted = col_save.form_submit_button("Speichern", type="primary")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if submitted:
                try:
                    MaintenanceService.create_or_update_plan(
                        device_id=device_id,
                        first_maintenance=first_date,
                        interval_days=int(interval_days),
                        cost=float(cost),
                    )
                    switch_view(ViewMode.LIST)
                except ValueError as err:
                    st.error(str(err))

    elif mode == ViewMode.EDIT:
        device_id = st.session_state.selected_item_id
        plan = MaintenancePlan.find_by_attribute("device_id", device_id)
        if plan is None:
            st.error("Wartungsplan nicht gefunden.")
            if st.button("Zurück zur Übersicht"):
                switch_view(ViewMode.LIST)
            return

        st.subheader(f"Wartungstermin anpassen: {device_id}")
        with st.form("edit_maintenance_date_form"):
            new_date = st.date_input(
                "Neuer Start-/Wartungstermin (Intervall zählt ab hier neu)",
                value=plan.first_maintenance,
            )
            col_save, col_cancel = st.columns(2)
            submitted = col_save.form_submit_button("Termin speichern", type="primary")
            cancelled = col_cancel.form_submit_button("Abbrechen")

            if cancelled:
                switch_view(ViewMode.LIST)
            if submitted:
                try:
                    MaintenanceService.update_next_maintenance(device_id, new_date)
                    switch_view(ViewMode.LIST)
                except ValueError as err:
                    st.error(str(err))


def main() -> None:
    """Einstiegspunkt der Streamlit-App mit Sidebar-Navigation und State Machine."""
    st.set_page_config(page_title="Gerätemanagement", layout="wide")
    init_state()

    st.sidebar.title("Navigation")
    section_values = [s.value for s in Section]
    selected_section = st.sidebar.radio(
        "Bereich wählen",
        options=section_values,
        index=section_values.index(st.session_state.active_section),
    )

    # Bei Bereichswechsel in der Sidebar automatisch auf die Listenansicht zurücksetzen
    if selected_section != st.session_state.active_section:
        st.session_state.active_section = selected_section
        st.session_state.view_mode = ViewMode.LIST.value
        st.session_state.selected_item_id = None
        st.session_state.conflict_context = None
        st.rerun()

    if st.session_state.active_section == Section.DEVICES:
        render_devices_section()
    elif st.session_state.active_section == Section.USERS:
        render_users_section()
    elif st.session_state.active_section == Section.RESERVATIONS:
        render_reservations_section()
    elif st.session_state.active_section == Section.MAINTENANCE:
        render_maintenance_section()


if __name__ == "__main__":
    main()
