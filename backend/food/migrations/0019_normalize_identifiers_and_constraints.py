import re
import logging
from django.db import migrations

logger = logging.getLogger(__name__)


def normalize_phone_number(phone_raw):
    if not phone_raw:
        return ""
    s = str(phone_raw).strip()
    digits = re.sub(r'\D', '', s)
    if digits.startswith('91') and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith('0') and len(digits) == 11:
        return f"+91{digits[1:]}"
    if len(digits) == 10:
        return f"+91{digits}"
    if s.startswith('+') and len(digits) >= 10:
        return f"+{digits}"
    return s


def normalize_and_report_duplicates(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    UserProfile = apps.get_model('food', 'UserProfile')
    RiderProfile = apps.get_model('food', 'RiderProfile')

    # 1. Normalize auth_user emails and usernames
    seen_usernames = {}
    dupe_usernames = []
    seen_emails = {}
    dupe_emails = []

    for u in User.objects.all():
        clean_u = u.username.strip().lower()
        if clean_u in seen_usernames:
            dupe_usernames.append((clean_u, seen_usernames[clean_u], u.id))
        else:
            seen_usernames[clean_u] = u.id

        if u.email:
            clean_e = u.email.strip().lower()
            if clean_e != u.email:
                u.email = clean_e
                u.save(update_fields=['email'])
            if clean_e in seen_emails:
                dupe_emails.append((clean_e, seen_emails[clean_e], u.id))
            else:
                seen_emails[clean_e] = u.id

    if dupe_usernames:
        logger.warning("Data Migration: Duplicate lower(username) detected: %s", dupe_usernames)
    if dupe_emails:
        logger.warning("Data Migration: Duplicate lower(email) detected: %s", dupe_emails)

    # 2. Normalize UserProfile phones and FSSAI
    seen_phones = {}
    dupe_phones = []
    seen_fssai = {}
    dupe_fssai = []

    for prof in UserProfile.objects.all():
        if prof.phone:
            norm_p = normalize_phone_number(prof.phone)
            if norm_p != prof.phone:
                prof.phone = norm_p
                prof.save(update_fields=['phone'])
            if norm_p in seen_phones:
                dupe_phones.append((norm_p, seen_phones[norm_p], prof.id))
            else:
                seen_phones[norm_p] = prof.id

        if prof.fssai_number:
            norm_f = prof.fssai_number.strip().upper()
            if norm_f != prof.fssai_number:
                prof.fssai_number = norm_f
                prof.save(update_fields=['fssai_number'])
            if norm_f in seen_fssai:
                dupe_fssai.append((norm_f, seen_fssai[norm_f], prof.id))
            else:
                seen_fssai[norm_f] = prof.id

    if dupe_phones:
        logger.warning("Data Migration: Duplicate phone detected: %s", dupe_phones)
    if dupe_fssai:
        logger.warning("Data Migration: Duplicate FSSAI detected: %s", dupe_fssai)

    # 3. Normalize RiderProfile vehicle numbers
    seen_vehs = {}
    dupe_vehs = []
    for rp in RiderProfile.objects.all():
        if rp.vehicle_number:
            norm_v = re.sub(r'[\s\-]', '', str(rp.vehicle_number)).strip().upper()
            if norm_v != rp.vehicle_number:
                rp.vehicle_number = norm_v
                rp.save(update_fields=['vehicle_number'])
            if norm_v in seen_vehs:
                dupe_vehs.append((norm_v, seen_vehs[norm_v], rp.id))
            else:
                seen_vehs[norm_v] = rp.id

    if dupe_vehs:
        logger.warning("Data Migration: Duplicate vehicle number detected: %s", dupe_vehs)

    # 4. Create Unique Indexes if not already present
    try:
        schema_editor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_lower_email ON auth_user(LOWER(email)) WHERE email != '';"
        )
    except Exception as e:
        logger.info("idx_unique_lower_email index skipped or exists: %s", e)

    try:
        schema_editor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_userprofile_phone ON food_userprofile(phone) WHERE phone != '';"
        )
    except Exception as e:
        logger.info("idx_unique_userprofile_phone index skipped or exists: %s", e)

    try:
        schema_editor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_riderprofile_vehicle ON food_riderprofile(UPPER(vehicle_number)) WHERE vehicle_number != '';"
        )
    except Exception as e:
        logger.info("idx_unique_riderprofile_vehicle index skipped or exists: %s", e)


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('food', '0018_platformsetting_identifier_retention_days'),
    ]

    operations = [
        migrations.RunPython(normalize_and_report_duplicates, reverse_code=reverse_noop),
    ]
