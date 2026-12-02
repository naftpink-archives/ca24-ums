"""Round history, player stats and the admin overview."""
from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ban, CustomUser, Round
from .permissions import IsAdminOrSystem, IsSystemService
from .serializers import AdminUserSerializer, CreateRoundSerializer, RoundSerializer
from .views import error_response


def totals(rounds):
    """Aggregate figures for a queryset of rounds."""
    data = rounds.aggregate(
        rounds=Count('id'),
        wins=Count('id', filter=Q(payout__gt=0)),
        wagered=Sum('bet'),
        paid_out=Sum('payout'),
    )
    return {
        'rounds': data['rounds'],
        'wins': data['wins'],
        'wagered': data['wagered'] or 0,
        'paid_out': data['paid_out'] or 0,
    }


def with_house_profit(figures):
    return {**figures, 'house_profit': figures['wagered'] - figures['paid_out']}


def int_param(request, name, default, minimum, maximum):
    try:
        value = int(request.query_params.get(name, default))
    except ValueError:
        return default
    return min(max(value, minimum), maximum)


def target_user(request):
    """
    Whose data a request is about: the caller, or (admins only) the user named
    in ?username=. Returns (user, error_response).
    """
    username = request.query_params.get('username')
    if username is None or username == request.user.username:
        return request.user, None
    if not request.user.is_admin_or_system:
        return None, Response({'message': "You don't have permissions!"}, status=status.HTTP_403_FORBIDDEN)
    user = CustomUser.objects.filter(username=username).first()
    if user is None:
        return None, Response({'message': "User doesn't exist"}, status=status.HTTP_404_NOT_FOUND)
    return user, None


class RoundListCreateApiView(APIView):
    parser_classes = [JSONParser]

    def get_permissions(self):
        # Only the games service records rounds; players read their own.
        if self.request.method == 'POST':
            return [IsAuthenticated(), IsSystemService()]
        return [IsAuthenticated()]

    def get(self, request):
        user, error = target_user(request)
        if error:
            return error
        limit = int_param(request, 'limit', 20, 1, 100)
        rounds = Round.objects.filter(user=user).order_by('-created_at', '-id')[:limit]
        return Response(RoundSerializer(rounds, many=True).data)

    def post(self, request):
        serializer = CreateRoundSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        round_ = Round.objects.create(user=request.user, **serializer.validated_data)
        return Response(RoundSerializer(round_).data, status=status.HTTP_201_CREATED)


class StatsApiView(APIView):
    """Totals over every round a player has played."""

    def get(self, request):
        user, error = target_user(request)
        if error:
            return error
        return Response(totals(Round.objects.filter(user=user)))


class UserListApiView(APIView):
    """Admins browse users: ?search=&page=&page_size=."""
    permission_classes = [IsAdminOrSystem]

    def get(self, request):
        users = CustomUser.objects.filter(system=False).order_by('id')
        search = request.query_params.get('search', '').strip()
        if search:
            users = users.filter(Q(username__icontains=search) | Q(email__icontains=search))
        paginator = Paginator(users, int_param(request, 'page_size', 10, 1, 50))
        page = paginator.get_page(request.query_params.get('page', 1))
        return Response({
            'count': paginator.count,
            'page': page.number,
            'pages': paginator.num_pages,
            'results': AdminUserSerializer(page.object_list, many=True).data,
        })


class OverviewApiView(APIView):
    """Headline numbers for the admin dashboard."""
    permission_classes = [IsAdminOrSystem]

    def get(self, request):
        day_ago = timezone.now() - timedelta(hours=24)
        players = CustomUser.objects.filter(system=False)
        return Response({
            'users': players.count(),
            'new_users_24h': players.filter(created_at__gte=day_ago).count(),
            'active_bans': Ban.objects.active().count(),
            'total': with_house_profit(totals(Round.objects.all())),
            'last_24h': with_house_profit(totals(Round.objects.filter(created_at__gte=day_ago))),
        })
