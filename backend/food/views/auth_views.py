from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from ..serializers import RegisterSerializer
from ..models import UserProfile, Restaurant, Wallet
from ..throttling import AdminLoginThrottle


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data.copy()
        role = data.get('role', 'CUSTOMER')

        # Admin roles can NEVER be chosen at public registration (TC317, TC451)
        if role in ['ADMIN', 'SUPER_ADMIN']:
            return Response({'role': 'Super admin and admin roles cannot be chosen at public registration.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Validate early for RESTAURANT_OWNER
        if role == 'RESTAURANT_OWNER':
            required = ['restaurant_name', 'restaurant_address']
            for field in required:
                if not data.get(field):
                    return Response({field: 'This field is required for restaurant owners.'},
                                    status=status.HTTP_400_BAD_REQUEST)

        serializer = RegisterSerializer(data=data)
        if serializer.is_valid():
            user = serializer.save()
            # Create wallet for every user
            Wallet.objects.create(user=user)

            # If RESTAURANT_OWNER, create a Restaurant (pending approval)
            if role == 'RESTAURANT_OWNER':
                Restaurant.objects.create(
                    owner=user,
                    name=data.get('restaurant_name', ''),
                    cuisine=data.get('restaurant_cuisine', 'Multi-cuisine'),
                    cuisines=data.get('restaurant_cuisine', ''),
                    address=data.get('restaurant_address', ''),
                    lat=data.get('lat', 13.0827),
                    lng=data.get('lng', 80.2707),
                    is_approved=False,
                    is_open=False,
                )

            refresh = RefreshToken.for_user(user)
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'username': user.username,
                'role': user.profile.role,
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AdminLoginThrottle]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if not user:
            return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        role = user.profile.role if hasattr(user, 'profile') else 'CUSTOMER'

        # Super Admin session: 8 hours JWT lifetime (TC318)
        if role == 'SUPER_ADMIN':
            refresh.set_exp(lifetime=timedelta(hours=8))
            refresh.access_token.set_exp(lifetime=timedelta(hours=8))

        # For owner, include approval status
        extra = {}
        if role == 'RESTAURANT_OWNER':
            try:
                r = Restaurant.objects.get(owner=user)
                extra['restaurant_approved'] = r.is_approved
                extra['restaurant_id'] = r.id
            except Restaurant.DoesNotExist:
                extra['restaurant_approved'] = False

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'username': user.username,
            'role': role,
            'user': {
                'id': user.id,
                'username': user.username,
                'role': role,
            },
            **extra,
        })


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        role = u.profile.role if hasattr(u, 'profile') else 'CUSTOMER'
        data = {'username': u.username, 'role': role}
        if role == 'RESTAURANT_OWNER':
            try:
                r = Restaurant.objects.get(owner=u)
                data['restaurant_approved'] = r.is_approved
                data['restaurant_id'] = r.id
            except Restaurant.DoesNotExist:
                data['restaurant_approved'] = False
        return Response(data)
