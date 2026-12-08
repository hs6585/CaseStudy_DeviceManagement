from collections import defaultdict
from datetime import date, timedelta
import math
from typing import Optional

from devices import Device
from maintenance import MaintenancePlan


class MaintenanceService:
    """Service-Klasse für Wartungsplanung, Terminberechnung und Quartalskosten.

    Verbindet Device (insbesondere end_of_life) mit MaintenancePlan, damit
    die Fachlogik sauber von der UI getrennt bleibt.
    """

    @staticmethod
    def quarter_of(d: date) -> tuple[int, int]:
        """Berechnet zu einem Datum das zugehörige Paar (Jahr, Quartal)."""
        return (d.year, (d.month - 1) // 3 + 1)

    @classmethod
    def next_maintenance(
        cls,
        first: date,
        interval_days: int,
        ref: date,
        end_of_life: Optional[date] = None,
    ) -> Optional[date]:
        """Berechnet den ersten Wartungstermin am oder nach dem Stichtag ref in O(1).

        Gibt None zurück, falls der berechnete Termin nach end_of_life liegt.
        """
        if interval_days <= 0:
            raise ValueError("Das Wartungsintervall muss größer als 0 Tage sein.")

        if ref <= first:
            candidate = first
        else:
            # Anzahl benötigter Intervalle direkt berechnen statt schleifenweise zu addieren
            k = math.ceil((ref - first).days / interval_days)
            candidate = first + timedelta(days=k * interval_days)

        if end_of_life is not None and candidate > end_of_life:
            return None
        return candidate

    @classmethod
    def create_or_update_plan(
        cls,
        device_id: str,
        first_maintenance: date,
        interval_days: int,
        cost: float,
    ) -> MaintenancePlan:
        """Legt einen Wartungsplan für ein existierendes Gerät an oder aktualisiert ihn."""
        if Device.find_by_attribute("device_name", device_id) is None:
            raise ValueError(f"Gerät '{device_id}' existiert nicht in der Datenbank.")

        plan = MaintenancePlan(
            device_id=device_id,
            first_maintenance=first_maintenance,
            interval_days=interval_days,
            cost=cost,
        )
        plan.store_data()
        return plan

    @classmethod
    def update_next_maintenance(
        cls,
        device_id: str,
        new_first_maintenance: date,
    ) -> MaintenancePlan:
        """Ermöglicht dem Administrator das Verschieben des nächsten Wartungstermins.

        Ab dem neu gesetzten Datum zählt die Intervallformel wieder neu.
        """
        plan = MaintenancePlan.find_by_attribute("device_id", device_id)
        if plan is None:
            raise ValueError(f"Für Gerät '{device_id}' existiert noch kein Wartungsplan.")

        plan.first_maintenance = new_first_maintenance
        plan.store_data()
        return plan

    @classmethod
    def get_next_maintenance_for_device(
        cls,
        device_id: str,
        ref: Optional[date] = None,
    ) -> Optional[date]:
        """Liefert den nächsten Wartungstermin für ein Gerät unter Beachtung von end_of_life."""
        plan = MaintenancePlan.find_by_attribute("device_id", device_id)
        if plan is None:
            return None

        device = Device.find_by_attribute("device_name", device_id)
        eol = device.end_of_life if device is not None else None
        reference_date = ref if ref is not None else date.today()
        return cls.next_maintenance(
            first=plan.first_maintenance,
            interval_days=plan.interval_days,
            ref=reference_date,
            end_of_life=eol,
        )

    @classmethod
    def cost_per_quarter(
        cls,
        start_date: date,
        end_date: date,
    ) -> dict[tuple[int, int], float]:
        """Summiert alle anfallenden Wartungskosten je (Jahr, Quartal) im Zeitraum."""
        if end_date < start_date:
            raise ValueError("Das Enddatum darf nicht vor dem Startdatum liegen.")

        costs: dict[tuple[int, int], float] = defaultdict(float)
        plans = MaintenancePlan.find_all()

        for plan in plans:
            device = Device.find_by_attribute("device_name", plan.device_id)
            eol = device.end_of_life if device is not None else None

            # Nach end_of_life des Geräts fallen keine weiteren Wartungen mehr an
            effective_end = min(end_date, eol) if eol is not None else end_date
            if effective_end < start_date:
                continue

            t = cls.next_maintenance(
                first=plan.first_maintenance,
                interval_days=plan.interval_days,
                ref=start_date,
                end_of_life=eol,
            )
            while t is not None and t <= effective_end:
                costs[cls.quarter_of(t)] += plan.cost
                t += timedelta(days=plan.interval_days)

        return dict(sorted(costs.items()))

    @classmethod
    def delete_plan(cls, device_id: str) -> bool:
        """Löscht den Wartungsplan eines Geräts, falls vorhanden."""
        plan = MaintenancePlan.find_by_attribute("device_id", device_id)
        if plan is None:
            return False
        return plan.delete()
