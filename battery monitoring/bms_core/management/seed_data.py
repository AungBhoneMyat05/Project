from datetime import timedelta
from decimal import Decimal
import random

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from bms_core.models import (
    BatteryModel,
    Battery,
    OperatingLimit,
    BatteryReading,
    BatteryAlert,
    UserProfile,
)


class Command(BaseCommand):
    help = "Seed initial BMS battery models, operating limits, packs, and telemetry readings."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Starting BMS database seeding..."))

        # 1. Ensure a default admin technician exists
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            admin_user, _ = User.objects.get_or_create(
                username="admin",
                defaults={"email": "admin@bms.local", "is_staff": True, "is_superuser": True}
            )
            admin_user.set_password("admin123")
            admin_user.save()

        admin_profile, _ = UserProfile.objects.get_or_create(
            user=admin_user,
            defaults={"role": "ADMIN"}
        )
        if admin_profile.role != "ADMIN":
            admin_profile.role = "ADMIN"
            admin_profile.save(update_fields=["role"])

        # 2. Seed Battery Models (Dual-Chemistry)
        lifepo4_model, _ = BatteryModel.objects.get_or_create(
            manufacturer="Duroxo",
            model_name="DX-48V-100Ah",
            chemistry="LiFePO4",
            defaults={
                "nominal_voltage_v": Decimal("51.20"),
                "capacity_ah": Decimal("100.00"),
            }
        )
        leadacid_model, _ = BatteryModel.objects.get_or_create(
            manufacturer="TAB",
            model_name="TAB-48V-500Ah",
            chemistry="Lead-Acid",
            defaults={
                "nominal_voltage_v": Decimal("48.00"),
                "capacity_ah": Decimal("500.00"),
            }
        )
        self.stdout.write(self.style.SUCCESS("Battery models populated (LiFePO4 & Lead-Acid)"))

        # 3. Seed Operating Limits
        limits_config = [
            # Duroxo LiFePO4 limits
            (lifepo4_model, "VOLTAGE", Decimal("42.0"), Decimal("54.6"), "DISCHARGING", "CRITICAL", "Datasheet Rev 1.2"),
            (lifepo4_model, "CURRENT", Decimal("-100.0"), Decimal("100.0"), "ACTIVE", "WARNING", "Datasheet Rev 1.2"),
            (lifepo4_model, "TEMPERATURE", Decimal("0.0"), Decimal("55.0"), "ACTIVE", "CRITICAL", "Datasheet Rev 1.2"),
            (lifepo4_model, "CELL_DELTA", None, Decimal("0.050"), "ACTIVE", "WARNING", "Internal Standard"),

            # TAB Lead-Acid limits
            (leadacid_model, "VOLTAGE", Decimal("40.0"), Decimal("58.0"), "DISCHARGING", "CRITICAL", "TAB Traction Manual"),
            (leadacid_model, "CURRENT", Decimal("-150.0"), Decimal("150.0"), "ACTIVE", "WARNING", "TAB Traction Manual"),
            (leadacid_model, "TEMPERATURE", Decimal("-10.0"), Decimal("50.0"), "ACTIVE", "CRITICAL", "TAB Traction Manual"),
        ]

        for model_obj, metric, min_val, max_val, state, sev, source in limits_config:
            OperatingLimit.objects.get_or_create(
                model=model_obj,
                metric=metric,
                operating_state=state,
                defaults={
                    "min_value": min_val,
                    "max_value": max_val,
                    "severity": sev,
                    "approved_source": source,
                    "duration_seconds": 5,
                }
            )
        self.stdout.write(self.style.SUCCESS("Operating threshold envelopes configured"))

        # 4. Seed Battery Packs
        pack_lifepo4, _ = Battery.objects.get_or_create(
            battery_code="BATT-DUROXO-001",
            defaults={
                "model": lifepo4_model,
                "location": "Warehouse Sector A",
                "status": "ACTIVE",
                "commissioned_date": timezone.now().date() - timedelta(days=90),
            }
        )

        pack_leadacid, _ = Battery.objects.get_or_create(
            battery_code="BATT-TAB-001",
            defaults={
                "model": leadacid_model,
                "location": "Forklift Station B",
                "status": "ACTIVE",
                "commissioned_date": timezone.now().date() - timedelta(days=180),
            }
        )
        self.stdout.write(self.style.SUCCESS("Physical battery units created"))

        # 5. Seed 24 Hours of Time-Series Readings for BATT-DUROXO-001
        now = timezone.now()
        start_time = now - timedelta(hours=24)
        readings_batch = []
        alerts_batch = []

        base_voltage = Decimal("51.20")
        base_soc = Decimal("85.00")
        base_temp = Decimal("28.50")

        # Clear previous simulated readings for idempotency
        BatteryReading.objects.filter(battery=pack_lifepo4, is_simulated=True).delete()

        for step in range(96):  # 15-minute intervals across 24h
            timestamp = start_time + timedelta(minutes=step * 15)

            # Discharge curve simulation
            voltage = base_voltage - Decimal(str(round(step * 0.04 + random.uniform(-0.05, 0.05), 2)))
            soc = base_soc - Decimal(str(round(step * 0.45, 2)))
            current = Decimal(str(round(random.uniform(-35.0, -15.0), 2)))
            temp = base_temp + Decimal(str(round(step * 0.08 + random.uniform(-0.3, 0.4), 2)))
            power = Decimal(str(round(float(voltage) * float(current) / 1000.0, 2)))
            cell_delta = Decimal(str(round(random.uniform(0.005, 0.025), 3)))

            # Inject an anomalous cell delta condition at step 80
            if step == 80:
                cell_delta = Decimal("0.065")  # Exceeds 0.050V limit

            reading = BatteryReading(
                battery=pack_lifepo4,
                recorded_at=timestamp,
                voltage_v=voltage,
                current_a=current,
                temperature_c=temp,
                soc_percent=max(soc, Decimal("0.0")),
                power_kw=power,
                cell_voltage_delta=cell_delta,
                is_simulated=True,
            )
            readings_batch.append(reading)

        saved_readings = BatteryReading.objects.bulk_create(readings_batch)

        # 6. Seed Alert for the Injected Anomaly
        anomalous_reading = saved_readings[80]
        alert, created = BatteryAlert.objects.get_or_create(
            battery=pack_lifepo4,
            reading=anomalous_reading,
            alert_type="HIGH_CELL_VOLTAGE_DELTA",
            defaults={
                "severity": "WARNING",
                "occurred_at": anomalous_reading.recorded_at,
                "review_status": "NEW",
                "notes": "Cell voltage imbalance delta exceeded 50mV threshold (recorded 65mV).",
            }
        )

        self.stdout.write(self.style.SUCCESS(f"Created {len(saved_readings)} telemetry readings"))
        self.stdout.write(self.style.SUCCESS("Seeded anomaly alert for cell imbalance"))
        self.stdout.write(self.style.SUCCESS("Seeding process completed successfully."))