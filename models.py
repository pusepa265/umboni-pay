from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    country_code = db.Column(db.String(10), nullable=False)
    phone = db.Column(db.String(30), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='BUYER')
    kyc_status = db.Column(db.String(20), nullable=False, default='UNSUBMITTED')
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class KYCProfile(db.Model):
    __tablename__ = 'kyc_profiles'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    doc_type = db.Column(db.String(30), nullable=False)
    doc_first_name = db.Column(db.String(80), nullable=False)
    doc_last_name = db.Column(db.String(80), nullable=False)
    doc_number_hash = db.Column(db.String(255), nullable=False)
    doc_number_last4 = db.Column(db.String(10), nullable=False)
    date_of_birth = db.Column(db.String(20), nullable=False)
    date_of_issue = db.Column(db.String(20), nullable=True)
    expiry_date = db.Column(db.String(20), nullable=False)
    front_image_path = db.Column(db.String(255), nullable=False)
    back_image_path = db.Column(db.String(255), nullable=True)
    selfie_image_path = db.Column(db.String(255), nullable=False)
    reviewer_notes = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), unique=True, nullable=False)
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    carrier_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    item_name = db.Column(db.String(140), nullable=False)
    amount_mwk = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), nullable=False, default='PENDING_PAYMENT')
    delivery_pin = db.Column(db.String(10), nullable=True)
    pin_used = db.Column(db.Boolean, default=False)
    paychangu_ref = db.Column(db.String(100), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import string
from werkzeug.security import check_password_hash, generate_password_hash

OTP_ALPHABET = string.ascii_uppercase + string.digits
OTP_LENGTH = 6
OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5

def utcnow():
    return datetime.now(timezone.utc)

def generate_alnum_otp(length=OTP_LENGTH):
    return ''.join(secrets.choice(OTP_ALPHABET) for _ in range(length))

def hash_otp(code, salt):
    return hashlib.sha256(f'{salt}:{code.strip().upper()}'.encode('utf-8')).hexdigest()

class AdminUser(db.Model):
    __tablename__ = 'admin_users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    otps = db.relationship('AdminOTP', backref='admin_user', cascade='all, delete-orphan')
    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)
    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

class AdminOTP(db.Model):
    __tablename__ = 'admin_otps'
    id = db.Column(db.Integer, primary_key=True)
    admin_user_id = db.Column(db.Integer, db.ForeignKey('admin_users.id'), nullable=False, index=True)
    otp_salt = db.Column(db.String(32), nullable=False)
    code_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    @property
    def is_expired(self):
        exp = self.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return utcnow() >= exp
    def verify(self, candidate):
        if self.consumed_at is not None or self.is_expired or self.attempts >= OTP_MAX_ATTEMPTS:
            return False
        return hmac.compare_digest(self.code_hash, hash_otp(candidate, self.otp_salt))
