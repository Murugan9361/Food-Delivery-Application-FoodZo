from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from food.models import Order, OrderEvent, Wallet, WalletTransaction, Notification


class Command(BaseCommand):
    help = 'Automatically cancels orders in PLACED status older than 5 minutes and refunds wallet payments.'

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(minutes=5)
        stale_orders = Order.objects.filter(status='PLACED', created_at__lte=cutoff)
        count = stale_orders.count()

        for o in stale_orders:
            o.status = 'CANCELLED'
            o.save(update_fields=['status'])
            OrderEvent.objects.create(order=o, status='CANCELLED')

            if o.payment_method == 'WALLET' and o.payment_status == 'PAID':
                try:
                    wallet = Wallet.objects.get(user=o.user)
                    wallet.balance += o.total
                    wallet.save(update_fields=['balance'])
                    WalletTransaction.objects.create(
                        wallet=wallet,
                        amount=o.total,
                        type='CREDIT',
                        description=f'Refund for auto-cancelled Order #{o.id}'
                    )
                    o.payment_status = 'REFUNDED'
                    o.save(update_fields=['payment_status'])
                except Wallet.DoesNotExist:
                    pass

            Notification.objects.create(
                user=o.user,
                title='Order Cancelled',
                body=f'Order #{o.id} was automatically cancelled because the restaurant did not accept it within 5 minutes. Full refund processed if paid.',
                order=o
            )

        self.stdout.write(self.style.SUCCESS(f'Successfully checked and cancelled {count} stale orders.'))
