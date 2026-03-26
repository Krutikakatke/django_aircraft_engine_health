from django.contrib.auth.models import User
from django.db import models


class UserAccessRequest(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    ROLE_CHOICES = [
        ("Operator", "Operator"),
        ("Engineer", "Engineer"),
        ("Analyst", "Analyst"),
        ("Supervisor", "Supervisor"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="access_request")
    role = models.CharField(max_length=32, choices=ROLE_CHOICES)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING)
    admin_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.role}"
