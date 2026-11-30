"""
Management command to seed initial categories and demo data.
Run: python manage.py seed_data
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from wardrobe.models import Category, Subcategory, UserProfile, ClothingItem, Outfit, OutfitItem
from django.utils.text import slugify


CATEGORIES = [
    {
        'name': 'Tops',
        'icon': 'bi-person-standing',
        'subcategories': ['T-Shirts', 'Shirts', 'Blouses', 'Tank Tops', 'Sweatshirts', 'Hoodies', 'Sweaters', 'Polo Shirts'],
    },
    {
        'name': 'Bottoms',
        'icon': 'bi-layout-text-window',
        'subcategories': ['Jeans', 'Pants', 'Shorts', 'Skirts', 'Leggings', 'Trousers', 'Joggers'],
    },
    {
        'name': 'Dresses',
        'icon': 'bi-stars',
        'subcategories': ['Casual Dress', 'Formal Dress', 'Maxi Dress', 'Mini Dress', 'Evening Gown', 'Sundress'],
    },
    {
        'name': 'Outerwear',
        'icon': 'bi-cloud-snow',
        'subcategories': ['Jackets', 'Coats', 'Blazers', 'Vests', 'Windbreakers', 'Raincoats', 'Leather Jackets'],
    },
    {
        'name': 'Footwear',
        'icon': 'bi-bootstrap',
        'subcategories': ['Sneakers', 'Heels', 'Boots', 'Sandals', 'Loafers', 'Flats', 'Flip Flops', 'Oxford Shoes'],
    },
    {
        'name': 'Accessories',
        'icon': 'bi-watch',
        'subcategories': ['Bags', 'Belts', 'Scarves', 'Hats', 'Sunglasses', 'Jewelry', 'Watches', 'Ties'],
    },
    {
        'name': 'Sportswear',
        'icon': 'bi-activity',
        'subcategories': ['Gym Tops', 'Sports Shorts', 'Yoga Pants', 'Sports Bras', 'Track Suits', 'Sports Shoes'],
    },
    {
        'name': 'Ethnic Wear',
        'icon': 'bi-flower1',
        'subcategories': ['Sarees', 'Kurtas', 'Salwar Kameez', 'Lehenga', 'Sherwanis', 'Dhoti', 'Kurtis'],
    },
    {
        'name': 'Innerwear',
        'icon': 'bi-shield',
        'subcategories': ['Underwear', 'Bras', 'Socks', 'Undershirts', 'Thermal Wear'],
    },
    {
        'name': 'Swimwear',
        'icon': 'bi-water',
        'subcategories': ['Swimsuits', 'Bikinis', 'Board Shorts', 'Swim Trunks', 'Cover Ups'],
    },
]


class Command(BaseCommand):
    help = 'Seed initial categories and demo data'

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true', help='Also create demo user and clothing items')

    def handle(self, *args, **options):
        self.stdout.write('🌱 Seeding categories...')

        for order, cat_data in enumerate(CATEGORIES):
            category, created = Category.objects.get_or_create(
                slug=slugify(cat_data['name']),
                defaults={
                    'name': cat_data['name'],
                    'icon': cat_data.get('icon', ''),
                    'is_active': True,
                    'order': order,
                }
            )
            if created:
                self.stdout.write(f'  ✅ Created category: {category.name}')

            for subcat_name in cat_data.get('subcategories', []):
                Subcategory.objects.get_or_create(
                    category=category,
                    slug=slugify(subcat_name),
                    defaults={'name': subcat_name}
                )

        self.stdout.write(self.style.SUCCESS('✅ Categories seeded successfully!'))

        if options['demo']:
            self._create_demo_data()

    def _create_demo_data(self):
        self.stdout.write('👤 Creating demo user...')

        # Create demo user
        user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@outfit.app',
                'first_name': 'Demo',
                'last_name': 'User',
            }
        )
        if created:
            user.set_password('demo123456')
            user.save()

        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.location = 'Mumbai, India'
        profile.monthly_budget = 5000
        profile.currency = 'INR'
        profile.save()

        self.stdout.write(f'  ✅ Demo user: username=demo, password=demo123456')

        # Create demo clothing items
        demo_items = [
            {'name': 'White Oxford Shirt', 'category': 'Tops', 'color': 'white', 'brand': 'H&M', 'size': 'M', 'purchase_price': 1200, 'season': 'all', 'occasion': 'formal', 'condition': 'good', 'times_worn': 8},
            {'name': 'Navy Blue Blazer', 'category': 'Outerwear', 'color': 'navy', 'brand': 'Zara', 'size': 'M', 'purchase_price': 3500, 'season': 'autumn', 'occasion': 'formal', 'condition': 'excellent', 'times_worn': 5},
            {'name': 'Black Slim Jeans', 'category': 'Bottoms', 'color': 'black', 'brand': 'Levi\'s', 'size': '32', 'purchase_price': 2800, 'season': 'all', 'occasion': 'casual', 'condition': 'good', 'times_worn': 20},
            {'name': 'Blue Denim Jacket', 'category': 'Outerwear', 'color': 'blue', 'brand': 'Gap', 'size': 'L', 'purchase_price': 2500, 'season': 'spring', 'occasion': 'casual', 'condition': 'good', 'times_worn': 12},
            {'name': 'Floral Summer Dress', 'category': 'Dresses', 'color': 'pink', 'brand': 'Forever 21', 'size': 'S', 'purchase_price': 1800, 'season': 'summer', 'occasion': 'casual', 'condition': 'excellent', 'times_worn': 3},
            {'name': 'White Sneakers', 'category': 'Footwear', 'color': 'white', 'brand': 'Nike', 'size': '8', 'purchase_price': 4500, 'season': 'all', 'occasion': 'casual', 'condition': 'good', 'times_worn': 25},
            {'name': 'Beige Trench Coat', 'category': 'Outerwear', 'color': 'beige', 'brand': 'Mango', 'size': 'M', 'purchase_price': 5000, 'season': 'autumn', 'occasion': 'formal', 'condition': 'excellent', 'times_worn': 4},
            {'name': 'Grey Hoodie', 'category': 'Tops', 'color': 'gray', 'brand': 'Uniqlo', 'size': 'L', 'purchase_price': 1500, 'season': 'winter', 'occasion': 'casual', 'condition': 'good', 'times_worn': 15},
            {'name': 'Black Leather Belt', 'category': 'Accessories', 'color': 'black', 'brand': 'Tommy Hilfiger', 'size': 'M', 'purchase_price': 1200, 'season': 'all', 'occasion': 'formal', 'condition': 'excellent', 'times_worn': 30},
            {'name': 'Khaki Chinos', 'category': 'Bottoms', 'color': 'khaki', 'brand': 'H&M', 'size': '32', 'purchase_price': 1800, 'season': 'all', 'occasion': 'casual', 'condition': 'good', 'times_worn': 10},
        ]

        created_items = []
        for item_data in demo_items:
            category_name = item_data.pop('category')
            try:
                category = Category.objects.get(name=category_name)
            except Category.DoesNotExist:
                continue

            item, created = ClothingItem.objects.get_or_create(
                user=user,
                name=item_data['name'],
                defaults={**item_data, 'category': category}
            )
            if created:
                created_items.append(item)
                self.stdout.write(f'  👗 Created: {item.name}')

        self.stdout.write(self.style.SUCCESS(f'✅ Created {len(created_items)} demo clothing items!'))

        # Create a demo outfit
        if len(created_items) >= 3:
            outfit, created = Outfit.objects.get_or_create(
                user=user,
                name='Classic Office Look',
                defaults={
                    'description': 'A timeless professional outfit',
                    'occasion': 'formal',
                    'season': 'all',
                    'compatibility_score': 90,
                }
            )
            if created:
                for item in created_items[:3]:
                    OutfitItem.objects.get_or_create(outfit=outfit, clothing_item=item)
                self.stdout.write(f'  👔 Created demo outfit: {outfit.name}')

        self.stdout.write(self.style.SUCCESS('🎉 Demo data seeded! Login with username=demo, password=demo123456'))
