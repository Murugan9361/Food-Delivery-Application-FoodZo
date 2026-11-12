import re
import uuid
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# In-memory captured SMS store for tests and inspections
_CAPTURED_SMS = []


def clear_captured_sms():
    """Clear captured SMS list (for test isolation)."""
    global _CAPTURED_SMS
    _CAPTURED_SMS.clear()


def get_captured_sms():
    """Retrieve list of captured SMS messages."""
    return list(_CAPTURED_SMS)


def normalize_phone_number(raw_phone: str, default_country: str = 'IN'):
    """
    Normalize phone input to E.164 format (+91XXXXXXXXXX for India).
    Accepts:
      - '9876543210' -> '+919876543210'
      - '09876543210' -> '+919876543210'
      - '+919876543210' -> '+919876543210'
      - '919876543210' -> '+919876543210'
      - '98765 43210' or '98765-43210' -> '+919876543210'
    Returns (e164_phone: str, error: str)
    """
    if not raw_phone:
        return None, "Phone number is missing"

    # Strip whitespace, hyphens, parentheses
    cleaned = re.sub(r'[\s\-\(\)\.]', '', str(raw_phone).strip())

    # International number already in E.164 format (+1..., +44..., etc.)
    if cleaned.startswith('+') and not cleaned.startswith('+91'):
        if re.match(r'^\+[1-9]\d{6,14}$', cleaned):
            return cleaned, None
        return None, "Invalid international E.164 phone number"

    if default_country == 'IN':
        # Check Indian format
        if cleaned.startswith('+91'):
            digits = cleaned[3:]
        elif cleaned.startswith('91') and len(cleaned) == 12:
            digits = cleaned[2:]
        elif cleaned.startswith('0') and len(cleaned) == 11:
            digits = cleaned[1:]
        else:
            digits = cleaned

        if re.match(r'^[6-9]\d{9}$', digits):
            return f"+91{digits}", None
        return None, f"Invalid Indian mobile number: must be 10 digits starting with 6-9"

    # Fallback generic international
    if re.match(r'^\+[1-9]\d{6,14}$', cleaned):
        return cleaned, None

    return None, f"Invalid phone number format"


def mask_phone_number(phone: str) -> str:
    """Mask phone as +91******10 or similar."""
    if not phone:
        return ""
    p = str(phone).strip()
    if len(p) <= 4:
        return "****"
    if p.startswith('+91') and len(p) >= 7:
        return "+91******" + p[-2:]
    if len(p) >= 6:
        return p[:3] + "******" + p[-2:]
    return "****" + p[-2:]


def mask_sms_body(body: str) -> str:
    """
    Mask OTP numbers (4 to 6 digits) and sensitive tokens in SMS body text
    so logs NEVER record plain OTPs.
    """
    if not body:
        return ""
    # Mask 4-digit or 6-digit delivery codes
    masked = re.sub(r'(code (?:is |:)?|otp (?:is |:)?|is )(\d{4,6})', r'\1****', body, flags=re.IGNORECASE)
    # Generic standalone 4-digit code after words like 'is'
    masked = re.sub(r'\b(\d{4})\b', '****', masked)
    return masked


class SegmentInfo(int):
    """
    Subclasses int so calculate_gsm7_segments can be used as an int (segments),
    or unpacked as (chars, segments, is_gsm7).
    """
    def __new__(cls, segments, chars=0, is_gsm7=True):
        obj = super().__new__(cls, segments)
        obj.segments = segments
        obj.chars = chars
        obj.is_gsm7 = is_gsm7
        return obj

    def __iter__(self):
        yield self.chars
        yield self.segments
        yield self.is_gsm7


