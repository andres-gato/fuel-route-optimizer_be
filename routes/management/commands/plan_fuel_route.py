import json

from django.core.management.base import BaseCommand, CommandError

from routes.exceptions import RoutingError
from routes.services.fuel_optimizer import FuelOptimizer
from routes.services.routing import RoutingService


class Command(BaseCommand):
    help = "Plan a route and compute optimal fuel stops along it."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help='Start location, e.g. "Los Angeles, CA"')
        parser.add_argument("--finish", required=True, help='Finish location, e.g. "New York, NY"')
        parser.add_argument(
            "--json",
            action="store_true",
            help="Print the full JSON response.",
        )

    def handle(self, *args, **options):
        routing_service = RoutingService()
        optimizer = FuelOptimizer()

        try:
            route = routing_service.plan_route(options["start"], options["finish"])
            fuel_plan = optimizer.plan(route)
        except RoutingError as exc:
            raise CommandError(str(exc)) from exc

        routing_service.geocoder.save_cache()

        if options["json"]:
            payload = {
                "route": route.as_geojson_feature(),
                "fuel_plan": fuel_plan.as_dict(),
            }
            self.stdout.write(json.dumps(payload, indent=2))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Route: {options['start']} -> {options['finish']}\n"
                f"  Distance: {route.distance_miles:.1f} miles\n"
                f"  Fuel stops: {len(fuel_plan.fuel_stops)}\n"
                f"  Total gallons: {fuel_plan.total_gallons:.1f}\n"
                f"  Total fuel cost: ${float(fuel_plan.total_fuel_cost):.2f}"
            )
        )

        for index, stop in enumerate(fuel_plan.fuel_stops, start=1):
            self.stdout.write(
                f"  Stop {index}: {stop.station.name} ({stop.station.city}, {stop.station.state}) "
                f"@ mile {stop.miles_from_start:.1f} - ${float(stop.station.price):.3f}/gal, "
                f"${float(stop.cost):.2f}"
            )
