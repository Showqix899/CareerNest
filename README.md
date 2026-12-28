# CareerNest Job Portal

A professional job portal platform built with Django REST Framework that enables users to connect, apply for jobs, and refer candidates for job opportunities. Features include peer networking, job applications, CV management, and a new Job Referral System that allows users to refer qualified candidates to job openings.

## 🚀 Key Features

- **User Authentication & Profiles**: Secure login with custom user model and detailed user profiles
- **Peer Networking**: Send, accept, and manage peer connections with status tracking
- **Job Posting**: Create, search, filter, and apply for job opportunities
- **CV Management**: Upload, manage, and analyze CVs for job applications
- **Peer Endorsements**: Endorse skills and validate peer expertise
- **Real-time Notifications**: Instant notifications for peer requests, job applications, and referrals
- **Real-time Messaging**: Instant messaging between connected peers
- **AI Job Recommendations**: AI-powered job suggestions based on CV data
- **Job Referral System**: Allow users to refer candidates to job openings (new feature)

## 🏗️ System Architecture

The system follows a clean Django architecture with the following components:

### 📦 Core Components

1. **Accounts App**: Custom user model with email/username authentication
2. **User Profile App**: Detailed user profiles with skills, experience, and CV management
3. **Job Posting App**: Job creation, search, filtering, and application system
4. **Peer App**: Peer connection management with status tracking (pending, accepted, rejected)
5. **Notifications App**: Real-time notifications using Django Channels
6. **Referral App**: New module for job referral requests with status tracking

### 🔄 Data Flow

1. **Job Referral**: User A (requester) finds a job posting and requests a referral from User B (referrer)
2. **Peer Verification**: System verifies User A and User B are accepted peers
3. **Notification**: User B receives real-time notification of the referral request
4. **Acceptance**: User B can accept or decline the request
5. **Submission**: If accepted, User B can submit the referral with a recommendation message
6. **Status Tracking**: All referral states are tracked (PENDING, ACCEPTED, DECLINED, SUBMITTED, etc.)
7. **Notification**: Both parties receive status change notifications

### 🔐 Security & Permissions

- All endpoints require authentication via JWT tokens
- Role-based permissions enforce access control:
  - Only authenticated users can use referral features
  - Only accepted peers can request referrals
  - Only the referrer can accept/decline/submit referrals
  - Only the requester can withdraw their request
  - CVs are only visible if explicitly shared

## 🧩 API Endpoints

### Job Referral Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/referrals/` | Create new referral request |
| `GET` | `/api/referrals/incoming/` | List incoming referral requests |
| `GET` | `/api/referrals/outgoing/` | List outgoing referral requests |
| `GET` | `/api/referrals/{id}/` | Retrieve referral details |
| `POST` | `/api/referrals/{id}/withdraw/` | Withdraw referral request (requester only) |
| `POST` | `/api/referrals/{id}/accept/` | Accept referral request (referrer only) |
| `POST` | `/api/referrals/{id}/decline/` | Decline referral request (referrer only) |
| `POST` | `/api/referrals/{id}/submit/` | Submit referral with recommendation (referrer only) |
| `POST` | `/api/referrals/{id}/cv-share/` | Share CV with referrer (requester only) |
| `GET` | `/api/referrals/job/{job_id}/referrers/` | Find available referrers for a job |

### Referral Status History

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/referrals/{id}/history/` | View referral status history and transitions |

## 🗃️ Database Models

### Core Models

- **User**: Custom user model with email/username
- **JobPost**: Job listings with company association
- **JobReferral**: Job referral requests with status tracking
- **EmploymentHistory**: User employment history for identifying peers at companies
- **ReferralStatusHistory**: Track status transitions for audit purposes

### Key Fields

- `requester`: User requesting the referral
- `referrer`: User being asked for the referral
- `job`: Job posting being referred to
- `status`: Current referral status (PENDING, ACCEPTED, DECLINED, SUBMITTED, etc.)
- `cv_shared`: Whether the requester has shared their CV with the referrer

## 🛠️ Setup Instructions

### Manual Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-username/careernest-job-portal.git
   cd careernest-job-portal
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/macOS
   venv\Scripts\activate   # Windows
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**:
   Create a `.env` file with the following required variables:
   ```env
   DEBUG=True
   DATABASE_URL=sqlite:///db.sqlite3  # For development
   SECRET_KEY=your-secret-key-here
   DEBUG=True
   ```

5. **Run migrations**:
   ```bash
   python manage.py migrate
   ```

6. **Create superuser**:
   ```bash
   python manage.py createsuperuser
   ```

7. **Start the development server**:
   ```bash
   python manage.py runserver
   ```

8. **Access the application**:
   Open http://localhost:8000 in your browser

### Docker Setup

1. **Build the Docker image**:
   ```bash
   docker build -t careernest-job-portal .
   ```

2. **Run the container**:
   ```bash
   docker run -p 8000:8000 careernest-job-portal
   ```

3. **Access the application**:
   Open http://localhost:8000 in your browser

## 🧪 Testing

Run tests using the test settings module:
```bash
python manage.py test referral --settings=config.test_settings
```

## 📚 Documentation

For detailed API documentation, visit:
- Swagger UI: http://localhost:8000/api/docs/
- Redoc: http://localhost:8000/api/redoc/

## 📝 Notes

- The system uses Django Channels for real-time WebSocket notifications
- All API endpoints are documented with OpenAPI/Swagger
- The Job Referral System integrates seamlessly with the existing Peer networking system
- All status transitions are validated and logged for audit purposes