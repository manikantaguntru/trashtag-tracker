from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_cors import CORS
import sqlite3
import os
from datetime import datetime
import json
import qrcode
from io import BytesIO
import base64
from PIL import Image
import math

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'
CORS(app)

# Database configuration
DATABASE = 'trashtag.db'
UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'before'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'after'), exist_ok=True)

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database with tables"""
    conn = get_db()
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  email TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL,
                  total_points INTEGER DEFAULT 0,
                  badges TEXT,
                  rank TEXT DEFAULT 'Beginner',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Cleanup sites table
    c.execute('''CREATE TABLE IF NOT EXISTS cleanup_sites
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  site_name TEXT NOT NULL,
                  latitude REAL NOT NULL,
                  longitude REAL NOT NULL,
                  status TEXT DEFAULT 'pending',
                  qr_code TEXT UNIQUE,
                  before_image TEXT,
                  after_image TEXT,
                  trash_bags INTEGER DEFAULT 0,
                  plastic_weight REAL DEFAULT 0,
                  created_by INTEGER,
                  description TEXT,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  completed_at TIMESTAMP,
                  FOREIGN KEY (created_by) REFERENCES users(id))''')
    
    # Cleanup activities table
    c.execute('''CREATE TABLE IF NOT EXISTS cleanup_activities
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  site_id INTEGER,
                  trash_collected REAL,
                  points_earned INTEGER,
                  activity_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (site_id) REFERENCES cleanup_sites(id))''')
    
    # Achievements table
    c.execute('''CREATE TABLE IF NOT EXISTS achievements
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  badge_name TEXT NOT NULL,
                  badge_type TEXT,
                  requirement INTEGER,
                  icon TEXT)''')
    
    # User achievements junction table
    c.execute('''CREATE TABLE IF NOT EXISTS user_achievements
                 (user_id INTEGER,
                  achievement_id INTEGER,
                  earned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY (user_id, achievement_id),
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (achievement_id) REFERENCES achievements(id))''')
    
    # Insert default achievements
    c.execute("DELETE FROM achievements")
    achievements = [
        ('First Cleanup', 'cleanup', 1),
        ('Cleanup Enthusiast', 'cleanup', 5),
        ('Environmental Hero', 'cleanup', 10),
        ('Plastic Eliminator', 'waste', 50),
        ('Community Champion', 'community', 3)
    ]
    for badge_name, badge_type, requirement in achievements:
        c.execute("INSERT INTO achievements (badge_name, badge_type, requirement, icon) VALUES (?, ?, ?, ?)",
                  (badge_name, badge_type, requirement, '🏆'))
    
    conn.commit()
    conn.close()

def calculate_impact(trash_bags, plastic_weight):
    """Calculate environmental impact metrics"""
    co2_saved = trash_bags * 2.5  # kg CO2 per bag
    plastic_reduced = plastic_weight * 0.8  # kg plastic
    points = int((trash_bags * 10) + (plastic_weight * 5))
    return {
        'co2_saved': round(co2_saved, 2),
        'plastic_reduced': round(plastic_reduced, 2),
        'points': points
    }

def get_user_rank(total_points):
    """Determine user rank based on points"""
    if total_points < 50:
        return 'Beginner'
    elif total_points < 150:
        return 'Eco Warrior'
    elif total_points < 300:
        return 'Environmental Hero'
    else:
        return 'Sustainability Champion'

def generate_qr_code(site_id):
    """Generate QR code for cleanup site"""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(f'http://localhost:5000/verify/{site_id}')
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    
    # Convert to base64
    buffered = BytesIO()
    img.save(buffered, format='PNG')
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return img_str

# Routes
@app.route('/')
def index():
    """Homepage with map"""
    conn = get_db()
    c = conn.cursor()
    
    # Get all cleanup sites
    c.execute("SELECT * FROM cleanup_sites")
    sites = c.fetchall()
    
    # Get global stats
    c.execute("SELECT COUNT(*) as total_sites FROM cleanup_sites WHERE status='completed'")
    total_cleanups = c.fetchone()['total_sites']
    
    c.execute("SELECT SUM(trash_bags) as total_bags FROM cleanup_sites WHERE status='completed'")
    result = c.fetchone()
    total_bags = result['total_bags'] if result['total_bags'] else 0
    
    conn.close()
    
    sites_json = [dict(site) for site in sites]
    return render_template('index.html', sites=json.dumps(sites_json), 
                          total_cleanups=total_cleanups, total_bags=total_bags)

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db()
        c = conn.cursor()
        
        try:
            c.execute("INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                      (username, email, password))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('register.html', error='Username or email already exists')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    """User dashboard"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    
    # Get user stats
    c.execute("SELECT * FROM users WHERE id=?", (user_id,))
    user = c.fetchone()
    
    # Get user's cleanups
    c.execute("""SELECT ca.*, cs.site_name FROM cleanup_activities ca
                 JOIN cleanup_sites cs ON ca.site_id = cs.id
                 WHERE ca.user_id=? ORDER BY ca.activity_date DESC LIMIT 10""", (user_id,))
    activities = c.fetchall()
    
    # Get user's achievements
    c.execute("""SELECT a.* FROM achievements a
                 JOIN user_achievements ua ON a.id = ua.achievement_id
                 WHERE ua.user_id=?""", (user_id,))
    achievements = c.fetchall()
    
    conn.close()
    
    return render_template('dashboard.html', user=user, activities=activities, achievements=achievements)

