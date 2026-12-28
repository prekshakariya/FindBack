# 9. Architecture Diagram

## 9.1 System Architecture

![Architecture diagram](diagrams/architecture.png)

The diagram shows one Flask application between the browser and the database. The modules are described in section 6.

| Component | Responsibility |
|---|---|
| Web client | Screens, forms, polling for chat and notifications |
| API dispatcher | Routes `/api?r=...` requests |
| Auth, session, CSRF | Identifies the user and protects POST requests |
| Matching engine | Image, text and location scores |
| Clue vault | Encrypts and decrypts private clues |
| Database | All records |
| Upload folder | Report photos |
| External services | Map preview, geocoding, optional email |

## 9.2 Matching Pipeline

![Matching pipeline](diagrams/matching-pipeline.png)

The path from a new report to a suggestion on screen (section 6.9). It runs in the backend, in real time, with no offline training.

## 9.3 Design Decisions

| ID | Decision | Reasoning | Trade-off accepted |
|---|---|---|---|
| ADR-1 | One Flask application in one file | Fast to build and run at this size | `app.py` is large and hard to test in parts |
| ADR-2 | One API path with an `r` parameter | Kept the client contract from the earlier PHP version | Not RESTful; routing is a long `if` chain |
| ADR-3 | Session cookie, not tokens | One web client on the same origin | A future mobile app would need another method |
| ADR-4 | Matching inside the report request | Results appear at once; no job queue | Submission slows as reports grow |
| ADR-5 | Scoring runs in the backend, not a separate service | No trained model and light processing | Cannot be scaled separately |
| ADR-6 | AI suggests, a clue check decides | Similar items must not unlock contact | Extra step, and see gap 1 in section 7.4 |
| ADR-7 | One verification attempt | Prevents guessing the multiple-choice answers | A genuine typing mistake needs an administrator |
| ADR-8 | Polling instead of WebSockets | Simple with the Flask development server | Delay of a few seconds and repeated requests |
| ADR-9 | Rewards paid user to user by UPI | Avoids handling money | Payment cannot be verified |