# Standard GSM 03.38 7-bit alphabet characters
GSM7_CHARS = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ`abcdefghijklmnopqrstuvwxyzäöñüà"
    "|^€{}[~]\\~"
)


def calculate_gsm7_segments(text: str):
    """
    Calculate SMS segment count for GSM-7 characters.
    Single segment: up to 160 chars.
    Multi-segment: 153 chars per segment.
    """
    if not text:
        return SegmentInfo(1, 0, True)
    length = len(text)
    is_gsm7 = all(c in GSM7_CHARS for c in text)

    if is_gsm7:
        if length <= 160:
            segs = 1
        else:
            segs = (length + 152) // 153
    else:
        # UCS-2 encoding: 70 chars for single segment, 67 for concatenated
        if length <= 70:
            segs = 1
        else:
            segs = (length + 66) // 67

    return SegmentInfo(segs, length, is_gsm7)


class TwilioSMSService:
    """
    Twilio SMS Client wrapper supporting console, test mocking, and production Twilio.
    """

    @classmethod
    def clear_captured(cls):
        clear_captured_sms()

    @classmethod
    def get_captured(cls):
        return get_captured_sms()

    @classmethod
    def send_sms(cls, to_phone_e164: str, body_text: str, **kwargs):
        """
        Dispatch SMS to normalized E.164 phone number.
        Returns:
          {
             'success': bool,
             'sid': str,
             'status': str, # 'SENT' or 'FAILED'
             'error_code': str,
             'error_message': str,
             'segments': int
          }
        """
        segments = calculate_gsm7_segments(body_text)
        backend = getattr(settings, 'SMS_BACKEND', 'console').lower()
        is_testing = getattr(settings, 'IS_TESTING', False)
        sms_enabled = getattr(settings, 'SMS_ENABLED', True)

        if not sms_enabled:
            return {
                'success': False,
                'sid': '',
                'status': 'FAILED',
                'error_code': 'SMS_DISABLED',
                'error_message': 'SMS dispatch is disabled in platform settings',
                'segments': segments,
            }

        # In testing or console mode: capture locally without network calls
        if backend == 'console' or is_testing:
            mock_sid = f"SM_CONSOLE_{uuid.uuid4().hex[:16]}"
            record = {
                'to': to_phone_e164,
                'body': body_text,
                'sid': mock_sid,
                'status': 'sent',
            }
            _CAPTURED_SMS.append(record)
            if not is_testing:
                print(f"[CONSOLE SMS] To: {mask_phone_number(to_phone_e164)} | Length: {len(body_text)} chars | Segments: {segments}")
                print(f"             Body: {mask_sms_body(body_text)}")

            return {
                'success': True,
                'sid': mock_sid,
                'status': 'SENT',
                'error_code': '',
                'error_message': '',
                'segments': segments,
            }

        # Real Twilio API dispatch
        try:
            from twilio.rest import Client
            from twilio.base.exceptions import TwilioRestException

            account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
            auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')

            if not account_sid or not auth_token:
                return {
                    'success': False,
                    'sid': '',
                    'status': 'FAILED',
                    'error_code': 'CREDENTIALS_MISSING',
                    'error_message': 'Twilio Account SID or Auth Token missing in configuration',
                    'segments': segments,
                }

            client = Client(account_sid, auth_token)

            send_kwargs = {
                'to': to_phone_e164,
                'body': body_text,
            }

            messaging_service_sid = getattr(settings, 'TWILIO_MESSAGING_SERVICE_SID', '')
            from_number = getattr(settings, 'TWILIO_FROM_NUMBER', '')
            if messaging_service_sid:
                send_kwargs['messaging_service_sid'] = messaging_service_sid
            elif from_number:
                send_kwargs['from_'] = from_number

            callback_url = getattr(settings, 'TWILIO_STATUS_CALLBACK_URL', '')
            if callback_url:
                send_kwargs['status_callback'] = callback_url

            message = client.messages.create(**send_kwargs)

            return {
                'success': True,
                'sid': message.sid,
                'status': 'SENT',
                'error_code': '',
                'error_message': '',
                'segments': int(getattr(message, 'num_segments', segments) or segments),
            }

        except TwilioRestException as e:
            logger.error(f"Twilio API Error [{e.code}]: {e.msg}")
            return {
                'success': False,
                'sid': getattr(e, 'sid', '') or '',
                'status': 'FAILED',
                'error_code': str(getattr(e, 'code', 'TWILIO_ERROR')),
                'error_message': str(getattr(e, 'msg', str(e)))[:500],
                'segments': segments,
            }
        except Exception as exc:
            logger.error(f"Twilio Dispatch Exception: {exc}")
            return {
                'success': False,
                'sid': '',
                'status': 'FAILED',
                'error_code': 'DISPATCH_ERROR',
                'error_message': str(exc)[:500],
                'segments': segments,
            }
