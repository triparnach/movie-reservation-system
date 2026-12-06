# Movie Reservation System API

A portfolio-ready backend for movie scheduling and seat reservations. Customers can browse movies and showtimes, see live seat availability, reserve several seats in one request, view their reservations, and cancel upcoming bookings. Administrators manage the movie catalogue and screen schedules, while a reporting endpoint summarizes capacity, bookings, and gross booked revenue.

**Roadmap project:** [Movie Reservation System](https://roadmap.sh/projects/movie-reservation-system)

## Features

- JWT login with Argon2 password hashing and customer/admin roles
- Admin-only promotion and demotion of customer accounts, with protection for the last admin
- Public movie catalogue with title search and genre filtering
- Admin movie management and soft deactivation
- Admin showtime scheduling with screen-overlap prevention
- Per-showtime seat inventory and live availability map
- Atomic seat claims with database constraints to prevent double booking
- Reservation confirmation codes, customer history, and upcoming cancellation
- Historical seat labels retained after a cancellation
- Admin access to all reservation records with date and status filters
- Admin reports for capacity, reserved seats, and gross booked revenue
- SQLite by default, with PostgreSQL support through `DATABASE_URL`
- Interactive OpenAPI docs at `/docs`

## Stack

- Python 3.11+
- FastAPI and Uvicorn
- SQLAlchemy 2
- SQLite or PostgreSQL
- PyJWT and pwdlib with Argon2

## Run locally on Windows

Open PowerShell in this project folder and run each step separately.

1. Create the virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   ```

2. Activate it:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

3. Install the packages:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Create your private settings file:

   ```powershell
   Copy-Item .env.example .env
   ```

5. Open `.env` and replace `JWT_SECRET_KEY` with a long random value. Keep `.env` private; Git ignores it.

6. Create the first admin account. The password is entered without displaying it:

   ```powershell
   python -m app.seed_admin
   ```

7. Start the API:

   ```powershell
   uvicorn app.main:app --reload
   ```

Open [http://localhost:8000/docs](http://localhost:8000/docs) to use the API. The SQLite database is created automatically in the project folder.

## Authentication

Create a customer account with `POST /auth/register`. Log in through `POST /auth/login` using the email address as the OAuth2 `username` and the account password. Copy the returned `access_token`, click **Authorize** in `/docs`, and enter the token. The first admin is created with `python -m app.seed_admin`; admins can promote or demote accounts with `PATCH /admin/users/{user_id}/role`.

Prices are stored as integer paise. For example, ₹250.00 is `25000`.

## API workflow

1. An admin creates movies with `POST /movies`.
2. An admin schedules screenings with `POST /showtimes`, including the screen, timezone-aware start and end timestamps, seat count, and ticket price. Overlapping schedules on a screen are rejected.
3. Customers browse `GET /movies` and `GET /showtimes?show_date=YYYY-MM-DD`.
4. Customers inspect `GET /showtimes/{showtime_id}/seats` and book chosen seat labels with `POST /reservations`.
5. Customers review `GET /reservations/me` and cancel an upcoming booking with `POST /reservations/{reservation_id}/cancel`.
6. Admins review all booking records at `GET /reservations/admin` and capacity and gross booked revenue at `GET /admin/reports/reservations`.

## Main routes

| Method | Route | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | Public | Create a customer account |
| `POST` | `/auth/login` | Public | Obtain an access token |
| `GET` | `/auth/me` | Customer or admin | View the current account |
| `GET` | `/movies` | Public | Search and browse active movies |
| `POST` | `/movies` | Admin | Add a movie |
| `PATCH` | `/movies/{movie_id}` | Admin | Update movie details |
| `DELETE` | `/movies/{movie_id}` | Admin | Deactivate a movie |
| `GET` | `/showtimes` | Public | Find screenings by date or movie |
| `POST` | `/showtimes` | Admin | Schedule a screening and create its seats |
| `GET` | `/showtimes/{showtime_id}/seats` | Public | See each seat's availability |
| `DELETE` | `/showtimes/{showtime_id}` | Admin | Cancel a screening and release its seats |
| `POST` | `/reservations` | Customer | Reserve one or more seats |
| `GET` | `/reservations/me` | Customer | View personal reservations |
| `GET` | `/reservations/admin` | Admin | Review all reservations by date and status |
| `POST` | `/reservations/{reservation_id}/cancel` | Reservation owner or admin | Cancel an upcoming reservation |
| `PATCH` | `/admin/users/{user_id}/role` | Admin | Promote or demote a user |
| `GET` | `/admin/reports/reservations` | Admin | Review bookings, capacity, and gross revenue |
| `GET` | `/health` | Public | Check API status |

## Database and booking safety

Every seat is stored as inventory for its showtime. A booking claims all requested seats in one database transaction, and database uniqueness plus conditional updates reject a competing booking instead of overbooking. If a claim fails, the whole reservation is rolled back. Cancelling an upcoming reservation releases the seats while retaining the cancellation record for reporting and history.

The default database is SQLite for easy local setup. For a hosted deployment, configure `DATABASE_URL` for PostgreSQL and use a migration workflow before evolving the schema. This project is a learning portfolio demo; production deployments also need rate limiting, monitoring, email delivery, backups, and operational policies for refunds and cancelled shows.

## Configuration

`.env.example` documents local settings. Never commit `.env`, production secrets, or the local database. The repository contains placeholders only.

