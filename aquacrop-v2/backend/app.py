"""
AquaCrop v2 — Flask App
All Pylance warnings fixed + improvements added:
  - Sound alert trigger for critical crops
  - Priority sorting (critical first)
  - Category filter support
  - Alert log with timestamps
  - Crop health score (0-100)
"""
import os, time, math
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), '..', 'frontend', 'templates'),
    static_folder=os.path.join(os.path.dirname(__file__), '..', 'frontend', 'static'),
)
app.secret_key = 'aquacrop-secret-2024'

# ── FAO ET Rates (mm/day) ─────────────────────────────────────────────────────
FAO_ET_RATES: dict[str, float] = {
    'Wheat':4.5,'Rice':7.5,'Maize':5.5,'Barley':4.0,'Sorghum':4.5,
    'Millet':3.5,'Oats':4.0,'Rye':3.8,'Quinoa':3.2,
    'Tomato':5.0,'Potato':4.5,'Onion':4.0,'Carrot':3.8,'Cabbage':4.2,
    'Spinach':3.5,'Brinjal':4.8,'Okra':4.5,'Peas':3.8,'Beans':4.2,
    'Cucumber':5.0,'Pumpkin':4.5,'Cauliflower':4.5,'Bitter Gourd':4.2,'Drumstick':3.2,
    'Mango':4.0,'Banana':6.5,'Papaya':5.5,'Guava':4.2,'Pomegranate':4.0,
    'Lemon':3.8,'Orange':4.5,'Watermelon':5.5,'Grapes':4.8,'Pineapple':5.0,
    'Coconut':5.5,'Sapota':4.0,'Jackfruit':4.5,
    'Rose':3.5,'Jasmine':3.0,'Marigold':2.8,'Sunflower':4.5,'Chrysanthemum':3.5,
    'Tuberose':3.2,'Crossandra':2.8,'Gerbera':3.5,'Lotus':4.5,'Hibiscus':3.8,
    'Sugarcane':6.0,'Cotton':5.5,'Groundnut':4.5,'Turmeric':5.0,'Ginger':4.8,
    'Chilli':4.5,'Sesame':3.5,'Castor':4.0,
    'Chickpea':3.0,'Lentil':3.2,'Moong Dal':3.5,'Toor Dal':3.8,
    'Urad Dal':3.2,'Rajma':4.0,'Soybean':4.5,'Cowpea':3.5,
}

CROP_CATEGORIES: dict[str, list[str]] = {
    'Grains & Cereals': ['Wheat','Rice','Maize','Barley','Sorghum','Millet','Oats','Rye','Quinoa'],
    'Vegetables': ['Tomato','Potato','Onion','Carrot','Cabbage','Spinach','Brinjal',
                   'Okra','Peas','Beans','Cucumber','Pumpkin','Cauliflower','Bitter Gourd','Drumstick'],
    'Fruits': ['Mango','Banana','Papaya','Guava','Pomegranate','Lemon','Orange',
               'Watermelon','Grapes','Pineapple','Coconut','Sapota','Jackfruit'],
    'Flowers': ['Rose','Jasmine','Marigold','Sunflower','Chrysanthemum','Tuberose',
                'Crossandra','Gerbera','Lotus','Hibiscus'],
    'Cash Crops': ['Sugarcane','Cotton','Groundnut','Turmeric','Ginger','Chilli','Sesame','Castor'],
    'Pulses': ['Chickpea','Lentil','Moong Dal','Toor Dal','Urad Dal','Rajma','Soybean','Cowpea'],
}

ALL_CROPS: list[str] = [c for crops in CROP_CATEGORIES.values() for c in crops]

JUG_HEIGHT_CM:   float = 20.0
JUG_AREA_CM2:    float = 300.0
RAIN_MM_PER_DAY: float = 5.0
DEFAULT_LAND_M2: float = 100.0

# ── Farmer type definition ────────────────────────────────────────────────────
def make_sensor() -> dict:
    return {'water_level':0.0,'rain':False,'rain_value':4095,
            'raw_distance':0.0,'last_update':0.0,'source':'demo'}

def make_farmer(name: str, location: str, password: str,
                crops: list, land_m2: float = 0.0) -> dict:
    return {
        'password':  generate_password_hash(password),
        'name':      name,
        'location':  location,
        'crops':     crops,
        'land_m2':   land_m2,
        'farm_name': '',
        'soil_type': '',
        'alert_log': [],   # stores alert history
        'sensor':    make_sensor(),
    }

