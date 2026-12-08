from django.contrib import admin
from .models import (
    BatteryModel,
    Battery,
    OperatingLimit,
    DataUploadBatch,
    BatteryReading,
    BatteryAlert,
    UserProfile,
    AuditLog,
    TechnicalDocument,
    DocumentChunk,
    AIQueryLog,
)

@admin.register(BatteryModel)
class BatteryModelAdmin(admin.ModelAdmin):
    list_display = ('manufacturer', 'model_name', 'chemistry')
    search_fields = ('manufacturer', 'model_name', 'chemistry')

@admin.register(Battery)
class BatteryAdmin(admin.ModelAdmin):
    list_display = (
        "battery_code",
        "model",
        "location",
        "status",
        "manager",
        "customer",
        "commissioned_date",
    )
    list_filter = ("status", "model", "manager")
    search_fields = ("battery_code", "location", "manager__username", "customer__username")

@admin.register(OperatingLimit)
class OperatingLimitAdmin(admin.ModelAdmin):
    list_display = ('model', 'metric', 'min_value', 'max_value', 'operating_state', 'severity')
    list_filter = ('severity', 'operating_state', 'metric')

@admin.register(BatteryReading)
class BatteryReadingAdmin(admin.ModelAdmin):
    list_display = ('battery', 'recorded_at', 'voltage_v', 'current_a', 'temperature_c', 'soc_percent', 'is_simulated')
    list_filter = ('is_simulated', 'battery')
    date_hierarchy = 'recorded_at'

@admin.register(BatteryAlert)
class BatteryAlertAdmin(admin.ModelAdmin):
    list_display = ('battery', 'alert_type', 'severity', 'occurred_at', 'review_status', 'resolved_by')
    list_filter = ('severity', 'review_status', 'alert_type')



@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "managed_by")
    list_filter = ("role",)
    search_fields = ("user__username", "user__email", "managed_by__username")

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action_type', 'resource_type', 'resource_id', 'ip_address')
    list_filter = ('action_type', 'resource_type')

@admin.register(TechnicalDocument)
class TechnicalDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'model', 'revision', 'is_approved', 'uploaded_at')
    list_filter = ('is_approved', 'model')

@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ('document', 'page_number', 'section_title', 'chunk_index')
    search_fields = ('section_title', 'chunk_text')

@admin.register(AIQueryLog)
class AIQueryLogAdmin(admin.ModelAdmin):
    list_display = ('asked_at', 'user', 'response_status', 'latency_ms')
    list_filter = ('response_status',)

import csv
import io
from decimal import Decimal, InvalidOperation

from django import forms
from django.contrib import admin, messages
from django.core.files.storage import default_storage
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import path
from django.utils.dateparse import parse_datetime

from .models import (
    BatteryModel,
    Battery,
    BatteryReading,
    BatteryAlert,
    OperatingLimit,
    DataUploadBatch,
)


class AdminCSVUploadForm(forms.Form):
    battery = forms.ModelChoiceField(
        queryset=Battery.objects.select_related('model').all(),
        empty_label="-- Select Battery Pack --",
    )
    csv_file = forms.FileField(label="CSV Telemetry File")


