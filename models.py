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