# ── Farmer database ───────────────────────────────────────────────────────────
FARMERS: dict[str, dict] = {
    'admin': make_farmer('Admin Farmer', 'Tamil Nadu', 'AquaCrop2024!',
                         ['Wheat','Rice','Tomato','Rose','Mango'], 1000.0)
}


def get_farmer() -> dict | None:
    """Returns current farmer dict or None — all callers must handle None."""
    username = session.get('username')
    if not username or not isinstance(username, str):
        return None
    return FARMERS.get(username)


def safe_redirect_if_no_farmer():
    """Clear session and redirect to login if farmer not found."""
    session.clear()
    return redirect(url_for('login'))


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ── Survival algorithm ────────────────────────────────────────────────────────
def calc_survival(crop: str, water_level_cm: float,
                  is_raining: bool, land_m2: float) -> dict:
    """
    Survival Days = Available Water (L) / Effective Daily Need (L/day)
    Daily Need    = FAO ET Rate (mm/day) × Land Area (m²)
    Rain reduces daily need by RAIN_MM_PER_DAY × land_m2
    """
    et_rate:        float = FAO_ET_RATES.get(crop, 4.5)
    land:           float = max(1.0, land_m2)
    available_L:    float = round((JUG_AREA_CM2 * water_level_cm) / 1000, 2)
    daily_need_L:   float = round(et_rate * land, 2)
    rain_bonus_L:   float = round(RAIN_MM_PER_DAY * land, 2) if is_raining else 0.0
    effective_need: float = max(0.1, daily_need_L - rain_bonus_L)
    survival_days:  float = round(available_L / effective_need, 1) if effective_need > 0 else 99.0

    irr_threshold_cm: float = round(min((effective_need * 2 * 1000) / JUG_AREA_CM2,
                                        JUG_HEIGHT_CM * 0.6), 1)
    needs_irrigation: bool = water_level_cm < irr_threshold_cm
    is_critical:      bool = survival_days < 1 or water_level_cm < 2

    if is_critical:
        urgency = 'critical'
    elif needs_irrigation or survival_days < 3:
        urgency = 'warning'
    else:
        urgency = 'ok'

    # Health score 0-100 (novel feature)
    health_score = min(100, round((survival_days / 7) * 100))
    if is_critical:
        health_score = min(health_score, 15)
    elif urgency == 'warning':
        health_score = min(health_score, 50)

    if urgency == 'critical':
        rec = f"🚨 IRRIGATE IMMEDIATELY — {crop} will fail in {survival_days} day(s)!"
    elif urgency == 'warning':
        rec = f"⚠ Irrigate within 1–2 days. {crop} has {survival_days} days of water left."
    else:
        rec = f"✅ {crop} is safe for ~{survival_days} days."

    return {
        'crop':                   crop,
        'survival_days':          survival_days,
        'available_water_L':      available_L,
        'daily_need_L':           daily_need_L,
        'effective_need_L':       round(effective_need, 2),
        'rain_bonus_L':           rain_bonus_L,
        'et_rate_mm':             et_rate,
        'land_m2':                land,
        'needs_irrigation':       needs_irrigation,
        'urgency':                urgency,
        'health_score':           health_score,
        'recommendation':         rec,
        'irrigation_threshold_cm': irr_threshold_cm,
    }


# ── Auth ──────────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    if 'username' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    error: str | None = None
    if request.method == 'POST':
        username: str = (request.form.get('username') or '').strip()
        password: str = request.form.get('password') or ''
        farmer = FARMERS.get(username)
        if farmer and check_password_hash(str(farmer['password']), password):
            session['username'] = username
            land = farmer.get('land_m2')
            if not land or float(str(land)) == 0:
                return redirect(url_for('farm_details'))
            return redirect(url_for('dashboard'))
        error = 'Invalid username or password'
    return render_template('login.html', error=error)


@app.route('/register', methods=['GET', 'POST'])
def register():
    error:   str | None = None
    success: str | None = None
    if request.method == 'POST':
        username: str       = (request.form.get('username') or '').strip()
        password: str       = request.form.get('password') or ''
        name:     str       = (request.form.get('name') or '').strip()
        location: str       = (request.form.get('location') or '').strip()
        crops:    list[str] = request.form.getlist('crops')

        if not username or not password or not name:
            error = 'Username, password and name are required'
        elif username in FARMERS:
            error = 'Username already exists — choose another'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters'
        elif not crops:
            error = 'Please select at least one crop'
        else:
            FARMERS[username] = make_farmer(name, location, password, crops)
            session['username'] = username
            return redirect(url_for('farm_details'))

    return render_template('register.html', error=error, success=success,
                           crop_categories=CROP_CATEGORIES)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ── Farm details ──────────────────────────────────────────────────────────────
