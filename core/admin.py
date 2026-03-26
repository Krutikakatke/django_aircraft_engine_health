from django.contrib import admin

from .models import UserAccessRequest


@admin.register(UserAccessRequest)
class UserAccessRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "admin_approved", "approved_at", "created_at")
    list_filter = ("role", "admin_approved", "created_at")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
