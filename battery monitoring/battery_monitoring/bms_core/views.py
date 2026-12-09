import csv
import io
import mimetypes
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework import generics, permissions
from rest_framework.views import APIView
from .serializers import RegisterSerializer

from django.contrib.auth.models import User
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from .permissions import BatteryAccessPermission, IsManagerOrSuperAdmin, get_user_role
from rest_framework_simplejwt.views import TokenObtainPairView
#from .serializers import RoleTokenObtainPairSerializer
from .models import (
    Battery,
    BatteryReading,
    BatteryAlert,
    OperatingLimit,
    BatteryModel,
    DataUploadBatch,
    UserProfile,
)
from .serializers import (
    BatterySerializer,
    BatteryReadingSerializer,
    BatteryAlertSerializer,
    BatteryModelSerializer,
    DataUploadBatchSerializer,
    CSVBatchUploadSerializer,
    LiveTelemetryBatchSerializer,
    RegisterSerializer,
    ManagedUserSerializer,
    RoleTokenObtainPairSerializer,
    )


class IsAdminUser(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        profile = getattr(request.user, 'profile', None)
        return bool(profile and profile.role == 'ADMIN')


def frontend_page(request, filename='index.html'):
    allowed_files = {
        'index.html',
        'register.html',
        'dashboard.html',
        'battery-types.html',
        'style.css',
        'app.js',
    }
    if filename not in allowed_files:
        raise Http404

    file_path = Path(settings.FRONTEND_DIR) / filename
    if not file_path.is_file():
        raise Http404

    content_type = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
    return FileResponse(file_path.open('rb'), content_type=content_type)


class BatteryModelViewSet(viewsets.ModelViewSet):
    queryset = BatteryModel.objects.all()
    serializer_class = BatteryModelSerializer


class BatteryViewSet(viewsets.ModelViewSet):
    permission_classes = [BatteryAccessPermission]
    # serializer_class = BatterySerializer

    def get_queryset(self):
        user = self.request.user
        role = get_user_role(user)

        if role == "SUPER_ADMIN":
            return Battery.objects.all()
        if role == "MANAGER":
            return Battery.objects.filter(manager=user)
        if role == "CUSTOMER":
            return Battery.objects.filter(customer=user)
        return Battery.objects.none()


class BatteryReadingViewSet(viewsets.ModelViewSet):
    queryset = BatteryReading.objects.select_related('battery').order_by('-recorded_at')
    serializer_class = BatteryReadingSerializer
    permission_classes = [BatteryAccessPermission]

    def get_queryset(self):
        """Scope telemetry by 3-tier RBAC role, then filter by battery ID or code."""
        queryset = super().get_queryset()
        user = self.request.user
        role = get_user_role(user)

        # 1. Enforce 3-tier RBAC visibility
        if role == "SUPER_ADMIN":
            pass
        elif role == "MANAGER":
            queryset = queryset.filter(battery__manager=user)
        elif role == "CUSTOMER":
            queryset = queryset.filter(battery__customer=user)
        else:
            return queryset.none()

        # 2. Keep your existing query parameter filters
        battery_code = self.request.query_params.get('battery_code')
        battery_id = self.request.query_params.get('battery_id')

        if battery_code:
            queryset = queryset.filter(battery__battery_code=battery_code)
        if battery_id:
            queryset = queryset.filter(battery_id=battery_id)
        return queryset

    def perform_create(self, serializer):
        reading = serializer.save()
        self._evaluate_operating_limits(reading)

    @action(detail=False, methods=['post'], url_path='ingest-live')
    def ingest_live(self, request):
        """Ingest a list of live telemetry readings from an external poller."""
        batch_serializer = LiveTelemetryBatchSerializer(data=request.data)
        batch_serializer.is_valid(raise_exception=True)
        readings = batch_serializer.validated_data['readings']

        created_readings = []
        with transaction.atomic():
            for reading_data in readings:
                reading_data['is_simulated'] = False
                reading = BatteryReading.objects.create(**reading_data)
                self._evaluate_operating_limits(reading)
                created_readings.append(reading)

        return Response(
            {
                'created': len(created_readings),
                'readings': BatteryReadingSerializer(created_readings, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )

    def _evaluate_operating_limits(self, reading):
        """Check reading values against OperatingLimit rules and log BatteryAlert if breached."""
        battery = reading.battery
        limits = OperatingLimit.objects.filter(model=battery.model)

        alerts_to_create = []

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
                        review_status="NEW",
                        notes=reason,
                    )
                )

        if alerts_to_create:
            BatteryAlert.objects.bulk_create(alerts_to_create)


class BatteryAlertViewSet(viewsets.ModelViewSet):
    queryset = BatteryAlert.objects.select_related('battery', 'reading').order_by('-occurred_at')
    serializer_class = BatteryAlertSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        status_param = self.request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(review_status=status_param.upper())
        return queryset


class DataUploadBatchViewSet(viewsets.ModelViewSet):
    queryset = DataUploadBatch.objects.select_related('battery', 'user').order_by('-uploaded_at')
    serializer_class = DataUploadBatchSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @action(detail=False, methods=['post'], url_path='upload-csv')
    def upload_csv(self, request):
        """Parse an uploaded CSV telemetry file, bulk-insert readings, and evaluate threshold limits."""
        upload_serializer = CSVBatchUploadSerializer(data=request.data)
        upload_serializer.is_valid(raise_exception=True)

        battery = upload_serializer.validated_data['battery']
        csv_file = upload_serializer.validated_data['file']

        if request.user and request.user.is_authenticated:
            uploader = request.user
        else:
            uploader = User.objects.filter(is_superuser=True).first() or User.objects.first()
            if not uploader:
                return Response(
                    {'detail': 'No user exists in the database to assign to this upload batch.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        raw_bytes = csv_file.read()
        try:
            decoded_file = raw_bytes.decode('utf-8-sig')
        except UnicodeDecodeError:
            return Response(
                {'detail': 'Invalid file encoding. Please upload a UTF-8 encoded CSV file.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        csv_file.seek(0)
        saved_rel_path = default_storage.save(f"uploads/bms_csv/{csv_file.name}", csv_file)

        reader = csv.DictReader(io.StringIO(decoded_file))
        required_columns = {'recorded_at', 'voltage_v', 'current_a', 'temperature_c', 'soc_percent'}
        if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
            batch = DataUploadBatch.objects.create(
                user=uploader,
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
            return Response(DataUploadBatchSerializer(batch).data, status=status.HTTP_400_BAD_REQUEST)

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
                user=uploader,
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

        batch_data = DataUploadBatchSerializer(batch).data
        batch_data['alerts_triggered'] = alerts_count
        http_status = status.HTTP_201_CREATED if successful_rows > 0 else status.HTTP_400_BAD_REQUEST
        return Response(batch_data, status=http_status)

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

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [IsAdminUser]


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = getattr(request.user, 'profile', None)
        return Response({
            'id': request.user.id,
            'username': request.user.username,
            'email': request.user.email,
            'role': profile.role if profile else 'TECHNICIAN',
            'is_active': request.user.is_active,
            'is_superuser': request.user.is_superuser,
        })


class AdminUserListCreateView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        users = User.objects.select_related('profile').all().order_by('-date_joined')
        data = []
        for user in users:
            profile = getattr(user, 'profile', None)
            data.append({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': profile.role if profile else 'TECHNICIAN',
                'is_active': user.is_active,
                'is_superuser': user.is_superuser,
                'date_joined': user.date_joined,
            })
        return Response(data)

    def post(self, request):
        username = str(request.data.get('username', '')).strip()
        email = str(request.data.get('email', '')).strip()
        password = str(request.data.get('password', '')).strip()
        role = str(request.data.get('role', 'TECHNICIAN')).upper()

        if not username or not password:
            return Response({'detail': 'Username and password are required.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(password) < 6:
            return Response({'detail': 'Password must be at least 6 characters.'}, status=status.HTTP_400_BAD_REQUEST)
        if role not in ('TECHNICIAN', 'ENGINEER', 'ADMIN'):
            return Response({'detail': 'Invalid role.'}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(username=username).exists():
            return Response({'detail': 'Username already exists.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            is_active=True,
        )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role
        profile.save(update_fields=['role'])

        return Response({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': role,
            'is_active': True,
        }, status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminUser]

    def patch(self, request, user_id):
        user = generics.get_object_or_404(User.objects.select_related('profile'), id=user_id)

        if 'is_active' in request.data:
            if user.is_superuser:
                return Response({'detail': 'The superuser account cannot be disabled.'},
                                status=status.HTTP_400_BAD_REQUEST)
            user.is_active = bool(request.data['is_active'])
            user.save(update_fields=['is_active'])

        if 'role' in request.data:
            role = str(request.data['role']).upper()
            if role not in ('TECHNICIAN', 'ENGINEER', 'ADMIN'):
                return Response({'detail': 'Invalid role.'}, status=status.HTTP_400_BAD_REQUEST)
            if user.is_superuser:
                role = 'ADMIN'
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = role
            profile.save(update_fields=['role'])

        profile = getattr(user, 'profile', None)
        return Response({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': profile.role if profile else 'TECHNICIAN',
            'is_active': user.is_active,
            'is_superuser': user.is_superuser,
        })


class BatteryDashboardDataView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, battery_id):
        battery = generics.get_object_or_404(Battery.objects.select_related('model'), id=battery_id)
        readings_qs = BatteryReading.objects.filter(battery=battery).order_by('-recorded_at')[:100]
        readings = list(reversed(readings_qs))
        alerts = BatteryAlert.objects.filter(battery=battery).order_by('-occurred_at')[:20]

        return Response({
            'battery': BatterySerializer(battery).data,
            'readings': BatteryReadingSerializer(readings, many=True).data,
            'alerts': BatteryAlertSerializer(alerts, many=True).data,
        })

class UserManagementViewSet(viewsets.ModelViewSet):
    serializer_class = ManagedUserSerializer
    permission_classes = [IsManagerOrSuperAdmin]

    def get_queryset(self):
        user = self.request.user
        role = get_user_role(user)

        if role == "SUPER_ADMIN":
            return User.objects.select_related("profile").all()
        if role == "MANAGER":
            return User.objects.select_related("profile").filter(
                profile__role="CUSTOMER",
                profile__managed_by=user,
            )
        return User.objects.none()

class RoleTokenObtainPairView(TokenObtainPairView):
    serializer_class = RoleTokenObtainPairSerializer