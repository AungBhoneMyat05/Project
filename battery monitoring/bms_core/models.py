from django.db import models
from django.contrib.auth.models import User
from pgvector.django import VectorField

# ==========================================
# PAGE 1: CORE BATTERY MONITORING SCHEMA
# ==========================================

class BatteryModel(models.Model):
    """Corresponds to BATTERY_MODEL"""
    manufacturer = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)
    chemistry = models.CharField(max_length=50)  # e.g., 'LiFePO4', 'Lead-Acid'
    nominal_voltage_v = models.DecimalField(max_digits=8, decimal_places=2)
    capacity_ah = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'battery_model'

    def __str__(self):
        return f"{self.manufacturer} {self.model_name} ({self.chemistry})"


class Battery(models.Model):
    battery_code = models.CharField(max_length=50, unique=True)
    model = models.ForeignKey(BatteryModel, on_delete=models.PROTECT, related_name="batteries")
    location = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, default="ACTIVE")
    commissioned_date = models.DateField(null=True, blank=True)

    # 3-Tier RBAC ownership links
    manager = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_batteries",
        limit_choices_to={"profile__role": "MANAGER"},
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_batteries",
        limit_choices_to={"profile__role": "CUSTOMER"},
    )

    def __str__(self):
        return self.battery_code


class OperatingLimit(models.Model):
    """Corresponds to OPERATING_LIMIT"""
    model = models.ForeignKey(BatteryModel, on_delete=models.CASCADE, related_name='limits')
    metric = models.CharField(max_length=50)  # e.g., 'VOLTAGE_MAX', 'TEMP_MAX'
    min_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    operating_state = models.CharField(max_length=50)  # e.g., 'CHARGING', 'DISCHARGING', 'IDLE'
    approved_source = models.CharField(max_length=200)
    severity = models.CharField(max_length=20, default='WARNING')  # 'WARNING', 'CRITICAL'
    duration_seconds = models.IntegerField(default=0)

    class Meta:
        db_table = 'operating_limit'


class DataUploadBatch(models.Model):
    """Corresponds to DATA_UPLOAD_BATCH"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='upload_batches')
    battery = models.ForeignKey(Battery, on_delete=models.SET_NULL, null=True, blank=True, related_name='upload_batches')
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    total_rows = models.IntegerField(default=0)
    successful_rows = models.IntegerField(default=0)
    failed_rows = models.IntegerField(default=0)
    error_summary = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=30, default='PENDING')  # 'PENDING', 'PROCESSED', 'FAILED'
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'data_upload_batch'


class BatteryReading(models.Model):
    """Corresponds to BATTERY_READING"""
    battery = models.ForeignKey(Battery, on_delete=models.CASCADE, related_name='readings')
    upload_batch = models.ForeignKey(DataUploadBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name='readings')
    recorded_at = models.DateTimeField()
    voltage_v = models.DecimalField(max_digits=8, decimal_places=2)
    current_a = models.DecimalField(max_digits=8, decimal_places=2)
    temperature_c = models.DecimalField(max_digits=6, decimal_places=2)
    soc_percent = models.DecimalField(max_digits=5, decimal_places=2)
    power_kw = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    cell_voltage_delta = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    is_simulated = models.BooleanField(default=False)

    class Meta:
        db_table = 'battery_reading'
        indexes = [
            # High-performance compound index for time-series dashboard charts
            models.Index(fields=['battery', '-recorded_at']),
        ]


class BatteryAlert(models.Model):
    """Corresponds to BATTERY_ALERT"""
    battery = models.ForeignKey(Battery, on_delete=models.CASCADE, related_name='alerts')
    reading = models.ForeignKey(BatteryReading, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    alert_type = models.CharField(max_length=100)
    severity = models.CharField(max_length=20)  # 'INFO', 'WARNING', 'CRITICAL'
    occurred_at = models.DateTimeField()
    review_status = models.CharField(max_length=30, default='NEW')  # 'NEW', 'UNDER_INVESTIGATION', 'RESOLVED'
    notes = models.TextField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_alerts')

    class Meta:
        db_table = 'battery_alert'


# ==========================================
# PAGE 2: USERS, AUDIT, & AI/RAG SCHEMA
# ==========================================

class UserProfile(models.Model):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin (BAS)"
        MANAGER = "MANAGER", "Manager"
        CUSTOMER = "CUSTOMER", "Customer"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    managed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_customers",
        limit_choices_to={"profile__role": Role.MANAGER},
    )

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class AuditLog(models.Model):
    """Corresponds to AUDIT_LOG"""
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action_type = models.CharField(max_length=100)
    resource_type = models.CharField(max_length=100)  # e.g., 'BATTERY_ALERT', 'DATA_UPLOAD_BATCH'
    resource_id = models.BigIntegerField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'audit_log'


class TechnicalDocument(models.Model):
    """Corresponds to TECHNICAL_DOCUMENT"""
    model = models.ForeignKey(BatteryModel, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    title = models.CharField(max_length=255)
    revision = models.CharField(max_length=50)
    file_path = models.CharField(max_length=500)
    is_approved = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'technical_document'


class DocumentChunk(models.Model):
    """Corresponds to DOCUMENT_CHUNK with pgvector support"""
    document = models.ForeignKey(TechnicalDocument, on_delete=models.CASCADE, related_name='chunks')
    page_number = models.IntegerField()
    section_title = models.CharField(max_length=255, null=True, blank=True)
    chunk_text = models.TextField()
    chunk_index = models.IntegerField()
    #embedding = VectorField(dimensions=1536)  # Default for OpenAI/standard embedding dimensions
    embedding = models.JSONField(null=True, blank=True)
    class Meta:
        db_table = 'document_chunk'


class AIQueryLog(models.Model):
    """Corresponds to AI_QUERY_LOG"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_queries')
    alert = models.ForeignKey(BatteryAlert, on_delete=models.SET_NULL, null=True, blank=True, related_name='ai_queries')
    asked_at = models.DateTimeField(auto_now_add=True)
    question_redacted = models.TextField()
    response_text = models.TextField(null=True, blank=True)
    response_status = models.CharField(max_length=50)
    source_ids = models.JSONField(null=True, blank=True)  # Array of chunk IDs cited
    latency_ms = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = 'ai_query_log'