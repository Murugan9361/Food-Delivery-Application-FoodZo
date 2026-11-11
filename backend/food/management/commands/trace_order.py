from django.core.management.base import BaseCommand
from food.order_tracer import trace_order_flow


class Command(BaseCommand):
    help = "Trace an order flow through every hop (H1 to H10) from placement to post-delivery"

    def add_arguments(self, parser):
        parser.add_argument('order_id', nargs='?', type=int, default=None, help='Order ID to trace (optional)')
        parser.add_argument('--json', action='store_true', help='Output trace as JSON')

    def handle(self, *args, **options):
        order_id = options.get('order_id')
        trace = trace_order_flow(order_id)

        if options.get('json'):
            import json
            self.stdout.write(json.dumps(trace, indent=2))
            return

        self.stdout.write("=" * 80)
        self.stdout.write(f" ORDER FLOW TRACER: Order #{trace['order_id'] or 'None'} | Overall: {trace['overall_status']}")
        self.stdout.write("=" * 80)
        self.stdout.write(f"{'HOP':<5} | {'NAME':<32} | {'STATUS':<7} | {'REASON'}")
        self.stdout.write("-" * 80)

        for h in trace['hops']:
            status_style = h['status']
            if h['status'] == 'PASS':
                status_styled = self.style.SUCCESS(f"{h['status']:<7}")
            elif h['status'] == 'FAIL':
                status_styled = self.style.ERROR(f"{h['status']:<7}")
            else:
                status_styled = self.style.WARNING(f"{h['status']:<7}")

            self.stdout.write(f"{h['hop']:<5} | {h['name']:<32} | {status_styled} | {h['reason']}")

        if trace.get('riders_feed_breakdown'):
            self.stdout.write("-" * 80)
            self.stdout.write("RIDER FEED BREAKDOWN:")
            for rb in trace['riders_feed_breakdown']:
                self.stdout.write(f"  * {rb['rider']:<12}: {rb['status']:<8} - {rb['reason']}")

        self.stdout.write("=" * 80)
