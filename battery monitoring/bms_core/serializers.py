from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .permissions import get_user_role
from rest_framework import serializers
from .models import (
    BatteryModel,
    Battery,
    BatteryReading,
    BatteryAlert,
    OperatingLimit,
    DataUploadBatch,
    UserProfile,
)
from django.contrib.auth.models import User
class BatteryModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = BatteryModel
        fields = '__all__'


class BatterySerializer(serializers.ModelSerializer):
    model_details = BatteryModelSerializer(source='model', read_only=True)

    class Meta:
        model = Battery
        fields = ['id', 'battery_code', 'model', 'model_details', 'location', 'status', 'commissioned_date', 'created_at']


class BatteryReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = BatteryReading
        fields = [
            'id',
            'battery',
            'upload_batch',
            'recorded_at',
            'voltage_v',
            'current_a',
            'temperature_c',
            'soc_percent',
            'power_kw',
            'cell_voltage_delta',
            'is_simulated',
        ]

    def validate(self, data):
        # Auto-compute power_kw if not explicitly sent: Power (kW) = (V * A) / 1000
        if data.get('power_kw') is None and data.get('voltage_v') is not None and data.get('current_a') is not None:
            data['power_kw'] = round((data['voltage_v'] * data['current_a']) / 1000, 2)
        return data


class BatteryAlertSerializer(serializers.ModelSerializer):
    battery_code = serializers.CharField(source='battery.battery_code', read_only=True)

    class Meta:
        model = BatteryAlert
        fields = [
            'id',
            'battery',
            'battery_code',
            'reading',
            'alert_type',
            'severity',
            'occurred_at',
            'review_status',
            'notes',
            'resolved_at',
            'resolved_by',
        ]

class DataUploadBatchSerializer(serializers.ModelSerializer):
    battery_code = serializers.CharField(source='battery.battery_code', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = DataUploadBatch
        fields = [
            'id',
            'user',
            'username',
            'battery',
            'battery_code',
            'file_name',
            'file_path',
            'total_rows',
            'successful_rows',
            'failed_rows',
            'error_summary',
            'status',
            'uploaded_at',
        ]
        read_only_fields = [
            'id',
            'file_path',
            'total_rows',
            'successful_rows',
            'failed_rows',
            'error_summary',
            'status',
            'uploaded_at',
        ]


class CSVBatchUploadSerializer(serializers.Serializer):
    battery = serializers.PrimaryKeyRelatedField(queryset=Battery.objects.all())
    file = serializers.FileField()

    def validate_file(self, value):
        if not value.name.lower().endswith('.csv'):
            raise serializers.ValidationError("Only .csv files are supported.")
        return value


class LiveTelemetryBatchSerializer(serializers.Serializer):
    readings = BatteryReadingSerializer(many=True)

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    role = serializers.ChoiceField(
        choices=['TECHNICIAN', 'ENGINEER', 'ADMIN'],
        default='TECHNICIAN',
        required=False
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'role']

    def create(self, validated_data):
        role = validated_data.pop('role', 'TECHNICIAN')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password']
        )
        UserProfile.objects.create(user=user, role=role)
        return user

class ManagedUserSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=UserProfile.Role.choices, required=False)
    password = serializers.CharField(write_only=True, required=True)
    managed_by = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(profile__role="MANAGER"),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "role", "managed_by"]

    def create(self, validated_data):
        request_user = self.context["request"].user
        requester_role = get_user_role(request_user)
        password = validated_data.pop("password")

        # Prevent privilege escalation: Managers can ONLY create Customers linked to themselves
        if requester_role == "MANAGER":
            role = UserProfile.Role.CUSTOMER
            managed_by = request_user
        else:
            role = validated_data.pop("role", UserProfile.Role.CUSTOMER)
            managed_by = validated_data.pop("managed_by", None)

        user = User.objects.create_user(password=password, **validated_data)
        UserProfile.objects.update_or_create(
            user=user,
            defaults={"role": role, "managed_by": managed_by},
        )
        return user

class RoleTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["username"] = self.user.username
        data["role"] = get_user_role(self.user)
        return data