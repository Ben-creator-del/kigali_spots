from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

DEMO_OWNER_EMAIL = 'demo.owner@kigalispots.local'
DEMO_OWNER_PASSWORD = 'DemoPass123!'  # development only

ZONES = ['Remera', 'Kimironko', 'Kiyovu', 'Nyamirambo', 'Kacyiru', 'Gisozi']

AMENITIES = [
    'Wifi',
    'Parking',
    'Outdoor Seating',
    'Quiet',
    'Romantic',
    'Good For Meetings',
    'Family Friendly',
    'Card Payment',
    'Power Outlets',
    'Pet Friendly',
]

INTENTS = ['Eat', 'Work', 'Date', 'Stay', 'Meet']

# Demo places. Coordinates are approximate (Kigali latitudes are NEGATIVE).
# Pili Pili is left unverified on purpose so you can see the "pending" state.
PLACES = [
    {
        'name': 'Shokola Cafe',
        'zone': 'Remera',
        'address': 'KG 7 Ave, Remera, Kigali',
        'lat': '-1.956300',
        'lon': '30.112900',
        'description': 'A bright neighbourhood café with fast Wi-Fi, strong coffee and plenty of power outlets. Easy for a work session or a catch-up.',
        'verified': True,
        'intents': ['Work', 'Meet', 'Eat'],
        'amenities': ['Wifi', 'Power Outlets', 'Quiet', 'Card Payment'],
    },
    {
        'name': 'Question Coffee',
        'zone': 'Kiyovu',
        'address': 'KN 4 Ave, Kiyovu, Kigali',
        'lat': '-1.951800',
        'lon': '30.059700',
        'description': 'Specialty Rwandan coffee in a calm setting. Popular with people who want to focus or meet someone without the noise.',
        'verified': True,
        'intents': ['Work', 'Meet', 'Eat'],
        'amenities': ['Wifi', 'Quiet', 'Power Outlets', 'Good For Meetings'],
    },
    {
        'name': 'Heaven Restaurant',
        'zone': 'Kiyovu',
        'address': 'KN 29 St, Kiyovu, Kigali',
        'lat': '-1.953400',
        'lon': '30.060900',
        'description': 'Fine dining with a garden terrace and an international menu. A reliable pick for a special dinner.',
        'verified': True,
        'intents': ['Eat', 'Date', 'Meet'],
        'amenities': ['Outdoor Seating', 'Romantic', 'Parking', 'Card Payment'],
    },
    {
        'name': 'Pili Pili',
        'zone': 'Nyamirambo',
        'address': 'Nyamirambo Sector, Kigali',
        'lat': '-1.977900',
        'lon': '30.041800',
        'description': 'Relaxed grill and bar in lively Nyamirambo. Good food, good music, good people.',
        'verified': False,
        'intents': ['Eat', 'Date'],
        'amenities': ['Outdoor Seating', 'Family Friendly'],
    },
    {
        'name': 'Inzora Rooftop Cafe',
        'zone': 'Kimironko',
        'address': 'Kimironko Shopping Area, Kigali',
        'lat': '-1.939500',
        'lon': '30.126500',
        'description': 'Rooftop café with open views over the hills. Best at sunset, and quiet enough to talk.',
        'verified': True,
        'intents': ['Eat', 'Date', 'Meet'],
        'amenities': ['Outdoor Seating', 'Romantic', 'Wifi'],
    },
    {
        'name': 'Kigali Marriott',
        'zone': 'Kiyovu',
        'address': 'KN 3 Ave, Kiyovu, Kigali',
        'lat': '-1.950900',
        'lon': '30.063600',
        'description': 'Full-service hotel in the city centre with meeting rooms, restaurants and secure parking.',
        'verified': True,
        'intents': ['Stay', 'Meet', 'Eat'],
        'amenities': ['Wifi', 'Parking', 'Good For Meetings', 'Card Payment'],
    },
    {
        'name': 'Republic Restaurant',
        'zone': 'Kimironko',
        'address': 'KG 11 Ave, Kimironko, Kigali',
        'lat': '-1.936800',
        'lon': '30.128300',
        'description': 'Busy restaurant known for generous plates and a lively evening crowd.',
        'verified': True,
        'intents': ['Eat', 'Meet'],
        'amenities': ['Outdoor Seating', 'Parking', 'Family Friendly'],
    },
    {
        'name': 'Impact Hub Kigali',
        'zone': 'Kiyovu',
        'address': 'KN 5 Rd, Kiyovu, Kigali',
        'lat': '-1.954800',
        'lon': '30.057900',
        'description': 'Co-working space and community hub with hot desks, meeting rooms and regular events.',
        'verified': True,
        'intents': ['Work', 'Meet'],
        'amenities': ['Wifi', 'Power Outlets', 'Good For Meetings', 'Quiet'],
    },
    {
        'name': 'Black Pepper Restaurant',
        'zone': 'Kacyiru',
        'address': 'KG 7 Ave, Kacyiru, Kigali',
        'lat': '-1.934800',
        'lon': '30.082400',
        'description': 'A polished restaurant and lounge for relaxed lunches, dinners and small celebrations.',
        'verified': True,
        'intents': ['Eat', 'Date', 'Meet'],
        'amenities': ['Outdoor Seating', 'Parking', 'Romantic', 'Card Payment'],
    },
    {
        'name': 'The Retreat by Heaven',
        'zone': 'Kacyiru',
        'address': 'KG 7 Ave, Kacyiru, Kigali',
        'lat': '-1.935400',
        'lon': '30.085100',
        'description': 'An intimate boutique hotel with peaceful gardens, fine dining and wellness facilities.',
        'verified': True,
        'intents': ['Stay', 'Date', 'Eat'],
        'amenities': ['Wifi', 'Parking', 'Romantic', 'Quiet'],
    },
    {
        'name': 'Moko Cafe',
        'zone': 'Gisozi',
        'address': 'KN 2 St, Gisozi, Kigali',
        'lat': '-1.911600',
        'lon': '30.085900',
        'description': 'A friendly neighborhood café for coffee, casual meals and focused work in Gisozi.',
        'verified': True,
        'intents': ['Eat', 'Work', 'Meet'],
        'amenities': ['Wifi', 'Power Outlets', 'Quiet', 'Card Payment'],
    },
    {
        'name': 'Urban Style Hotel',
        'zone': 'Gisozi',
        'address': 'KK 15 Rd, Gisozi, Kigali',
        'lat': '-1.914200',
        'lon': '30.092100',
        'description': 'A modern city hotel offering comfortable rooms, meeting space and convenient parking.',
        'verified': True,
        'intents': ['Stay', 'Meet'],
        'amenities': ['Wifi', 'Parking', 'Good For Meetings', 'Card Payment'],
    },
]


