from django.core.management.base import BaseCommand
from django.utils import timezone
from food.models import SmsLog, EmailLog
from food.notifications.service import _dispatch_single_sms
from food.email_service import _deliver_email_log


class Command(BaseCommand):
    help = 'Retries queued and failed SMS and Email notifications with exponential backoff'

    def handle(self, *args, **options):
        self.stdout.write("Processing queued notifications...")

        # 1. Process SMS
        pending_sms = SmsLog.objects.filter(status__in=['QUEUED', 'FAILED'], attempts__lt=3)
        sms_count = 0
        for log in pending_sms:
            # Skip security OTP if body was masked and cannot reconstruct
            if log.event in ['DELIVERY_OTP', 'DELIVERY_OTP_REISSUED'] and not log.raw_phone_e164:
                continue
            _dispatch_single_sms(log.id)
            sms_count += 1

        # 2. Process Emails
        pending_emails = EmailLog.objects.filter(status__in=['QUEUED', 'FAILED'], attempts__lt=3)
        email_count = 0
        for elog in pending_emails:
            _deliver_email_log(elog.id)
            email_count += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully processed {sms_count} SMS and {email_count} emails."))
