from django.contrib import admin

from .models import Facility, Room, RoomImage, RoomType


class FixedInventoryAdmin(admin.ModelAdmin):
    """Kamar dan tipe kamar hotel bersifat TETAP: tidak boleh ditambah/dihapus (juga lewat Django admin)."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Facility)
admin.site.register(RoomType, FixedInventoryAdmin)
admin.site.register(Room, FixedInventoryAdmin)
admin.site.register(RoomImage)
