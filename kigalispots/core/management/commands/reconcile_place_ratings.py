from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Q

from places.models import Place


class Command(BaseCommand):
    help = "Reconciles and reports approved-review rating aggregates for every place."

    def handle(self, *args, **options):
        checked = 0
        with_ratings = 0
        for place in Place.objects.iterator():
            aggregate = place.reviews.filter(
                moderation_status="APPROVED"
            ).aggregate(
                average=Avg("rating"),
                count=Count("id"),
            )
            checked += 1
            if aggregate["count"]:
                with_ratings += 1
                distribution = {
                    rating: place.reviews.filter(
                        moderation_status="APPROVED",
                        rating=rating,
                    ).count()
                    for rating in range(1, 6)
                }
                self.stdout.write(
                    f"{place.pk}: average={aggregate['average']:.2f}, "
                    f"count={aggregate['count']}, distribution={distribution}"
                )
            else:
                self.stdout.write(f"{place.pk}: no approved reviews")
        self.stdout.write(
            self.style.SUCCESS(
                f"Reconciled {checked} places; {with_ratings} have approved ratings."
            )
        )
