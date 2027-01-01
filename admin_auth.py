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

import json
import os
import urllib.request
from flask import current_app

def send_admin_otp(admin, raw_otp: str) -> bool:
    api_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    recipient = (os.environ.get("ADMIN_OTP_EMAIL") or getattr(admin, "email", "") or "umbonipay@gmail.com").strip()
    sender = (os.environ.get("MAIL_FROM") or "onboarding@resend.dev").strip()
    if not api_key or not recipient:
        current_app.logger.warning("Admin OTP email skipped: missing RESEND_API_KEY or recipient")
        return False
    payload = {"from": sender, "to": [recipient], "subject": "Umboni Pay Admin OTP", "text": f"Your 6-character Umboni Pay admin verification code is: {raw_otp}"}
    req = urllib.request.Request("https://api.resend.com/emails", data=json.dumps(payload).encode("utf-8"), headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "umboni-pay/1.0"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 300
    except Exception as exc:
        current_app.logger.warning("Failed to send Admin OTP email: %s", exc)
        return False
