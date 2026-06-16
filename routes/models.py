from django.db import models


class FuelStation(models.Model):
    class GeocodeSource(models.TextChoices):
        ADDRESS = "address", "Address"
        CITY = "city", "City"
        FAILED = "failed", "Failed"

    opis_id = models.IntegerField(unique=True, db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.IntegerField(null=True, blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=4)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    geocode_source = models.CharField(
        max_length=20,
        choices=GeocodeSource.choices,
        default=GeocodeSource.FAILED,
    )

    class Meta:
        indexes = [
            models.Index(fields=["latitude", "longitude"]),
            models.Index(fields=["state", "price"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state})"

    @property
    def is_geocoded(self):
        return self.latitude is not None and self.longitude is not None
