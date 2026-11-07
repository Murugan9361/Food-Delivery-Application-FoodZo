from django.db import migrations


def populate_menu_categories(apps, schema_editor):
    MenuItem = apps.get_model('food', 'MenuItem')
    MenuCategory = apps.get_model('food', 'MenuCategory')

    for item in MenuItem.objects.all():
        cat_name = item.category or 'Main Course'
        category, _ = MenuCategory.objects.get_or_create(
            restaurant_id=item.restaurant_id,
            name=cat_name
        )
        item.menu_category = category
        item.save(update_fields=['menu_category'])


class Migration(migrations.Migration):

    dependencies = [
        ('food', '0003_addon_addongroup_collection_itemvariant_menucategory_and_more'),
    ]

    operations = [
        migrations.RunPython(populate_menu_categories, migrations.RunPython.noop),
    ]
