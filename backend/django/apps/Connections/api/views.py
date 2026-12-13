from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import AIAccount, Connector
from ..providers import PROVIDERS, not_set_up_message, provider_available
from .serializers import ConnectorSerializer


def _unknown_provider():
    return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_accounts_view(request):
    """The AI accounts Imagi supports, with the caller's own connection state."""
    mine = {a.provider: a for a in AIAccount.objects.filter(user=request.user)}
    accounts = []
    for key, info in PROVIDERS.items():
        account = mine.get(key)
        accounts.append({
            'provider': key,
            'name': info['name'],
            'note': info['note'],
            'available': provider_available(key),
            'connected': account is not None,
            'account_email': (account.account_email or None) if account else None,
        })
    return Response({'accounts': accounts})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def connect_ai_account_view(request, provider):
    """Start connecting an AI account. Not built yet for any provider."""
    if provider not in PROVIDERS:
        return _unknown_provider()
    return Response(
        {'detail': not_set_up_message(provider)},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def disconnect_ai_account_view(request, provider):
    """Disconnect the caller's own account for this provider (if any)."""
    if provider not in PROVIDERS:
        return _unknown_provider()
    AIAccount.objects.filter(user=request.user, provider=provider).delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def connectors_view(request):
    """List the caller's connectors, or add one."""
    if request.method == 'GET':
        connectors = Connector.objects.filter(user=request.user)
        return Response({'connectors': ConnectorSerializer(connectors, many=True).data})

    if Connector.objects.filter(user=request.user).count() >= Connector.MAX_PER_USER:
        return Response(
            {'detail': f'You can add up to {Connector.MAX_PER_USER} connectors.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = ConnectorSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    connector = serializer.save(user=request.user)
    return Response(ConnectorSerializer(connector).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def connector_detail_view(request, connector_id):
    """Remove one of the caller's connectors. Someone else's is a 404."""
    deleted, _ = Connector.objects.filter(user=request.user, id=connector_id).delete()
    if not deleted:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
    return Response(status=status.HTTP_204_NO_CONTENT)
