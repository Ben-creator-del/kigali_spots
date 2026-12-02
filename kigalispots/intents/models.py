from django.db import models
from django.utils.text import slugify

from core.models import BaseModel


class PlaceIntent(BaseModel):
    place = models.ForeignKey('places.Place', on_delete=models.CASCADE, related_name='place_intents')
    intent = models.ForeignKey('intents.Intent', on_delete=models.CASCADE, related_name='intent_places')

    class Meta:
        ordering = ['place']
        constraints = [
            models.UniqueConstraint(fields=['place', 'intent'], name='unique_place_intent')
        ]

    def __str__(self):
        return f"{self.place} - {self.intent}"


class Intent(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True, db_index=True)
    icon = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            base_slug = slugify(self.name)[:90]
            slug = base_slug
            counter = 1
            while Intent.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

