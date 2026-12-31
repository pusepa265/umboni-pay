import os, secrets, hashlib
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from models import db, User, KYCProfile, Order, AuditLog

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

def hash_doc_number(doc_num):
    return hashlib.sha256(doc_num.strip().upper().encode()).hexdigest()

def log_action(actor_id, action, details=''):
    db.session.add(AuditLog(actor_id=actor_id, action=action, details=details))

def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for('auth_page'))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect(url_for('auth_page'))
        if not user.is_admin:
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return fn(*args, **kwargs)
    return wrapper

def kyc_approved_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect(url_for('auth_page'))
        if user.kyc_status != 'APPROVED':
            flash('Complete KYC and wait for approval before using orders or payouts.', 'warning')
            return redirect(url_for('dashboard'))
        return fn(*args, **kwargs)
    return wrapper

@app.route('/')
def index():
    return render_template('index.html', user=current_user())

@app.route('/auth', methods=['GET', 'POST'])
def auth_page():
    if request.method == 'POST':
        mode = request.form.get('mode')
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        if mode == 'login':
            user = User.query.filter_by(phone=phone).first()
            if user and check_password_hash(user.password_hash, password):
                session['user_id'] = user.id
                log_action(user.id, 'LOGIN', phone)
                db.session.commit()
                return redirect(url_for('dashboard'))
            flash('Invalid phone or password.', 'error')
        else:
            first = request.form.get('first_name', '').strip()
            last = request.form.get('last_name', '').strip()
            code = request.form.get('country_code', '+265').strip()
            role = request.form.get('role', 'BUYER').upper()
            if role not in ('BUYER', 'SELLER', 'CARRIER'):
                role = 'BUYER'
            pw2 = request.form.get('password_confirm', '')
            if password != pw2 or len(password) < 6:
                flash('Passwords must match and be at least 6 characters.', 'error')
                return redirect(url_for('auth_page'))
            if User.query.filter_by(phone=phone).first():
                flash('Phone number already registered.', 'error')
                return redirect(url_for('auth_page'))
            user = User(
                first_name=first, last_name=last, country_code=code,
                phone=phone, password_hash=generate_password_hash(password),
                role=role, kyc_status='UNSUBMITTED'
            )
            db.session.add(user)
            db.session.flush()
            log_action(user.id, 'REGISTER', f'role={role}')
            db.session.commit()
            session['user_id'] = user.id
            return redirect(url_for('kyc_step'))
    return render_template('auth.html', user=current_user())

@app.route('/logout')
def logout():
    user = current_user()
    if user:
        log_action(user.id, 'LOGOUT')
        db.session.commit()
    session.clear()
    return redirect(url_for('index'))

@app.route('/kyc', methods=['GET', 'POST'])
@login_required
def kyc_step():
    user = current_user()
    if request.method == 'POST':
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        doc_type = request.form.get('doc_type', 'NATIONAL_ID')
        doc_num = request.form.get('doc_number', '').strip()
        front = request.files.get('front_image')
        back = request.files.get('back_image')
        selfie = request.files.get('selfie_image')
        if not front or not selfie or not allowed_file(front.filename) or not allowed_file(selfie.filename):
            flash('Front document and selfie images are required.', 'error')
            return redirect(url_for('kyc_step'))
        front_name = f'{user.id}_front_{secrets.token_hex(6)}.jpg'
        selfie_name = f'{user.id}_selfie_{secrets.token_hex(6)}.jpg'
        front.save(os.path.join(app.config['UPLOAD_FOLDER'], front_name))
        selfie.save(os.path.join(app.config['UPLOAD_FOLDER'], selfie_name))
        back_name = None
        if back and back.filename and allowed_file(back.filename):
            back_name = f'{user.id}_back_{secrets.token_hex(6)}.jpg'
            back.save(os.path.join(app.config['UPLOAD_FOLDER'], back_name))

        profile = KYCProfile.query.filter_by(user_id=user.id).first()
        if not profile:
            profile = KYCProfile(user_id=user.id)
            db.session.add(profile)
        profile.doc_type = doc_type
        profile.doc_first_name = request.form.get('doc_first_name', '').strip()
        profile.doc_last_name = request.form.get('doc_last_name', '').strip()
        profile.doc_number_hash = hash_doc_number(doc_num)
        profile.doc_number_last4 = doc_num[-4:] if len(doc_num) >= 4 else doc_num
        profile.date_of_birth = request.form.get('date_of_birth', '').strip()
        profile.date_of_issue = request.form.get('date_of_issue', '').strip()
        profile.expiry_date = request.form.get('expiry_date', '').strip()
        profile.front_image_path = front_name
        profile.back_image_path = back_name
        profile.selfie_image_path = selfie_name
        user.kyc_status = 'PENDING_REVIEW'
        log_action(user.id, 'KYC_SUBMITTED', doc_type)
        db.session.commit()
        flash('KYC submitted. Your dashboard is gated until review completes.', 'info')
        return redirect(url_for('dashboard'))
    return render_template('kyc.html', user=user)

