from django.contrib.auth.tokens import PasswordResetTokenGenerator


class AccountActivationTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}{timestamp}{user.is_active}"


class AdminApprovalTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        request = getattr(user, "access_request", None)
        approved = request.admin_approved if request else False
        return f"{user.pk}{timestamp}{approved}"


account_activation_token = AccountActivationTokenGenerator()
admin_approval_token = AdminApprovalTokenGenerator()