class Command(BaseCommand):
    help = 'Seed zones, amenities, intents and demo places (safe to run more than once).'

    def handle(self, *args, **options):
        from businesses.models import Business
        from intents.models import Intent, PlaceIntent
        from places.models import Amenity, Place, PlaceAmenity, Zone

        User = get_user_model()

        self.stdout.write('Seeding zones...')
        zones = {}
        for name in ZONES:
            zones[name], created = Zone.objects.get_or_create(name=name)
            if created:
                self.stdout.write(f'  Created zone: {name}')

        self.stdout.write('Seeding amenities...')
        amenities = {}
        for name in AMENITIES:
            amenities[name], created = Amenity.objects.get_or_create(
                name__iexact=name,
                defaults={'name': name},
            )
            if created:
                self.stdout.write(f'  Created amenity: {name}')

        self.stdout.write('Seeding intents...')
        intents = {}
        for name in INTENTS:
            intents[name], created = Intent.objects.get_or_create(name=name)
            if created:
                self.stdout.write(f'  Created intent: {name}')

        # A dedicated demo owner, so seeding never hands businesses to a real or admin account.
        owner, owner_created = User.objects.get_or_create(
            email=DEMO_OWNER_EMAIL,
            defaults={'first_name': 'Demo', 'last_name': 'Owner', 'role': 'BUSINESS_OWNER'},
        )
        if owner_created:
            owner.set_password(DEMO_OWNER_PASSWORD)
            owner.save()

        self.stdout.write('Seeding places...')
        for data in PLACES:
            # Reuse a business with this name if one already exists (e.g. from an older seed).
            business = Business.objects.filter(name=data['name']).first()
            if business is None:
                business = Business.objects.create(
                    name=data['name'],
                    owner=owner,
                    status="APPROVED" if data['verified'] else "PENDING",
                )
            else:
                desired_status = "APPROVED" if data['verified'] else business.status
                if business.status != desired_status:
                    business.status = desired_status
                    business.save(update_fields=["status", "updated_at"])

            # update_or_create also repairs rows created by the old seed
            # (positive latitudes, missing zones).
            place, created = Place.objects.update_or_create(
                business=business,
                name=data['name'],
                defaults={
                    'zone': zones[data['zone']],
                    'address': data['address'],
                    'latitude': Decimal(data['lat']),
                    'longitude': Decimal(data['lon']),
                    'description': data['description'],
                    'verified': data['verified'],
                    'listing_status': (
                        'PUBLISHED' if data['verified'] else 'PENDING_REVIEW'
                    ),
                    'verification_status': (
                        'VERIFIED' if data['verified'] else 'UNVERIFIED'
                    ),
                },
            )
            for intent_name in data['intents']:
                PlaceIntent.objects.get_or_create(place=place, intent=intents[intent_name])
            for amenity_name in data['amenities']:
                PlaceAmenity.objects.get_or_create(place=place, amenity=amenities[amenity_name])

            self.stdout.write(f"  {'Created' if created else 'Updated'} place: {data['name']}")

        self.stdout.write(self.style.SUCCESS('Reference data seeding complete.'))
        if owner_created:
            self.stdout.write(f'Demo business owner: {DEMO_OWNER_EMAIL} / {DEMO_OWNER_PASSWORD}')
