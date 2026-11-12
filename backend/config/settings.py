import os
import sys
from pathlib import Path
from datetime import timedelta
import json

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file into os.environ if present
env_file = BASE_DIR / '.env'
if env_file.exists():
    try:
        with open(env_file, 'r', encoding='utf-8') as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith('#') and '=' in _line:
                    _k, _v = _line.split('=', 1)
                    _k = _k.strip()
                    _v = _v.strip().strip("'\"")
                    if _k not in os.environ:
                        os.environ[_k] = _v
    except Exception:
        pass
ENV_FILE_PATH = str(env_file) if env_file.exists() else None
SECRET_KEY = 'django-insecure-food-delivery-secret-key-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'food',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'food.authentication.SafeJWTAuthentication',
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '60/min',
        'user': '200/min',
        'location': '12/min',
        'registration': '5/hour',
        'otp_resend': '5/hour',
        'availability_check': '60/min',
        'admin_write': '60/min',
        'test_email': '3/hour',
        'test_sms': '3/hour',
        'twilio_webhook': '120/min',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
}

DELIVERY_RADIUS_METERS = 150

# =====================================================
# EMAIL CONFIGURATION (SMTP / Console / Locmem)
# =====================================================
IS_TESTING = 'test' in sys.argv or getattr(sys, '_called_from_test', False)

if IS_TESTING:
    REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['anon'] = '10000/min'
    REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['user'] = '10000/min'

EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND',
    'django.core.mail.backends.locmem.EmailBackend' if IS_TESTING
    else 'django.core.mail.backends.console.EmailBackend' if DEBUG
    else 'django.core.mail.backends.smtp.EmailBackend'
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'localhost')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587 if os.environ.get('EMAIL_USE_TLS') else 25))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'False').lower() in ('true', '1', 't')
EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL', 'False').lower() in ('true', '1', 't')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'FoodZo <noreply@foodzo.com>')
EMAIL_TIMEOUT = int(os.environ.get('EMAIL_TIMEOUT', 10))
SITE_URL = os.environ.get('SITE_URL', 'http://localhost:5173')

# Startup validation & warning for SMTP email (never fall back silently to console)
if 'smtp' in EMAIL_BACKEND.lower():
    missing_email_fields = []
    if not EMAIL_HOST: missing_email_fields.append('EMAIL_HOST')
    if not EMAIL_HOST_USER: missing_email_fields.append('EMAIL_HOST_USER')
    if not EMAIL_HOST_PASSWORD: missing_email_fields.append('EMAIL_HOST_PASSWORD')
    if missing_email_fields:
        print(f"[WARNING] SMTP email backend is configured but required settings are missing ({', '.join(missing_email_fields)}). Outgoing emails will fail. (No silent fallback to console).")
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        print("[WARNING] Both EMAIL_USE_TLS and EMAIL_USE_SSL are enabled. Only one protocol should be active.")

# =====================================================
# TWILIO SMS CONFIGURATION
# =====================================================
SMS_BACKEND = os.environ.get(
    'SMS_BACKEND',
    'console' if (DEBUG or IS_TESTING) else 'twilio'
)
SMS_ENABLED = os.environ.get('SMS_ENABLED', 'True').lower() in ('true', '1', 't')
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', '')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '')
TWILIO_MESSAGING_SERVICE_SID = os.environ.get('TWILIO_MESSAGING_SERVICE_SID', '')
TWILIO_FROM_NUMBER = os.environ.get('TWILIO_FROM_NUMBER', '')
TWILIO_STATUS_CALLBACK_URL = os.environ.get('TWILIO_STATUS_CALLBACK_URL', '')
SMS_DEFAULT_COUNTRY = os.environ.get('SMS_DEFAULT_COUNTRY', 'IN')
SMS_BRAND = os.environ.get('SMS_BRAND', 'FoodZo')

try:
    SMS_TEMPLATE_IDS = json.loads(os.environ.get('SMS_TEMPLATE_IDS', '{}'))
except Exception:
    SMS_TEMPLATE_IDS = {}


def mask_twilio_sid(sid: str) -> str:
    """Mask Twilio Account SID as AC********abcd."""
    if not sid:
        return ""
    sid = str(sid).strip()
    if len(sid) <= 6:
        return sid[:2] + "****"
    return sid[:2] + "********" + sid[-4:]


def mask_phone_number(phone: str) -> str:
    """Mask phone number as +91******10."""
    if not phone:
        return ""
    p = str(phone).strip()
    if len(p) <= 4:
        return "****"
    if p.startswith('+91') and len(p) >= 7:
        return "+91******" + p[-2:]
    return p[:3] + "******" + p[-2:]


# Startup validation & warning for Twilio SMS (never fall back silently to console)
if SMS_BACKEND.lower() == 'twilio' and SMS_ENABLED:
    missing_fields = []
    if not TWILIO_ACCOUNT_SID:
        missing_fields.append('TWILIO_ACCOUNT_SID')
    if not TWILIO_AUTH_TOKEN:
        missing_fields.append('TWILIO_AUTH_TOKEN')
    if not TWILIO_MESSAGING_SERVICE_SID and not TWILIO_FROM_NUMBER:
        missing_fields.append('TWILIO_MESSAGING_SERVICE_SID or TWILIO_FROM_NUMBER')
    if not TWILIO_STATUS_CALLBACK_URL:
        missing_fields.append('TWILIO_STATUS_CALLBACK_URL')
    if missing_fields:
        print(f"[WARNING] Twilio SMS backend is selected but required configuration is missing ({', '.join(missing_fields)}). Outgoing SMS will fail. (No silent fallback to console).")

# Razorpay Configuration
RAZORPAY_HANDLE = os.environ.get('RAZORPAY_HANDLE', 'razorpay.me/@murugan9348')
RAZORPAY_MERCHANT_NAME = os.environ.get('RAZORPAY_MERCHANT_NAME', 'Murugan')
RAZORPAY_UPI_ID = os.environ.get('RAZORPAY_UPI_ID', 'murugan9348@razorpay')


