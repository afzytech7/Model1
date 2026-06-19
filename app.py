import os
import uuid
import csv
import io
import logging
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask import Flask, render_template, redirect, url_for, flash, request, send_file, jsonify
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from bson import ObjectId
from pymongo import MongoClient
import bcrypt
from werkzeug.utils import secure_filename

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask application
app = Flask(__name__)

# Configuration Constants (Direct declaration, no .env)
app.config['SECRET_KEY'] = 'super-secret-key-change-in-production'
app.config['MONGO_URI'] = 'mongodb+srv://afzytech7_db_user:afzal123@cluster0.jtcsq5c.mongodb.net/measiit_alumni?appName=Cluster0'

# Mail Configuration
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = ''
app.config['MAIL_PASSWORD'] = ''
app.config['MAIL_DEFAULT_SENDER'] = 'noreply@measiit.edu.in'

# Upload Settings
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

# Initialize Extensions
mail = Mail(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'warning'

# Initialize MongoDB Connection
client = None
db = None

try:
    client = MongoClient(app.config['MONGO_URI'], serverSelectionTimeoutMS=5000)
    # Ping database to verify connection
    client.admin.command('ping')
    db = client.get_default_database(default='measiit_alumni')
    logger.info(f"Connected to MongoDB database: {db.name}")
    
    # Create Indexes
    db.alumni.create_index('rollnumber', unique=True)
    db.alumni.create_index('email', unique=True)
    db.staff.create_index('email', unique=True)
    db.contributions.create_index('alumni_id')
    
    # Text Index for searching
    db.alumni.create_index([
        ('name', 'text'),
        ('company_name', 'text'),
        ('designation', 'text'),
        ('company_location', 'text'),
        ('employment_status', 'text')
    ], name='alumni_text_index')
    logger.info("MongoDB indexes verified successfully.")
except Exception as e:
    logger.error(f"Failed to connect to MongoDB: {e}")
    # We don't crash, but db remains None or raises on operations

# Create uploads folder if missing
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# =====================================================================
# Flask-Login & Security Model Setup
# =====================================================================

class StaffUser(UserMixin):
    """
    User model wrapping staff collection documents for session integration.
    """
    def __init__(self, doc):
        self.id = str(doc['_id'])
        self.name = doc.get('name')
        self.email = doc.get('email')
        self.phone = doc.get('phone')
        self.role = doc.get('role', 'Staff')  # Admin or Staff
        self.status = doc.get('status', 'pending')  # approved, pending, rejected

    @staticmethod
    def get_by_id(user_id):
        if db is None:
            return None
        try:
            doc = db.staff.find_one({'_id': ObjectId(user_id)})
            if doc:
                return StaffUser(doc)
        except Exception:
            return None
        return None

@login_manager.user_loader
def load_user(user_id):
    return StaffUser.get_by_id(user_id)


# =====================================================================
# Core Helpers & Decorators
# =====================================================================

def hash_password(password):
    if isinstance(password, str):
        password = password.encode('utf-8')
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password, salt).decode('utf-8')

def check_password(hashed_password, password):
    if not hashed_password or not password:
        return False
    if isinstance(hashed_password, str):
        hashed_password = hashed_password.encode('utf-8')
    if isinstance(password, str):
        password = password.encode('utf-8')
    try:
        return bcrypt.checkpw(password, hashed_password)
    except Exception as e:
        logger.error(f"Password verification error: {e}")
        return False

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def save_photo(file):
    if not file or file.filename == '':
        return None
    if allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_prefix = uuid.uuid4().hex[:8]
        filename = f"{unique_prefix}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        return f"/static/uploads/{filename}"
    return None

def send_email(subject, recipients, html_body):
    try:
        username = app.config.get('MAIL_USERNAME')
        server = app.config.get('MAIL_SERVER')
        if not username or not server:
            logger.info("Mail server not configured. Logging content:")
            _log_email_console(subject, recipients, html_body)
            return True
            
        msg = Message(
            subject=subject,
            recipients=recipients,
            html=html_body,
            sender=app.config.get('MAIL_DEFAULT_SENDER')
        )
        mail.send(msg)
        logger.info(f"Email sent to {recipients}")
        return True
    except Exception as e:
        logger.error(f"Email failed to send: {e}")
        _log_email_console(subject, recipients, html_body)
        return False

