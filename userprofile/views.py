from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from rest_framework import status
from django.conf import settings
from django.db.models import Q
from django.core.cache import cache
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import transaction
from .tasks import analyze_cv

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)

from .serializers import (
    UserProfileSerializer,
    ProjectDescriptionSerializer,
    ProjectMediaSerializer,
    CVSerializer,
    _ProfileProjectDoc,
    _UserProfileDetailDoc,
)
from .models import UserProfile, ProjectDescription, ProjectMedia,CV,EmploymentHistory
from config.permissions import IsOwnerOrReadOnly
from config.cache_set import _get_version,bump_version,_version_key
from config.pagination import AddPagination






class UserProfileCreateView(APIView):
    """
    Create the authenticated user's profile.

    The owner is taken from the access token, so `user` is never sent in the body.
    `city` must be the id of an existing City, and `Skills` is a list of existing
    Skill ids. `profile_pic` and `experiance` are optional.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["User Profile"],
        summary="Create my profile",
        description=(
            "Creates a profile for the logged-in user. The `user` field is set "
            "automatically from the access token and cannot be supplied.\n\n"
            "**Required:** `city` (City id), `Skills` (list of Skill ids).\n"
            "**Optional:** `address`, `experiance`, `profile_pic` (file upload).\n\n"
            "Cities and skills are managed by admins under `/api/admin/cities/` "
            "and `/api/admin/skills/`.\n\n"
            "On success the profile is returned under `data` and becomes visible "
            "in the profile list."
        ),
        request=UserProfileSerializer,
        examples=[
            OpenApiExample(
                "Create profile",
                value={
                    "address": "House 12, Road 5, Dhanmondi",
                    "city": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "Skills": [
                        "7c9e6679-7425-40de-944b-e07fc1f90ae7",
                        "1b4e28ba-2fa1-11d2-883f-0016d3cca427",
                    ],
                    "experiance": "3 years of Django and PostgreSQL development.",
                },
                request_only=True,
            ),
        ],
        responses={
            201: OpenApiResponse(
                response=UserProfileSerializer,
                description="Profile created. The response wraps the profile in `data`.",
                examples=[
                    OpenApiExample(
                        "Created",
                        value={
                            "message": "Your profile is set up",
                            "data": {
                                "id": "9d1f0c4e-3b2a-4c5d-8e6f-7a8b9c0d1e2f",
                                "user": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d",
                                "profile_pic": None,
                                "address": "House 12, Road 5, Dhanmondi",
                                "city": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                                "Skills": ["7c9e6679-7425-40de-944b-e07fc1f90ae7"],
                                "experiance": "3 years of Django and PostgreSQL development.",
                                "created_at": "2026-12-07T10:00:00Z",
                                "updated_at": "2026-12-07T10:00:00Z",
                            },
                        },
                        response_only=True,
                        status_codes=["201"],
                    ),
                ],
            ),
            400: OpenApiResponse(
                description=(
                    "Validation failed, for example an unknown `city` or `Skills` id, "
                    "a missing required field, or a malformed UUID."
                ),
            ),
            401: OpenApiResponse(
                description="Missing or invalid access token.",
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
    """
    Paginated, searchable list of all user profiles, newest first.

    Any logged-in user can read every profile. Results are cached for 5 minutes
    and the cache is cleared whenever a profile is created, updated, or deleted.
    """

    permission_classes = [IsAuthenticated]

    pagination_class = AddPagination

    @extend_schema(
        tags=["User Profile"],
        summary="List and search profiles",
        description=(
            "Returns profiles in pages of 10 (newest first).\n\n"
            "**Search:** `search` matches a substring of the user's email or full name, "
            "case-insensitive. Leave it out to list everyone.\n\n"
            "**Paging:** use `page` to choose a page and `page_size` for the page size "
            "(max 50). The response has `count`, `next`, `previous`, and `results`."
        ),
        parameters=[
            OpenApiParameter(
                name="search",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Case-insensitive match on user email or full name.",
                examples=[OpenApiExample("By name", value="Rahim")],
            ),
            OpenApiParameter(
                name="page",
                type=int,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Page number, starting at 1.",
            ),
            OpenApiParameter(
                name="page_size",
                type=int,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Items per page (default 10, max 50).",
            ),
        ],
        responses={
            200: OpenApiResponse(
                response=UserProfileSerializer(many=True),
                description="A page of profiles with pagination links.",
                examples=[
                    OpenApiExample(
                        "Page 1",
                        value={
                            "count": 1,
                            "next": None,
                            "previous": None,
                            "results": [
                                {
                                    "id": "9d1f0c4e-3b2a-4c5d-8e6f-7a8b9c0d1e2f",
                                    "user": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d",
                                    "profile_pic": None,
                                    "address": "House 12, Road 5, Dhanmondi",
                                    "city": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                                    "Skills": ["7c9e6679-7425-40de-944b-e07fc1f90ae7"],
                                    "experiance": "3 years of Django and PostgreSQL development.",
                                    "created_at": "2026-12-07T10:00:00Z",
                                    "updated_at": "2026-12-07T10:00:00Z",
                                }
                            ],
                        },
                        response_only=True,
                        status_codes=["200"],
                    ),
                ],
            ),
            401: OpenApiResponse(description="Missing or invalid access token."),
        },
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
    """
    Read one profile by its profile id (not the user id).

    The response includes the user's projects (with media) and CVs.
    Any logged-in user can read any profile. Only the owner can change or delete it,
    and those actions are handled by the update and delete views.
    """

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    @extend_schema(
        tags=["User Profile"],
        summary="Get a profile",
        description=(
            "Returns one profile with its city, skills, projects (each with its "
            "media files) and CVs.\n\n"
            "`pk` is the **profile id** from the list or create response. "
            "Any logged-in user can read any profile."
        ),
        responses={
            200: OpenApiResponse(
                response=_UserProfileDetailDoc,
                description=(
                    "The requested profile, including `projects` (each with a "
                    "`media` list) and `cvs`."
                ),
            ),
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(description="No profile exists with this id."),
        },
    )
    def get(self, request, pk):

        profile = get_object_or_404(
            UserProfile.objects.select_related(
                "user", "city"
            ).prefetch_related("Skills"),
            pk=pk
        )

        self.check_object_permissions(request, profile)

        user_id = profile.user_id

        cache_key = (
            f"user_profile:detail:{pk}:"
            f"{_get_version(user_id, 'user_profile')}:"
            f"{_get_version(user_id, 'user_project')}:"
            f"{_get_version(user_id, 'user_cv')}"
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(cached_data)

        context = {"request": request}

        projects = ProjectDescription.objects.filter(
            user_id=user_id
        ).prefetch_related("proj_des")

        cvs = CV.objects.filter(user_id=user_id)

        data = dict(UserProfileSerializer(profile, context=context).data)

        data["projects"] = []
        for project in projects:
            project_data = dict(
                ProjectDescriptionSerializer(project, context=context).data
            )
            project_data["media"] = ProjectMediaSerializer(
                project.proj_des.all(), many=True, context=context
            ).data
            data["projects"].append(project_data)

        data["cvs"] = CVSerializer(cvs, many=True, context=context).data

        cache.set(cache_key, data, timeout=300)

        return Response(data)




class UserProfileUpdateView(APIView):
    """
    Edit a profile. Only the owner of the profile may change it.

    `PUT` requires every writable field. `PATCH` changes only the fields you send.
    `user` and the timestamps are read-only.
    """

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
        summary="Replace a profile (PUT)",
        description=(
            "Replaces the whole profile. Send `city` and `Skills` along with any "
            "other fields you want to keep. Only the profile owner can call this."
        ),
        request=UserProfileSerializer,
        examples=[
            OpenApiExample(
                "Full update",
                value={
                    "address": "House 14, Road 5, Dhanmondi",
                    "city": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "Skills": ["7c9e6679-7425-40de-944b-e07fc1f90ae7"],
                    "experiance": "4 years of backend development.",
                },
                request_only=True,
            ),
        ],
        responses={
            200: OpenApiResponse(
                response=UserProfileSerializer,
                description="Profile replaced. The response has `message` and `data`.",
            ),
            400: OpenApiResponse(description="Validation failed, for example a missing required field or unknown id."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The profile belongs to another user."),
            404: OpenApiResponse(description="No profile exists with this id."),
        },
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
        summary="Update some fields (PATCH)",
        description=(
            "Updates only the fields you send. Omitted fields keep their current values. "
            "Only the profile owner can call this."
        ),
        request=UserProfileSerializer,
        examples=[
            OpenApiExample(
                "Change experience only",
                value={"experiance": "4 years of backend development."},
                request_only=True,
            ),
        ],
        responses={
            200: OpenApiResponse(
                response=UserProfileSerializer,
                description="Profile updated. The response has `message` and `data`.",
            ),
            400: OpenApiResponse(description="Validation failed, for example an unknown `city` or `Skills` id."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The profile belongs to another user."),
            404: OpenApiResponse(description="No profile exists with this id."),
        },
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
    """
    Permanently delete a profile. Only the owner may delete it.

    Deleting a profile does not delete the user account. The user can create a new
    profile afterward. Attached projects and CVs are not handled here.
    """

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    @extend_schema(
        tags=["User Profile"],
        summary="Delete a profile",
        description=(
            "Permanently deletes the profile with this id. This cannot be undone. "
            "The user account is kept, so the user can create a new profile later."
        ),
        responses={
            200: OpenApiResponse(
                description="Profile deleted. Returns a `message`, not an empty 204 body.",
                examples=[
                    OpenApiExample(
                        "Deleted",
                        value={"message": "Profile deleted successfully"},
                        response_only=True,
                        status_codes=["200"],
                    ),
                ],
            ),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The profile belongs to another user."),
            404: OpenApiResponse(description="No profile exists with this id."),
        },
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


# ---------------------------------------------------------------------------
# Project descriptions and project media
# ---------------------------------------------------------------------------

CACHE_SECONDS = 300


class IsProjectOwnerOrReadOnly(BasePermission):
    """Media has no user field, so ownership is checked through its project."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.project.user == request.user


