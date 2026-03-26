from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from functools import wraps

from .forms import RegistrationForm
from .models import UserAccessRequest
from .tokens import account_activation_token, admin_approval_token
from .utils import analyze_telemetry, get_prediction_warning

# GLOBAL VARIABLE (temporary storage)
latest_data = {}


def build_shell_context(request, active_page, extra_context=None):
    access_request = getattr(request.user, "access_request", None) if request.user.is_authenticated else None
    full_name = request.user.get_full_name().strip() if request.user.is_authenticated else ""

    context = {
        "active_page": active_page,
        "app_nav_items": [
            {"label": "Engine Telemetry", "url_name": "dashboard", "icon": "analytics", "key": "dashboard"},
            {"label": "Maintenance Logs", "url_name": "maintenance", "icon": "build", "key": "maintenance"},
            {"label": "Fleet Status", "url_name": "fleet", "icon": "flight", "key": "fleet"},
            {"label": "System Health", "url_name": "health", "icon": "monitor_heart", "key": "health"},
        ],
        "profile_name": full_name or request.user.username if request.user.is_authenticated else "",
        "profile_email": request.user.email if request.user.is_authenticated else "",
        "profile_role": access_request.role if access_request else ("Super Admin" if getattr(request.user, "is_superuser", False) else "Crew Member"),
        "profile_status": access_request.get_status_display() if access_request else ("Privileged" if getattr(request.user, "is_superuser", False) else "Active"),
        "is_superadmin": bool(request.user.is_authenticated and request.user.is_superuser),
    }

    if extra_context:
        context.update(extra_context)

    return context


def superadmin_required(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not request.user.is_superuser:
            return HttpResponseForbidden("Only superadmins can access this panel.")
        return view_func(request, *args, **kwargs)

    return wrapped_view


def login_view(request):
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            access_request = getattr(user, "access_request", None)
            if access_request and access_request.status == UserAccessRequest.STATUS_REJECTED:
                return render(
                    request,
                    "core/login.html",
                    {"error": "Your access request was rejected. Please contact the superadmin for a new request."},
                )
            login(request, user)
            return redirect('/dashboard/')
        else:
            inactive_user = User.objects.filter(username=username, is_active=False).first()
            if inactive_user and inactive_user.check_password(password):
                return render(
                    request,
                    'core/login.html',
                    {'error': 'Your account is not active yet. Please check your email and use the activation link.'},
                )
            return render(request, 'core/login.html', {'error': 'Invalid username or password'})

    return render(request, 'core/login.html')


def register_view(request):
    context = {"form_data": {}, "role_choices": RegistrationForm.base_fields["role"].choices}

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        context["form_data"] = request.POST

        if form.is_valid():
            email = form.cleaned_data["email"]
            first_name = form.cleaned_data["first_name"].strip()
            last_name = form.cleaned_data["last_name"].strip()
            role = form.cleaned_data["role"]

            with transaction.atomic():
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=form.cleaned_data["password1"],
                    first_name=first_name,
                    last_name=last_name,
                    is_active=False,
                )

                access_request = UserAccessRequest.objects.create(
                    user=user,
                    role=role,
                )

            current_site = get_current_site(request)
            admin_recipients = list(
                User.objects.filter(is_superuser=True)
                .exclude(email="")
                .values_list("email", flat=True)
            )
            if not admin_recipients:
                admin_recipients = [settings.DEFAULT_FROM_EMAIL]

            approval_message = render_to_string(
                "core/admin_approval_email.html",
                {
                    "user": user,
                    "access_request": access_request,
                    "domain": current_site.domain,
                    "protocol": "https" if request.is_secure() else "http",
                    "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                    "token": admin_approval_token.make_token(user),
                    "site_name": "AERO_CORE",
                },
            )

            send_mail(
                "New AERO_CORE access request awaiting approval",
                "",
                settings.DEFAULT_FROM_EMAIL,
                admin_recipients,
                html_message=approval_message,
                fail_silently=False,
            )

            return render(
                request,
                "core/registration_pending.html",
                {"email": email},
            )

        context["error"] = "Please correct the highlighted details and try again."
        context["field_errors"] = {
            field: [str(error) for error in errors]
            for field, errors in form.errors.items()
        }
        context["non_field_errors"] = context["field_errors"].get("__all__", [])

    return render(request, "core/register.html", context)


