from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from decimal import Decimal
from food.models import (
    UserProfile, Restaurant, MenuItem, Coupon, Address, Review, Order, OrderItem
)


class Command(BaseCommand):
    help = 'Seed database with FoodZo premium Swiggy-style demo data'

    def handle(self, *args, **options):
        # 1. Create demo users
        demo_cust, created = User.objects.get_or_create(
            username='demo', defaults={'email': 'demo@foodzo.com'}
        )
        if created:
            demo_cust.set_password('demo1234')
            demo_cust.save()
        UserProfile.objects.update_or_create(
            user=demo_cust,
            defaults={'role': 'CUSTOMER', 'phone': '9876543210', 'full_name': 'Karthik Raja'}
        )

        demo_rider, created = User.objects.get_or_create(
            username='rider', defaults={'email': 'rider@foodzo.com'}
        )
        if created:
            demo_rider.set_password('rider1234')
            demo_rider.save()
        UserProfile.objects.update_or_create(
            user=demo_rider,
            defaults={'role': 'DELIVERY', 'phone': '9876543211', 'full_name': 'Murugan Selvam', 'is_online': True}
        )

        # Saved Address for Demo Customer
        Address.objects.get_or_create(
            user=demo_cust,
            label='Home',
            defaults={
                'address_line': 'Flat 302, Green Meadows, 4th Main Road, T. Nagar, Chennai',
                'landmark': 'Opposite Panagal Park',
                'lat': Decimal('13.0410'),
                'lng': Decimal('80.2330'),
                'is_default': True,
            }
        )
        Address.objects.get_or_create(
            user=demo_cust,
            label='Work',
            defaults={
                'address_line': 'Tidel Park, 6th Floor, Rajiv Gandhi Salai, Taramani, Chennai',
                'landmark': 'Next to Ascendas IT Park',
                'lat': Decimal('12.9890'),
                'lng': Decimal('80.2480'),
                'is_default': False,
            }
        )

        # 2. Coupons
        coupons = [
            {'code': 'WELCOME50', 'description': '50% OFF up to ₹100 on your first order', 'discount_type': 'PERCENT', 'value': 50, 'min_order': 149, 'max_discount': 100, 'first_order_only': True},
            {'code': 'FLAT75', 'description': 'Flat ₹75 OFF on orders above ₹399', 'discount_type': 'FLAT', 'value': 75, 'min_order': 399, 'max_discount': 75, 'first_order_only': False},
            {'code': 'FREEDEL', 'description': 'Free Delivery on orders above ₹199', 'discount_type': 'FLAT', 'value': 40, 'min_order': 199, 'max_discount': 40, 'first_order_only': False},
            {'code': 'FEAST100', 'description': 'Flat ₹100 OFF on party orders above ₹599', 'discount_type': 'FLAT', 'value': 100, 'min_order': 599, 'max_discount': 100, 'first_order_only': False},
            {'code': 'SWEET20', 'description': '20% OFF on all gourmet desserts', 'discount_type': 'PERCENT', 'value': 20, 'min_order': 199, 'max_discount': 80, 'first_order_only': False},
            {'code': 'SUPER30', 'description': '30% OFF up to ₹150 on weekend specials', 'discount_type': 'PERCENT', 'value': 30, 'min_order': 499, 'max_discount': 150, 'first_order_only': False},
        ]
        for c in coupons:
            Coupon.objects.update_or_create(code=c['code'], defaults=c)

        # 3. Eight Chennai Restaurants with 8-12 dishes each
        restaurants_data = [
            {
                'name': 'Murugan Idli Shop',
                'cuisine': 'South Indian',
                'cuisines': 'South Indian, Tiffin, Filter Coffee',
                'address': '77 Gandhi Nagar, T. Nagar, Chennai 600017',
                'image_url': 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0418'), 'lng': Decimal('80.2341'),
                'is_open': True, 'is_pure_veg': True,
                'avg_rating': Decimal('4.6'), 'rating_count': 1420,
                'delivery_time_min': 22, 'price_for_two': 250,
                'offer_text': '20% OFF UPTO ₹50',
                'items': [
                    {'name': 'Ghee Podi Idli (3 pcs)', 'category': 'Breakfast & Tiffin', 'description': 'Soft idlis smothered in fragrant gunpowder podi and desi ghee', 'price': 95, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=300'},
                    {'name': 'Crispy Medu Vada (2 pcs)', 'category': 'Breakfast & Tiffin', 'description': 'Golden fried urad dal fritters served with 4 fresh chutneys and sambar', 'price': 65, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Special Masala Dosa', 'category': 'Dosas & Crepes', 'description': 'Paper thin golden crepe with spiced mashed potato filling', 'price': 110, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=300'},
                    {'name': 'Ghee Roast Dosa', 'category': 'Dosas & Crepes', 'description': 'Extra crisp cone shaped dosa roasted in pure melted ghee', 'price': 130, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=300'},
                    {'name': 'Onion Rava Masala Dosa', 'category': 'Dosas & Crepes', 'description': 'Semolina batter dosa with chopped green chilies and onions', 'price': 125, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Ven Pongal with Sambar', 'category': 'Main Course', 'description': 'Steaming hot rice and yellow lentil porridge with cashews and peppercorns', 'price': 90, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=300'},
                    {'name': 'Curd Rice with Pomegranate', 'category': 'Main Course', 'description': 'Cool tempered yogurt rice garnished with fresh mustard and pomegranate', 'price': 80, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Traditional Filter Coffee', 'category': 'Beverages', 'description': 'Frothy South Indian chicory infused brew served piping hot in brass dabarah', 'price': 45, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1517705008128-361805174919?w=300'},
                ]
            },
            {
                'name': 'Dindigul Thalappakatti',
                'cuisine': 'Biryani',
                'cuisines': 'Biryani, Seeraga Samba, Chettinad, Mughlai',
                'address': '18 Venkatnarayana Road, T. Nagar, Chennai 600017',
                'image_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0385'), 'lng': Decimal('80.2355'),
                'is_open': True, 'is_pure_veg': False,
                'avg_rating': Decimal('4.5'), 'rating_count': 3280,
                'delivery_time_min': 28, 'price_for_two': 550,
                'offer_text': 'FLAT ₹75 OFF ABOVE ₹399',
                'items': [
                    {'name': 'Thalappakatti Mutton Biryani', 'category': 'Biryani Specials', 'description': 'Legendary short grain seeraga samba rice cooked with tender farm mutton', 'price': 345, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=300'},
                    {'name': 'Thalappakatti Chicken Biryani', 'category': 'Biryani Specials', 'description': 'Seeraga samba rice cooked with spiced succulent country chicken pieces', 'price': 275, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=300'},
                    {'name': 'Black Pepper Chicken Dry', 'category': 'Starters', 'description': 'Spicy stir fried chicken with fresh crushed Malabar black peppercorns', 'price': 230, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=300'},
                    {'name': 'Mutton Sukka Varuval', 'category': 'Starters', 'description': 'Dry roast boneless mutton cooked in dark roasted aromatic spices', 'price': 320, 'is_veg': False, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1567188040759-fb8a883dc6d6?w=300'},
                    {'name': 'Chicken 65 (Boneless)', 'category': 'Starters', 'description': 'Chennai classic deep fried spiced chicken bites with curry leaves', 'price': 210, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=300'},
                    {'name': 'Chettinad Egg Curry', 'category': 'Gravies', 'description': 'Boiled eggs in a fiery shallot and coconut based Chettinad masala gravy', 'price': 170, 'is_veg': False, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Malabar Parotta (2 pcs)', 'category': 'Breads', 'description': 'Flaky layered Kerala style flatbread tossed on a hot griddle', 'price': 60, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Rose Milk Thalappakatti', 'category': 'Desserts', 'description': 'Nostalgic cold fragrant rose syrup blended with boiled thickened chilled milk', 'price': 65, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=300'},
                ]
            },
            {
                'name': 'Little Italy Trattoria',
                'cuisine': 'Pizza',
                'cuisines': 'Pizza, Italian, Pasta, Wood Fired, Salad',
                'address': 'E-45, 2nd Avenue, Besant Nagar, Chennai 600090',
                'image_url': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('12.9995'), 'lng': Decimal('80.2670'),
                'is_open': True, 'is_pure_veg': True,
                'avg_rating': Decimal('4.7'), 'rating_count': 940,
                'delivery_time_min': 32, 'price_for_two': 800,
                'offer_text': 'BUY 1 GET 1 ON PASTA',
                'items': [
                    {'name': 'Margherita Gourmet Pizza', 'category': 'Wood Fired Pizzas', 'description': 'San Marzano tomato sauce, fresh mozzarella di bufala, and fragrant basil', 'price': 395, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=300'},
                    {'name': 'Quattro Formaggi Pizza', 'category': 'Wood Fired Pizzas', 'description': 'Decadent 4 cheese blend: mozzarella, gorgonzola, parmesan, and provolone', 'price': 490, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1534308983496-4fabb1a015ee?w=300'},
                    {'name': 'Spicy Peri-Peri Paneer Pizza', 'category': 'Wood Fired Pizzas', 'description': 'Charred cottage cheese cubes, bell peppers, pickled jalapeños, and spiced drizzle', 'price': 445, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=300'},
                    {'name': 'Fettuccine Alfredo con Funghi', 'category': 'Pasta & Risotto', 'description': 'Creamy parmesan butter sauce with sautéed wild button mushrooms and parsley', 'price': 380, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1621996346565-e3d5d6281728?w=300'},
                    {'name': 'Penne all Arrabbiata', 'category': 'Pasta & Risotto', 'description': 'Spicy garlic infused tomato pomodoro sauce with chili flakes and black olives', 'price': 340, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=300'},
                    {'name': 'Garlic Bread with Melted Cheese', 'category': 'Appetizers', 'description': 'Artisan French baguette toasted with herbed garlic butter and pull-apart mozzarella', 'price': 180, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1573140247632-f8fd74997d5c?w=300'},
                    {'name': 'Classic Tiramisu al Mascarpone', 'category': 'Desserts', 'description': 'Espresso dipped savoiardi ladyfingers layered with whipped mascarpone cream', 'price': 240, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1571877227200-a0d98ea607e9?w=300'},
                    {'name': 'Iced Lemon Peach Tea', 'category': 'Beverages', 'description': 'Fresh brewed Earl Grey tea infused with ripe peach puree and lemon slice', 'price': 120, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?w=300'},
                ]
            },
            {
                'name': 'Copper Chimney',
                'cuisine': 'North Indian',
                'cuisines': 'North Indian, Mughlai, Tandoor, Kebabs, Biryani',
                'address': '73 Cathedral Road, Gopalapuram, Chennai 600086',
                'image_url': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0480'), 'lng': Decimal('80.2520'),
                'is_open': True, 'is_pure_veg': False,
                'avg_rating': Decimal('4.4'), 'rating_count': 1860,
                'delivery_time_min': 35, 'price_for_two': 650,
                'offer_text': '₹100 OFF ON PARTY ORDERS',
                'items': [
                    {'name': 'Butter Chicken (Murgh Makhani)', 'category': 'Curries & Gravies', 'description': 'Smoked tandoori chicken simmered in rich satin smooth tomato butter gravy', 'price': 360, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1588166524941-3bf61a9c41db?w=300'},
                    {'name': 'Paneer Tikka Masala', 'category': 'Curries & Gravies', 'description': 'Clay oven charred cottage cheese in velvety onion tomato gravy with fenugreek', 'price': 310, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Dal Makhani Slow Cooked', 'category': 'Curries & Gravies', 'description': 'Black lentils simmered overnight on charcoal fire with cream and churned butter', 'price': 260, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Tandoori Murgh (Half)', 'category': 'Tandoor & Kebabs', 'description': 'Whole chicken marinated in Kashmiri chili yogurt spice blend and roasted in clay oven', 'price': 295, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1599488615731-7e5c2823ff28?w=300'},
                    {'name': 'Bhatti Da Murgh Tikka', 'category': 'Tandoor & Kebabs', 'description': 'Charred boneless chicken marinated in roasted gram flour and carom seeds', 'price': 285, 'is_veg': False, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=300'},
                    {'name': 'Butter Garlic Naan', 'category': 'Breads', 'description': 'Soft leavened tandoor bread topped with minced garlic cloves and fresh coriander', 'price': 70, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Amritsari Kulcha', 'category': 'Breads', 'description': 'Crisp flaky bread stuffed with spiced potatoes and fresh pomegranate seeds', 'price': 85, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Gulab Jamun (2 pcs)', 'category': 'Desserts', 'description': 'Warm golden fried khoya dumplings soaked in rose and cardamom sugar syrup', 'price': 90, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=300'},
                ]
            },
            {
                'name': 'Mainland China & Dim Sum',
                'cuisine': 'Chinese',
                'cuisines': 'Chinese, Asian, Dim Sum, Noodles, Seafood',
                'address': '5 Phoenix Marketcity, Velachery, Chennai 600042',
                'image_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('12.9915'), 'lng': Decimal('80.2170'),
                'is_open': True, 'is_pure_veg': False,
                'avg_rating': Decimal('4.5'), 'rating_count': 1120,
                'delivery_time_min': 38, 'price_for_two': 700,
                'offer_text': '20% OFF ON DIMSUMS',
                'items': [
                    {'name': 'Steamed Chicken Sui Mai', 'category': 'Dim Sum', 'description': 'Open face delicate dumplings stuffed with minced chicken, scallions and water chestnuts', 'price': 260, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1496116218417-1a781b1c416c?w=300'},
                    {'name': 'Crystal Truffle Edamame Dumpling', 'category': 'Dim Sum', 'description': 'Translucent potato starch skins packed with crushed edamame and truffle aroma', 'price': 280, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1541696432-82c6da8ce7bf?w=300'},
                    {'name': 'Schezwan Chilli Chicken Dry', 'category': 'Starters', 'description': 'Wok tossed chicken with dried red chilies, Sichuan peppercorns and spring onion greens', 'price': 290, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=300'},
                    {'name': 'Crispy Chilli Baby Corn', 'category': 'Starters', 'description': 'Crunchy battered baby corn tossed in soy vinegar garlic sauce', 'price': 230, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Hakka Noodles (Chicken)', 'category': 'Noodles & Rice', 'description': 'Smoky wok tossed wheat noodles with shredded chicken and crunchy julienned veggies', 'price': 270, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=300'},
                    {'name': 'Yangzhou Fried Rice (Veg)', 'category': 'Noodles & Rice', 'description': 'Fragrant jasmine rice wok tossed with diced sweet corn, carrots, beans and sesame oil', 'price': 240, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1603133872878-684f208fb84b?w=300'},
                    {'name': 'Hot & Sour Soup', 'category': 'Soups', 'description': 'Spicy tangy soup infused with shiitake mushrooms, tofu, bamboo shoots and cracked pepper', 'price': 170, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1547592166-23ac45744acd?w=300'},
                    {'name': 'Darsaan with Vanilla Ice Cream', 'category': 'Desserts', 'description': 'Crispy fried honey glazed wonton noodles sprinkled with toasted sesame seeds', 'price': 190, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=300'},
                ]
            },
            {
                'name': 'Ibaco Artisan Ice Cream',
                'cuisine': 'Desserts',
                'cuisines': 'Desserts, Ice Cream, Cakes, Waffles, Shakes',
                'address': '22 Khader Nawaz Khan Road, Nungambakkam, Chennai 600006',
                'image_url': 'https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0610'), 'lng': Decimal('80.2450'),
                'is_open': True, 'is_pure_veg': True,
                'avg_rating': Decimal('4.8'), 'rating_count': 2410,
                'delivery_time_min': 18, 'price_for_two': 350,
                'offer_text': '20% OFF CODE SWEET20',
                'items': [
                    {'name': 'Belgian Dark Chocolate Scoop', 'category': 'Ice Cream Scoops', 'description': '70% pure cocoa Belgian chocolate ice cream with bittersweet chocolate shavings', 'price': 130, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=300'},
                    {'name': 'Alphonso Mango Delight Tub (500ml)', 'category': 'Tubs & Packs', 'description': 'Crafted with 100% Ratnagiri Alphonso mango pulp and fresh cream', 'price': 295, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=300'},
                    {'name': 'Swiss Roasted Almond', 'category': 'Ice Cream Scoops', 'description': 'Velvety vanilla infused cream with hand-roasted golden caramel almond chunks', 'price': 140, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1497034825429-c343d7c6a68f?w=300'},
                    {'name': 'Lotus Biscoff Waffle Sundae', 'category': 'Sundaes & Waffles', 'description': 'Crispy Belgian waffle topped with Biscoff spread, speculoos crumbs and vanilla scoop', 'price': 220, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1562376552-0d160a2f238d?w=300'},
                    {'name': 'Red Velvet Ice Cream Cake Slice', 'category': 'Ice Cream Cakes', 'description': 'Layers of moist red velvet sponge and white chocolate cream cheese gelato', 'price': 185, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1578985545062-69928b1d9587?w=300'},
                    {'name': 'Nutty Salted Caramel Tub (500ml)', 'category': 'Tubs & Packs', 'description': 'Gourmet salted caramel swirl with roasted cashew nut pralines', 'price': 310, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=300'},
                    {'name': 'Thick Ferrero Rocher Shake', 'category': 'Beverages', 'description': 'Chocolate hazelnut milkshake blended with whole Ferrero Rocher chocolate balls', 'price': 195, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=300'},
                    {'name': 'Pistachio Kulfi Bar', 'category': 'Kulfis', 'description': 'Traditional malai kulfi stick studded with slow roasted Iranian pistachios', 'price': 90, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=300'},
                ]
            },
            {
                'name': 'The Salad Company & Bowls',
                'cuisine': 'Healthy',
                'cuisines': 'Healthy, Salads, Protein Bowls, Keto, Smoothies',
                'address': '14 Harrington Road, Chetpet, Chennai 600031',
                'image_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0710'), 'lng': Decimal('80.2390'),
                'is_open': True, 'is_pure_veg': False,
                'avg_rating': Decimal('4.6'), 'rating_count': 680,
                'delivery_time_min': 24, 'price_for_two': 450,
                'offer_text': 'FREE DETOX DRINK ON ₹350',
                'items': [
                    {'name': 'Mediterranean Falafel Bowl', 'category': 'Warm Grain Bowls', 'description': 'Crispy baked chickpea falafels on quinoa with lemon tahini, beet hummus and feta', 'price': 280, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=300'},
                    {'name': 'Grilled Teriyaki Chicken Bowl', 'category': 'Warm Grain Bowls', 'description': 'Lean grilled chicken breast glazed with house teriyaki sauce, brown rice, and broccoli', 'price': 320, 'is_veg': False, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=300'},
                    {'name': 'Superfood Avocado Kale Salad', 'category': 'Cold Salad Bowls', 'description': 'Baby kale, sliced Hass avocado, dried cranberries, toasted pumpkin seeds, apple cider vinaigrette', 'price': 295, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1540420773420-3366772f4999?w=300'},
                    {'name': 'Smoked Paneer Protein Salad', 'category': 'Cold Salad Bowls', 'description': 'Spiced grilled low-fat paneer, edamame, cherry tomatoes, and mint lime dressing', 'price': 260, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=300'},
                    {'name': 'Zucchini Pesto Roll Wrap', 'category': 'Wraps & Sandwiches', 'description': 'Whole wheat tortilla roll stuffed with basil pesto, grilled zucchini and bocconcini', 'price': 210, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1509722747041-616f39b57569?w=300'},
                    {'name': 'Avocado Sourdough Toast', 'category': 'Wraps & Sandwiches', 'description': 'Artisan toasted sourdough smeared with chunky guac, microgreens and chili oil', 'price': 230, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1588137378633-dea1336ce1e2?w=300'},
                    {'name': 'Cold Pressed Detox Green Juice', 'category': 'Beverages', 'description': 'Zero added sugar fresh pressed blend of celery, green apple, cucumber, and ginger', 'price': 140, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1540420773420-3366772f4999?w=300'},
                    {'name': 'Berry Blast Protein Smoothie', 'category': 'Beverages', 'description': 'Blueberries, strawberries, Greek yogurt, whey protein isolate and chia seeds', 'price': 180, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1553530666-ba11a7da3888?w=300'},
                ]
            },
            {
                'name': 'Sangeetha Vegetarian Feast',
                'cuisine': 'South Indian',
                'cuisines': 'South Indian, North Indian, Thali, Chaat',
                'address': '24 Usman Road, T. Nagar, Chennai 600017',
                'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=1200&auto=format&fit=crop&q=80',
                'lat': Decimal('13.0390'), 'lng': Decimal('80.2335'),
                'is_open': True, 'is_pure_veg': True,
                'avg_rating': Decimal('4.4'), 'rating_count': 1650,
                'delivery_time_min': 25, 'price_for_two': 300,
                'offer_text': 'MIN ₹150 ORDER',
                'items': [
                    {'name': 'South Indian Executive Meals', 'category': 'Thali & Meals', 'description': 'Steamed Ponni rice, Sambar, Rasam, 2 Kootu, Poriyal, Appalam, Curd and Payasam', 'price': 165, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=300'},
                    {'name': 'Chole Bhature (2 pcs)', 'category': 'North Indian Tiffin', 'description': 'Grand puffed bhaturas served with spicy Punjabi chickpea masala and pickled onion', 'price': 140, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1626777552726-4a6b54c97e46?w=300'},
                    {'name': 'Pani Puri Platter (8 pcs)', 'category': 'Chaat Specials', 'description': 'Crispy puris packed with spiced sprouts, accompanied by chilled mint and sweet tamarind water', 'price': 85, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Dahi Papdi Chaat', 'category': 'Chaat Specials', 'description': 'Crisp flour crackers smothered in sweetened beaten curd, sev, and zesty chutneys', 'price': 95, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Paneer Pulao with Raita', 'category': 'Rice Bowls', 'description': 'Fragrant basmati rice tossed with fresh pan-fried paneer cubes and whole spices', 'price': 175, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1633945274405-b6c8069047b0?w=300'},
                    {'name': 'Poori Masala (3 pcs)', 'category': 'Tiffin', 'description': 'Fluffy golden wheat pooris served with tempered South Indian potato subzi', 'price': 85, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=300'},
                    {'name': 'Rava Kesari with Cashews', 'category': 'Desserts', 'description': 'Golden semolina sweet pudding roasted in pure cow ghee and fragrant saffron', 'price': 60, 'is_veg': True, 'is_bestseller': False, 'image_url': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=300'},
                    {'name': 'Masala Chaas Buttermilk', 'category': 'Beverages', 'description': 'Refreshing churned spiced buttermilk with crushed ginger, green chili, and cilantro', 'price': 40, 'is_veg': True, 'is_bestseller': True, 'image_url': 'https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?w=300'},
                ]
            },
        ]

        for r_info in restaurants_data:
            items_info = r_info.pop('items')
            rest, _ = Restaurant.objects.update_or_create(
                name=r_info['name'],
                defaults=r_info
            )
            # Create or update menu items
            for item in items_info:
                MenuItem.objects.update_or_create(
                    restaurant=rest,
                    name=item['name'],
                    defaults=item
                )

        # 4. Sample reviews for restaurants
        murugan = Restaurant.objects.filter(name='Murugan Idli Shop').first()
        if murugan:
            order1 = Order.objects.filter(user=demo_cust, restaurant=murugan).first()
            if not order1:
                order1 = Order.objects.create(
                    user=demo_cust,
                    restaurant=murugan,
                    address='Flat 302, Green Meadows, T. Nagar, Chennai',
                    phone='9876543210',
                    dest_lat=Decimal('13.0410'),
                    dest_lng=Decimal('80.2330'),
                    subtotal=Decimal('225.00'),
                    delivery_fee=Decimal('25.00'),
                    tax=Decimal('11.25'),
                    platform_fee=Decimal('5.00'),
                    discount=Decimal('50.00'),
                    total=Decimal('216.25'),
                    status='DELIVERED',
                    delivery_partner=demo_rider,
                    payment_method='UPI',
                    payment_status='PAID',
                )
            if not hasattr(order1, 'review'):
                Review.objects.create(
                    order=order1,
                    user=demo_cust,
                    restaurant=murugan,
                    restaurant_rating=5,
                    rider_rating=5,
                    comment='Best Ghee Podi Idlis in the whole of Chennai! Delivery was super fast within 20 mins.',
                )

        self.stdout.write(self.style.SUCCESS('FoodZo Swiggy-style database successfully seeded!'))
