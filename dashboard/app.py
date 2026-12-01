import os
from datetime import timedelta
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from authlib.integrations.flask_client import OAuth


# --------------------------------------------------
# Load environment variables
# --------------------------------------------------

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

load_dotenv(
    os.path.join(PROJECT_ROOT, ".env")
)


# --------------------------------------------------
# Flask configuration
# --------------------------------------------------

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is missing from the .env file."
    )

# Session settings
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_PATH"] = "/"
app.config["SESSION_COOKIE_DOMAIN"] = None

# Local HTTP development: false
# HTTPS production deployment: set SESSION_COOKIE_SECURE=true
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv(
        "SESSION_COOKIE_SECURE",
        "false"
    ).lower() == "true"
)

# Keep login session for 8 hours
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
    hours=8
)

app.config["SESSION_REFRESH_EACH_REQUEST"] = False


# --------------------------------------------------
# AWS API configuration
# --------------------------------------------------

BASE_API_URL = os.getenv(
    "BASE_API_URL",
    "https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com"
).strip().rstrip("/")

READINGS_API_URL = (
    f"{BASE_API_URL}/readings"
)

INCIDENTS_API_URL = (
    f"{BASE_API_URL}/incidents"
)

HISTORY_API_URL = (
    f"{BASE_API_URL}/incidents/history"
)

UPDATE_INCIDENT_API_URL = (
    f"{BASE_API_URL}/incidents/update"
)


# --------------------------------------------------
# IoT device configuration
# --------------------------------------------------

DEVICE_ID = os.getenv(
    "DEVICE_ID",
    "EnvironmentalSensor01"
)


# --------------------------------------------------
# Cognito configuration
# --------------------------------------------------

COGNITO_DOMAIN = os.getenv(
    "COGNITO_DOMAIN",
    ""
).strip().rstrip("/")

COGNITO_CLIENT_ID = os.getenv(
    "COGNITO_CLIENT_ID",
    ""
).strip()

COGNITO_CLIENT_SECRET = os.getenv(
    "COGNITO_CLIENT_SECRET",
    ""
).strip()

COGNITO_ISSUER = os.getenv(
    "COGNITO_ISSUER",
    ""
).strip().rstrip("/")

APP_BASE_URL = os.getenv(
    "APP_BASE_URL",
    "http://127.0.0.1:5000"
).strip().rstrip("/")


if not all([
    COGNITO_DOMAIN,
    COGNITO_CLIENT_ID,
    COGNITO_CLIENT_SECRET,
    COGNITO_ISSUER
]):
    raise RuntimeError(
        "One or more Cognito settings are missing from .env."
    )


# --------------------------------------------------
# Cognito OAuth setup
# --------------------------------------------------

oauth = OAuth(app)

oauth.register(
    name="cognito",
    client_id=COGNITO_CLIENT_ID,
    client_secret=COGNITO_CLIENT_SECRET,
    server_metadata_url=(
        f"{COGNITO_ISSUER}/.well-known/openid-configuration"
    ),
    client_kwargs={
        "scope": "openid email"
    }
)


# --------------------------------------------------
# Helper: retrieve environmental readings
# --------------------------------------------------

def get_readings():

    try:
        response = requests.get(
            READINGS_API_URL,
            params={
                "device_id": DEVICE_ID,
                "limit": 500
            },
            timeout=10
        )

        response.raise_for_status()

        readings = response.json()

        if isinstance(readings, list):
            return readings

        if isinstance(readings, dict):
            return readings.get(
                "readings",
                []
            )

        return []

    except requests.exceptions.RequestException:
        app.logger.exception(
            "Unable to retrieve readings"
        )
        return []

    except ValueError:
        app.logger.exception(
            "Invalid readings API response"
        )
        return []


# --------------------------------------------------
# Helper: retrieve active incidents
# --------------------------------------------------

def get_incidents():

    try:
        response = requests.get(
            INCIDENTS_API_URL,
            timeout=10
        )

        response.raise_for_status()

        incidents = response.json()

        if isinstance(incidents, list):
            return incidents

        if isinstance(incidents, dict):
            return incidents.get(
                "incidents",
                []
            )

        return []

    except requests.exceptions.RequestException:
        app.logger.exception(
            "Unable to retrieve incidents"
        )
        return []

    except ValueError:
        app.logger.exception(
            "Invalid incidents API response"
        )
        return []


# --------------------------------------------------
# Helper: retrieve incident history
# --------------------------------------------------

def get_incident_history():

    try:
        response = requests.get(
            HISTORY_API_URL,
            timeout=10
        )

        response.raise_for_status()

        history = response.json()

        if isinstance(history, list):
            return history

        if isinstance(history, dict):
            return history.get(
                "history",
                []
            )

        return []

    except requests.exceptions.RequestException:
        app.logger.exception(
            "Unable to retrieve incident history"
        )
        return []

    except ValueError:
        app.logger.exception(
            "Invalid incident history API response"
        )
        return []


# --------------------------------------------------
# Home page
# --------------------------------------------------

@app.route("/")
def home():

    role = session.get("role")

    if role == "Administrator":
        return redirect(
            url_for("admin_dashboard")
        )

    if role == "Technician":
        return redirect(
            url_for("technician_dashboard")
        )

    return redirect(
        url_for("login")
    )


# --------------------------------------------------
# Cognito login
# --------------------------------------------------

