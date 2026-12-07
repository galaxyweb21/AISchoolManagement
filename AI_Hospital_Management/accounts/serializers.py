from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import DoctorProfile, NurseProfile, PatientProfile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "first_name", "last_name",
            "role", "phone", "employee_id", "is_active", "password",
        )
        read_only_fields = ("id",)

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class DoctorProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )

    class Meta:
        model = DoctorProfile
        fields = (
            "id", "user", "user_id", "specialization", "license_number",
            "years_of_experience", "consultation_fee", "bio",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class NurseProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )

    class Meta:
        model = NurseProfile
        fields = ("id", "user", "user_id", "department", "license_number",
                  "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class PatientProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )

    class Meta:
        model = PatientProfile
        fields = (
            "id", "user", "user_id", "blood_group", "allergies",
            "emergency_contact_name", "emergency_contact_phone",
            "insurance_provider", "insurance_number",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")