"""
Django REST Framework views for the job posting app.
"""

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.pagination import PageNumberPagination
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse

from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum
from django.utils import timezone

from .models import JobPost, AppliedJob
from .serializers import JobPostSerializer, AppliedJobSerializer
from userprofile.models import UserProfile


class IsJobOwnerOrReadOnly(permissions.BasePermission):
    """Only the job owner can change or delete; anyone authenticated can read."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner == request.user


def _filter_jobs(request, jobs):
    """Apply optional filters from query params"""
    job_type = request.query_params.get("job_type")
    city = request.query_params.get("city")
    experience = request.query_params.get("experience")
    search = request.query_params.get("search", "").strip()[:100]
    posted = request.query_params.get("posted")

    #every word must be in the title, in any order
    for word in search.split()[:5]:
        if word.lower() == "developer":
            word = "dev"  #matches both "dev" and "developer"
        jobs = jobs.filter(title__icontains=word)

    if posted:
        if posted not in ["24h", "week", "month"]:
            raise ValidationError({"posted": "Use 24h, week or month."})
        jobs = jobs.filter(created_at__gte=timezone.now() - {
            "24h": timezone.timedelta(hours=24),
            "week": timezone.timedelta(days=7),
            "month": timezone.timedelta(days=30),
        }[posted])

    if job_type:
        jobs = jobs.filter(job_type=job_type)

    if city:
        try:
            jobs = jobs.filter(city_id=city)
        except ValueError:
            raise ValidationError({"city": "Invalid city id."})

    if experience:
        try:
            jobs = jobs.filter(experience_years__lte=int(experience))
        except ValueError:
            raise ValidationError({"experience": "Must be a number."})

    return jobs


def _cached_list(view, request, queryset, serializer_class, key_id, tag, shared=False):
    """paginate, serialize and cache a list"""
    from django.core.cache import cache
    from hashlib import md5
    from urllib.parse import urlencode

    version = getattr(view, "_version", "0")
    params = [(k, request.query_params[k]) for k in CACHE_PARAMS if request.query_params.get(k)]
    params_hash = md5(urlencode(params).encode()).hexdigest()

    owner = "all" if shared else request.user.id
    cache_key = f"{tag}:{view.__class__.__name__}:{owner}:{key_id}:v{version}:{params_hash}"

    cached = cache.get(cache_key)
    if cached is not None:
        return Response(cached, status=status.HTTP_200_OK)

    paginator = AddPagination()
    page_items = paginator.paginate_queryset(queryset, request, view=view)
    serializer = serializer_class(page_items, many=True, context={"request": request})
    data = paginator.get_paginated_response(serializer.data).data

    cache.set(cache_key, data, CACHE_TTL)
    return Response(data, status=status.HTTP_200_OK)


class AddPagination(PageNumberPagination):
    """pagination configuration"""
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class JobPostListCreateView(APIView):
    """List of open jobs and creating a job"""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Job"],
        summary="Search and filter open job posts",
        parameters=PAGE_PARAMS + [
            OpenApiParameter("search", OpenApiTypes.STR, description="Job title, e.g. django developer, devops, ai engineer"),
        ],
        responses={
            200: JobPostSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter value"),
        },
    )
    def get(self, request):
        from .cache_set import bump_version, CACHE_TTL
        from django.conf import settings

        CACHE_TTL = settings.CACHE_TTL
        jobs = JobPost.objects.filter(status=True).prefetch_related("skill").order_by("-created_at")
        jobs = _filter_jobs(request, jobs)
        return _cached_list(self, request, jobs, JobPostSerializer, "all", "job_post", shared=True)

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
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MyJobPostListView(APIView):
    """List of my own job posts (open and closed)"""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Job"],
        summary="All job posts created by you",
        parameters=PAGE_PARAMS,
        responses={
            200: JobPostSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter value"),
        },
    )
    def get(self, request):
        jobs = JobPost.objects.filter(owner=request.user).prefetch_related("skill").order_by("-created_at")
        return _cached_list(self, request, jobs, JobPostSerializer, "all", "job_post")


class JobPostDetailView(APIView):
    """Retrieve, update and delete a job post"""

    permission_classes = [permissions.IsAuthenticated, IsJobOwnerOrReadOnly]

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
        job.delete()
        return Response({"message": "job deleted"}, status=status.HTTP_200_OK)


class ApplyJobView(APIView):
    """Apply to a job"""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="Apply to a job with a CV",
        description=(
            "`cv` is required and must be one of your own CVs. "
            "Fails if the job is closed, is your own, was already applied to, "
            "or has reached its application limit."
        ),
        request=None,
        responses={
            201: AppliedJobSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request):
        from .serializers import AppliedJobSerializer

        serializer = AppliedJobSerializer(data=request.data, context={"request": request})

        if serializer.is_valid():
            application = serializer.save(applicant=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MyApplicationListView(APIView):
    """List of jobs I applied to"""

    permission_classes = [permissions.IsAuthenticated]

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

    permission_classes = [permissions.IsAuthenticated]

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


class RankedJobApplicantsView(APIView):
    """List top N ranked job applicants based on CV ATS score, referral score, and endorsement score."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Job Application"],
        summary="Ranked job applicants by fit score",
        description="""
        Returns the top N ranked applicants for a job posting, considering:
        - CV Analysis Score: Skills and experience match with job requirements
        - Referral Score: Frequency and quality of referrals for similar positions
        - Endorsement Score: Peer validations of relevant skills
        """,
        parameters=[
            OpenApiParameter("limit", OpenApiTypes.INT, description="Maximum applicants to return (default: 10)"),
            OpenApiParameter("min_score", OpenApiTypes.FLOAT, description="Minimum composite score threshold (default: 0)"),
        ],
        responses={
            200: OpenApiResponse(description="Ranked applicants with scores"),
            404: OpenApiResponse(description="Job not found"),
        },
    )
    def get(self, request, id):
        job = get_object_or_404(JobPost, id=id, owner=request.user)

        limit = int(request.query_params.get("limit", 10))
        min_score = float(request.query_params.get("min_score", 0))

        # Get all applicants for this job
        applications = job.applications.select_related("cv", "cv__user").order_by("-applied_at")

        # Collect job skill IDs once
        job_skill_ids = set(job.skill.values_list("id", flat=True))

        # Build ranked list with scores
        ranked = []
        for app in applications:
            cv = app.cv
            if not cv:
                continue

            user = cv.user

            # 1. CV ATS Score: Match candidate skills against job skills
            cv_ats_score = 0.0
            if hasattr(user, "profiles") and user.profiles and user.profiles.Skills.exists():
                candidate_skill_ids = set(user.profiles.Skills.values_list("id", flat=True))
                if job_skill_ids and candidate_skill_ids:
                    match_count = len(job_skill_ids.intersection(candidate_skill_ids))
                    cv_ats_score = round((match_count / max(len(job_skill_ids), 1)) * 100, 2)

            # 2. Referral Score: How many referrals this candidate has received for similar jobs
            referral_score = 0.0
            from referral.models import JobReferral

            referrals = JobReferral.objects.filter(
                requester=user,
                job__company=job.company,
                status=JobReferral.Status.SUBMITTED,
            ).count()
            if referrals > 0:
                referral_score = round(min(referrals * 10, 100), 2)

            # 3. Endorsement Score: Number of peer endorsements for relevant skills
            endorsement_score = 0.0
            if hasattr(user, "profiles") and user.profiles and user.profiles.Skills.exists():
                endorsed_count = SkillEndorsement.objects.filter(
                    recipient=user,
                    skill__in=user.profiles.Skills.all(),
                ).count()
                endorsement_score = round(min((endorsed_count / 10) * 100, 100), 2)

            # Composite score (weights: 50% CV, 30% Referral, 20% Endorsement)
            composite_score = round(
                (cv_ats_score * 0.5) + (referral_score * 0.3) + (endorsement_score * 0.2),
                2,
            )

            if composite_score >= min_score:
                ranked.append({
                    "application": AppliedJobSerializer(app).data,
                    "ats_score": cv_ats_score,
                    "referral_score": referral_score,
                    "endorsement_score": endorsement_score,
                    "composite_score": composite_score,
                })

        # Sort by composite score descending
        ranked.sort(key=lambda x: x["composite_score"], reverse=True)

        # Apply limit
        ranked = ranked[:limit]

        return Response({
            "job": JobPostSerializer(job).data,
            "applicants": ranked,
            "total_considered": len(ranked),
            "filters_applied": {
                "limit": limit,
                "min_score": min_score,
            },
        })


