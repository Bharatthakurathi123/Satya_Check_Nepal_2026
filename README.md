# SatyaCheck

SatyaCheck is a bilingual (Nepali/English) fact-checking and phishing-detection tool. Give it a
claim and it detects the language, retrieves bilingual web evidence, scores source credibility
and language bias, and uses an AI model to produce a final verdict with citations. It also includes a
phishing-URL scanner that combines a trained classifier with rule-based signal analysis.

For full details on how the pipelines work, see [documentation/ARCHITECTURE.md](documentation/ARCHITECTURE.md).
For how the ML models were trained, see [documentation/MODEL_TRAINING.md](documentation/MODEL_TRAINING.md).
For the threat model and security controls, see [documentation/SECURITY.md](documentation/SECURITY.md).
For known limitations and planned work, see [documentation/LIMITATIONS.md](documentation/LIMITATIONS.md).

## Project layout

```
SatyaCheck/
├── backend/              FastAPI service (app code, API routes, modules, tests, env config)
├── frontend/             React/Vite UI
├── training/             Trained model artifacts loaded by the backend at runtime
├── documentation/        ARCHITECTURE.md, MODEL_TRAINING.md
├── requirements.txt      Shared Python dependencies (backend + training)
└── README.md             This file
```

## Installation & Setup

### Prerequisites

- Python 3.8+
- Node.js 18+
- npm 9+
- PostgreSQL 14+ (installed in step 4) — or MySQL

### 1. Clone the repository

```bash
git clone https://github.com/Bharatthakurathi123/Satya_Check_Nepal_2026.git
cd SatyaCheck
```

### 2. Set up Python virtual environment

Create and activate a virtual environment:

```bash
python3 -m venv venv-linux
source venv-linux/bin/activate  # On Windows: venv-linux\Scripts\activate
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure backend environment variables

The backend requires a `.env` file for API keys and configuration:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set your values:

```env
# Google Gemini API key (required for /api/verify)
# Get one at https://aistudio.google.com/apikey
GEMINI_API_KEY=your_gemini_api_key_here

# Application secret — also signs auth tokens (use a long random string)
SECRET_KEY=your_random_secret_here

# Database (Postgres by default; MySQL works too — see step 4)
DATABASE_URL=postgresql+psycopg2://satyacheck:satyacheck@localhost:5432/satyacheck

# How long a login stays valid, in minutes (default 1 day)
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Optional bootstrap admin — created/promoted automatically on startup
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=change_this_admin_password
```

### 4. Set up the database (PostgreSQL)

Accounts, verification history, feedback, and the admin dashboard are persisted in a
SQL database. If you already run PostgreSQL, skip to **4c**.

#### 4a. Install PostgreSQL (Debian/Ubuntu/Pop!_OS)

```bash
sudo apt update
sudo apt install -y postgresql postgresql-contrib
```

For other systems see https://www.postgresql.org/download/ (or `brew install postgresql` on macOS).

#### 4b. Start the service (and enable it on boot)

```bash
sudo systemctl enable --now postgresql
systemctl status postgresql --no-pager   # should report "active (running)"
psql --version
```

#### 4c. Create a role and database

Create a login role and a database that match your `DATABASE_URL`:

```bash
sudo -u postgres psql <<'SQL'
CREATE USER satyacheck WITH PASSWORD 'satyacheck';
CREATE DATABASE satyacheck OWNER satyacheck;
SQL
```

> **Prefer one personal admin role for all your projects?** Create a superuser that matches
> your needs and give each project its own database instead:
> ```bash
> sudo -u postgres psql -c "CREATE ROLE myname WITH LOGIN SUPERUSER PASSWORD 'secret';"
> createdb -U myname -h localhost satyacheck       # one database per project
> psql   -U myname -h localhost -l                 # list all your databases
> ```

Then point `DATABASE_URL` at whichever role/database you created. Tables are created
automatically on first backend startup — no manual migration needed.

> ⚠️ **Special characters in the password** must be percent-encoded in `DATABASE_URL`
> (it is a URL). For example `@` → `%40`, so a password `Aurelium@666` becomes:
> ```
> DATABASE_URL=postgresql+psycopg2://aurelius:Aurelium%40666@localhost:5432/satyacheck
> ```

> **MySQL instead?** Set `DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/satyacheck`
> and `pip install pymysql`. Everything else is identical (the ORM is database-agnostic).

### 5. Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

## Running the Application

### Run Backend (Terminal 1)

```bash
source venv-linux/bin/activate  # On Windows: venv-linux\Scripts\activate
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The backend will start on `http://127.0.0.1:8000`
- Interactive API docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

### Run Frontend (Terminal 2)

```bash
cd frontend
npm run dev
```

The frontend will start on `http://localhost:5173` and automatically proxy API requests to the backend.

## Accounts, History, Feedback & Admin Dashboard

The app supports user accounts on top of the fact-checking and phishing tools:

- **Sign up / log in** — JWT-based auth (bcrypt-hashed passwords). The token is stored
  in the browser and sent on subsequent requests.
- **Verification history** — every verify/phishing scan run while logged in is saved and
  shown under the **My History** tab.
- **Feedback / "Report wrong result"** — a 👍 / 👎 bar appears under each result; a thumbs-down
  opens a box to describe what was wrong.
- **Admin / research dashboard** — users with the `admin` role get a **Dashboard** tab showing
  aggregate stats (totals, verdict distributions, average confidence, wrong-result reports) plus
  recent verifications and feedback.

### Creating an admin account

There is no self-service way to become an admin — accounts registered through the UI always get
the `user` role. Use one of the two options below.

#### Option A — bootstrap on startup (recommended)

Set these in `backend/.env`, then **restart the backend**:

```env
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=change_this_admin_password
```

On startup the backend will:

- **create** a new admin account with this email/password if the email is not yet registered, or
- **promote** an existing account with this email to the `admin` role.

> ⚠️ Promotion only changes the role — it does **not** reset an existing user's password. If the
> email already belongs to a registered user, they keep their own password; `ADMIN_PASSWORD` is
> only used when the account is created fresh. Once promoted, you can remove these two variables.

Then log in at the normal login screen and you'll see the **Dashboard** tab.

#### Option B — promote an existing user via SQL

Register the account through the UI first, then flip its role directly in the database:

```bash
psql -U satyacheck -h localhost -d satyacheck \
  -c "UPDATE users SET role = 'admin' WHERE email = 'you@example.com';"
```

Log out and back in (the role is embedded in the auth token) to pick up the new access.

### API endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | — | Create an account, returns a token |
| POST | `/api/auth/login` | — | Log in, returns a token |
| GET | `/api/auth/me` | user | Current user |
| POST | `/api/verify` · `/api/verify/stream` | optional | Verify a claim (attributed to user if logged in) |
| POST | `/api/phishing-check` · `/api/phishing-check/stream` | optional | Scan a URL |
| GET | `/api/history` | user | The current user's saved scans |
| POST | `/api/feedback` | user | Submit feedback / report a wrong result |
| GET | `/api/admin/stats` | admin | Aggregate dashboard stats |
| GET | `/api/admin/users` · `/verifications` · `/phishing-checks` · `/feedback` | admin | Recent records |

## Development

### Running tests

```bash
source venv-linux/bin/activate
cd backend
pytest
```

### Building for production

Frontend:
```bash
cd frontend
npm run build
```

Backend is ready for production as-is with uvicorn.

## Models

Trained model artifacts live in `training/models/` and are loaded by the backend at startup.
To retrain or reproduce them, see [documentation/MODEL_TRAINING.md](documentation/MODEL_TRAINING.md).
