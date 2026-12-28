# FindBack: AI-Assisted Lost and Found

FindBack is a web application that connects people who lose items with people who find them. It suggests possible matches from photos, text and location, then asks the person who reported the loss to pass a one-attempt private-clue check before chat and handover are opened.

## Tech stack

| Layer | Technology |
|---|---|
| Web client | HTML, CSS, plain JavaScript (`frontend/web/`) |
| Backend | Python, Flask (`backend/`) |
| Database | MySQL 5.7+ or MariaDB 10.3+ |
| Matching | OpenCV, scikit-learn, Geopy |
| Security | bcrypt, AES-256-GCM (`cryptography`), CSRF token |

## Setup

You need Python 3.10 or newer and a running MySQL or MariaDB server. The project was tested with Python 3.13 and MariaDB 10.11. The web client is served by the backend, so there is nothing separate to build or start for it.

### 1. Create the database and sample data

```bash
cd backend
mysql -u root -p < database/findback.sql
```

Run this once on a server that has no `findback` database. On Ubuntu, use `sudo mysql < database/findback.sql` if root logs in through the system account. You can also import the file with phpMyAdmin or MySQL Workbench.

### 2. Configure

```bash
cp .env.example .env
```

Set `DB_USER` and `DB_PASSWORD` to a MySQL account that uses a password. Keep `FB_APP_KEY` at its sample value, otherwise the sample private clues cannot be decrypted.

### 3. Install and run

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python setup_seed.py              # computes image features for the sample photos
python app.py
```

Open http://127.0.0.1:5000

### Sample accounts (local demonstration only)

| Role | Email | Password |
|---|---|---|
| Administrator | admin@findback.in | FindBack@Admin123 |
| Finder | prem@example.com | FindBack@123 |
| Owner | preksha@example.com | FindBack@123 |

Sample verification answers for the seeded wallet, asked of the owner: `Blue inner stripes`, `Small scratch on the right side`, `Small family photograph inside`, `Ahmedabad Metro card`.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

The tests create and rebuild a separate database named `findback_test`, so the MySQL account needs permission to create it.

## Documentation

The project report is in [`docs/`](docs/), files `01` to `14`. The API specification is [`docs/openapi.yaml`](docs/openapi.yaml).

## Warning

This is a local academic demonstration and must not be exposed to the internet as it is. See the known security gaps in section 7.4.