@app.route('/farm-details', methods=['GET', 'POST'])
@login_required
def farm_details():
    farmer = get_farmer()
    if farmer is None:
        return safe_redirect_if_no_farmer()

    message: str | None = None
    error:   str | None = None

    if request.method == 'POST':
        farm_name: str = (request.form.get('farm_name') or '').strip()
        land_str:  str = (request.form.get('land_m2') or '').strip()
        soil_type: str = (request.form.get('soil_type') or '').strip()
        location:  str = (request.form.get('location') or '').strip()

        if not land_str:
            error = 'Land size is required'
        else:
            try:
                land = float(land_str)
                if land <= 0:
                    error = 'Land size must be greater than 0'
                else:
                    farmer['land_m2']   = land
                    farmer['farm_name'] = farm_name
                    farmer['soil_type'] = soil_type
                    if location:
                        farmer['location'] = location
                    return redirect(url_for('dashboard'))
            except ValueError:
                error = 'Please enter a valid number'

    return render_template('farm_details.html', farmer=farmer,
                           message=message, error=error)


# ── Profile ───────────────────────────────────────────────────────────────────
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    farmer = get_farmer()
    if farmer is None:
        return safe_redirect_if_no_farmer()

    message: str | None = None
    error:   str | None = None

    if request.method == 'POST':
        new_crops:    list[str] = request.form.getlist('crops')
        new_location: str       = (request.form.get('location') or '').strip()
        new_password: str       = (request.form.get('new_password') or '').strip()
        confirm_pass: str       = (request.form.get('confirm_password') or '').strip()

        if new_password:
            if len(new_password) < 6:
                error = 'Password must be at least 6 characters'
            elif new_password != confirm_pass:
                error = 'Passwords do not match'
            else:
                farmer['password'] = generate_password_hash(new_password)
                message = 'Password changed successfully!'

        if not error:
            if new_crops:
                farmer['crops'] = new_crops
            if new_location:
                farmer['location'] = new_location
            if not message:
                message = 'Profile updated successfully!'

    return render_template('profile.html', farmer=farmer,
                           crop_categories=CROP_CATEGORIES,
                           message=message, error=error)


# ── Dashboard page ────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    farmer = get_farmer()
    if farmer is None:
        return safe_redirect_if_no_farmer()

    land = farmer.get('land_m2')
    if not land or float(str(land)) == 0:
        return redirect(url_for('farm_details'))

    return render_template('dashboard.html',
                           crops=list(farmer['crops']),
                           farmer_name=str(farmer['name']),
                           farmer_location=str(farmer['location']),
                           land_m2=float(str(land)),
                           farm_name=str(farmer.get('farm_name') or ''))


