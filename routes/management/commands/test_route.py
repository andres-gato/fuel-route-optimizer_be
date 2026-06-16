import json

from django.core.management.base import BaseCommand, CommandError

from routes.exceptions import RoutingError
from routes.services.routing import RoutingService


class Command(BaseCommand):
    help = "Geocode two locations and fetch a driving route from OpenRouteService."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help='Start location, e.g. "Los Angeles, CA"')
        parser.add_argument("--finish", required=True, help='Finish location, e.g. "New York, NY"')
        parser.add_argument(
            "--json",
            action="store_true",
            help="Print the full GeoJSON feature instead of a summary.",
        )

    def handle(self, *args, **options):
        service = RoutingService()

        try:
            result = service.plan_route(options["start"], options["finish"])
        except RoutingError as exc:
            raise CommandError(str(exc)) from exc

        self.geocoder = service.geocoder
        self.geocoder.save_cache()

        if options["json"]:
            self.stdout.write(json.dumps(result.as_geojson_feature(), indent=2))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Route from {options['start']} to {options['finish']}\n"
                f"  Distance: {result.distance_miles:.1f} miles\n"
                f"  Duration: {result.duration_hours:.1f} hours\n"
                f"  Coordinates: {len(result.geometry.get('coordinates', []))} points\n"
                f"  Start: {result.start.latitude:.5f}, {result.start.longitude:.5f}\n"
                f"  End: {result.end.latitude:.5f}, {result.end.longitude:.5f}"
            )
        )
