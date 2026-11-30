# Taqwa Education Hub — Smart Institute Management System

Production-grade full-stack Institute Management Platform built for **Taqwa Education Hub**, Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India (`9004698510`).

Supports **Standard 5th to 12th** across **Maharashtra State Board (SSC / HSC)**, **CBSE**, and **ICSE**.

---

## Architecture & Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 15 (App Router), TypeScript, Tailwind CSS, shadcn/ui primitives, Lucide Icons, Recharts |
| **Backend** | Python FastAPI, SQLAlchemy 2.0 ORM, Pydantic v2, Alembic Migrations, ReportLab PDF Engine |
| **Database** | PostgreSQL (39 normalized tables with PK/FK/indexes/unique constraints) |
| **Security** | Argon2id password hashing, HttpOnly/SameSite/Secure rotating session cookies, Double-Submit CSRF, Sliding-Window Rate Limiting, Account Lockout, RBAC + Record-Ownership IDOR Guards, Private File Vault with magic-byte verification, Redacted Audit Logs |
| **Hosting** | Frontend: Vercel (`frontend/vercel.json`) • Backend: Render (`render.yaml` + `backend/Dockerfile`) • DB: Managed PostgreSQL |

---

## Four Independent Role Portals

1. **Super Admin / Admin Portal (`/admin`)**: Executive analytics, Student Management (unique IDs, duplicate prevention, CSV bulk import, CSV/Excel export, year promotion), Faculty & Parents, Classes/Batches/Subjects/Syllabus, Attendance + Defaulters + Absent WhatsApp Notice Generator + GPS Check-In Logs, Conflict-Checked Timetable, Examinations + Rankings + PDF Report Cards (SSC/HSC/CBSE/ICSE), Homework & Study Materials, Fees/Payments/PDF Receipts/Expenses + Razorpay HMAC verification, Explainable RCA, Admission CRM (with 1-click admission conversion), Parent Meetings, Notifications, Co-Admin Permissions, Institute Settings & Audit Logs.
2. **Teacher Portal (`/teacher`)**: Strictly scoped to assigned classes, batches, and subjects. Includes GPS Geofence Check-In, daily attendance marking, absent WhatsApp text generator, subject-scoped marks entry, homework & study materials, chapter completion updates, RCA observations, leave requests, and personal timetable. Completely blocked from financial administration and unauthorized batches.
3. **Student Portal (`/student`)**: Strictly scoped to own records (read-only on attendance, marks, fees). Includes progress charts, attendance calendar/log, exam results & PDF Report Cards, online homework submission, study material downloads, timetable, fee receipts, and announcements.
4. **Parent Portal (`/parent`)**: Multi-child switcher strictly scoped to linked wards (`parent_student_links`). Includes attendance, marks & PDF report cards, homework status, teacher remarks, fee status & PDF receipts, PTM meetings, and notifications.

---

## Local Setup & Installation

### Prerequisites
- Python 3.11+
- Node.js 20+
- PostgreSQL 15+

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```
Edit `backend/.env` and set strong random secrets for `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, and your PostgreSQL `DATABASE_URL`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Run Alembic database migrations:
```bash
alembic upgrade head
```

### 2. Create Initial Super Admin (Secure — No Default Credentials)
```bash
python scripts/create_admin.py
```
Follow the interactive prompts (or provide `ADMIN_EMAIL`, `ADMIN_NAME`, `ADMIN_PASSWORD` environment variables).

### 3. Google / Gmail Sign-In Setup (Optional One-Click OAuth)
All portals support Gmail addresses natively for password login **and** one-click **Continue with Google (Gmail)** sign-in verified cryptographically on the backend via Google Identity Services:
1. Open [Google Cloud Console](https://console.cloud.google.com/apis/credentials) → Create Credentials → **OAuth 2.0 Client ID** (Web application).
2. Add Authorized JavaScript Origins: `http://localhost:3000` (and your production Vercel domain).
3. Copy the Client ID into:
   - `backend/.env` → `GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com`
   - `frontend/.env.local` → `NEXT_PUBLIC_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com`
4. Only Gmail accounts registered by the Institute Admin (under **Settings & Audit → Accounts → Bind Gmail**, or when creating Teachers/Students/Parents) can sign in — preserving strict RBAC boundaries.

### Resetting to a Clean Database
To remove all operational data while preserving roles, institute configuration, academic year, and Super Admin:
```bash
python scripts/reset_clean_db.py
```

### 4. Run Backend Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 5. Frontend Setup
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Open `http://localhost:3000`.

---

## Automated Security & End-to-End Tests
Tests run against a real PostgreSQL test database (`taqwa_test`) and verify:
- Argon2id hashing, security headers & CSP, double-submit CSRF enforcement, brute-force account lockout, audit log secret redaction
- Student IDOR protection & read-only enforcement
- Parent IDOR protection (strictly linked children only)
- Teacher batch/subject isolation & complete financial block (`403 Forbidden`)
- Admin endpoint RBAC protection
- Immediate session revocation when an account is deactivated
- Duplicate student prevention, CSV/Excel exports, attendance corrections, WhatsApp generator, Teacher GPS geofence verification, Timetable overlap conflicts, ICSE/SSC/CBSE/HSC PDF report cards, idempotent fee payments, PDF receipts, Razorpay HMAC rejection, RCA, and CRM conversion.

```bash
cd backend
pytest -v
```

---

## Automated Database Backups
Run on a schedule (Cron / Render Cron Job / Windows Task Scheduler):
```bash
cd backend
python scripts/backup_db.py
```
Creates compressed `pg_dump -Fc` backups in `BACKUP_DIR` and automatically prunes archives older than `BACKUP_RETENTION_DAYS`.

---

## Production Deployment

### Backend & Managed PostgreSQL (Render)
1. Push repository to GitHub (verify `.env`, `.local_pg/`, `storage/`, and `backups/` remain gitignored).
2. Connect repository to Render using `render.yaml` Blueprint.
3. Configure `CORS_ORIGINS=https://your-vercel-domain.vercel.app` (never `*`) and optional `GOOGLE_CLIENT_ID`.
4. Keep `ENVIRONMENT=production`, `DEBUG=false`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`.
5. Run `python scripts/create_admin.py` once via Render Shell to create your Super Admin account with your Gmail address.

### Frontend (Vercel)
1. Import this GitHub repository into Vercel and set **Root Directory** to `frontend`.
2. Set environment variables in Vercel:
   - `BACKEND_URL=https://your-render-api.onrender.com` (Next.js automatically proxies `/api/v1/*` first-party so HttpOnly & CSRF cookies work across all desktop and mobile browsers).
   - `NEXT_PUBLIC_GOOGLE_CLIENT_ID=<your-google-client-id>` (optional, for one-click Gmail Sign-In).
3. Deploy — `frontend/vercel.json` automatically applies security headers.
