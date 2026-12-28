# ShopSphere — Multi-Vendor E-Commerce Platform

ShopSphere is a web-based e-commerce platform that allows multiple independent sellers to list products under one storefront, while customers browse, purchase, and track orders across sellers in a single checkout flow. Sellers also get AI-assisted category suggestions when creating a listing.

This repository is a **sample capstone submission** demonstrating the required documentation format and repository structure. It is not a fully implemented system — code files are stubbed to illustrate project layout, not functionality.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend (web) | React, TypeScript, Tailwind CSS |
| Backend | Node.js, Express, TypeScript |
| Database | PostgreSQL |
| Auth | JWT (access + refresh tokens) |
| Payments | Razorpay (test mode) |
| ML (offline training) | Python, scikit-learn |
| Deployment | Render (backend + DB), Vercel (web frontend) |

See [`docs/04-TOOLS-AND-TECHNOLOGY.md`](docs/04-TOOLS-AND-TECHNOLOGY.md) for the full stack justification.

## Repository Structure

```
shopsphere/
├── README.md
├── docs/
│   ├── 01-INTRODUCTION.md
│   ├── 02-PROJECT-DEFINITION.md
│   ├── 03-PROJECT-PROFILE.md
│   ├── 04-TOOLS-AND-TECHNOLOGY.md
│   ├── 05-FEASIBILITY-STUDY.md
│   ├── 06-MODULES-OF-THE-SYSTEM.md
│   ├── 07-FEATURES-OF-THE-SYSTEM.md
│   ├── 08-USERS-OF-THE-SYSTEM.md
│   ├── 09-ARCHITECTURE-DIAGRAM.md
│   ├── 10-UML-DIAGRAMS.md
│   ├── 11-DATABASE-DESIGN.md
│   ├── 12-GUI-DESIGN.md
│   ├── 13-MIS-REPORTS-DESIGN.md
│   ├── 14-CONCLUSION-AND-FUTURE-SCOPE.md
│   ├── openapi.yaml
│   ├── diagrams/
│   │   └── (diagram images)
│   ├── screens/
│   │   └── (mock screen images)
│   └── Certificate.pdf (provided by the guide after approval)
├── backend/
│   ├── src/
│   │   ├── routes/
│   │   ├── controllers/
│   │   ├── models/
│   │   ├── middleware/
│   │   └── ml/
│   ├── .env.example
│   ├── package.json
│   └── tsconfig.json
├── ml/
│   ├── notebooks/
│   ├── src/
│   ├── data/
│   ├── models/
│   └── requirements.txt
└── frontend/
    └── web/
        ├── src/
        │   ├── components/
        │   ├── pages/
        │   └── api/
        ├── .env.example
        ├── package.json
        └── tsconfig.json
```

This project has a web client only, so there is no `frontend/mobile/` folder.

The documents in `docs/` are numbered 01 to 14, in the order they appear in the final project report. The title page, college certificate, acknowledgement, and index are provided by the project guide and are not written in the repository. Once the guide approves the project, the signed certificate is committed as `docs/Certificate.pdf`.

## Getting Started

```bash
# Backend
cd backend
npm install
cp .env.example .env   # fill in the values listed in .env.example
npm run migrate
npm run dev

# Web frontend
cd frontend/web
npm install
cp .env.example .env   # fill in the values listed in .env.example
npm run dev
```

The backend runs on `http://localhost:5000`, the web frontend on `http://localhost:5173`.

**Retraining the category-suggestion model** (optional, the trained model is already included):

```bash
cd ml
pip install -r requirements.txt
python src/train.py
python src/export_model.py
```

See section 6.10 of [`docs/06-MODULES-OF-THE-SYSTEM.md`](docs/06-MODULES-OF-THE-SYSTEM.md) for details.

## Documentation Index

| Section | Document | Covers |
|---|---|---|
| 1 | [Introduction](docs/01-INTRODUCTION.md) | Background, purpose, overview |
| 2 | [Project Definition](docs/02-PROJECT-DEFINITION.md) | Problem statement, objectives, scope |
| 3 | [Project Profile](docs/03-PROJECT-PROFILE.md) | Key project facts at a glance |
| 4 | [Tools and Technology](docs/04-TOOLS-AND-TECHNOLOGY.md) | Stack with justification, tools, deployment |
| 5 | [Feasibility Study](docs/05-FEASIBILITY-STUDY.md) | Technical, economic, operational, schedule, legal |
| 6 | [Modules of the System](docs/06-MODULES-OF-THE-SYSTEM.md) | Modules, API endpoints, ML module |
| 7 | [Features of the System](docs/07-FEATURES-OF-THE-SYSTEM.md) | Features by role, security features |
| 8 | [Users of the System](docs/08-USERS-OF-THE-SYSTEM.md) | Roles and permissions |
| 9 | [Architecture Diagram](docs/09-ARCHITECTURE-DIAGRAM.md) | Architecture, ML pipeline, design decisions |
| 10 | [UML Diagrams](docs/10-UML-DIAGRAMS.md) | Class, use case, sequence, activity |
| 11 | [Database Design](docs/11-DATABASE-DESIGN.md) | ER diagram and data dictionary |
| 12 | [GUI Design](docs/12-GUI-DESIGN.md) | Mock screens |
| 13 | [MIS Reports Design](docs/13-MIS-REPORTS-DESIGN.md) | Management report designs |
| 14 | [Conclusion and Future Scope](docs/14-CONCLUSION-AND-FUTURE-SCOPE.md) | Summary, testing, limitations, future scope |

The API specification is in [`docs/openapi.yaml`](docs/openapi.yaml).
