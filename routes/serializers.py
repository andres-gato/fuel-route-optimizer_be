from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=255)
    finish = serializers.CharField(max_length=255)

    def validate_start(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Start location cannot be empty.")
        return value

    def validate_finish(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Finish location cannot be empty.")
        return value
