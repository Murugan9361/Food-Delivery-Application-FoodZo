import time
from django.core.management.base import BaseCommand
from food.alert_engine import evaluate_admin_alerts


class Command(BaseCommand):
    help = 'Evaluate operational anomalies and generate admin alerts (idempotent)'

    def add_arguments(self, parser):
        parser.add_argument('--loop', action='store_true', help='Run continuously every 30 seconds')
        parser.add_argument('--interval', type=int, default=30, help='Polling interval in seconds (default: 30)')

    def handle(self, *args, **options):
        loop = options['loop']
        interval = options['interval']

        if loop:
            self.stdout.write(self.style.NOTICE(f"Starting alert evaluation loop (every {interval}s)..."))
            try:
                while True:
                    count = evaluate_admin_alerts()
                    self.stdout.write(f"Alert evaluation complete: {count} new alert(s) raised.")
                    time.sleep(interval)
            except KeyboardInterrupt:
                self.stdout.write(self.style.SUCCESS("Alert engine stopped."))
        else:
            count = evaluate_admin_alerts()
            self.stdout.write(self.style.SUCCESS(f"Alert evaluation complete: {count} new alert(s) raised."))