def _log_email_console(subject, recipients, html_body):
    print("\n" + "="*60)
    print("                      OUTGOING EMAIL (CONSOLE LOG)")
    print("="*60)
    print(f"To:      {recipients}")
    print(f"Subject: {subject}")
    print(f"Body:")
    print(html_body)
    print("="*60 + "\n")

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if current_user.role != 'Admin':
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def approved_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if current_user.status != 'approved':
            flash('Your account is pending admin approval.', 'warning')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


# =====================================================================
# Main Blueprint / Routes
# =====================================================================

@app.route('/')
def index():
    """
    Public landing homepage showing showcase and dynamic stats.
    """
    alumni_count = db.alumni.count_documents({})
    if alumni_count == 0:
        alumni_count = 1450
        company_count = 112
        batch_count = 15
        contributions_count = 35
    else:
        company_count = len(db.alumni.distinct('company_name', {'company_name': {'$ne': '', '$exists': True}}))
        batch_count = len(db.alumni.distinct('batch', {'batch': {'$ne': '', '$exists': True}}))
        contributions_count = db.contributions.count_documents({})
        if company_count == 0: company_count = 80
        if batch_count == 0: batch_count = 12
        if contributions_count == 0: contributions_count = 25

    featured = list(db.alumni.find({'status': 'approved', 'photo_url': {'$ne': '', '$exists': True}}).limit(3))
    if not featured:
        featured = list(db.alumni.find({'status': 'approved'}).limit(3))
        
    for f in featured:
        f['id'] = str(f['_id'])

    return render_template(
        'index.html',
        alumni_count=alumni_count,
        company_count=company_count,
        batch_count=batch_count,
        contributions_count=contributions_count,
        featured=featured
    )

@app.route('/directory')
def directory():
    """
    Publicly searchable alumni directory view.
    """
    batches = sorted(db.alumni.distinct('batch', {'batch': {'$ne': '', '$exists': True}}))
    companies = sorted(db.alumni.distinct('company_name', {'company_name': {'$ne': '', '$exists': True}}))
    locations = sorted(db.alumni.distinct('company_location', {'company_location': {'$ne': '', '$exists': True}}))
    return render_template(
        'directory.html',
        batches=batches,
        companies=companies,
        locations=locations
    )


# =====================================================================
# Authentication & Reset Password Routes
# =====================================================================

@app.route('/auth/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == 'Admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('staff_dashboard'))
        
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        role = request.form.get('role', 'Staff')
        
        user_doc = db.staff.find_one({'email': email})
        
        if user_doc and check_password(user_doc.get('password'), password):
            if user_doc.get('role') != role:
                flash('Invalid credentials or role mismatch.', 'error')
                return render_template('login.html')
                
            status = user_doc.get('status', 'pending')
            if status == 'pending':
                flash('Registered successfully – pending admin approval.', 'warning')
                return render_template('login.html')
            elif status == 'rejected':
                flash('Your account registration has been rejected.', 'error')
                return render_template('login.html')
            
            user = StaffUser(user_doc)
            login_user(user)
            flash(f'Welcome back, {user.name}!', 'success')
            
            if user.role == 'Admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('staff_dashboard'))
        else:
            flash('Invalid email or password.', 'error')
            
    return render_template('login.html')

