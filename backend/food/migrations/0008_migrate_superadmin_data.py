from django.db import migrations


def forward_func(apps, schema_editor):
    Restaurant = apps.get_model('food', 'Restaurant')
    UserProfile = apps.get_model('food', 'UserProfile')
    RiderProfile = apps.get_model('food', 'RiderProfile')
    CustomerProfile = apps.get_model('food', 'CustomerProfile')
    PlatformSetting = apps.get_model('food', 'PlatformSetting')

    # 1. Migrate Restaurant approval_status
    for r in Restaurant.objects.all():
        if r.is_approved:
            r.approval_status = 'APPROVED'
        else:
            r.approval_status = 'PENDING'
        r.save(update_fields=['approval_status'])

    # 2. Existing riders become APPROVED
    for up in UserProfile.objects.filter(role='DELIVERY'):
        RiderProfile.objects.get_or_create(
            user=up.user,
            defaults={'approval_status': 'APPROVED', 'vehicle_type': 'Bike'}
        )

    # 3. Existing customers get CustomerProfile
    for up in UserProfile.objects.filter(role='CUSTOMER'):
        CustomerProfile.objects.get_or_create(
            user=up.user,
            defaults={'is_blocked': False}
        )

    # 4. Initialize PlatformSetting single row
    PlatformSetting.objects.get_or_create(
        id=1,
        defaults={
            'delivery_fee_base': 30.00,
            'delivery_fee_per_km': 5.00,
            'delivery_fee_cap': 150.00,
            'free_delivery_above': 500.00,
            'platform_fee': 5.00,
            'tax_percent': 5.00,
            'default_commission_percent': 15.00,
            'default_dispatch_radius_km': 5.00,
            'offer_expiry_seconds': 30,
            'auto_cancel_minutes': 5,
        }
    )


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('food', '0007_adminalert_announcement_auditlog_customerprofile_and_more'),
    ]

    operations = [
        migrations.RunPython(forward_func, reverse_func),
    ]
