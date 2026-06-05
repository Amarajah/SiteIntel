from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.contrib.auth.models import User

from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    UserSerializer
)

from crawl.rate_limit import (
    check_rate_limit,
    increment_rate_limit,
    check_honeypot,
    format_time_remaining,
)

from django.conf import settings

IS_SECURE = not settings.DEBUG   # True in prod (HTTPS), False locally

@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    """
    Register a new user.
    
    POST /api/auth/register/
    Body: {
        "username": "johndoe",
        "email": "john@example.com",
        "password": "securepass123",
        "password2": "securepass123",
        "first_name": "John",  (optional)
        "last_name": "Doe",    (optional)
        "website": ""          (honeypot - must be empty)
    }
    
    Protection:
    - Honeypot field to catch bots
    - IP rate limiting (3 attempts per hour)
    
    Returns: {
        "user": {...},
        "tokens": {
            "access": "...",
            "refresh": "..."
        },
        "message": "Registration successful"
    }
    """
    
    # ── STEP 1: Check honeypot (catches bots) ──
    if check_honeypot(request, field_name='website'):
        # Bot detected - return generic error (don't reveal we caught them)
        return Response(
            {'error': 'Invalid submission. Please try again.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # ── STEP 2: Check IP rate limit ──
    is_allowed, attempts_left, reset_time = check_rate_limit(request, action='signup')
    
    if not is_allowed:
        time_remaining = format_time_remaining(reset_time)
        return Response(
            {
                'error': 'Too many signup attempts',
                'message': f'You have exceeded the maximum number of signup attempts. Please try again in {time_remaining}.',
                'retry_after': reset_time,
            },
            status=status.HTTP_429_TOO_MANY_REQUESTS
        )
    
    # ── STEP 3: Validate registration data ──
    serializer = RegisterSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    # ── STEP 4: Increment rate limit counter (before creating user) ──
    increment_rate_limit(request, action='signup')
    
    # ── STEP 5: Create user ──
    user = serializer.save()
    
    # ── STEP 6: Generate JWT tokens ──
    refresh = RefreshToken.for_user(user)
    
    # Prepare response
    response_data = {
        'user': UserSerializer(user).data,
        'tokens': {
            'access': str(refresh.access_token),
            'refresh': str(refresh)
        },
        'message': 'Registration successful'
    }
    
    # Create response
    response = Response(response_data, status=status.HTTP_201_CREATED)
    
    # Set tokens in httpOnly cookies (secure, can't be accessed by JavaScript)
    response.set_cookie(
        key='access_token',
        value=str(refresh.access_token),
        httponly=True,
        secure=IS_SECURE,  # Set to True in production with HTTPS!
        samesite='Lax',
        max_age=3600  # 1 hour
    )
    
    response.set_cookie(
        key='refresh_token',
        value=str(refresh),
        httponly=True,
        secure=IS_SECURE,  # Set to True in production with HTTPS!
        samesite='Lax',
        max_age=604800  # 7 days
    )
    
    return response

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    """
    Login existing user.
    
    POST /api/auth/login/
    Body: {
        "username": "johndoe",  (or "email": "john@example.com")
        "password": "securepass123"
    }
    
    Returns: {
        "user": {...},
        "tokens": {
            "access": "...",
            "refresh": "..."
        },
        "message": "Login successful"
    }
    """
    
    serializer = LoginSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    # Get credentials
    username = serializer.validated_data.get('username')
    email = serializer.validated_data.get('email')
    password = serializer.validated_data.get('password')
    
    # Find user by username or email
    user = None
    if username:
        user = authenticate(request, username=username, password=password)
    elif email:
        try:
            user_obj = User.objects.get(email=email)
            user = authenticate(request, username=user_obj.username, password=password)
        except User.DoesNotExist:
            pass
    
    if user is None:
        return Response(
            {'error': 'Invalid credentials'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    if not user.is_active:
        return Response(
            {'error': 'Account is disabled'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    # Generate JWT tokens
    refresh = RefreshToken.for_user(user)
    
    # Prepare response
    response_data = {
        'user': UserSerializer(user).data,
        'tokens': {
            'access': str(refresh.access_token),
            'refresh': str(refresh)
        },
        'message': 'Login successful'
    }
    
    # Create response
    response = Response(response_data, status=status.HTTP_200_OK)
    
    # Set tokens in httpOnly cookies
    response.set_cookie(
        key='access_token',
        value=str(refresh.access_token),
        httponly=True,
        secure=IS_SECURE,  # Set to True in production with HTTPS!
        samesite='Lax',
        max_age=3600  # 1 hour
    )
    
    response.set_cookie(
        key='refresh_token',
        value=str(refresh),
        httponly=True,
        secure=IS_SECURE,  # Set to True in production with HTTPS!
        samesite='Lax',
        max_age=604800  # 7 days
    )
    
    return response


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """
    Logout user and blacklist refresh token.
    
    POST /api/auth/logout/
    Headers: Authorization: Bearer <access_token>
    
    Returns: {
        "message": "Logout successful"
    }
    """
    
    try:
        # Get refresh token from cookie or request body
        refresh_token = request.COOKIES.get('refresh_token') or request.data.get('refresh')
        
        if refresh_token:
            # Blacklist the refresh token
            token = RefreshToken(refresh_token)
            token.blacklist()
        
        # Prepare response
        response = Response(
            {'message': 'Logout successful'},
            status=status.HTTP_200_OK
        )
        
        # Clear cookies
        response.delete_cookie('access_token')
        response.delete_cookie('refresh_token')
        
        return response
        
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def refresh_token_view(request):
    """
    Refresh access token using refresh token.
    
    POST /api/auth/refresh/
    Body: {
        "refresh": "..."
    }
    OR refresh token in httpOnly cookie
    
    Returns: {
        "access": "...",
        "message": "Token refreshed"
    }
    """
    
    # Get refresh token from cookie or request body
    refresh_token = request.COOKIES.get('refresh_token') or request.data.get('refresh')
    
    if not refresh_token:
        return Response(
            {'error': 'Refresh token not provided'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # Verify and refresh token
        refresh = RefreshToken(refresh_token)
        access_token = str(refresh.access_token)
        
        # Prepare response
        response_data = {
            'access': access_token,
            'message': 'Token refreshed'
        }
        
        response = Response(response_data, status=status.HTTP_200_OK)
        
        # Update access token in cookie
        response.set_cookie(
            key='access_token',
            value=access_token,
            httponly=True,
            secure=IS_SECURE,  # Set to True in production with HTTPS!
            samesite='Lax',
            max_age=3600  # 1 hour
        )
        
        return response
        
    except Exception as e:
        return Response(
            {'error': 'Invalid refresh token'},
            status=status.HTTP_401_UNAUTHORIZED
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user_view(request):
    """
    Get current authenticated user info.
    
    GET /api/auth/me/
    Headers: Authorization: Bearer <access_token>
    
    Returns: {
        "id": 1,
        "username": "johndoe",
        "email": "john@example.com",
        "first_name": "John",
        "last_name": "Doe",
        "date_joined": "2026-02-12T10:00:00Z"
    }
    """
    
    serializer = UserSerializer(request.user)
    return Response(serializer.data)