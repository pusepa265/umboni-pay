import os
import smtplib
from email.message import EmailMessage
from datetime import timedelta
import secrets
from functools import wraps
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from models import AdminOTP, AdminUser, OTP_MAX_ATTEMPTS, OTP_TTL_MINUTES, db, generate_alnum_otp, hash_otp, utcnow

admin_bp = Blueprint("admin_auth", __name__, url_prefix="/admin")

def get_current_admin():
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    admin = db.session.get(AdminUser, admin_id)
    if not admin or not admin.is_active:
        session.pop("admin_id", None)
        return None
    return admin

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        admin = get_current_admin()
        if admin is None:
            flash("Admin authentication required.", "warning")
            return redirect(url_for("admin_auth.login", next=request.path))
        g.current_admin = admin
        return view(*args, **kwargs)
    return wrapped

def _admin_otp_recipient(admin) -> str:
    return (
        getattr(admin, "email", None)
        or os.environ.get("ADMIN_OTP_EMAIL")
        or os.environ.get("ADMIN_EMAIL")
        or ""
    ).strip()

def send_admin_otp(admin, raw_code):
    recipient = _admin_otp_recipient(admin)
    current_app.logger.info("Admin OTP generated for %s (expires in %s min)", admin.username, OTP_TTL_MINUTES)

    smtp_host = (os.environ.get("SMTP_HOST") or "").strip()
    smtp_user = (os.environ.get("SMTP_USER") or "").strip()
    smtp_pass = (os.environ.get("SMTP_PASS") or "").strip()
    mail_from = (os.environ.get("MAIL_FROM") or smtp_user).strip()

    if not recipient or not smtp_host or not smtp_user or not smtp_pass:
        current_app.logger.warning("Admin OTP email skipped: missing SMTP or recipient config.")
        return False

    msg = EmailMessage()
    msg["Subject"] = "Umboni Pay Admin Login OTP"
    msg["From"] = mail_from
    msg["To"] = recipient
    msg.set_content(
        f"Your Umboni Pay admin login OTP is: {raw_code}\n"
        f"It expires in {OTP_TTL_MINUTES} minutes."
    )

    port = int(os.environ.get("SMTP_PORT", "587"))
    try:
        with smtplib.SMTP(smtp_host, port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception:
        current_app.logger.exception("Failed to send Admin OTP email to %s", recipient)
        return False

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_admin() is not None:
        return redirect("/admin/kyc")
    if request.method == "POST":
        identifier = (request.form.get("email") or request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""

        admin = None
        if hasattr(AdminUser, "email"):
            admin = AdminUser.query.filter_by(email=identifier, is_active=True).first()
        if not admin:
            admin = AdminUser.query.filter_by(username=identifier, is_active=True).first()

        if not admin or not admin.check_password(password):
            flash("Invalid admin credentials.", "error")
            return render_template("admin/login.html"), 401

        AdminOTP.query.filter_by(admin_user_id=admin.id, consumed_at=None).update({"consumed_at": utcnow()})
        raw_otp = generate_alnum_otp()
        salt = secrets.token_hex(16)
        otp_record = AdminOTP(
            admin_user_id=admin.id,
            otp_salt=salt,
            code_hash=hash_otp(raw_otp, salt),
            expires_at=utcnow() + timedelta(minutes=OTP_TTL_MINUTES),
        )
        db.session.add(otp_record)
        db.session.commit()

        sent = send_admin_otp(admin, raw_otp)
        session.pop("admin_id", None)
        session["pending_admin_id"] = admin.id
        session["pending_admin_otp_id"] = otp_record.id
        session["admin_next_url"] = request.args.get("next") or "/admin/kyc"
        if sent:
            flash("Enter the 6-character code sent to the Umboni Pay email.", "info")
        else:
            flash("OTP generated, but email delivery is not configured yet.", "error")
        return redirect(url_for("admin_auth.verify_otp"))
    return render_template("admin/login.html")
@admin_bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    pending_admin_id = session.get("pending_admin_id")
    pending_otp_id = session.get("pending_admin_otp_id")
    if not pending_admin_id or not pending_otp_id:
        return redirect(url_for("admin_auth.login"))
    if request.method == "POST":
        code = (request.form.get("otp") or "").strip().upper()
        otp_record = db.session.get(AdminOTP, pending_otp_id)
        admin = db.session.get(AdminUser, pending_admin_id)
        if not otp_record or not admin or not admin.is_active or otp_record.admin_user_id != admin.id:
            session.pop("pending_admin_id", None)
            session.pop("pending_admin_otp_id", None)
            flash("Verification session expired. Please sign in again.", "error")
            return redirect(url_for("admin_auth.login"))
        if otp_record.verify(code):
            otp_record.consumed_at = utcnow()
            admin.last_login_at = utcnow()
            db.session.commit()
            session.pop("pending_admin_id", None)
            session.pop("pending_admin_otp_id", None)
            next_url = session.pop("admin_next_url", "/admin/kyc")
            session["admin_id"] = admin.id
            session.permanent = True
            return redirect(next_url if next_url.startswith("/admin") else "/admin/kyc")
        otp_record.attempts += 1
        if otp_record.attempts >= OTP_MAX_ATTEMPTS:
            otp_record.consumed_at = utcnow()
            db.session.commit()
            session.pop("pending_admin_id", None)
            session.pop("pending_admin_otp_id", None)
            flash("Too many invalid OTP attempts. Please log in again.", "error")
            return redirect(url_for("admin_auth.login"))
        db.session.commit()
        flash("Invalid or expired 6-character code.", "error")
        return render_template("admin/verify_otp.html"), 401
    return render_template("admin/verify_otp.html")

@admin_bp.route("/logout", methods=["POST"])
def logout():
    session.pop("admin_id", None)
    session.pop("pending_admin_id", None)
    session.pop("pending_admin_otp_id", None)
    flash("Signed out of admin portal.", "info")
    return redirect(url_for("admin_auth.login"))
