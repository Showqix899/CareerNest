# CareerNest Job Portal - Documentation

## Table of Contents

1. [Overview](#overview)
2. [System Architecture](#system-architecture)
3. [API Documentation](#api-documentation)
4. [Database Models](#database-models)
5. [Authentication & Authorization](#authentication--authorization)
6. [Real-time Features](#real-time-features)
7. [Setup & Deployment](#setup--deployment)
8. [Development Guidelines](#development-guidelines)

---

## 1. Overview

**CareerNest** is a professional job portal platform built with Django REST Framework that enables users to connect, apply for jobs, and refer candidates for job opportunities. The platform features peer networking, job applications, CV management, and a comprehensive Job Referral System.

### Core Features
- User authentication and profile management
- Job posting, search, and application system
- Peer networking with status tracking
- CV upload and management
- AI-powered job recommendations
- Job Referral System for peer-to-peer candidate referrals
- Real-time notifications via Django Channels
- Real-time messaging between connected peers

---

## 2. System Architecture

### 2.1 High-Level Architecture

The system follows a clean Django MVC (Model-View-Controller) architecture with REST API exposure:

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT APPLICATIONS                          │
│  (Web Browser, Mobile Apps, Third-Party Integrations)           │
└─────────────────────────────────────────────────────────────────┘
                              │ HTTPS/API
┌─────────────────────────────────────────────────────────────────┐
│                    DANGO REST FRAMEWORK                          │
│  ├─ API Views (DRF ViewSets/APIViews)                           │
│  ├─ Serializers (Data Validation/Conversion)                    │
│  ├─ Authentication (JWT + Session)                              │
│  └─ Permissions (Role-Based Access Control)                     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ ORM
┌─────────────────────────────────────────────────────────────────┐
│                    DATABASE (PostgreSQL)                         │
│  ├─ User Model (Custom AbstractUser)                            │
│  ├─ JobPost, AppliedJob Models                                  │
│  ├─ JobReferral, ReferralStatusHistory                            │
│  ├─ UserProfile, CV, EmploymentHistory                           │
│  └─ Skill, City, Company Reference Tables                        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ WebSocket
┌─────────────────────────────────────────────────────────────────┐
│                    DJANGO CHANNELS                               │
│  └─ Real-time Notifications                                     │
│  └─ Real-time Messaging                                         │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Breakdown

| Component | App | URLs Prefix | Responsibility |
|-----------|-----|-------------|----------------|
| **Accounts** | `accounts` | `/api/user/` | Custom user model, authentication, registration, activation |
| **User Profiles** | `userprofile` | `/api/user-profile/` | Detailed user profiles, skills, CV management, employment history |
| **Job Posting** | `job_posting` | `/api/jobs/` | Job creation, search/filtering, applications, recommendations |
| **Peer Networking** | `peer` | `/api/peer/` | Peer connections, requests, status tracking |
| **Referrals** | `referral` | `/api/referrals/` | Job referral requests, status tracking, CV sharing |
| **Admin Panel** | `admin_panel` | `/api/admin/` | Skills, cities, companies management |
| **Notifications** | `notifications` | `/api/notification/` | Real-time notifications via WebSockets |
| **Messaging** | `messaging` | `/api/messages/` | Real-time peer-to-peer messaging |

### 2.3 Data Flow Diagrams

#### Job Referral Flow

```
1. Requester finds job → Clicks "Refer"
2. System verifies accepted peer relationship
3. Referral request created (status: PENDING)
4. Notifier → Referrer receives real-time notification
5. Referrer accepts → Status → ACCEPTED
6. Notifier → Requester receives acceptance notification
7. Referrer submits referral with recommendation → Status → SUBMITTED
8. Notifier → Requester receives submission notification
9. CV can be shared → cv_shared flag set
10. Referrer views CV → Hiring decision
```

#### Peer Connection Flow

```
1. User A sends peer request to User B
2. User B accepts/rejects
3. If accepted → Peer relationship established
4. Both users can now request referrals
5. Real-time notification on acceptance
```

---

## 3. API Documentation

### 3.1 Base URL
```
http://localhost:8000/api/
```

### 3.2 API Versioning
The API currently operates at version 1.0.0.

### 3.3 Authentication

All authenticated endpoints require JWT Bearer token authentication:

```
Authorization: Bearer <access_token>
```

- **Public endpoints**: Registration, login, account activation
- **Authenticated endpoints**: All other API routes
- **Token lifecycle**: Access token (7 days), Refresh token (30 days)

### 3.4 API Endpoints Classification

#### Authentication Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `POST` | `/api/user/register/` | Register new user | None |
| `GET` | `/api/user/activate/<uidb64>/<token>/` | Activate account | None |
| `POST` | `/api/user/login/` | User login | None |
| `POST` | `/api/user/logout/` | User logout | Required |
| `POST` | `/api/token/refresh/` | Refresh access token | Required |

#### Job Posting Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `GET/POST` | `/api/jobs/` | List/create job posts | Required |
| `GET` | `/api/jobs/mine/` | List user's job posts | Required |
| `GET` | `/api/jobs/<id>/` | Retrieve job post | Required |
| `GET` | `/api/jobs/<id>/applicants/` | List applicants | Required |
| `POST` | `/api/jobs/applications/` | Apply for job | Required |
| `GET` | `/api/jobs/applications/mine/` | List user's applications | Required |
| `GET` | `/api/jobs/applications/<id>/` | Retrieve application | Required |
| `POST` | `/api/jobs/applications/<id>/withdraw/` | Withdraw application | Required |
| `GET` | `/api/jobs/recommended/` | Get recommended jobs | Required |

#### Referral Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `POST` | `/api/referrals/` | Create referral request | Required |
| `GET` | `/api/referrals/incoming/` | List incoming requests | Required |
| `GET` | `/api/referrals/outgoing/` | List outgoing requests | Required |
| `GET` | `/api/referrals/<id>/` | Retrieve referral details | Required |
| `POST` | `/api/referrals/<id>/withdraw/` | Withdraw referral | Required |
| `POST` | `/api/referrals/<id>/accept/` | Accept referral | Required |
| `POST` | `/api/referrals/<id>/decline/` | Decline referral | Required |
| `POST` | `/api/referrals/<id>/submit/` | Submit referral | Required |
| `POST` | `/api/referrals/<id>/cv-share/` | Share CV with referrer | Required |
| `GET` | `/api/referrals/<id>/cvs/` | View candidate CVs | Required |
| `GET` | `/api/referrals/job/<job_id>/referrers/` | Find referrers for job | Required |
| `GET` | `/api/referrals/<id>/history/` | View status history | Required |

#### Peer Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `POST` | `/api/peer/send-request/` | Send peer request | Required |
| `GET` | `/api/peer/peer-request-list` | List peer requests | Required |
| `POST` | `/api/peer/accepte/<id>/` | Accept peer request | Required |
| `POST` | `/api/peer/reject/<id>/` | Reject peer request | Required |
| `GET` | `/api/peer/peer-list/` | List peers | Required |

#### User Profile Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `GET/POST` | `/api/user-profile/create/` | Create user profile | Required |
| `GET` | `/api/user-profile/list/` | List user profiles | Required |
| `GET` | `/api/user-profile/<pk>/` | Retrieve profile detail | Required |
| `POST` | `/api/user-profile/<pk>/update/` | Update profile | Required |
| `POST` | `/api/user-profile/<pk>/delete/` | Delete profile | Required |
| `GET` | `/api/user-profile/projects/` | List user projects | Required |
| `POST` | `/api/user-profile/projects/create/` | Create project | Required |
| `GET` | `/api/user-profile/cvs/` | List user CVs | Required |
| `POST` | `/api/user-profile/cvs/add/` | Add CV | Required |

#### Admin Panel Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `GET/POST` | `/api/admin/cities/` | Manage cities | Required |
| `GET/POST` | `/api/admin/skills/` | Manage skills | Required |
| `GET/POST` | `/api/admin/companies/` | Manage companies | Required |

#### Schema & Documentation

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/schema/` | OpenAPI schema (JSON/YAML) |
| `GET` | `/api/docs/` | Swagger UI |
| `GET` | `/api/redoc/` | Redoc documentation |

### 3.5 OpenAPI/Swagger Documentation

The API is fully documented using **drf-spectacular**. All endpoints include:

- Summary and description
- Request/response schemas
- Example values
- Parameter definitions
- Status code documentation

Access documentation at:
- **Swagger UI**: http://localhost:8000/api/docs/
- **Redoc**: http://localhost:8000/api/redoc/

---

## 4. Database Models

### 4.1 Core Models Overview

The database uses PostgreSQL with the following core models:

#### 4.1.1 Custom User Model (`accounts.User`)

```python
class User(AbstractBaseUser, PermissionsMixin):
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    email = EmailField(unique=True)  # USERNAME_FIELD
    full_name = CharField(max_length=150)
    phone = CharField(max_length=11, null=True, blank=True)
    is_active = BooleanField(default=False)
    is_staff = BooleanField(default=False)
    date_joined = DateTimeField(default=timezone.now)
```

**Purpose**: Custom user model extending AbstractBaseUser for authentication.

#### 4.1.2 Job Post Model (`job_posting.JobPost`)

```python
class JobPost(models.Model):
    class JobType(models.TextChoices):
        INTERN = "intern", "Intern"
        FRESHER = "fresher", "Fresher"
        JUNIOR = "junior", "Junior"
        MID = "mid", "Mid"
        SENIOR = "senior", "Senior"
    
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    owner = ForeignKey(User, related_name="job_posts")
    title = CharField(max_length=220)
    description = TextField()
    job_type = CharField(max_length=20, choices=JobType.choices)
    experience_years = PositiveSmallIntegerField(default=0)
    skill = ManyToManyField(Skill)
    city = ForeignKey(City, on_delete=PROTECT)
    address = CharField(max_length=200, null=True, blank=True)
    status = BooleanField(default=True)  # Active/inactive
    salary = DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_min = DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_max = DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    vacancy = PositiveIntegerField(null=True, blank=True)
    mail = EmailField(null=True, blank=True)
    contact_number = CharField(max_length=20, null=True, blank=True)
    apply_link = URLField(null=True, blank=True)
    company = ForeignKey(Company, null=True, blank=True, on_delete=CASCADE)
    max_applicant = PositiveBigIntegerField(null=True, blank=True)
    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)
```

#### 4.1.3 Job Referral Model (`referral.JobReferral`)

```python
class JobReferral(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        SUBMITTED = "submitted", "Submitted"
        WITHDRAWN = "withdrawn", "Withdrawn"
        HIRED = "hired", "Hired"
        NOT_SELECTED = "not_selected", "Not Selected"
    
    TRANSITIONS = {
        PENDING: {ACCEPTED, DECLINED, WITHDRAWN},
        ACCEPTED: {SUBMITTED, WITHDRAWN},
        SUBMITTED: {HIRED, NOT_SELECTED},
        DECLINED: set(),
        WITHDRAWN: set(),
        HIRED: set(),
        NOT_SELECTED: set(),
    }
    
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    requester = ForeignKey(User, related_name="referral_requests_sent")
    referrer = ForeignKey(User, related_name="referral_requests_received")
    job = ForeignKey(JobPost, related_name="referrals")
    request_message = TextField(blank=True)
    recommendation_message = TextField(blank=True, null=True)
    cv_shared = BooleanField(default=False)
    status = CharField(max_length=20, choices=Status.choices, default=PENDING)
    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)
    responded_at = DateTimeField(null=True, blank=True)
    submitted_at = DateTimeField(null=True, blank=True)
```

**Status Transition Graph**:
```
PENDING → {ACCEPTED, DECLINED, WITHDRAWN}
ACCEPTED → {SUBMITTED, WITHDRAWN}
SUBMITTED → {HIRED, NOT_SELECTED}
DECLINED → (terminal)
WITHDRAWN → (terminal)
HIRED → (terminal)
NOT_SELECTED → (terminal)
```

#### 4.1.4 Referral Status History (`referral.ReferralStatusHistory`)

Tracks all status changes with timestamps and change agents.

#### 4.1.5 User Profile (`userprofile.UserProfile`)

```python
class UserProfile(models.Model):
    user = OneToOneField(User, related_name="profiles")
    profile_pic = FileField(upload_to='static/profile_pic', null=True, blank=True)
    address = TextField(null=True, blank=True)
    city = ForeignKey(City, related_name='cities')
    skills = ManyToManyField(Skill)
    experience = TextField(null=True, blank=True)
    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)
```

#### 4.1.6 CV Model (`userprofile.CV`)

```python
class CV(models.Model):
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    user = ForeignKey(User, related_name='cvs')
    file = FileField(upload_to='static/cvs')
    title = CharField(max_length=150)
    created_at = DateTimeField(auto_now_add=True)
```

#### 4.1.7 Employment History (`userprofile.EmploymentHistory`)

```python
class EmploymentHistory(models.Model):
    class Status(models.TextChoices):
        CURRENT = "current", "Currently working here"
        PAST = "past", "Past employment"
    
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    user = ForeignKey(User, related_name="employment_history")
    company = ForeignKey(Company, related_name="employees")
    title = CharField(max_length=200)
    start_date = DateField()
    end_date = DateField(null=True, blank=True)
    is_current = BooleanField(default=False)
    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)
```

#### 4.1.8 Peer Model (`peer.Peer`)

```python
class Peer(models.Model):
    sender = ForeignKey(User, on_delete=models.CASCADE, related_name="peers_as_sender")
    receiver = ForeignKey(User, on_delete=models.CASCADE, related_name="peers_as_receiver")
    responded_at = DateTimeField(auto_now_add=True)
```

#### 4.1.8 Skill, City, Company (`admin_panel`)

```python
class Skill(models.Model):
    name = CharField(max_length=100, unique=True)

class City(models.Model):
    name = CharField(max_length=100)

class Company(models.Model):
    name = CharField(max_length=200)
    slug = SlugField(max_length=255, blank=True, unique=True)
    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)
```

### 4.2 Indexes & Performance

Key database indexes for performance:

| Model | Index | Purpose |
|-------|-------|---------|
| `JobPost` | `(status, -created_at)` | Job status + recency sorting |
| `JobPost` | `(city, status, -created_at)` | City filtering + status |
| `JobReferral` | `requester` | Requester lookups |
| `JobReferral` | `referrer` | Referrer lookups |
| `JobReferral` | `job` | Job referrals |
| `JobReferral` | `(requester, status)` | Requester + status |
| `JobReferral` | `(referrer, status)` | Referrer + status |
| `EmploymentHistory` | `(user, company)` | User-company lookups |
| `EmploymentHistory` | `(company, is_current)` | Current employment |
| `EmploymentHistory` | `(user, company)` | User-company composite |
| `Peer` | `(receiver, status)` | Peer requests by status |
| `Peer` | `(sender, status)` | Peer requests by status |

### 4.3 Constraints

| Model | Constraint | Purpose |
|-------|-----------|---------|
| `AppliedJob` | `UniqueConstraint(applicant, job)` | One application per user per job |
| `JobReferral` | `CheckConstraint(cannot_self_referral)` | Cannot refer yourself |
| `JobReferral` | `UniqueConstraint(unique_active_referral)` | No duplicate active referrals |
| `SkillEndorsement` | `UniqueConstraint(unique_skill_endorsement)` | One endorsement per skill pair |
| `SkillEndorsement` | `CheckConstraint(cannot_endorse_self)` | Cannot endorse yourself |
| `PeerRequest` | `UniqueConstraint(unique_sender_receiver)` | One request per pair |

---

## 5. Authentication & Authorization

### 5.1 Authentication Scheme

The API uses **JWT (JSON Web Tokens)** via `drf-simplejwt`:

- **Access Token**: 7 days validity, sent in `Authorization: Bearer <token>` header
- **Refresh Token**: 30 days validity, used to obtain new access tokens
- **Token Blacklisting**: Refresh tokens are blacklisted on logout

### 5.2 Permission Classes

| Permission | Description |
|------------|-------------|
| `AllowAny` | No authentication required (register, login, activate) |
| `IsAuthenticated` | JWT token required (most endpoints) |

### 5.3 Role-Based Access Control

Referral system permissions:

| Feature | Who Can |
|---------|---------|
| Create referral request | Authenticated user with accepted peer relationship |
| View incoming referrals | Referrer (user being asked) |
| View outgoing referrals | Requester (user who requested) |
| Accept referral | Only the referrer |
| Decline referral | Only the referrer |
| Withdraw referral | Only the requester |
| Submit referral | Only the referrer (after acceptance) |
| Share CV | Only the requester |
| View CVs | Only the referrer (when cv_shared=True) |
| Find referrers for job | Any authenticated user |

### 5.4 JWT Token Flow

```
1. POST /api/user/login/ (email + password)
2. Response: { access, refresh }
3. Client stores tokens
4. API calls: Authorization: Bearer <access_token>
5. When access token expires:
   6. POST /api/token/refresh/ (with refresh token)
   7. Response: new { access }
8. POST /api/user/logout/ (blacklists refresh token)
```

---

## 6. Real-time Features

### 6.1 Django Channels Setup

- **Channel Layer**: Redis-backed (`channels_redis.core.RedisChannelLayer`)
- **Redis URL**: Configured via `REDIS_URL` environment variable

### 6.2 Notification System

Events published via Channels:

| Event Type | Trigger | Recipient |
|------------|---------|-----------|
| `job_referral_sent` | New referral request sent | Referrer |
| `job_referral_accepted` | Referral accepted | Requester |
| `job_referral_declined` | Referral declined | Requester |
| `job_referral_submitted` | Referral submitted | Requester |
| `job_referral_withdrawn` | Referral withdrawn | Referrer |
| `peer_request_sent` | New peer request | Receiver |
| `peer_request_accepted` | Peer request accepted | Sender |

### 6.3 Messaging System

- WebSocket-based real-time messaging between peers
- Managed by `messaging` app
- Endpoints: `/api/messages/`

### 6.4 WebSocket Connection

```
ws://localhost:8000/ws/  (configured in routing)
```

---

## 7. Setup & Deployment

### 7.1 Prerequisites

- Python 3.12+
- PostgreSQL 13+
- Redis 6+
- Node.js (optional, for frontend)

### 7.2 Environment Configuration

Create `.env` file in project root:

```env
# Django Settings
DEBUG=True
SECRET_KEY=your-secret-key-here

# Database
DB_NAME=careernest
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/1
REDIS_URL_CACHING=redis://localhost:6379/2

# Security
ALLOWED_HOSTS=localhost,127.0.0.1

# Email (optional)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# Site Configuration
SITE_URL=http://localhost:8000
SITE_NAME=CareerNest Job Portal

# AI/Optional
GEMINI_MODEL=gemini-pro
GEMINI_API_KEY=your-api-key
```

### 7.3 Installation Steps

```bash
# 1. Clone repository
git clone https://github.com/your-username/careernest-job-portal.git
cd careernest-job-portal

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run migrations
python manage.py migrate

# 5. Create superuser
python manage.py createsuperuser

# 6. Start development server
python manage.py runserver

# 7. Access application
# - API: http://localhost:8000/api/
# - Swagger Docs: http://localhost:8000/api/docs/
# - Admin: http://localhost:8000/admin/
```

### 7.4 Docker Deployment

```bash
# Build
docker build -t careernest-job-portal .

# Run
docker run -p 8000:8000 \
  -e DEBUG=True \
  -e SECRET_KEY=your-key \
  -e DB_NAME=careernest \
  -e DB_USER=postgres \
  -e DB_PASSWORD=your-password \
  -e DB_HOST=localhost \
  -e DB_PORT=5432 \
  -e REDIS_URL=redis://host.docker.internal:6379/1 \
  -e REDIS_URL_CACHING=redis://host.docker.internal:6379/2 \
  careernest-job-portal
```

### 7.5 Production Checklist

- [ ] Set `DEBUG=False`
- [ ] Configure secure `SECRET_KEY`
- [ ] Set up production database (PostgreSQL)
- [ ] Configure Redis for caching and channels
- [ ] Set up HTTPS/TLS
- [ ] Configure allowed hosts
- [ ] Set up email backend (SMTP service)
- [ ] Enable database backups
- [ ] Monitor Redis and PostgreSQL performance

---

## 8. Development Guidelines

### 8.1 Code Style

- Follow PEP 8 Python style guidelines
- Use type hints where appropriate
- Docstrings for all public functions/classes
- Consistent naming conventions (snake_case for functions/variables, PascalCase for classes)

### 8.2 API Design

- Use DRF's `@extend_schema` for OpenAPI documentation
- Return consistent response formats
- Use appropriate HTTP status codes
- Version API endpoints if needed in future
- Keep serializers focused on single responsibilities

### 8.3 Model Best Practices

- Use `TextChoices` for status/enum fields
- Add appropriate indexes on frequently queried fields
- Implement `clean()` methods for validation
- Use `UniqueConstraint` where business logic requires
- Add `related_name` for reverse relations

### 8.4 Security Considerations

- Validate all user inputs
- Use parameterized queries (Django ORM handles this)
- Implement proper authentication checks
- Use `transaction.atomic()` for write operations
- Blacklist tokens on logout
- Validate file uploads (size, type)
- Use `get_object_or_404` for safe object retrieval

### 8.5 Testing

- Write tests for all new features
- Test status code transitions
- Test permission boundaries
- Test referral status transitions
- Test peer relationship validation

Run tests:
```bash
python manage.py test referral --settings=config.test_settings
python manage.py test job_posting --settings=config.test_settings
```

### 8.6 Migration Workflow

```bash
# Create new migration
python manage.py makemigrations app_name

# Apply migrations
python manage.py migrate

# Check migration status
python manage.py showmigrations
```

### 8.7 Common Patterns

#### Creating a Referral Request

```python
# View pattern
@extend_schema(...)
class CreateReferralRequestView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = JobReferralCreateSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            with transaction.atomic():
                referral = serializer.save()
                notify(...)
            return Response(...)
        return Response(serializer.errors, status=400)
```

#### Status Transition Validation

```python
# Model pattern
def clean(self):
    if self.pk:
        old = JobReferral.objects.get(pk=self.pk)
        self._validate_transition(old.status, self.status)
    else:
        if self.status != Status.PENDING:
            raise ValidationError("New referrals must start as PENDING.")

def _validate_transition(self, from_status, to_status):
    if from_status == to_status:
        return
    if to_status not in self.TRANSITIONS.get(from_status, set()):
        raise ValidationError(
            f"Invalid status transition from {from_status} to {to_status}."
        )
```

---

## Appendix A: API Response Formats

### 8.1 Success Response

```json
{
    "message": "Operation successful",
    "data": { ... }
}
```

### 8.2 Error Response

```json
{
    "error": "Error description",
    "details": { ... }
}
```

### 8.3 Pagination (if applicable)

```json
{
    "count": 100,
    "next": "http://...?page=2",
    "previous": "http://...?page=1",
    "results": [ ... ]
}
```

---

## Appendix B: Status Transition Reference

### Referral States

```
PENDING → ACCEPTED → SUBMITTED → {HIRED, NOT_SELECTED}
PENDING → DECLINED (terminal)
PENDING → WITHDRAWN (terminal)
```

### Application States

```
applied → (terminal, can withdraw)
```

### Peer States

```
pending → accepted (or reject)
```

---

## Appendix C: Glossary

| Term | Definition |
|------|------------|
| **Requester** | User who initiates a job referral request |
| **Referrer** | User who is asked to provide a referral |
| **Peer** | Two users who have accepted each other's peer requests |
| **cv_shared** | Boolean flag indicating if requester shared CV with referrer |
| **status_history** | Audit trail of all referral status changes |
| **TextChoices** | Django pattern for typed choice fields |
| **JWT** | JSON Web Token - stateless authentication mechanism |
| **Channels** | Django system for real-time WebSocket handling |
| **Referral Transition** | Allowed state change from one status to another |

---

*Documentation generated on 2026-12-29*
*CareerNest Job Portal - Django REST Framework API*