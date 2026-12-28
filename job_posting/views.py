import uuid

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, BasePermission, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema

from .models import JobPost, AppliedJob
from .serializers import JobPostSerializer, AppliedJobSerializer
from config.cache_set import bump_version, _get_version
from config.pagination import AddPagination


CACHE_TTL = settings.CACHE_TTL

PAGE_PARAMS = [
    OpenApiParameter("page", OpenApiTypes.INT, description="Page number"),
    OpenApiParameter("page_size", OpenApiTypes.INT, description="Items per page (max 50)"),
]

FILTER_PARAMS = [
    OpenApiParameter("job_type", OpenApiTypes.STR, enum=JobPost.JobType.values),
    OpenApiParameter("city", OpenApiTypes.UUID, description="City ID"),
    OpenApiParameter("experience", OpenApiTypes.INT, description="Your years of experience"),
]


class IsJobOwnerOrReadOnly(BasePermission):
    """anyone authenticated can read, only the job owner can change or delete"""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.owner == request.user


def _cached_list(view, request, queryset, serializer_class, key_id, tag):
    """paginate, serialize and cache a list"""
    version = _get_version(key_id, tag)  #current version
    params = request.query_params.urlencode()  #page, page_size and filters

    #unique per view + user + id + version + query params
    cache_key = f"{tag}:{view.__class__.__name__}:{request.user.id}:{key_id}:v{version}:{params}"

    cached = cache.get(cache_key)
    if cached is not None:
        return Response(cached, status=status.HTTP_200_OK)

    #cache miss
    paginator = AddPagination()
    page_items = paginator.paginate_queryset(queryset, request, view=view)
    serializer = serializer_class(page_items, many=True, context={"request": request})
    data = paginator.get_paginated_response(serializer.data).data

    cache.set(cache_key, data, CACHE_TTL)
    return Response(data, status=status.HTTP_200_OK)


def _filter_jobs(request, jobs):
    """apply optional filters from query params"""
    job_type = request.query_params.get("job_type")
    city = request.query_params.get("city")
    experience = request.query_params.get("experience")

    if job_type:
        jobs = jobs.filter(job_type=job_type)

    if city:
        try:
            jobs = jobs.filter(city_id=uuid.UUID(city))
        except ValueError:
            raise ValidationError({"city": "Invalid city id."})

    if experience:
        try:
            jobs = jobs.filter(experience_years__lte=int(experience))
        except ValueError:
            raise ValidationError({"experience": "Must be a number."})

    return jobs


class JobPostListCreateView(APIView):
    """List of open jobs and creating a job"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job"],
        summary="All open job posts",
        parameters=PAGE_PARAMS + FILTER_PARAMS,
        responses={
            200: JobPostSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter value"),
        },
    )
    def get(self, request):
        jobs = JobPost.objects.filter(status=True).prefetch_related("skill").order_by("-created_at")
        jobs = _filter_jobs(request, jobs)
        return _cached_list(self, request, jobs, JobPostSerializer, "all", "job_post")

    @extend_schema(
        tags=["Job"],
        summary="Create a job post",
        description=(
            "`max_applicants` limits how many people can apply (minimum 1). "
            "Leave it empty or null for no limit. "
            "Give either `salary` or both `salary_min` and `salary_max`."
        ),
        request=JobPostSerializer,
        responses={
            201: JobPostSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request):
        serializer = JobPostSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(owner=request.user)
            bump_version("all", "job_post")  #invalidate cache
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MyJobPostListView(APIView):
    """List of my own job posts (open and closed)"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job"],
        summary="All job posts created by you",
        parameters=PAGE_PARAMS + FILTER_PARAMS,
        responses={
            200: JobPostSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter value"),
        },
    )
    def get(self, request):
        jobs = JobPost.objects.filter(owner=request.user).prefetch_related("skill").order_by("-created_at")
        jobs = _filter_jobs(request, jobs)
        return _cached_list(self, request, jobs, JobPostSerializer, "all", "job_post")