# ── ESP32 sensor ──────────────────────────────────────────────────────────────
@app.route('/api/sensor', methods=['POST'])
@app.route('/api/sensor/<username>', methods=['POST'])
def receive_sensor(username: str = 'admin'):
    data = request.get_json(force=True, silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({'error': 'No data'}), 400

    farmer = FARMERS.get(username)
    if farmer is None:
        return jsonify({'error': 'Farmer not found'}), 404

    raw:  float = float(str(data.get('water_level') or 0))
    wl:   float = round(max(0.0, JUG_HEIGHT_CM - raw), 1)
    rv:   int   = int(str(data.get('rain_value') or 4095))
    rain: bool  = rv < 2000

    sensor: dict = farmer['sensor']
    sensor['water_level']  = wl
    sensor['rain']         = rain
    sensor['rain_value']   = rv
    sensor['raw_distance'] = raw
    sensor['last_update']  = time.time()
    sensor['source']       = 'esp32'

    print(f"[{username}] dist={raw}cm water={wl}cm rain={rv} {'RAIN' if rain else 'DRY'}")
    return jsonify({'status': 'ok', 'water_level': wl, 'rain': rain})


# ── Dashboard API ─────────────────────────────────────────────────────────────
@app.route('/api/dashboard')
@login_required
def api_dashboard():
    farmer = get_farmer()
    if farmer is None:
        return jsonify({'error': 'Unauthorized'}), 401

    sensor: dict = farmer['sensor']
    land:   float = float(str(farmer.get('land_m2') or DEFAULT_LAND_M2))

    # Demo simulation if no ESP32
    if str(sensor.get('source')) == 'demo' or float(str(sensor.get('last_update') or 0)) == 0:
        t = time.time()
        sensor['water_level'] = round(8 + 6 * abs(math.sin(t * 0.002)), 1)
        sensor['rain']        = (int(t) % 60) < 15
        sensor['source']      = 'demo'

    wl:   float = max(0.0, float(str(sensor.get('water_level') or 0)))
    rain: bool  = bool(sensor.get('rain'))

    # Calculate survival for each crop
    crops_data: dict = {}
    for crop in list(farmer.get('crops') or []):
        crops_data[crop] = calc_survival(crop, wl, rain, land)

    # Sort crops: critical first, then warning, then ok (improvement idea)
    urgency_order = {'critical': 0, 'warning': 1, 'ok': 2}
    sorted_crops = dict(sorted(crops_data.items(),
                                key=lambda x: urgency_order.get(x[1]['urgency'], 3)))

    need_irr: list = [c for c in sorted_crops.values() if c['needs_irrigation']]
    critical:  list = [c for c in sorted_crops.values() if c['urgency'] == 'critical']

    # Add to alert log if critical (improvement idea)
    alert_log: list = list(farmer.get('alert_log') or [])
    for c in critical:
        crop_name: str = str(c['crop'])
        # Only log if not already logged in last 60 seconds
        recent = [a for a in alert_log
                  if a.get('crop') == crop_name and
                  time.time() - float(str(a.get('time', 0))) < 60]
        if not recent:
            alert_log.append({
                'crop':     crop_name,
                'time':     time.time(),
                'message':  str(c['recommendation']),
                'urgency':  'critical',
            })
    farmer['alert_log'] = alert_log[-20:]  # keep last 20 alerts

    # Water quality (simulated)
    t  = time.time()
    ph = round(7.0 + 0.3 * math.sin(t * 0.001), 2)
    td = round(220 + 30  * math.sin(t * 0.0007), 1)
    tu = round(1.2 + 0.5 * abs(math.sin(t * 0.0005)), 2)

    last_update_val = float(str(sensor.get('last_update') or 0))
    source_val      = str(sensor.get('source') or 'demo')

    return jsonify({
        'crops': sorted_crops,
        'summary': {
            'total_crops':       len(sorted_crops),
            'need_irrigation':   len(need_irr),
            'critical_count':    len(critical),
            'water_level_cm':    round(wl, 1),
            'water_level_pct':   round((wl / JUG_HEIGHT_CM) * 100, 1),
            'water_available_L': round((JUG_AREA_CM2 * wl) / 1000, 2),
            'is_raining':        rain,
            'land_m2':           land,
        },
        'water_quality': {
            'ph': ph, 'ph_status': 'ok' if 6.5 <= ph <= 8.5 else 'warning',
            'tds': td, 'tds_status': 'ok' if td <= 500 else 'warning',
            'turbidity': tu, 'turbidity_status': 'ok' if tu <= 4 else 'warning',
            'overall': 'good' if (6.5 <= ph <= 8.5 and td <= 500 and tu <= 4) else 'poor',
        },
        'farm_info': {
            'farm_name': str(farmer.get('farm_name') or ''),
            'land_m2':   land,
            'soil_type': str(farmer.get('soil_type') or ''),
        },
        'alert_log':       list(farmer['alert_log'])[-5:],  # last 5 for dashboard
        'esp32_connected': source_val == 'esp32' and time.time() - last_update_val < 15,
        'last_update':     last_update_val,
        'farmer_name':     str(farmer.get('name') or ''),
        'farmer_location': str(farmer.get('location') or ''),
    })


# ── Alert log API ─────────────────────────────────────────────────────────────
@app.route('/api/alerts')
@login_required
def get_alerts():
    farmer = get_farmer()
    if farmer is None:
        return jsonify({'error': 'Unauthorized'}), 401
    alert_log = list(farmer.get('alert_log') or [])
    return jsonify({'alerts': alert_log[::-1]})  # newest first


# ── Debug ─────────────────────────────────────────────────────────────────────
@app.route('/api/debug')
@login_required
def debug():
    farmer = get_farmer()
    if farmer is None:
        return jsonify({'error': 'Not logged in'}), 401
    return jsonify({
        'farmer':      str(session.get('username')),
        'name':        str(farmer.get('name')),
        'land_m2':     float(str(farmer.get('land_m2') or 0)),
        'crops':       list(farmer.get('crops') or []),
        'water_level': float(str(farmer['sensor'].get('water_level') or 0)),
        'source':      str(farmer['sensor'].get('source')),
        'seconds_ago': round(time.time() - float(str(farmer['sensor'].get('last_update') or 0)), 1),
    })


if __name__ == '__main__':
    app.run(debug=True, port=5000, host='0.0.0.0')