@app.route("/login")
def login():

    # Do not clear the session here.
    # Authlib stores OAuth state in the session.
    # Clearing it repeatedly can interfere with login.

    callback_url = url_for(
        "callback",
        _external=True
    )

    return oauth.cognito.authorize_redirect(
        callback_url
    )


# --------------------------------------------------
# Cognito callback
# --------------------------------------------------

@app.route("/callback")
def callback():

    try:
        token = oauth.cognito.authorize_access_token()

        user_info = token.get("userinfo")

        if not user_info:
            user_info = oauth.cognito.parse_id_token(
                token
            )

        groups = user_info.get(
            "cognito:groups",
            []
        )

        if isinstance(groups, str):
            groups = [groups]

        # Administrator takes priority
        if "Administrator" in groups:
            role = "Administrator"

        elif "Technician" in groups:
            role = "Technician"

        else:
            session.clear()

            return (
                "Access denied. Your Cognito account is not "
                "assigned to an authorised group.",
                403
            )

        # Make the session permanent
        session.permanent = True

        session["role"] = role
        session["user_email"] = user_info.get(
            "email",
            ""
        )
        session["user_id"] = user_info.get(
            "sub",
            ""
        )

        app.logger.info(
            "Login successful for role: %s",
            role
        )

        return redirect(
            url_for("home")
        )

    except Exception:
        app.logger.exception(
            "Cognito login failed"
        )

        session.clear()

        return (
            "Login failed. Please try again.",
            401
        )


# --------------------------------------------------
# Administrator dashboard
# --------------------------------------------------

@app.route("/admin")
def admin_dashboard():

    if session.get("role") != "Administrator":
        return redirect(
            url_for("login")
        )

    readings = get_readings()
    incidents = get_incidents()
    incident_history = get_incident_history()

    total_readings = len(readings)

    latest_reading = (
        readings[0] if readings else None
    )

    normal_count = sum(
        1 for reading in readings
        if reading.get("status") == "NORMAL"
    )

    warning_count = sum(
        1 for reading in readings
        if reading.get("status") == "WARNING"
    )

    critical_count = sum(
        1 for reading in readings
        if reading.get("status") == "CRITICAL"
    )

    return render_template(
        "admin.html",
        readings=readings,
        incidents=incidents,
        incident_history=incident_history,
        total_readings=total_readings,
        latest_reading=latest_reading,
        normal_count=normal_count,
        warning_count=warning_count,
        critical_count=critical_count,
        active_incident_count=len(incidents)
    )


# --------------------------------------------------
# Technician dashboard
# --------------------------------------------------

@app.route("/technician")
def technician_dashboard():

    if session.get("role") != "Technician":
        return redirect(
            url_for("login")
        )

    incidents = get_incidents()

    return render_template(
        "technician.html",
        incidents=incidents
    )


# --------------------------------------------------
# Technician incident actions
# --------------------------------------------------

@app.route(
    "/technician/action",
    methods=["POST"]
)
def technician_action():

    if session.get("role") != "Technician":
        return redirect(
            url_for("login")
        )

    action = request.form.get(
        "action",
        ""
    ).strip().upper()

    device_id = request.form.get(
        "device_id",
        ""
    ).strip()

    if not device_id:
        flash(
            "Device ID is missing.",
            "error"
        )

        return redirect(
            url_for("technician_dashboard")
        )

    data = {
        "action": action,
        "device_id": device_id
    }

    # Maintenance report
    if action == "SUBMIT_REPORT":

        report = request.form.get(
            "report",
            ""
        ).strip()

        if not report:
            flash(
                "Please enter a maintenance report.",
                "error"
            )

            return redirect(
                url_for("technician_dashboard")
            )

        data["report"] = report

    # Resolve incident
    elif action == "RESOLVE":

        resolution_note = request.form.get(
            "resolution_note",
            ""
        ).strip()

        if not resolution_note:
            flash(
                "Please enter a resolution note.",
                "error"
            )

            return redirect(
                url_for("technician_dashboard")
            )

        data["resolution_note"] = resolution_note

    # Acknowledge incident
    elif action != "ACKNOWLEDGE":

        flash(
            "Invalid technician action.",
            "error"
        )

        return redirect(
            url_for("technician_dashboard")
        )

    try:
        api_response = requests.post(
            UPDATE_INCIDENT_API_URL,
            json=data,
            timeout=15
        )

        api_response.raise_for_status()

        result = api_response.json()

        flash(
            result.get(
                "message",
                "Action completed successfully."
            ),
            "success"
        )

    except requests.exceptions.RequestException:
        app.logger.exception(
            "Unable to update incident"
        )

        flash(
            "Unable to update the incident. Please try again.",
            "error"
        )

    except ValueError:
        app.logger.exception(
            "Invalid update incident API response"
        )

        flash(
            "The server returned an invalid response.",
            "error"
        )

    return redirect(
        url_for("technician_dashboard")
    )


# --------------------------------------------------
# Cognito logout
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    logout_uri = f"{APP_BASE_URL}/login"

    logout_url = (
        f"{COGNITO_DOMAIN}/logout?"
        + urlencode({
            "client_id": COGNITO_CLIENT_ID,
            "logout_uri": logout_uri
        })
    )

    return redirect(logout_url)


# --------------------------------------------------
# Run Flask locally
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv(
            "FLASK_DEBUG",
            "false"
        ).lower() == "true"
    )