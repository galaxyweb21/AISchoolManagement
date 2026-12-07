from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.role == "ADMIN"


class IsSelfOrAdmin(BasePermission):
    """Object-level: allow user to edit their own record, admin can edit all."""
    def has_object_permission(self, request, view, obj):
        if request.user.role == "ADMIN":
            return True
        target = getattr(obj, "user", obj)
        return target == request.user