from decimal import Decimal
from django.db import migrations
from django.utils.text import slugify


def seed_default_equipment(apps, schema_editor):
    EquipmentCategory = apps.get_model('investments', 'EquipmentCategory')
    Equipment = apps.get_model('investments', 'Equipment')

    categories = {
        'Small Tools': ('Small construction tools for fast daily circulation.', '🧰'),
        'Mixers': ('Concrete mixers and site preparation machines.', '🌀'),
        'Trucks': ('Dump trucks and transport equipment.', '🚚'),
        'Excavators': ('Heavy digging and earthmoving equipment.', '🚜'),
        'Cranes': ('Lifting and high-value site equipment.', '🏗️'),
    }
    category_objects = {}
    for name, (description, icon) in categories.items():
        category_objects[name], _ = EquipmentCategory.objects.update_or_create(
            name=name,
            defaults={'slug': slugify(name), 'description': description, 'icon': icon},
        )

    equipment_data = [
        ('Steel Wheelbarrow Pro', 'Small Tools', 'Reliable wheelbarrow package for fast site movement.', '30000', '8', 300, 'low', 'Starter plan'),
        ('Portable Site Mixer', 'Mixers', 'Compact mixer used for small and medium construction work.', '50000', '8', 240, 'low', '8% daily'),
        ('Road Barrier & Safety Kit', 'Small Tools', 'Safety equipment bundle for active site operations.', '80000', '8', 180, 'low', 'Popular'),
        ('Mini Excavator BX100', 'Excavators', 'Compact excavator package for trenching and site prep.', '100000', '10', 150, 'medium', '10% daily'),
        ('Dump Truck DT150', 'Trucks', 'Heavy transport unit for materials and site hauling.', '150000', '10', 120, 'medium', 'High demand'),
        ('Tower Crane TC200', 'Cranes', 'Premium lifting equipment used on major construction sites.', '200000', '10', 100, 'medium', 'Premium'),
    ]

    for name, category_name, description, price, rate, slots, risk, badge in equipment_data:
        Equipment.objects.update_or_create(
            slug=slugify(name),
            defaults={
                'name': name,
                'category': category_objects[category_name],
                'description': description,
                'location': 'Dar es Salaam',
                'price_per_share': Decimal(price),
                'daily_interest_rate': Decimal(rate),
                'total_slots': slots,
                'sold_slots': 0,
                'min_shares': 1,
                'max_shares': 10,
                'risk_level': risk,
                'is_active': True,
                'featured': True,
                'badge': badge,
            },
        )


def reverse_seed(apps, schema_editor):
    Equipment = apps.get_model('investments', 'Equipment')
    names = [
        'Steel Wheelbarrow Pro', 'Portable Site Mixer', 'Road Barrier & Safety Kit',
        'Mini Excavator BX100', 'Dump Truck DT150', 'Tower Crane TC200'
    ]
    Equipment.objects.filter(name__in=names).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('investments', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_default_equipment, reverse_seed),
    ]
