from decimal import Decimal

from django.core.management.base import BaseCommand

from investments.models import Equipment, EquipmentCategory


class Command(BaseCommand):
    help = 'Seed BuildVest default equipment categories and investment equipment.'

    def handle(self, *args, **options):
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
                defaults={'description': description, 'icon': icon},
            )

        equipment_data = [
            {
                'name': 'Steel Wheelbarrow Pro',
                'category': 'Small Tools',
                'price_per_share': Decimal('30000'),
                'daily_interest_rate': Decimal('8'),
                'total_slots': 300,
                'risk_level': Equipment.RiskLevel.LOW,
                'description': 'Reliable wheelbarrow package for fast site movement.',
                'badge': 'Starter plan',
                'featured': True,
            },
            {
                'name': 'Portable Site Mixer',
                'category': 'Mixers',
                'price_per_share': Decimal('50000'),
                'daily_interest_rate': Decimal('8'),
                'total_slots': 240,
                'risk_level': Equipment.RiskLevel.LOW,
                'description': 'Compact mixer used for small and medium construction work.',
                'badge': '8% daily',
                'featured': True,
            },
            {
                'name': 'Road Barrier & Safety Kit',
                'category': 'Small Tools',
                'price_per_share': Decimal('80000'),
                'daily_interest_rate': Decimal('8'),
                'total_slots': 180,
                'risk_level': Equipment.RiskLevel.LOW,
                'description': 'Safety equipment bundle for active site operations.',
                'badge': 'Popular',
                'featured': True,
            },
            {
                'name': 'Mini Excavator BX100',
                'category': 'Excavators',
                'price_per_share': Decimal('100000'),
                'daily_interest_rate': Decimal('10'),
                'total_slots': 150,
                'risk_level': Equipment.RiskLevel.MEDIUM,
                'description': 'Compact excavator package for trenching and site prep.',
                'badge': '10% daily',
                'featured': True,
            },
            {
                'name': 'Dump Truck DT150',
                'category': 'Trucks',
                'price_per_share': Decimal('150000'),
                'daily_interest_rate': Decimal('10'),
                'total_slots': 120,
                'risk_level': Equipment.RiskLevel.MEDIUM,
                'description': 'Heavy transport unit for materials and site hauling.',
                'badge': 'High demand',
                'featured': True,
            },
            {
                'name': 'Tower Crane TC200',
                'category': 'Cranes',
                'price_per_share': Decimal('200000'),
                'daily_interest_rate': Decimal('10'),
                'total_slots': 100,
                'risk_level': Equipment.RiskLevel.MEDIUM,
                'description': 'Premium lifting equipment used on major construction sites.',
                'badge': 'Premium',
                'featured': True,
            },
        ]

        for row in equipment_data:
            category = category_objects[row.pop('category')]
            Equipment.objects.update_or_create(
                name=row['name'],
                defaults={**row, 'category': category, 'is_active': True},
            )

        self.stdout.write(self.style.SUCCESS('BuildVest demo equipment seeded successfully.'))