class JobPostDetailView(APIView):
    """Retrieve, update and delete a job post"""

    permission_classes = [IsAuthenticated, IsJobOwnerOrReadOnly]

    def get_object(self, request, id):
        job = get_object_or_404(JobPost, id=id)
        self.check_object_permissions(request, job)
        return job

    @extend_schema(
        tags=["Job"],
        summary="Single job post",
        responses={200: JobPostSerializer, 404: OpenApiResponse(description="Job not found")},
    )
    def get(self, request, id):
        job = self.get_object(request, id)

        if not job.status and job.owner != request.user:
            return Response({"message": "job not found"}, status=status.HTTP_404_NOT_FOUND)

        return Response(JobPostSerializer(job).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Job"],
        summary="Update your job post",
        description="Send only the fields to change. Set `max_applicants` to null to remove the limit.",
        request=JobPostSerializer,
        responses={
            200: JobPostSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Not the job owner"),
            404: OpenApiResponse(description="Job not found"),
        },
    )
    def patch(self, request, id):
        job = self.get_object(request, id)
        serializer = JobPostSerializer(job, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            bump_version("all", "job_post")
            return Response(serializer.data, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Job"],
        summary="Delete your job post",
        responses={
            200: OpenApiResponse(description="Job deleted"),
            403: OpenApiResponse(description="Not the job owner"),
            404: OpenApiResponse(description="Job not found"),
        },
    )
    def delete(self, request, id):
        job = self.get_object(request, id)
        applicant_ids = list(job.applications.values_list("applicant_id", flat=True))
        job_id = job.id
        job.delete()

        bump_version("all", "job_post")
        bump_version(job_id, "job_applicants")
        for applicant_id in applicant_ids:
            bump_version(applicant_id, "applied_job")

        return Response({"message": "job deleted"}, status=status.HTTP_200_OK)


class ApplyJobView(APIView):
    """Apply to a job"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="Apply to a job with a CV",
        description=(
            "`cv` is required and must be one of your own CVs. "
            "Fails if the job is closed, is your own, was already applied to, "
            "or has reached its application limit."
        ),
        request=AppliedJobSerializer,
        responses={
            201: AppliedJobSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Apply",
                value={
                    "job": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "cv": "9b2d1c3e-8a4f-4e6b-9f10-2d7c5a1b4e88",
                },
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = AppliedJobSerializer(data=request.data, context={"request": request})

        if serializer.is_valid():
            application = serializer.save(applicant=request.user)
            bump_version(request.user.id, "applied_job")
            bump_version(application.job_id, "job_applicants")
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MyApplicationListView(APIView):
    """List of jobs I applied to"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="All of your applications",
        description="`cv_file` is the URL of the CV used. It is empty if that CV was deleted.",
        parameters=PAGE_PARAMS,
        responses={200: AppliedJobSerializer(many=True)},
    )
    def get(self, request):
        applications = (
            AppliedJob.objects.filter(applicant=request.user)
            .select_related("cv")
            .order_by("-applied_at")
        )
        return _cached_list(self, request, applications, AppliedJobSerializer, request.user.id, "applied_job")


class JobApplicantListView(APIView):
    """List of applicants of my job"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="All applicants of your job",
        description="Only the job owner can see this. `cv_file` is the applicant's CV URL.",
        parameters=PAGE_PARAMS,
        responses={200: AppliedJobSerializer(many=True), 404: OpenApiResponse(description="Job not found")},
    )
    def get(self, request, id):
        job = get_object_or_404(JobPost, id=id, owner=request.user)  #only the owner
        applications = job.applications.select_related("cv").order_by("-applied_at")
        return _cached_list(self, request, applications, AppliedJobSerializer, job.id, "job_applicants")


class WithdrawApplicationView(APIView):
    """Withdraw my application"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="Withdraw your application",
        description="Withdrawing frees a slot if the job has an application limit.",
        responses={
            200: OpenApiResponse(description="Application withdrawn"),
            404: OpenApiResponse(description="Application not found"),
        },
    )
    def delete(self, request, id):
        application = get_object_or_404(AppliedJob, id=id, applicant=request.user)
        job_id = application.job_id
        application.delete()

        bump_version(request.user.id, "applied_job")
        bump_version(job_id, "job_applicants")
        return Response({"message": "application withdrawn"}, status=status.HTTP_200_OK)