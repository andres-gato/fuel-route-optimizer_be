from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from routes.models import FuelStation
from routes.services.fuel_data import load_fuel_records
from routes.services.geocoding import GeocodingService


class Command(BaseCommand):
    help = "Import fuel stations from CSV, dedupe by OPIS ID, and geocode locations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            type=str,
            default=str(settings.FUEL_PRICES_CSV),
            help="Path to the fuel prices CSV file.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Import only the first N stations (useful for testing).",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing fuel stations before importing.",
        )
        parser.add_argument(
            "--skip-geocode",
            action="store_true",
            help="Import station data without geocoding coordinates.",
        )
        parser.add_argument(
            "--geocode-delay",
            type=float,
            default=0.05,
            help="Delay between geocoding requests in seconds.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv"])
        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        records = load_fuel_records(csv_path)
        if options["limit"]:
            records = records[: options["limit"]]

        if options["clear"]:
            deleted, _ = FuelStation.objects.all().delete()
            self.stdout.write(f"Deleted {deleted} existing fuel stations.")

        geocoder = GeocodingService(request_delay=options["geocode_delay"])
        created = 0
        updated = 0
        geocoded = 0
        failed = 0

        for index, record in enumerate(records, start=1):
            station, was_created = FuelStation.objects.get_or_create(
                opis_id=record.opis_id,
                defaults={
                    "name": record.name,
                    "address": record.address,
                    "city": record.city,
                    "state": record.state,
                    "rack_id": record.rack_id,
                    "price": record.price,
                },
            )

            station.name = record.name
            station.address = record.address
            station.city = record.city
            station.state = record.state
            station.rack_id = record.rack_id
            station.price = record.price

            if options["skip_geocode"]:
                if was_created:
                    created += 1
                else:
                    updated += 1
                station.save()
                continue

            if not station.is_geocoded or station.geocode_source == FuelStation.GeocodeSource.FAILED:
                coords, source = geocoder.geocode_station(
                    record.address,
                    record.city,
                    record.state,
                )
                if coords:
                    station.latitude = coords.latitude
                    station.longitude = coords.longitude
                    station.geocode_source = source
                    geocoded += 1
                else:
                    station.latitude = None
                    station.longitude = None
                    station.geocode_source = FuelStation.GeocodeSource.FAILED
                    failed += 1

            station.save()

            if was_created:
                created += 1
            else:
                updated += 1

            if index % 100 == 0:
                self.stdout.write(f"Processed {index}/{len(records)} stations...")

        geocoder.save_cache()

        self.stdout.write(
            self.style.SUCCESS(
                f"Import complete: {len(records)} records, "
                f"{created} created, {updated} updated, "
                f"{geocoded} geocoded, {failed} failed."
            )
        )
