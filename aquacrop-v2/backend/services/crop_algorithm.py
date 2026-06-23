"""
AquaCrop — Crop Survival Time Algorithm
========================================
Core Formula:
    Survival Days = Available Water (litres) / Daily Water Need (litres/day)

If raining:
    Survival Days = Available Water / max(0, Daily Need - Rain Contribution)
"""

# ── Crop daily water needs (litres per day for a standard 1000m² field) ──────
# Source: FAO irrigation guidelines
CROP_PROFILES = {
    'Wheat': {
        'emoji':                  '🌾',
        'daily_water_litres':     45,    # 45 L/day
        'irrigation_threshold_cm': 30,   # recommend irrigation below this
        'critical_threshold_cm':   10,   # crop in danger below this
        'color':                  '#f59e0b',
    },
    'Rice': {
        'emoji':                  '🍚',
        'daily_water_litres':     80,    # 80 L/day — highest need
        'irrigation_threshold_cm': 20,
        'critical_threshold_cm':   15,
        'color':                  '#3b82f6',
    },
    'Maize': {
        'emoji':                  '🌽',
        'daily_water_litres':     55,    # 55 L/day
        'irrigation_threshold_cm': 35,
        'critical_threshold_cm':   12,
        'color':                  '#eab308',
    },
    'Sunflower': {
        'emoji':                  '🌻',
        'daily_water_litres':     35,    # 35 L/day — drought tolerant
        'irrigation_threshold_cm': 40,
        'critical_threshold_cm':    8,
        'color':                  '#f97316',
    },
    'Tomato': {
        'emoji':                  '🍅',
        'daily_water_litres':     60,    # 60 L/day
        'irrigation_threshold_cm': 25,
        'critical_threshold_cm':   12,
        'color':                  '#ef4444',
    },
}

# ── Jug/Tank settings ────────────────────────────────────────────────────────
JUG_MAX_CM    = 20.0   # your jug height in cm (change to match your jug)
JUG_AREA_CM2  = 300.0  # jug base area in cm² (measure your jug base: width × depth)
RAIN_LITRES   = 20.0   # litres rain contributes per day when raining


def cm_to_litres(water_level_cm: float) -> float:
    """
    Convert water level in jug (cm) to litres.
    Formula: Volume = Area (cm²) × Height (cm) → convert cm³ to litres (/1000)
    """
    volume_cm3 = JUG_AREA_CM2 * water_level_cm
    return round(volume_cm3 / 1000, 2)


def estimate_survival(crop_name: str, water_level_cm: float, is_raining: bool) -> dict:
    """
    Calculate crop survival time using the formula:

        Survival Days = Available Water (L) / Daily Water Need (L/day)

    If raining, rain supplements daily need:
        Effective Daily Need = Daily Need - Rain Contribution
        Survival Days = Available Water / Effective Daily Need
    """
    profile = CROP_PROFILES.get(crop_name)
    if not profile:
        return {}

    # Step 1: Available water in litres
    available_water_L = cm_to_litres(water_level_cm)

    # Step 2: Daily water need for this crop
    daily_need_L = profile['daily_water_litres']

    # Step 3: Adjust for rain
    if is_raining:
        effective_daily_need_L = max(1, daily_need_L - RAIN_LITRES)
        rain_note = f"Rain reduces daily need from {daily_need_L}L to {effective_daily_need_L}L/day"
    else:
        effective_daily_need_L = daily_need_L
        rain_note = "No rain — full daily need applies"

    # Step 4: CORE FORMULA
    # Survival Days = Available Water / Daily Water Need
    if effective_daily_need_L <= 0:
        survival_days = 99.0
    else:
        survival_days = round(available_water_L / effective_daily_need_L, 1)

    # Step 5: Status classification
    needs_irrigation = water_level_cm < profile['irrigation_threshold_cm']
    is_critical      = water_level_cm < profile['critical_threshold_cm']

    if is_critical or survival_days < 2:
        urgency = 'critical'
    elif needs_irrigation or survival_days < 5:
        urgency = 'warning'
    else:
        urgency = 'ok'

    # Step 6: Recommendation
    if urgency == 'critical':
        recommendation = f"🚨 IRRIGATE IMMEDIATELY — only {survival_days} day(s) of water left!"
    elif urgency == 'warning':
        recommendation = f"⚠ Irrigate within 1–2 days. {survival_days} days of water remaining."
    else:
        recommendation = f"✅ {crop_name} is safe. Approximately {survival_days} days of water available."

    return {
        'crop':                   crop_name,
        'emoji':                  profile['emoji'],
        'color':                  profile['color'],

        # Core formula values — shown in dashboard detail
        'available_water_L':      available_water_L,
        'daily_need_L':           daily_need_L,
        'effective_daily_need_L': effective_daily_need_L,
        'rain_note':              rain_note,

        # Result
        'survival_days':          survival_days,

        # Status
        'needs_irrigation':       needs_irrigation,
        'urgency':                urgency,
        'recommendation':         recommendation,
        'irrigation_threshold_cm':profile['irrigation_threshold_cm'],
        'critical_threshold_cm':  profile['critical_threshold_cm'],
    }


def analyze_all_crops(water_level_cm: float, is_raining: bool) -> dict:
    """Run survival formula for all 5 crops and return full report."""
    crops = {}
    for crop_name in CROP_PROFILES:
        crops[crop_name] = estimate_survival(crop_name, water_level_cm, is_raining)

    need_irrigation = [c for c in crops.values() if c['needs_irrigation']]
    critical        = [c for c in crops.values() if c['urgency'] == 'critical']
    available_water = cm_to_litres(water_level_cm)

    return {
        'crops': crops,
        'summary': {
            'total_crops':       len(CROP_PROFILES),
            'need_irrigation':   len(need_irrigation),
            'critical_count':    len(critical),
            'water_level_cm':    round(water_level_cm, 1),
            'water_level_pct':   round((water_level_cm / JUG_MAX_CM) * 100, 1),
            'water_available_L': available_water,
            'is_raining':        is_raining,
        },
        'water_quality': check_water_quality(),
    }


def check_water_quality(ph=None, tds=None, turbidity=None) -> dict:
    """Simulated water quality — replace values with real sensor readings."""
    import math, time
    t = time.time()
    if ph       is None: ph       = round(7.0 + 0.3 * math.sin(t * 0.001), 2)
    if tds      is None: tds      = round(220 + 30  * math.sin(t * 0.0007), 1)
    if turbidity is None: turbidity = round(1.2 + 0.5 * abs(math.sin(t * 0.0005)), 2)

    return {
        'ph':               ph,
        'ph_status':        'ok' if 6.5 <= ph <= 8.5 else 'warning',
        'tds':              tds,
        'tds_status':       'ok' if 50 <= tds <= 500 else 'warning',
        'turbidity':        turbidity,
        'turbidity_status': 'ok' if turbidity <= 4.0 else 'warning',
        'overall':          'good' if (6.5 <= ph <= 8.5 and tds <= 500 and turbidity <= 4.0) else 'poor',
    }
