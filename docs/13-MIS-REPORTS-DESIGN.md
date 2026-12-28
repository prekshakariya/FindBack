# 13. MIS Reports Design

## 13.1 Report Catalogue

| # | Report | Screen | Endpoint |
|---|---|---|---|
| 13.3 | System summary | Admin, top cards | `admin/overview` |
| 13.4 | Suspicious claims | Admin, Suspicious claims | `admin/reviews` |
| 13.5 | Match report | Admin, AI matches | `admin/matches` |
| 13.6 | Item report | Admin, Reports | `admin/items` |
| 13.7 | User report | Admin, Users | `admin/users` |
| 13.8 | Audit log | Admin, Audit log | `admin/audit` |
| 13.9 | Cashback report | Admin, Cashback rewards | `admin/cashback` |

## 13.2 Rules for All Reports

- Administrators only.
- Output is an on-screen table or cards, built from JSON. **There is no CSV or PDF export.**
- **No report takes a date range or filter**; each shows all records, except the audit log (latest 250).

The rows below are illustrations.

## 13.3 System Summary

**Purpose:** quick view of activity. **Inputs:** none. **Source:** `items`, `ai_matches`, `admin_reviews`.

| Total reports | Matches | Flagged (pending) | Recovered |
|---|---|---|---|
| 2 | 1 | 0 | 2 |

"Recovered" counts report rows, so one recovered item shows as 2.

## 13.4 Suspicious Claims

**Purpose:** decide failed verifications. **Inputs:** none. **Source:** `admin_reviews`, `verifications`, `users`, `ai_matches`, `items`.

| Claim / tracking | Claimant | Reason | Status | Action |
|---|---|---|---|---|
| FB-2026-8840 vs FB-2026-8841 | Preksha | Ownership verification failed | Pending | Keep locked / Review |

## 13.5 Match Report

**Purpose:** check matching results. **Inputs:** none. **Source:** `ai_matches`, `items`.

| Match | Lost | Found | Image | Text | Location | Total | Status |
|---|---|---|---|---|---|---|---|
| #1 | FB-2026-8840 | FB-2026-8841 | 84 | 90 | 90 | 87% | potential |

## 13.6 Item Report

**Purpose:** moderate reports. **Inputs:** none. **Source:** `items`, `users`.

| Tracking ID | Type | Item | Reporter | Location | Status | Action |
|---|---|---|---|---|---|---|
| FB-2026-8840 | lost | Black Leather Wallet | Preksha | GLS University | active | Close |

## 13.7 User Report

**Purpose:** manage accounts. **Inputs:** none. **Source:** `users`, `items`.

| User | Email | Role | Reports | Trust | Status | Action |
|---|---|---|---|---|---|---|
| Prem | prem@example.com | finder | 1 | 50 | active | Suspend |

## 13.8 Audit Log

**Purpose:** trace actions. **Inputs:** none. **Source:** `audit_logs`, `users`.

| Time | Actor | Action | Details | Severity |
|---|---|---|---|---|
| 2026-12-14 19:30 | Prem | FOUND_REPORT | Found report submitted | success |

## 13.9 Cashback Report

**Purpose:** monitor requests between users. **Inputs:** none. **Source:** `cashback_rewards`, `users`, `ai_matches`, `items`.

| Claim | Finder | Owner | Item | Points | Amount | UPI ID | Status |
|---|---|---|---|---|---|---|---|
| #1 | Prem | Preksha | FB-2026-8840 | 50 (Bronze) | ₹25.00 | prem@okbank | pending |