class ProjectListCreateView(APIView):
    """List all projects (optionally filtered by user), or create one."""

    permission_classes = [IsAuthenticated]
    pagination_class = AddPagination

    @extend_schema(
        tags=["Projects"],
        summary="List projects",
        description=(
            "Paginated list of projects, newest first. Pass `user=<user id>` to see "
            "one person's projects. Page size is 10 by default (max 50)."
        ),
        parameters=[
            OpenApiParameter("user", OpenApiTypes.UUID, OpenApiParameter.QUERY, required=False,
                             description="Only projects owned by this user id."),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Items per page (max 50)."),
        ],
        responses={
            200: ProjectDescriptionSerializer(many=True),
            401: OpenApiResponse(description="Missing or invalid access token."),
        },
    )
    def get(self, request):
        owner = request.query_params.get("user", "").strip()
        page = request.query_params.get("page", 1)
        page_size = request.query_params.get("page_size", 10)

        version = _get_version("all", "projects")
        cache_key = f"projects:list:{version}:{owner}:{page}:{page_size}"

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        queryset = ProjectDescription.objects.select_related("user").order_by("-id")
        if owner:
            queryset = queryset.filter(user_id=owner)

        paginator = self.pagination_class()
        page_items = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ProjectDescriptionSerializer(page_items, many=True)
        data = paginator.get_paginated_response(serializer.data).data

        cache.set(cache_key, data, CACHE_SECONDS)
        return Response(data)

    @extend_schema(
        tags=["Projects"],
        summary="Create a project",
        description=(
            "Creates a project owned by the logged-in user. `user` is set from the token. "
            "Add images or videos afterwards with the media endpoint."
        ),
        request=ProjectDescriptionSerializer,
        examples=[
            OpenApiExample(
                "New project",
                value={"title": "CareerNest API", "description": "Django REST backend for a career network."},
                request_only=True,
            ),
        ],
        responses={
            201: OpenApiResponse(response=ProjectDescriptionSerializer, description="Project created."),
            400: OpenApiResponse(description="Validation failed."),
            401: OpenApiResponse(description="Missing or invalid access token."),
        },
    )
    def post(self, request):
        serializer = ProjectDescriptionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            bump_version("all", "projects")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProjectDetailView(APIView):
    """Read, update, or delete one project. Only the owner may change or delete it."""

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    def get_project(self, request, pk):
        project = get_object_or_404(ProjectDescription.objects.select_related("user"), pk=pk)
        self.check_object_permissions(request, project)
        return project

    @extend_schema(
        tags=["Projects"],
        summary="Get a project",
        description="Returns one project. Any logged-in user can read any project.",
        responses={
            200: ProjectDescriptionSerializer,
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def get(self, request, pk):
        project = self.get_project(request, pk)

        version = _get_version(project.id, "project")
        cache_key = f"project:detail:{pk}:{version}"

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        data = ProjectDescriptionSerializer(project).data
        cache.set(cache_key, data, CACHE_SECONDS)
        return Response(data)

    def _write(self, request, pk, partial):
        project = self.get_project(request, pk)
        serializer = ProjectDescriptionSerializer(project, data=request.data, partial=partial)
        if serializer.is_valid():
            serializer.save()
            bump_version(project.id, "project")
            bump_version("all", "projects")
            return Response(
                {"message": "Project updated successfully", "data": serializer.data},
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Projects"],
        summary="Replace a project (PUT)",
        description="Replaces `title` and `description`. Only the owner can call this.",
        request=ProjectDescriptionSerializer,
        responses={
            200: OpenApiResponse(description="Project updated. Returns `message` and `data`."),
            400: OpenApiResponse(description="Validation failed."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The project belongs to another user."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def put(self, request, pk):
        return self._write(request, pk, partial=False)

    @extend_schema(
        tags=["Projects"],
        summary="Update some fields of a project (PATCH)",
        description="Updates only the fields you send. Only the owner can call this.",
        request=ProjectDescriptionSerializer,
        responses={
            200: OpenApiResponse(description="Project updated. Returns `message` and `data`."),
            400: OpenApiResponse(description="Validation failed."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The project belongs to another user."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def patch(self, request, pk):
        return self._write(request, pk, partial=True)

    @extend_schema(
        tags=["Projects"],
        summary="Delete a project",
        description="Deletes the project and all its media rows. Only the owner can call this.",
        responses={
            200: OpenApiResponse(description="Project deleted."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The project belongs to another user."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def delete(self, request, pk):
        project = self.get_project(request, pk)
        project_id = project.id
        project.delete()
        bump_version(project_id, "project")
        bump_version(project_id, "project_media")
        bump_version("all", "projects")
        return Response({"message": "Project deleted successfully"}, status=status.HTTP_200_OK)


class ProjectMediaListCreateView(APIView):
    """List the media of one project, or attach a new image or video to it."""

    permission_classes = [IsAuthenticated]
    pagination_class = AddPagination

    @extend_schema(
        tags=["Project Media"],
        summary="List a project's media",
        description="Paginated list of images and videos for one project, newest first.",
        parameters=[
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Items per page (max 50)."),
        ],
        responses={
            200: ProjectMediaSerializer(many=True),
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def get(self, request, project_id):
        project = get_object_or_404(ProjectDescription, pk=project_id)

        page = request.query_params.get("page", 1)
        page_size = request.query_params.get("page_size", 10)
        version = _get_version(project.id, "project_media")
        cache_key = f"project_media:list:{project.id}:{version}:{page}:{page_size}"

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        queryset = ProjectMedia.objects.filter(project=project).order_by("-uploaded_at")

        paginator = self.pagination_class()
        page_items = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ProjectMediaSerializer(page_items, many=True)
        data = paginator.get_paginated_response(serializer.data).data

        cache.set(cache_key, data, CACHE_SECONDS)
        return Response(data)

    @extend_schema(
        tags=["Project Media"],
        summary="Upload media to a project",
        description=(
            "Attaches an image or video to a project you own. `media_type` must be "
            "`image` or `video`, and the file extension must match it.\n\n"
            "Image extensions: jpg, jpeg, png, gif, webp. "
            "Video extensions: mp4, mov, webm, avi."
        ),
        request=ProjectMediaSerializer,
        responses={
            201: OpenApiResponse(response=ProjectMediaSerializer, description="Media uploaded."),
            400: OpenApiResponse(description="Validation failed, for example a file type that does not match `media_type`."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The project belongs to another user."),
            404: OpenApiResponse(description="No project with this id."),
        },
    )
    def post(self, request, project_id):
        project = get_object_or_404(ProjectDescription, pk=project_id)

        if project.user != request.user:
            return Response(
                {"message": "You can only add media to your own projects."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ProjectMediaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(project=project)
            bump_version(project.id, "project_media")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProjectMediaDetailView(APIView):
    """Read or delete one media item. Only the project's owner may delete it."""

    permission_classes = [IsAuthenticated, IsProjectOwnerOrReadOnly]

    def get_media(self, request, pk):
        media = get_object_or_404(ProjectMedia.objects.select_related("project"), pk=pk)
        self.check_object_permissions(request, media)
        return media

    @extend_schema(
        tags=["Project Media"],
        summary="Get one media item",
        responses={
            200: ProjectMediaSerializer,
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(description="No media with this id."),
        },
    )
    def get(self, request, pk):
        media = self.get_media(request, pk)

        version = _get_version(media.project_id, "project_media")
        cache_key = f"project_media:detail:{pk}:{version}"

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        data = ProjectMediaSerializer(media).data
        cache.set(cache_key, data, CACHE_SECONDS)
        return Response(data)

    @extend_schema(
        tags=["Project Media"],
        summary="Delete a media item",
        description="Deletes the media row. Only the project's owner can call this.",
        responses={
            200: OpenApiResponse(description="Media deleted."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            403: OpenApiResponse(description="The media belongs to another user's project."),
            404: OpenApiResponse(description="No media with this id."),
        },
    )
    def delete(self, request, pk):
        media = self.get_media(request, pk)
        project_id = media.project_id
        media.delete()
        bump_version(project_id, "project_media")
        return Response({"message": "Media deleted successfully"}, status=status.HTTP_200_OK)



class AddCVView(APIView):
    """Upload a CV for the logged-in user."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["CV"],
        summary="Add a CV",
        description=(
            "Upload a `file` and a `title` as `multipart/form-data`. "
            "At most **5 CVs** per user. PDF CVs are analyzed in the background "
            "and used for job recommendations."
        ),
        request={"multipart/form-data": CVSerializer},
        responses={
            201: OpenApiResponse(response=CVSerializer, description="The CV was created."),
            400: OpenApiResponse(description="Validation error or CV limit reached."),
            401: OpenApiResponse(description="Missing or invalid access token."),
        },
    )
    def post(self, request):
        serializer = CVSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        cv = serializer.save(user=request.user)

        bump_version(request.user.id, "user_cv")
        transaction.on_commit(lambda: analyze_cv.delay(str(cv.id)))

        return Response(serializer.data, status=status.HTTP_201_CREATED)

def _cv_list_key(user_id):
    return f"cv:list:{user_id}:{_get_version(user_id, 'user_cv')}"


class CVListView(APIView):
    """List the logged-in user's CVs (max 5, so no pagination)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["CV"],
        summary="List my CVs",
        description=(
            "Returns all CVs of the logged-in user, newest first. A user can have "
            "at most 5, so the response is a plain list, not paginated. "
            "Results are cached for 5 minutes and the cache is cleared when a CV "
            "is added or deleted."
        ),
        responses={
            200: OpenApiResponse(
                response=CVSerializer(many=True),
                description="The user's CVs.",
            ),
            401: OpenApiResponse(description="Missing or invalid access token."),
        },
    )
    def get(self, request):

        cache_key = _cv_list_key(request.user.id)

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        cvs = CV.objects.filter(user=request.user).order_by("-created_at")

        data = list(
            CVSerializer(cvs, many=True, context={"request": request}).data
        )

        cache.set(cache_key, data, CACHE_SECONDS)

        return Response(data)


class CVDetailView(APIView):
    """Read or delete one of the logged-in user's CVs."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["CV"],
        summary="Get one of my CVs",
        description=(
            "Returns one CV owned by the logged-in user. The CV is looked up in "
            "the cached CV list first and only read from the database when that "
            "list is not cached. CVs of other users return 404."
        ),
        responses={
            200: OpenApiResponse(response=CVSerializer, description="The CV."),
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(
                description="No CV with this id among your CVs."
            ),
        },
    )
    def get(self, request, pk):

        # 1. Try the cached list first
        cached_list = cache.get(_cv_list_key(request.user.id))

        if cached_list is not None:
            for item in cached_list:
                if str(item["id"]) == str(pk):
                    return Response(item)

            # The cached list holds all of this user's CVs, so a miss means
            # the CV is not theirs (or does not exist)
            return Response(
                {"detail": "No CV matches the given id."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # 2. List not cached: read from the database
        cv = get_object_or_404(CV, pk=pk, user=request.user)

        return Response(
            CVSerializer(cv, context={"request": request}).data
        )

    @extend_schema(
        tags=["CV"],
        summary="Delete a CV",
        description=(
            "Permanently deletes one of your CVs and its uploaded file. "
            "This cannot be undone."
        ),
        responses={
            200: OpenApiResponse(
                description="CV deleted.",
                examples=[
                    OpenApiExample(
                        "Deleted",
                        value={"message": "CV deleted successfully"},
                        response_only=True,
                        status_codes=["200"],
                    ),
                ],
            ),
            401: OpenApiResponse(description="Missing or invalid access token."),
            404: OpenApiResponse(
                description="No CV with this id among your CVs."
            ),
        },
    )
    def delete(self, request, pk):

        cv = get_object_or_404(CV, pk=pk, user=request.user)

        file = cv.file
        cv.delete()
        file.delete(save=False)  # remove the file from storage too

        # Clears the CV list and the profile detail endpoint
        bump_version(request.user.id, "user_cv")

        return Response(
            {"message": "CV deleted successfully"},
            status=status.HTTP_200_OK,
        )

class EmploymentHistoryListView(APIView):
    """List the authenticated user's employment history."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        histories = (
            EmploymentHistory.objects.filter(user=request.user)
            .select_related("company")
            .order_by("-start_date")
        )
        data = [
            {
                "id": str(h.id),
                "user": str(h.user_id),
                "company": str(h.company_id),
                "title": h.title,
                "start_date": h.start_date.isoformat() if h.start_date else None,
                "end_date": h.end_date.isoformat() if h.end_date else None,
                "is_current": h.is_current,
            }
            for h in histories
        ]
        return Response(data)


class EmploymentHistoryCreateView(APIView):
    """Create employment history for the authenticated user."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        company_id = data.get("company")
        title = data.get("title")
        start_date = data.get("start_date")
        end_date = data.get("end_date")
        is_current = data.get("is_current", False)

        from admin_panel.models import Company
        company = Company.objects.get(id=company_id)

        try:
            h = EmploymentHistory(
                user=request.user,
                company=company,
                title=title,
                start_date=start_date,
                end_date=end_date,
                is_current=is_current,
            )
            h.full_clean()
            h.save()
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "id": str(h.id),
                "user": str(h.user_id),
                "company": str(h.company_id),
                "title": h.title,
                "start_date": h.start_date.isoformat(),
                "end_date": h.end_date.isoformat() if h.end_date else None,
                "is_current": h.is_current,
            },
            status=status.HTTP_201_CREATED,
        )
