from rest_framework.permissions import BasePermission

from .models import Role


class _RolePermission(BasePermission):
    roles: tuple = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role in self.roles)


class IsCustomer(_RolePermission):
    roles = (Role.CUSTOMER,)


class IsReceptionist(_RolePermission):
    roles = (Role.RECEPTIONIST,)


class IsAdminRole(_RolePermission):
    roles = (Role.ADMIN,)


class IsStaffRole(_RolePermission):
    """Receptionist atau Admin."""

    roles = (Role.RECEPTIONIST, Role.ADMIN)