@admin.register(DataUploadBatch)
class DataUploadBatchAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'file_name',
        'battery',
        'user',
        'total_rows',
        'successful_rows',
        'failed_rows',
        'status',
        'uploaded_at',
    )
    list_filter = ('status', 'battery')
    readonly_fields = (
        'user',
        'file_name',
        'file_path',
        'total_rows',
        'successful_rows',
        'failed_rows',
        'error_summary',
        'status',
        'uploaded_at',
    )
    change_list_template = "admin/bms_core/datauploadbatch/change_list.html"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'upload-csv/',
                self.admin_site.admin_view(self.upload_csv_view),
                name='bms_core_datauploadbatch_upload_csv',
            ),
        ]
        return custom_urls + urls

    def upload_csv_view(self, request):
        if request.method == 'POST':
            form = AdminCSVUploadForm(request.POST, request.FILES)
            if form.is_valid():
                battery = form.cleaned_data['battery']
                csv_file = form.cleaned_data['csv_file']

                if not csv_file.name.lower().endswith('.csv'):
                    messages.error(request, "Only .csv files are supported.")
                    return redirect('.')

                raw_bytes = csv_file.read()
                try:
                    decoded_file = raw_bytes.decode('utf-8-sig')
                except UnicodeDecodeError:
                    messages.error(request, "Invalid encoding. Please upload a UTF-8 CSV file.")
                    return redirect('.')

                csv_file.seek(0)
                saved_rel_path = default_storage.save(f"uploads/bms_csv/{csv_file.name}", csv_file)

                reader = csv.DictReader(io.StringIO(decoded_file))
                required_columns = {'recorded_at', 'voltage_v', 'current_a', 'temperature_c', 'soc_percent'}

                if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
                    DataUploadBatch.objects.create(
                        user=request.user,
                        battery=battery,
                        file_name=csv_file.name,
                        file_path=saved_rel_path,
                        status='FAILED',
                        error_summary={
                            'message': 'Missing required CSV columns.',
                            'required': sorted(list(required_columns)),
                            'found': reader.fieldnames or [],
                        },
                    )
                    messages.error(request, f"Missing required CSV columns. Found: {reader.fieldnames}")
                    return redirect('admin:bms_core_datauploadbatch_changelist')

                readings_to_create = []
                row_errors = []
                total_rows = 0

                for line_num, row in enumerate(reader, start=2):
                    total_rows += 1
                    try:
                        recorded_at = parse_datetime(row['recorded_at'].strip())
                        if recorded_at is None:
                            raise ValueError(f"Invalid ISO timestamp '{row['recorded_at']}'")

                        voltage = Decimal(row['voltage_v'].strip())
                        current = Decimal(row['current_a'].strip())
                        temperature = Decimal(row['temperature_c'].strip())
                        soc = Decimal(row['soc_percent'].strip())

                        raw_power = row.get('power_kw', '').strip()
                        power = Decimal(raw_power) if raw_power else round((voltage * current) / Decimal('1000'), 2)

                        raw_delta = row.get('cell_voltage_delta', '').strip()
                        cell_delta = Decimal(raw_delta) if raw_delta else None

                        readings_to_create.append(
                            BatteryReading(
                                battery=battery,
                                recorded_at=recorded_at,
                                voltage_v=voltage,
                                current_a=current,
                                temperature_c=temperature,
                                soc_percent=soc,
                                power_kw=power,
                                cell_voltage_delta=cell_delta,
                                is_simulated=False,
                            )
                        )
                    except (InvalidOperation, ValueError, KeyError) as exc:
                        row_errors.append({'row': line_num, 'error': str(exc)})

                successful_rows = len(readings_to_create)
                failed_rows = len(row_errors)
                batch_status = 'PROCESSED' if successful_rows > 0 else 'FAILED'

                with transaction.atomic():
                    batch = DataUploadBatch.objects.create(
                        user=request.user,
                        battery=battery,
                        file_name=csv_file.name,
                        file_path=saved_rel_path,
                        total_rows=total_rows,
                        successful_rows=successful_rows,
                        failed_rows=failed_rows,
                        error_summary={'errors': row_errors[:50]} if row_errors else None,
                        status=batch_status,
                    )

                    alerts_count = 0
                    if readings_to_create:
                        for r in readings_to_create:
                            r.upload_batch = batch
                        created_readings = BatteryReading.objects.bulk_create(readings_to_create)
                        alerts_count = self._evaluate_batch_limits(battery, created_readings)

                if successful_rows > 0:
                    messages.success(
                        request,
                        f"Imported {successful_rows}/{total_rows} rows from '{csv_file.name}' "
                        f"({alerts_count} threshold alerts triggered)."
                    )
                else:
                    messages.error(request, f"Import failed for '{csv_file.name}'. Check error_summary in the batch record.")

                return redirect('admin:bms_core_datauploadbatch_changelist')
        else:
            form = AdminCSVUploadForm()

        context = {
            **self.admin_site.each_context(request),
            'title': 'Upload CSV Telemetry Batch',
            'form': form,
        }
        return render(request, 'admin/bms_core/datauploadbatch/upload_csv.html', context)

    def _evaluate_batch_limits(self, battery, readings):
        limits = list(OperatingLimit.objects.filter(model=battery.model))
        if not limits:
            return 0

        alerts_to_create = []
        for reading in readings:
            for limit in limits:
                val = None
                if limit.metric == 'VOLTAGE':
                    val = reading.voltage_v
                elif limit.metric == 'CURRENT':
                    val = reading.current_a
                elif limit.metric == 'TEMPERATURE':
                    val = reading.temperature_c
                elif limit.metric == 'CELL_DELTA':
                    val = reading.cell_voltage_delta

                if val is None:
                    continue

                breached = False
                reason = ""
                if limit.max_value is not None and val > limit.max_value:
                    breached = True
                    reason = f"{limit.metric} exceeded max threshold ({val} > {limit.max_value})"
                elif limit.min_value is not None and val < limit.min_value:
                    breached = True
                    reason = f"{limit.metric} dropped below min threshold ({val} < {limit.min_value})"

                if breached:
                    alerts_to_create.append(
                        BatteryAlert(
                            battery=battery,
                            reading=reading,
                            alert_type=f"THRESHOLD_BREACH_{limit.metric}",
                            severity=limit.severity,
                            occurred_at=reading.recorded_at,
                            review_status='NEW',
                            notes=reason,
                        )
                    )

        if alerts_to_create:
            BatteryAlert.objects.bulk_create(alerts_to_create)
        return len(alerts_to_create)