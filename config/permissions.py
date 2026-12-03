from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Object-level permission: anyone authenticated can read a profile,
    but only the profile's owner can modify or delete it.
    """

    def has_object_permission(self, request, view, obj):
        # Read-only methods (GET, HEAD, OPTIONS) are always allowed
        if request.method in permissions.SAFE_METHODS:
            return True
        # Write methods are restricted to the owner
        return obj.user == request.user