# 4. Tools and Technology

## 4.1 Technology Choices

| Choice | Why | Alternative and what we gave up |
|---|---|---|
| Python | The image, text and distance libraries we need are all available in one language | Node.js or PHP would need a separate service for image processing. The project was first written in PHP and then moved to Python |
| Flask | One small API and one page do not need a large framework | Django offers an ORM and admin panel, but we would have had to adapt our existing schema to it |
| Plain JavaScript | The existing interface was reused and there is no build step | React would give reusable components; `app.js` is now one large file |
| MySQL / MariaDB | Related records with foreign keys (reports, matches, verifications) | A document database would leave these relationships to application code |
| OpenCV features | Runs on a laptop without training data | A pretrained neural network would likely judge visual similarity better but is much heavier |
| Term-frequency cosine similarity (scikit-learn) | Explainable and fast on short descriptions | Sentence embeddings would understand meaning better; we use a small synonym list instead |
| AES-256-GCM and HMAC | Private clues must be readable to build the quiz, so hashing alone is not enough | Hashing would be safer at rest but could not produce the multiple-choice options |
| bcrypt | Slow, salted password hashing | Argon2 is a newer option that we did not evaluate |

## 4.2 Development Tools

| Purpose | Tool |
|---|---|
| Version control | Git, GitHub |
| Testing | pytest with Flask's test client |
| Diagrams | PlantUML and Graphviz (sources in `docs/diagrams/source/`) |
| Editor | **TO FILL** |

## 4.3 Hardware and Software Requirements

| | Developer | End user |
|---|---|---|
| Hardware | Any computer able to run Python and MySQL; 4 GB RAM recommended | Computer or phone |
| Software | Python 3.10+, MySQL 5.7+ or MariaDB 10.3+, Git | Modern browser with JavaScript |

Tested with Python 3.13, MariaDB 10.11, Flask 3.1 and OpenCV 5.1.

## 4.4 Deployment

The project is **not deployed**. It runs locally with `python app.py` at `http://127.0.0.1:5000`.

**Environment variables** (names only): `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `FLASK_SECRET_KEY`, `FB_APP_KEY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_SSL` (optional), `TEST_DB_NAME` (tests only).

**How it would be deployed**

1. Fix the gaps in section 7.4, especially debug mode and the on-screen reset code.
2. Provision a Linux server and a MySQL database; load the schema without the sample data.
3. Set new random values for `FLASK_SECRET_KEY` and `FB_APP_KEY`, and configure SMTP.
4. Run the app under a WSGI server such as Gunicorn (`gunicorn app:app` from `backend/`) behind Nginx with HTTPS.
5. Keep `backend/storage/uploads/` on persistent, backed-up storage.
