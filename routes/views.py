from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from routes.exceptions import (
    ExternalServiceError,
    GeocodingError,
    RouteNotFoundError,
    RoutingError,
)
from routes.serializers import RouteRequestSerializer
from routes.services.fuel_optimizer import FuelOptimizer
from routes.services.routing import RoutingService


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class RouteView(APIView):
    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        start = serializer.validated_data["start"]
        finish = serializer.validated_data["finish"]

        routing_service = RoutingService()
        optimizer = FuelOptimizer()

        try:
            route = routing_service.plan_route(start, finish)
            fuel_plan = optimizer.plan(route)
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RouteNotFoundError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except ExternalServiceError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except RoutingError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        finally:
            routing_service.geocoder.save_cache()

        fuel_data = fuel_plan.as_dict()

        return Response(
            {
                "start": start,
                "finish": finish,
                "route": route.as_geojson_feature(),
                "fuel_stops": fuel_data["fuel_stops"],
                "summary": {
                    "distance_miles": round(route.distance_miles, 2),
                    "duration_hours": round(route.duration_hours, 2),
                    "total_gallons": fuel_data["summary"]["total_gallons"],
                    "total_fuel_cost": fuel_data["summary"]["total_fuel_cost"],
                    "mpg": fuel_data["summary"]["mpg"],
                    "num_stops": fuel_data["summary"]["num_stops"],
                },
            }
        )