def approve_access_request(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
        access_request = user.access_request
    except (TypeError, ValueError, OverflowError, User.DoesNotExist, UserAccessRequest.DoesNotExist):
        user = None
        access_request = None

    if (
        user is None
        or access_request is None
        or not admin_approval_token.check_token(user, token)
    ):
        return render(request, "core/admin_approval_result.html", {"success": False, "already_approved": False})

    if access_request.admin_approved:
        return render(request, "core/admin_approval_result.html", {"success": True, "already_approved": True, "user_email": user.email})

    access_request.admin_approved = True
    access_request.status = UserAccessRequest.STATUS_APPROVED
    access_request.approved_at = timezone.now()
    access_request.reviewed_at = timezone.now()
    access_request.save(update_fields=["admin_approved", "status", "approved_at", "reviewed_at"])

    approval_mail = render_to_string(
        "core/account_activation_email.html",
        {
            "user": user,
            "domain": request.get_host(),
            "protocol": "https" if request.is_secure() else "http",
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": account_activation_token.make_token(user),
            "role": access_request.role,
            "site_name": "AERO_CORE",
        },
    )

    send_mail(
        "Your AERO_CORE access request was approved",
        "",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        html_message=approval_mail,
        fail_silently=False,
    )

    return render(
        request,
        "core/admin_approval_result.html",
        {"success": True, "already_approved": False, "user_email": user.email},
    )


def activate_account(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    access_request = getattr(user, "access_request", None) if user is not None else None

    if (
        user is not None
        and access_request is not None
        and access_request.admin_approved
        and account_activation_token.check_token(user, token)
    ):
        user.is_active = True
        user.save(update_fields=["is_active"])
        return render(request, "core/activation_result.html", {"success": True})

    return render(request, "core/activation_result.html", {"success": False})


@login_required
def dashboard(request):
    global latest_data
    context = dict(latest_data)
    warning = get_prediction_warning()

    if warning:
        context["warning"] = warning

    if request.method == "POST":
        file = request.FILES.get('file')

        if file:
            try:
                latest_data = analyze_telemetry(file)
                latest_data["processed_at"] = timezone.now()
                latest_data["uploaded_filename"] = getattr(file, "name", "telemetry.csv")
                context.update(latest_data)
                if warning:
                    context["warning"] = warning
            except Exception as exc:
                context["error"] = str(exc)

    context = build_shell_context(request, "dashboard", context)
    return render(request, "core/dashboard.html", context)


@login_required
def fleet(request):
    context = build_shell_context(request, "fleet", latest_data)
    return render(request, "core/fleet.html", context)


@login_required
def maintenance(request):
    context = build_shell_context(request, "maintenance", latest_data)
    return render(request, "core/maintenance.html", context)


@login_required
def health(request):
    context = build_shell_context(request, "health", latest_data)
    return render(request, "core/health.html", context)


@login_required
@superadmin_required
def access_requests(request):
    pending_requests = UserAccessRequest.objects.select_related("user").filter(
        status=UserAccessRequest.STATUS_PENDING
    ).order_by("-created_at")
    recent_requests = UserAccessRequest.objects.select_related("user").exclude(
        status=UserAccessRequest.STATUS_PENDING
    ).order_by("-reviewed_at", "-created_at")[:6]
    status_counts = {
        row["status"]: row["total"]
        for row in UserAccessRequest.objects.values("status").annotate(total=Count("id"))
    }

    context = build_shell_context(
        request,
        "access_requests",
        {
            "pending_requests": pending_requests,
            "recent_requests": recent_requests,
            "pending_count": status_counts.get(UserAccessRequest.STATUS_PENDING, 0),
            "approved_count": status_counts.get(UserAccessRequest.STATUS_APPROVED, 0),
            "rejected_count": status_counts.get(UserAccessRequest.STATUS_REJECTED, 0),
        },
    )
    return render(request, "core/access_requests.html", context)


@login_required
@superadmin_required
def review_access_request(request, request_id, decision):
    if request.method != "POST":
        return redirect("access_requests")

    access_request = UserAccessRequest.objects.select_related("user").filter(pk=request_id).first()
    if access_request is None:
        messages.error(request, "That access request no longer exists.")
        return redirect("access_requests")

    if access_request.status != UserAccessRequest.STATUS_PENDING:
        messages.info(request, "This access request has already been reviewed.")
        return redirect("access_requests")

    if decision == "approve":
        access_request.admin_approved = True
        access_request.status = UserAccessRequest.STATUS_APPROVED
        access_request.approved_at = timezone.now()
        access_request.reviewed_at = access_request.approved_at
        access_request.save(update_fields=["admin_approved", "status", "approved_at", "reviewed_at"])

        approval_mail = render_to_string(
            "core/account_activation_email.html",
            {
                "user": access_request.user,
                "domain": request.get_host(),
                "protocol": "https" if request.is_secure() else "http",
                "uid": urlsafe_base64_encode(force_bytes(access_request.user.pk)),
                "token": account_activation_token.make_token(access_request.user),
                "role": access_request.role,
                "site_name": "AERO_CORE",
            },
        )

        send_mail(
            "Your AERO_CORE access request was approved",
            "",
            settings.DEFAULT_FROM_EMAIL,
            [access_request.user.email],
            html_message=approval_mail,
            fail_silently=False,
        )
        messages.success(request, f"{access_request.user.get_full_name() or access_request.user.email} was approved and sent an activation email.")
    elif decision == "reject":
        access_request.admin_approved = False
        access_request.status = UserAccessRequest.STATUS_REJECTED
        access_request.reviewed_at = timezone.now()
        access_request.save(update_fields=["admin_approved", "status", "reviewed_at"])
        access_request.user.is_active = False
        access_request.user.save(update_fields=["is_active"])
        messages.success(request, f"{access_request.user.get_full_name() or access_request.user.email} was rejected.")
    else:
        messages.error(request, "Unsupported review action.")

    return redirect("access_requests")


def logout_view(request):
    logout(request)
    return redirect('/login/')


def landing_view(request):
    return render(request, 'core/landing.html')
