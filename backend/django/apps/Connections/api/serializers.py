from urllib.parse import urlparse

from rest_framework import serializers

from ..models import Connector


class ConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Connector
        fields = ('id', 'name', 'url', 'created_at')
        read_only_fields = ('id', 'created_at')

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Give the connector a name.')
        return value

    def validate_url(self, value):
        value = value.strip()
        parsed = urlparse(value)
        if parsed.scheme != 'https' or not parsed.hostname:
            raise serializers.ValidationError('Use a web address that starts with https://.')
        if parsed.username or parsed.password:
            raise serializers.ValidationError("Leave the sign-in details out of the address.")
        user = self.context['request'].user
        if Connector.objects.filter(user=user, url=value).exists():
            raise serializers.ValidationError('You already added this connector.')
        return value