@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    if user.role == 'CARRIER':
        orders = Order.query.filter(
            (Order.carrier_id == user.id) | ((Order.carrier_id.is_(None)) & (Order.status == 'FUNDS_HELD'))
        ).order_by(Order.id.desc()).all()
    else:
        orders = Order.query.filter(
            (Order.buyer_id == user.id) | (Order.seller_id == user.id) | (Order.carrier_id == user.id)
        ).order_by(Order.id.desc()).all()
    return render_template('dashboard.html', user=user, orders=orders)

@app.route('/orders/create', methods=['POST'])
@kyc_approved_required
def create_order():
    user = current_user()
    seller_phone = request.form.get('seller_phone', '').strip()
    digits = ''.join(ch for ch in seller_phone if ch.isdigit())
    seller = User.query.filter_by(phone=seller_phone).first()
    if not seller and digits:
        tail = digits[-9:]
        seller = User.query.filter(User.phone.like(f'%{tail}')).first()
    if not seller:
        flash('Seller phone not found.', 'error')
        return redirect(url_for('dashboard'))
    ref = 'UMB-' + secrets.token_hex(4).upper()
    pin = f'{secrets.randbelow(900000) + 100000}'
    order = Order(
        reference=ref, buyer_id=user.id, seller_id=seller.id,
        item_name=request.form.get('item_name', '').strip(),
        amount_mwk=float(request.form.get('amount_mwk', 0)),
        status='FUNDS_HELD',
        delivery_pin=pin,
        pin_used=False
    )
    db.session.add(order)
    db.session.flush()
    log_action(user.id, 'ORDER_CREATED_ESCROW_HELD', ref)
    db.session.commit()
    flash(f'Order {ref} created. Funds held. Your delivery PIN is {pin} (share ONLY at handoff).', 'success')
    return redirect(url_for('dashboard'))

@app.route('/orders/<int:order_id>/claim', methods=['POST'])
@kyc_approved_required
def claim_order(order_id):
    user = current_user()
    order = db.session.get(Order, order_id)
    if order and user.role == 'CARRIER' and order.carrier_id is None and order.status == 'FUNDS_HELD':
        order.carrier_id = user.id
        order.status = 'IN_TRANSIT'
        log_action(user.id, 'CARRIER_CLAIMED', order.reference)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/orders/<int:order_id>/verify-pin', methods=['POST'])
@kyc_approved_required
def verify_pin(order_id):
    user = current_user()
    order = db.session.get(Order, order_id)
    pin_input = request.form.get('delivery_pin', '').strip()
    if not order or order.carrier_id != user.id:
        flash('Unauthorized carrier action.', 'error')
        return redirect(url_for('dashboard'))
    if order.pin_used or order.status != 'IN_TRANSIT':
        flash('Order already completed or invalid state.', 'error')
        return redirect(url_for('dashboard'))
    if secrets.compare_digest(order.delivery_pin or '', pin_input):
        order.pin_used = True
        order.status = 'COMPLETED'
        log_action(user.id, 'PIN_VERIFIED_PAYOUT_READY', order.reference)
        db.session.commit()
        flash(f'PIN verified! {order.reference} marked COMPLETED and queued for seller payout.', 'success')
    else:
        log_action(user.id, 'PIN_FAILED', order.reference)
        db.session.commit()
        flash('Incorrect delivery PIN.', 'error')
    return redirect(url_for('dashboard'))

@app.route('/admin/kyc', methods=['GET', 'POST'])
@admin_required
def admin_kyc():
    user = current_user()
    if request.method == 'POST':
        target_id = int(request.form.get('user_id'))
        decision = request.form.get('decision')
        notes = request.form.get('notes', '').strip()
        target = db.session.get(User, target_id)
        profile = KYCProfile.query.filter_by(user_id=target_id).first()
        if target and decision in ('APPROVED', 'REJECTED'):
            target.kyc_status = decision
            if profile:
                profile.reviewer_notes = notes
            log_action(user.id, f'KYC_{decision}', f'user={target_id}')
            db.session.commit()
    pending_users = User.query.filter_by(kyc_status='PENDING_REVIEW').all()
    pending = []
    for u in pending_users:
        p = KYCProfile.query.filter_by(user_id=u.id).first()
        pending.append({'user': u, 'kyc': p})
    return render_template('admin_kyc.html', user=user, pending=pending)

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})


@app.route('/webhooks/paychangu', methods=['POST'])
def paychangu_webhook():
    payload = request.get_json(silent=True) or {}
    tx_ref = str(payload.get('tx_ref') or payload.get('reference') or '').strip()
    status = str(payload.get('status') or '').upper()
    if not tx_ref:
        return jsonify({'error': 'missing reference'}), 400
    order = Order.query.filter_by(paychangu_ref=tx_ref).first()
    if not order:
        return jsonify({'ignored': True}), 200
    if status in ('SUCCESS', 'SUCCESSFUL', 'PAID') and order.status == 'PENDING_PAYMENT':
        order.status = 'FUNDS_HELD'
        if not order.delivery_pin:
            order.delivery_pin = f'{secrets.randbelow(900000) + 100000}'
        log_action(order.buyer_id, 'PAYCHANGU_ESCROW_HELD', tx_ref)
        db.session.commit()
    return jsonify({'ok': True}), 200

def _init_db():
    try:
        with app.app_context():
            db.create_all()
    except Exception as exc:
        app.logger.exception("DB init skipped: %s", exc)

_init_db()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