@app.route('/auth/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        
        if db.staff.find_one({'email': email}):
            flash('Email already registered.', 'error')
            return render_template('signup.html')
            
        hashed = hash_password(password)
        new_staff = {
            'name': name,
            'email': email,
            'phone': phone,
            'password': hashed,
            'role': 'Staff',
            'status': 'pending',
            'created_at': datetime.now(timezone.utc)
        }
        db.staff.insert_one(new_staff)
        flash('Registered successfully – pending admin approval.', 'success')
        return redirect(url_for('login'))
        
    return render_template('signup.html')

@app.route('/auth/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))

@app.route('/auth/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user_doc = db.staff.find_one({'email': email})
        
        if user_doc:
            token = uuid.uuid4().hex
            expiry = datetime.now(timezone.utc) + timedelta(hours=1)
            
            db.staff.update_one(
                {'_id': user_doc['_id']},
                {'$set': {'reset_token': token, 'reset_token_expiry': expiry}}
            )
            
            reset_url = url_for('reset_password', token=token, _external=True)
            subject = "Password Reset Request - MEASI IT"
            html_body = f"""
            <h3>MEASI IT Alumni Portal</h3>
            <p>You requested a password reset. Click below to proceed:</p>
            <p><a href="{reset_url}" style="padding: 10px 20px; background-color: #0b2545; color: #f4d35e; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">Reset Password</a></p>
            <p>{reset_url}</p>
            """
            send_email(subject, [email], html_body)
            
        flash('If the email is registered, a password reset link has been sent.', 'success')
        return redirect(url_for('login'))
        
    return render_template('forgot_password.html')

@app.route('/auth/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    user_doc = db.staff.find_one({
        'reset_token': token,
        'reset_token_expiry': {'$gt': datetime.now(timezone.utc)}
    })
    
    if not user_doc:
        flash('Invalid or expired password reset link.', 'error')
        return redirect(url_for('forgot_password'))
        
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('reset_password.html', token=token)
            
        hashed = hash_password(password)
        db.staff.update_one(
            {'_id': user_doc['_id']},
            {
                '$set': {'password': hashed},
                '$unset': {'reset_token': '', 'reset_token_expiry': ''}
            }
        )
        flash('Password updated successfully. You can now log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('reset_password.html', token=token)


# =====================================================================
# Staff Dashboard Route
# =====================================================================

@app.route('/staff/dashboard')
@login_required
@approved_required
def staff_dashboard():
    batches = sorted(db.alumni.distinct('batch', {'batch': {'$ne': '', '$exists': True}}))
    companies = sorted(db.alumni.distinct('company_name', {'company_name': {'$ne': '', '$exists': True}}))
    locations = sorted(db.alumni.distinct('company_location', {'company_location': {'$ne': '', '$exists': True}}))
    designations = sorted(db.alumni.distinct('designation', {'designation': {'$ne': '', '$exists': True}}))
    
    return render_template(
        'staff_dashboard.html',
        batches=batches,
        companies=companies,
        locations=locations,
        designations=designations
    )


# =====================================================================
# Admin Control Panel Routes
# =====================================================================

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    # Fetch all alumni
    alumni_list = list(db.alumni.find({}))
    for a in alumni_list:
        a['id'] = str(a['_id'])
        
    # Fetch all staff (excluding self)
    staff_list = list(db.staff.find({}))
    for s in staff_list:
        s['id'] = str(s['_id'])
        
    # Fetch contributions
    contributions = list(db.contributions.find({}))
    for c in contributions:
        c['id'] = str(c['_id'])
        alumni_doc = db.alumni.find_one({'_id': ObjectId(c['alumni_id'])})
        c['alumni_name'] = alumni_doc.get('name') if alumni_doc else 'Unknown Alumni'
        c['alumni_roll'] = alumni_doc.get('rollnumber') if alumni_doc else 'N/A'

    # Build JSON-serializable copies
    alumni_json = []
    for a in alumni_list:
        a_copy = a.copy()
        a_copy['_id'] = str(a_copy['_id'])
        if 'created_at' in a_copy and a_copy['created_at']:
            a_copy['created_at'] = a_copy['created_at'].isoformat()
        alumni_json.append(a_copy)
        
    staff_json = []
    for s in staff_list:
        s_copy = s.copy()
        s_copy['_id'] = str(s_copy['_id'])
        if 'created_at' in s_copy and s_copy['created_at']:
            s_copy['created_at'] = s_copy['created_at'].isoformat()
        if 'reset_token_expiry' in s_copy and s_copy['reset_token_expiry']:
            s_copy['reset_token_expiry'] = s_copy['reset_token_expiry'].isoformat()
        staff_json.append(s_copy)
        
    contributions_json = []
    for c in contributions:
        c_copy = c.copy()
        c_copy['_id'] = str(c_copy['_id'])
        c_copy['alumni_id'] = str(c_copy['alumni_id'])
        if 'date' in c_copy and c_copy['date']:
            c_copy['date'] = c_copy['date'].isoformat()
        if 'created_at' in c_copy and c_copy['created_at']:
            c_copy['created_at'] = c_copy['created_at'].isoformat()
        contributions_json.append(c_copy)
        
    return render_template(
        'admin_dashboard.html',
        alumni=alumni_list,
        staff=staff_list,
        contributions=contributions,
        alumni_json=alumni_json,
        staff_json=staff_json,
        contributions_json=contributions_json
    )

@app.route('/admin/alumni/add', methods=['POST'])
@login_required
@admin_required
def add_alumni():
    roll = request.form.get('rollnumber', '').strip()
    name = request.form.get('name', '').strip()
    batch = request.form.get('batch', '').strip()
    email = request.form.get('email', '').strip().lower()
    phone = request.form.get('phone', '').strip()
    emp_status = request.form.get('employment_status', 'Employed')
    designation = request.form.get('designation', '').strip()
    company = request.form.get('company_name', '').strip()
    location = request.form.get('company_location', '').strip()
    
    if db.alumni.find_one({'$or': [{'rollnumber': roll}, {'email': email}]}):
        flash('Alumni Roll Number or Email already exists.', 'error')
        return redirect(url_for('admin_dashboard'))
        
    photo_file = request.files.get('photo')
    photo_url = save_photo(photo_file) or '/static/uploads/default_avatar.png'
    
    new_alumni = {
        'rollnumber': roll,
        'name': name,
        'batch': batch,
        'email': email,
        'phone': phone,
        'employment_status': emp_status,
        'designation': designation,
        'company_name': company,
        'company_location': location,
        'photo_url': photo_url,
        'status': 'approved',
        'created_at': datetime.now(timezone.utc)
    }
    db.alumni.insert_one(new_alumni)
    flash(f'Alumni {name} added.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/alumni/edit/<alumni_id>', methods=['POST'])
@login_required
@admin_required
def edit_alumni(alumni_id):
    alumni = db.alumni.find_one({'_id': ObjectId(alumni_id)})
    if not alumni:
        flash('Alumni record not found.', 'error')
        return redirect(url_for('admin_dashboard'))
        
    roll = request.form.get('rollnumber', '').strip()
    name = request.form.get('name', '').strip()
    batch = request.form.get('batch', '').strip()
    email = request.form.get('email', '').strip().lower()
    phone = request.form.get('phone', '').strip()
    emp_status = request.form.get('employment_status', 'Employed')
    designation = request.form.get('designation', '').strip()
    company = request.form.get('company_name', '').strip()
    location = request.form.get('company_location', '').strip()
    
    duplicate = db.alumni.find_one({
        '_id': {'$ne': ObjectId(alumni_id)},
        '$or': [{'rollnumber': roll}, {'email': email}]
    })
    if duplicate:
        flash('Roll Number or Email already in use.', 'error')
        return redirect(url_for('admin_dashboard'))
        
    photo_file = request.files.get('photo')
    photo_url = save_photo(photo_file) or alumni.get('photo_url')
    
    update_data = {
        'rollnumber': roll,
        'name': name,
        'batch': batch,
        'email': email,
        'phone': phone,
        'employment_status': emp_status,
        'designation': designation,
        'company_name': company,
        'company_location': location,
        'photo_url': photo_url
    }
    db.alumni.update_one({'_id': ObjectId(alumni_id)}, {'$set': update_data})
    flash(f'Alumni {name} updated.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/alumni/delete/<alumni_id>', methods=['POST'])
@login_required
@admin_required
def delete_alumni(alumni_id):
    alumni = db.alumni.find_one({'_id': ObjectId(alumni_id)})
    if alumni:
        db.alumni.delete_one({'_id': ObjectId(alumni_id)})
        db.contributions.delete_many({'alumni_id': ObjectId(alumni_id)})
        flash(f"Alumni '{alumni.get('name')}' deleted.", 'success')
    else:
        flash('Alumni record not found.', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/staff/approve/<staff_id>', methods=['POST'])
@login_required
@admin_required
def approve_staff(staff_id):
    staff = db.staff.find_one({'_id': ObjectId(staff_id)})
    if staff:
        db.staff.update_one({'_id': ObjectId(staff_id)}, {'$set': {'status': 'approved'}})
        subject = "Account Approved - MEASI IT Alumni Portal"
        html_body = f"""
        <h3>Welcome to MEASI IT Alumni Portal</h3>
        <p>Dear {staff.get('name')},</p>
        <p>Your registration request has been approved by the Administrator.</p>
        <p>You can now log in using your email: {staff.get('email')}</p>
        <p><a href="{url_for('login', _external=True)}" style="padding: 10px 20px; background-color: #0b2545; color: #f4d35e; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">Login Now</a></p>
        """
        send_email(subject, [staff.get('email')], html_body)
        flash(f"Staff '{staff.get('name')}' approved.", 'success')
    else:
        flash('Staff record not found.', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/staff/reject/<staff_id>', methods=['POST'])
@login_required
@admin_required
def reject_staff(staff_id):
    staff = db.staff.find_one({'_id': ObjectId(staff_id)})
    if staff:
        db.staff.delete_one({'_id': ObjectId(staff_id)})
        subject = "Registration Update - MEASI IT"
        html_body = f"""
        <h3>MEASI IT Alumni Portal</h3>
        <p>Dear {staff.get('name')},</p>
        <p>Unfortunately, your request to register as a staff member was not approved.</p>
        """
        send_email(subject, [staff.get('email')], html_body)
        flash(f"Staff '{staff.get('name')}' rejected and removed.", 'success')
    else:
        flash('Staff record not found.', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/staff/modify/<staff_id>', methods=['POST'])
@login_required
@admin_required
def modify_staff(staff_id):
    phone = request.form.get('phone', '').strip()
    role = request.form.get('role', 'Staff')
    
    staff = db.staff.find_one({'_id': ObjectId(staff_id)})
    if staff:
        db.staff.update_one({'_id': ObjectId(staff_id)}, {'$set': {'phone': phone, 'role': role}})
        flash(f"Staff '{staff.get('name')}' updated.", 'success')
    else:
        flash('Staff not found.', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/staff/delete/<staff_id>', methods=['POST'])
@login_required
@admin_required
def delete_staff(staff_id):
    staff = db.staff.find_one({'_id': ObjectId(staff_id)})
    if staff:
        db.staff.delete_one({'_id': ObjectId(staff_id)})
        flash(f"Staff '{staff.get('name')}' deleted.", 'success')
    else:
        flash('Staff record not found.', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/alumni/export-template')
@login_required
@admin_required
def export_template():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'rollnumber', 'name', 'batch', 'email', 'phone', 
        'employment_status', 'designation', 'company_name', 'company_location'
    ])
    writer.writerow([
        'IT202301', 'John Doe', '2023', 'johndoe@example.com', '1234567890',
        'Employed', 'Software Engineer', 'Google', 'Bangalore'
    ])
    mem_file = io.BytesIO()
    mem_file.write(output.getvalue().encode('utf-8'))
    mem_file.seek(0)
    return send_file(
        mem_file,
        mimetype='text/csv',
        as_attachment=True,
        download_name='alumni_import_template.csv'
    )

@app.route('/admin/alumni/import-csv', methods=['POST'])
@login_required
@admin_required
def import_csv():
    file = request.files.get('csv_file')
    if not file or not file.filename.endswith('.csv'):
        flash('Please upload a valid CSV file.', 'error')
        return redirect(url_for('admin_dashboard'))
        
    try:
        stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
        csv_reader = csv.DictReader(stream)
        success_count = 0
        update_count = 0
        error_count = 0
        
        for row in csv_reader:
            roll = row.get('rollnumber', '').strip()
            name = row.get('name', '').strip()
            email = row.get('email', '').strip().lower()
            
            if not roll or not name or not email:
                error_count += 1
                continue
                
            alumni_data = {
                'rollnumber': roll,
                'name': name,
                'batch': row.get('batch', '').strip(),
                'email': email,
                'phone': row.get('phone', '').strip(),
                'employment_status': row.get('employment_status', 'Employed').strip(),
                'designation': row.get('designation', '').strip(),
                'company_name': row.get('company_name', '').strip(),
                'company_location': row.get('company_location', '').strip(),
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            }
            
            existing = db.alumni.find_one({'rollnumber': roll})
            if existing:
                alumni_data.pop('photo_url', None)
                alumni_data.pop('created_at', None)
                db.alumni.update_one({'rollnumber': roll}, {'$set': alumni_data})
                update_count += 1
            else:
                db.alumni.insert_one(alumni_data)
                success_count += 1
                
        flash(f"Import finished. Added: {success_count}, Updated: {update_count}, Skipped: {error_count}", 'success')
    except Exception as e:
        flash(f"Error parsing CSV: {e}", 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/contribution/add', methods=['POST'])
@login_required
@admin_required
def add_contribution():
    alumni_id = request.form.get('alumni_id')
    title = request.form.get('title', '').strip()
    date_str = request.form.get('date', '')
    desc = request.form.get('description', '').strip()
    amount = float(request.form.get('amount', 0) or 0)
    type_ = request.form.get('type', 'Financial Support')
    
    try:
        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
    except Exception:
        date_obj = datetime.now()
        
    new_contribution = {
        'alumni_id': ObjectId(alumni_id),
        'title': title,
        'date': date_obj,
        'description': desc,
        'amount': amount,
        'type': type_,
        'created_at': datetime.now(timezone.utc)
    }
    db.contributions.insert_one(new_contribution)
    
    alumni = db.alumni.find_one({'_id': ObjectId(alumni_id)})
    if alumni:
        subject = "Thank you for your Contribution! - MEASI IT"
        html_body = f"""
        <h3>Contribution Acknowledged</h3>
        <p>Dear {alumni.get('name')},</p>
        <p>We appreciate your support:</p>
        <ul>
            <li><strong>Type:</strong> {type_}</li>
            <li><strong>Description:</strong> {title}</li>
            <li><strong>Amount:</strong> INR {amount}</li>
        </ul>
        """
        send_email(subject, [alumni.get('email')], html_body)
        
    flash('Contribution added successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/contribution/delete/<contrib_id>', methods=['POST'])
@login_required
@admin_required
def delete_contribution(contrib_id):
    db.contributions.delete_one({'_id': ObjectId(contrib_id)})
    flash('Contribution removed successfully.', 'success')
    return redirect(url_for('admin_dashboard'))


# =====================================================================
# API Endpoints
# =====================================================================

@app.route('/api/alumni', methods=['GET'])
def get_alumni():
    search = request.args.get('search', '').strip()
    batch = request.args.get('batch', '').strip()
    company = request.args.get('company', '').strip()
    location = request.args.get('location', '').strip()
    designation = request.args.get('designation', '').strip()
    emp_status = request.args.get('employment_status', '').strip()
    
    query = {'status': 'approved'}
    
    if search:
        query['$or'] = [
            {'name': {'$regex': search, '$options': 'i'}},
            {'rollnumber': {'$regex': search, '$options': 'i'}},
            {'company_name': {'$regex': search, '$options': 'i'}},
            {'designation': {'$regex': search, '$options': 'i'}},
            {'company_location': {'$regex': search, '$options': 'i'}}
        ]
    if batch:
        query['batch'] = batch
    if company:
        query['company_name'] = company
    if location:
        query['company_location'] = location
    if designation:
        query['designation'] = designation
    if emp_status:
        query['employment_status'] = emp_status

    alumni_cursor = db.alumni.find(query).sort('name', 1)
    results = []
    for doc in alumni_cursor:
        results.append({
            'id': str(doc['_id']),
            'rollnumber': doc.get('rollnumber'),
            'name': doc.get('name'),
            'batch': doc.get('batch'),
            'email': doc.get('email'),
            'phone': doc.get('phone'),
            'employment_status': doc.get('employment_status'),
            'designation': doc.get('designation'),
            'company_name': doc.get('company_name'),
            'company_location': doc.get('company_location'),
            'photo_url': doc.get('photo_url', '/static/uploads/default_avatar.png')
        })
    return jsonify(results)

@app.route('/api/alumni/<alumni_id>', methods=['GET'])
def get_alumni_details(alumni_id):
    try:
        doc = db.alumni.find_one({'_id': ObjectId(alumni_id)})
        if not doc:
            return jsonify({'error': 'Alumni record not found'}), 404
            
        alumni_info = {
            'id': str(doc['_id']),
            'rollnumber': doc.get('rollnumber'),
            'name': doc.get('name'),
            'batch': doc.get('batch'),
            'email': doc.get('email'),
            'phone': doc.get('phone'),
            'employment_status': doc.get('employment_status'),
            'designation': doc.get('designation'),
            'company_name': doc.get('company_name'),
            'company_location': doc.get('company_location'),
            'photo_url': doc.get('photo_url', '/static/uploads/default_avatar.png'),
            'created_at': doc.get('created_at').isoformat() if doc.get('created_at') else None
        }
        
        contrib_cursor = db.contributions.find({'alumni_id': ObjectId(alumni_id)}).sort('date', -1)
        contributions = []
        for c in contrib_cursor:
            contributions.append({
                'id': str(c['_id']),
                'title': c.get('title'),
                'date': c.get('date').strftime('%d-%b-%Y') if c.get('date') else 'N/A',
                'description': c.get('description'),
                'amount': c.get('amount'),
                'type': c.get('type')
            })
            
        return jsonify({
            'alumni': alumni_info,
            'contributions': contributions
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400


if __name__ == '__main__':
    # Start server in debug mode
    app.run(host='127.0.0.1', port=5000, debug=True)