class WithdrawApplicationView(APIView):
    """Withdraw my application"""

    permission_classes = [permissions.IsAuthenticated]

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

        return Response({"message": "application withdrawn"}, status=status.HTTP_200_OK)


class RecommendedJobView(APIView):
    """Jobs recommended from the user's career profile"""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Job"],
        summary="Jobs recommended from your CVs",
        parameters=PAGE_PARAMS,
        responses={
            200: JobPostSerializer(many=True),
            202: OpenApiResponse(description="No career profile yet"),
        },
    )
    def get(self, request):
        from userprofile.models import CareerProfile

        profile = CareerProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response(
                {"message": "No job data yet. Upload a PDF CV or wait for processing."},
                status=status.HTTP_202_ACCEPTED,
            )

        params = hashlib.md5(request.query_params.urlencode().encode()).hexdigest()
        cache_key = (
            f"recommend:{request.user.id}:{profile.updated_at.timestamp()}:{params}:"
        )
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached, status=status.HTTP_200_OK)

        from django.conf import settings

        POSTED_WITHIN = {
            "24h": timezone.timedelta(hours=24),
            "week": timezone.timedelta(days=7),
            "month": timezone.timedelta(days=30),
        }

        skill_q = Q(pk__in=[])  # matches nothing
        for name in profile.skills:
            skill_q |= Q(skill__name__iexact=name)

        title_q = Q(pk__in=[])
        for title in profile.job_titles:
            title_q |= Q(title__icontains=title.lower().replace("developer", "dev"))

        jobs = (
            JobPost.objects.filter(status=True, experience_years__lte=profile.experience_years + 1)
            .exclude(owner=request.user)
            .exclude(applications__applicant=request.user)
            .annotate(
                skill_score=Count("skill", filter=skill_q, distinct=True),
                title_score=Case(
                    When(title_q, then=Value(3)),
                    default=Value(0),
                    output_field=IntegerField(),
                ),
            )
            .filter(Q(skill_score__gt=0) | Q(title_score__gt=0))
            .order_by((F("skill_score") * 2 + F("title_score")).desc(), "-created_at")
            .prefetch_related("skill")
        )

        paginator = AddPagination()
        page = paginator.paginate_queryset(jobs, request, view=self)
        data = paginator.get_paginated_response(JobPostSerializer(page, many=True).data).data

        cache.set(cache_key, data, CACHE_TTL)
        return Response(data, status=status.HTTP_200_OK)