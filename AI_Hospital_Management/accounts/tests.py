from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from core.permissions import IsAdminRole, IsDoctor, IsStaffRole

User = get_user_model()


class RolePermissionTests(TestCase):
    """core.permissions gates DRF views by role - these are the load-bearing
    checks that keep e.g. a receptionist out of admin-only endpoints."""

    def setUp(self):
        self.factory = RequestFactory()
        self.admin = User.objects.create_user(username="admin1", password="x", role=User.Role.ADMIN)
        self.doctor = User.objects.create_user(username="doc1", password="x", role=User.Role.DOCTOR)
        self.receptionist = User.objects.create_user(
            username="front_desk", password="x", role=User.Role.RECEPTIONIST
        )

    def _request_as(self, user):
        request = self.factory.get("/")
        request.user = user
        return request

    def test_admin_role_permission_allows_only_admins(self):
        perm = IsAdminRole()
        self.assertTrue(perm.has_permission(self._request_as(self.admin), None))
        self.assertFalse(perm.has_permission(self._request_as(self.doctor), None))

    def test_doctor_role_permission(self):
        perm = IsDoctor()
        self.assertTrue(perm.has_permission(self._request_as(self.doctor), None))
        self.assertFalse(perm.has_permission(self._request_as(self.receptionist), None))

    def test_staff_role_permission_excludes_patients(self):
        perm = IsStaffRole()
        patient_user = User.objects.create_user(username="pat1", password="x", role=User.Role.PATIENT)
        self.assertTrue(perm.has_permission(self._request_as(self.receptionist), None))
        self.assertFalse(perm.has_permission(self._request_as(patient_user), None))

    def test_unauthenticated_request_is_never_permitted(self):
        from django.contrib.auth.models import AnonymousUser
        request = self.factory.get("/")
        request.user = AnonymousUser()
        self.assertFalse(IsStaffRole().has_permission(request, None))


class UserModelTests(TestCase):
    def test_default_role_is_patient(self):
        user = User.objects.create_user(username="newbie", password="x")
        self.assertEqual(user.role, User.Role.PATIENT)

    def test_str_includes_role(self):
        user = User.objects.create_user(username="doc2", password="x", role=User.Role.DOCTOR, first_name="Greg")
        self.assertIn("DOCTOR", str(user))