@app.route('/create-cleanup', methods=['GET', 'POST'])
def create_cleanup():
    """Create new cleanup site"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        site_name = request.form.get('site_name')
        latitude = float(request.form.get('latitude'))
        longitude = float(request.form.get('longitude'))
        description = request.form.get('description')
        
        conn = get_db()
        c = conn.cursor()
        c.execute("""INSERT INTO cleanup_sites 
                     (site_name, latitude, longitude, description, created_by)
                     VALUES (?, ?, ?, ?, ?)""",
                  (site_name, latitude, longitude, description, session['user_id']))
        conn.commit()
        site_id = c.lastrowid
        
        # Generate QR code
        qr_code = generate_qr_code(site_id)
        c.execute("UPDATE cleanup_sites SET qr_code=? WHERE id=?", (qr_code, site_id))
        conn.commit()
        conn.close()
        
        return redirect(url_for('site_detail', site_id=site_id))
    
    return render_template('create_cleanup.html')

@app.route('/site/<int:site_id>')
def site_detail(site_id):
    """View specific cleanup site"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("SELECT * FROM cleanup_sites WHERE id=?", (site_id,))
    site = c.fetchone()
    
    if not site:
        conn.close()
        return "Site not found", 404
    
    c.execute("""SELECT ca.*, u.username FROM cleanup_activities ca
                 JOIN users u ON ca.user_id = u.id
                 WHERE ca.site_id=? ORDER BY ca.activity_date DESC""", (site_id,))
    activities = c.fetchall()
    
    conn.close()
    return render_template('site_detail.html', site=site, activities=activities)

@app.route('/api/upload-photo/<int:site_id>/<photo_type>', methods=['POST'])
def upload_photo(site_id, photo_type):
    """Upload before/after photo"""
    if 'photo' not in request.files:
        return jsonify({'error': 'No photo provided'}), 400
    
    file = request.files['photo']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    # Save file
    filename = f"{site_id}_{datetime.now().timestamp()}.png"
    filepath = os.path.join(UPLOAD_FOLDER, photo_type, filename)
    file.save(filepath)
    
    # Update database
    conn = get_db()
    c = conn.cursor()
    column = 'before_image' if photo_type == 'before' else 'after_image'
    c.execute(f"UPDATE cleanup_sites SET {column}=? WHERE id=?", 
              (f'uploads/{photo_type}/{filename}', site_id))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'filename': filename})

@app.route('/api/log-cleanup/<int:site_id>', methods=['POST'])
def log_cleanup(site_id):
    """Log cleanup activity"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.get_json()
    trash_bags = float(data.get('trash_bags', 0))
    plastic_weight = float(data.get('plastic_weight', 0))
    
    # Calculate impact
    impact = calculate_impact(trash_bags, plastic_weight)
    
    conn = get_db()
    c = conn.cursor()
    
    # Insert activity
    c.execute("""INSERT INTO cleanup_activities 
                 (user_id, site_id, trash_collected, points_earned)
                 VALUES (?, ?, ?, ?)""",
              (session['user_id'], site_id, trash_bags, impact['points']))
    
    # Update site
    c.execute("""UPDATE cleanup_sites 
                 SET trash_bags = trash_bags + ?,
                     plastic_weight = plastic_weight + ?,
                     status = 'completed'
                 WHERE id=?""",
              (trash_bags, plastic_weight, site_id))
    
    # Update user points
    c.execute("""UPDATE users SET total_points = total_points + ? WHERE id=?""",
              (impact['points'], session['user_id']))
    
    # Check for achievements
    c.execute("SELECT total_points FROM users WHERE id=?", (session['user_id'],))
    user_points = c.fetchone()['total_points']
    
    c.execute("""SELECT a.id FROM achievements a
                 WHERE a.requirement <= ? 
                 AND a.id NOT IN (SELECT achievement_id FROM user_achievements WHERE user_id=?)""",
              (user_points, session['user_id']))
    new_achievements = c.fetchall()
    
    for achievement in new_achievements:
        c.execute("""INSERT INTO user_achievements (user_id, achievement_id) 
                     VALUES (?, ?)""", (session['user_id'], achievement['id']))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'impact': impact,
        'new_achievements': len(new_achievements) > 0
    })

@app.route('/leaderboard')
def leaderboard():
    """View global leaderboard"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("""SELECT username, total_points, rank FROM users 
                 ORDER BY total_points DESC LIMIT 50""")
    users = c.fetchall()
    conn.close()
    
    return render_template('leaderboard.html', users=users)

@app.route('/api/stats')
def get_stats():
    """Get global statistics"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) as total FROM users")
    total_users = c.fetchone()['total']
    
    c.execute("SELECT COUNT(*) as total FROM cleanup_sites WHERE status='completed'")
    total_cleanups = c.fetchone()['total']
    
    c.execute("SELECT SUM(trash_bags) as total FROM cleanup_sites WHERE status='completed'")
    result = c.fetchone()
    total_bags = result['total'] if result['total'] else 0
    
    c.execute("SELECT SUM(plastic_weight) as total FROM cleanup_sites WHERE status='completed'")
    result = c.fetchone()
    total_plastic = result['total'] if result['total'] else 0
    
    # Calculate CO2 saved (2.5 kg CO2 per bag of trash)
    co2_saved = total_bags * 2.5
    
    conn.close()
    
    return jsonify({
        'total_users': total_users,
        'total_cleanups': total_cleanups,
        'total_bags': total_bags,
        'total_plastic': round(total_plastic, 2),
        'co2_saved': round(co2_saved, 2)
    })

@app.route('/verify/<int:site_id>')
def verify_cleanup(site_id):
    """Verify cleanup via QR code"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM cleanup_sites WHERE id=?", (site_id,))
    site = c.fetchone()
    conn.close()
    
    if not site:
        return "Site not found", 404
    
    return render_template('verify.html', site=site)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)