from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from rest_framework import status
from django.conf import settings
from django.db.models import Q
from django.core import cache



from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)

from .serializers import UserProfileSerializer
from .models import UserProfile
from config.permissions import IsOwnerOrReadOnly
from config.cache_set import _get_version,bump_version,_version_key
from config.pagination import AddPagination







class UserProfileCreateView(APIView):

    """User creates their profile."""

    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        tags=["User Profile"],
        summary="Create user profile",
        description=(
            "Create a profile for the currently authenticated user. "
            "The user field is automatically assigned from the access token."
        ),
        request=UserProfileSerializer,
        responses={
            201: OpenApiResponse(
                response=UserProfileSerializer,
                description="Profile created successfully."
            ),
            400: OpenApiResponse(
                description="Invalid profile data or profile already exists."
            ),
            401: OpenApiResponse(
                description="Authentication credentials were not provided."
            ),
        },
    )
    def post(self, request):

        serializer = UserProfileSerializer(data=request.data)

        if serializer.is_valid():

            serializer.save(user=request.user)

            bump_version(request.user.id, "user_profile")
            bump_version("all", "user_profiles")
            return Response({
                "message": "Your profile is set up",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
        



class UserProfileListView(APIView):

    """List and search user profiles."""

    permission_classes = [IsAuthenticated]

    pagination_class = AddPagination

    @extend_schema(
        tags=["User Profile"],
        summary="List and search user profiles",
        description="Search profiles by user email or full name.",
        parameters=[
            OpenApiParameter(
                name="search",
                type=str,
                location=OpenApiParameter.QUERY,
                description="Search by email or full name",
            ),
            OpenApiParameter(
                name="page",
                type=int,
                location=OpenApiParameter.QUERY,
            ),
            OpenApiParameter(
                name="page_size",
                type=int,
                location=OpenApiParameter.QUERY,
            ),
        ],
        responses={200: UserProfileSerializer(many=True)}
    )
    def get(self, request):

        search = request.query_params.get("search", "").strip()

        # Global version for the profile listing cache
        version = _get_version("all", "user_profiles")

        cache_key = (
            f"user_profiles:list:{version}:"
            f"{search}:{request.query_params.get('page', 1)}:"
            f"{request.query_params.get('page_size', 10)}"
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(cached_data)

        queryset = UserProfile.objects.select_related(
            "user", "city"
        ).prefetch_related("Skills").order_by("-created_at")

        # Search by email or full name
        if search:
            queryset = queryset.filter(
                Q(user__email__icontains=search) |
                Q(user__full_name__icontains=search)
            ).distinct()

        paginator = self.pagination_class()

        page = paginator.paginate_queryset(queryset, request)

        serializer = UserProfileSerializer(
            page,
            many=True,
            context={"request": request}
        )

        response = paginator.get_paginated_response(serializer.data)

        # Cache the complete paginated response
        cache.set(cache_key, response.data, timeout=300)

        return response



class UserProfileDetailView(APIView):

    """Retrieve a specific user profile."""

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    @extend_schema(
        tags=["User Profile"],
        summary="Retrieve a user profile",
        responses={200: UserProfileSerializer}
    )
    def get(self, request, pk):

        profile = get_object_or_404(
            UserProfile.objects.select_related(
                "user", "city"
            ).prefetch_related("Skills"),
            pk=pk
        )

        self.check_object_permissions(request, profile)

        version = _get_version(
            profile.user_id, "user_profile"
        )

        cache_key = f"user_profile:detail:{pk}:{version}"

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(cached_data)

        serializer = UserProfileSerializer(
            profile,
            context={"request": request}
        )

        cache.set(cache_key, serializer.data, timeout=300)

        return Response(serializer.data)




class UserProfileUpdateView(APIView):

    """Update own user profile."""

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    def get_profile(self, request, pk):

        profile = get_object_or_404(
            UserProfile.objects.select_related(
                "user", "city"
            ).prefetch_related("Skills"),
            pk=pk
        )

        self.check_object_permissions(request, profile)

        return profile

    @extend_schema(
        tags=["User Profile"],
        summary="Update profile completely",
        request=UserProfileSerializer,
        responses={200: UserProfileSerializer}
    )
    def put(self, request, pk):

        profile = self.get_profile(request, pk)

        serializer = UserProfileSerializer(
            profile,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            serializer.save()

            # Invalidate profile detail and list caches
            bump_version(profile.user_id, "user_profile")
            bump_version("all", "user_profiles")

            return Response({
                "message": "Profile updated successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @extend_schema(
        tags=["User Profile"],
        summary="Partially update profile",
        request=UserProfileSerializer,
        responses={200: UserProfileSerializer}
    )
    def patch(self, request, pk):

        profile = self.get_profile(request, pk)

        serializer = UserProfileSerializer(
            profile,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():

            serializer.save()

            # Invalidate caches
            bump_version(profile.user_id, "user_profile")
            bump_version("all", "user_profiles")

            return Response({
                "message": "Profile updated successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )



class UserProfileDeleteView(APIView):

    """Delete own user profile."""

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    @extend_schema(
        tags=["User Profile"],
        summary="Delete own profile",
        responses={
            204: OpenApiResponse(description="Profile deleted successfully"),
            404: OpenApiResponse(description="Profile not found"),
        }
    )
    def delete(self, request, pk):

        profile = get_object_or_404(
            UserProfile,
            pk=pk
        )

        self.check_object_permissions(request, profile)

        user_id = profile.user_id

        profile.delete()

        # Invalidate cached profile data and profile lists
        bump_version(user_id, "user_profile")
        bump_version("all", "user_profiles")

        return Response(
            {"message": "Profile deleted successfully"},
            status=status.HTTP_200_OK
        )
