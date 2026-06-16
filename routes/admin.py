from django.contrib import admin

from routes.models import FuelStation


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = (
        "opis_id",
        "name",
        "city",
        "state",
        "price",
        "geocode_source",
        "latitude",
        "longitude",
    )
    list_filter = ("state", "geocode_source")
    search_fields = ("name", "city", "address", "opis_id")
    ordering = ("state", "city", "name")
