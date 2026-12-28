# 6. Modules of the System

## 6.1 Module List

| # | Module | Purpose |
|---|---|---|
| 6.3 | Accounts | Registration, login, password reset |
| 6.4 | Reports | Lost and found reports, photos, dashboard |
| 6.5 | Verification | Private ownership check |
| 6.6 | Chat and handover | Messages, meetup, receipt, optional reward |
| 6.7 | Rewards | Trust points and cashback requests |
| 6.8 | Notifications and administration | Alerts, reviews, user and report control, audit |
| 6.9 | Matching engine | Scores lost and found pairs |

## 6.2 API Conventions

- **Base URL:** `http://127.0.0.1:5000/api`. There is one path; the action is chosen by the `r` query parameter, for example `/api?r=auth/login`.
- **Format:** JSON bodies, except report submission, which is `multipart/form-data`.
- **Authentication:** signed session cookie. Call `auth/me` first to get the CSRF token.
- **CSRF:** every POST sends the token in the `X-CSRF-Token` header. Login and logout return a new token.
- **Errors:** `{"ok": false, "error": "message"}` with status 400, 401, 403, 404, 409 or 500. Locked verification also returns `"locked": true`.
- **Specification:** [openapi.yaml](openapi.yaml).

## 6.3 Accounts Module

**Users:** everyone. **Tables:** `users`, `password_resets`, `audit_logs`. **Key functions:** `current_user`, `csrf`, `logged`, `admin_user`, `send_reset_email`.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| GET | `auth/me` | Current user and CSRF token | Anyone |
| POST | `auth/register` | Create an owner or finder account | Anyone |
| POST | `auth/login` | Log in | Anyone |
| POST | `auth/logout` | Log out | Anyone |
| POST | `auth/forgot` | Create a six-digit reset code | Anyone |
| POST | `auth/reset` | Set a new password with the code (10 minutes, 5 tries) | Anyone |

```http
POST /api?r=auth/login
{"email": "prem@example.com", "password": "wrong"}

401 {"ok": false, "error": "Email or password is incorrect."}
```

## 6.4 Reports Module

**Users:** guests (feed), members (reports). **Tables:** `items`, `item_images`, `item_private_clues`, `ai_matches`. **Key functions:** `get_coords`, `img_features`, `encrypt_clue`, `run_matching`.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| GET | `meta` | Categories, landmarks, meetup points, clue prompts | Anyone |
| GET | `public/feed` | Latest 12 open found items | Anyone |
| GET | `image&id=` | A report photo | Anyone |
| POST | `items/lost` | Report a lost item with four private clues | Member |
| POST | `items/found` | Report a found item | Member |
| GET | `dashboard` | Own counts, reports, matches and cashback | Logged in |
| GET | `matches` | Own matches with score breakdown | Logged in |

```http
POST /api?r=items/found   (multipart: item_name, category, description, location, photo)

200 {"ok": true, "tracking_id": "FB-2026-8613", "matches_found": 0}
```

## 6.5 Verification Module

**Users:** the member who reported the lost item. **Tables:** `verifications`, `item_private_clues`, `ai_matches`, `admin_reviews`. **Key functions:** `decrypt_clue`, `norm_answer`.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| POST | `verify/start` | Build three multiple-choice questions and one text question | Lost reporter of the match |
| POST | `verify/submit` | Check all four answers; one attempt | Same user |

```http
POST /api?r=verify/start
{"match_id": 1}

200 {"ok": true, "challenge": {
      "mcq": [{"q": "What is the inner lining or inside pattern of your item?",
               "options": ["Brown suede inner pocket", "Blue inner stripes",
                           "Plain black fabric lining", "Red checkered interior"]}, "..."],
      "text": {"q": "Describe one additional unique detail, card, or mark not listed above."}}}

POST /api?r=verify/submit
{"match_id": 1, "answers": [1, 1, 2], "text_answer": "Ahmedabad Metro card"}

200 {"ok": true, "passed": true, "message": "Ownership verified. Secure chat is now unlocked."}
```

The option order is random, so the indexes in `answers` differ each time.

## 6.6 Chat and Handover Module

**Users:** the two parties of a verified or administrator-cleared match. **Tables:** `messages`, `handovers`, `ai_matches`, `items`, `users`. **Key functions:** `chat_access`, `parse_handover_reward`, `upi_link`, `upi_qr_data_url`.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| GET | `chat/messages&match_id=&after=` | New messages and handover state | Either party |
| POST | `chat/send` | Send a message; email addresses are hidden | Either party |
| POST | `handover/meetup` | Choose an approved meetup point | Either party |
| GET | `handover/upi_qr&match_id=&amount=` | UPI link and QR code | Either party |
| POST | `handover/reward` | Record an optional reward | Lost reporter |
| POST | `handover/confirm` | Confirm receipt; finder gets 50 points | Lost reporter |

```http
POST /api?r=handover/confirm
{"match_id": 1}

200 {"ok": true, "message": "Handover confirmed. Item marked as recovered."}
```

## 6.7 Rewards Module

**Users:** members. **Tables:** `cashback_rewards`, `users`, `ai_matches`. **Key functions:** `cashback_tier`, `cashback_summary_for`.

| Available points | Tier | Rupees per point |
|---|---|---|
| 0 to 49 | Locked | not eligible |
| 50 to 149 | Bronze | 0.50 |
| 150 to 299 | Silver | 0.75 |
| 300 and above | Gold | 1.00 |

A finder redeems points against a verified or recovered match. The owner of that match is asked to pay. If the owner declines, the points are returned.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| GET | `cashback/summary` | Points, tier, claims, payouts | Logged in |
| POST | `cashback/upi` | Save own UPI ID | Logged in |
| POST | `cashback/claim` | Request cashback | Member with an eligible match |
| POST | `cashback/owner_pay` | Mark paid (with UTR) or decline (with reason) | The owner asked to pay |

```http
POST /api?r=cashback/claim
{"points": 50, "upi_id": "prem@okbank", "match_id": 1}

200 {"ok": true, "reward_id": 1, "amount_inr": 25.0, "cashback": {"...": "..."}}
```

## 6.8 Notifications and Administration Module

**Users:** members (notifications), administrators. **Tables:** `notifications`, `admin_reviews`, `audit_logs`, `users`, `items`, `ai_matches`, `cashback_rewards`. **Key functions:** `notify`, `notify_admins`, `audit`.

| Method | Route (`r=`) | Description | Who |
|---|---|---|---|
| GET | `notifications` | Latest 25 alerts | Logged in |
| POST | `notifications/read` | Mark one or all as read | Logged in |
| GET | `admin/overview` | Headline counts | Admin |
| GET | `admin/reviews` | Failed verifications | Admin |
| POST | `admin/review` | Clear or restrict a claim, with notes | Admin |
| GET | `admin/matches`, `admin/items`, `admin/users`, `admin/audit`, `admin/cashback` | Lists (audit limited to 250) | Admin |
| POST | `admin/user_status` | Suspend or activate a member | Admin |
| POST | `admin/item_status` | Close or reopen a report | Admin |

## 6.9 Matching Engine

The project **does not train a model**, so there is no `ml/` folder, dataset or training step. The engine combines hand-designed features and fixed weights.

| Signal | Method |
|---|---|
| Image (0 to 100) | Weighted mix of colour histogram (0.35), perceptual hashes (0.30), ORB keypoint matches (0.25) and a grey thumbnail (0.10), over the signals available |
| Text (0 to 100) | Stop-word removal, light stemming and synonym groups; then word and character n-gram cosine similarity (term frequency, IDF switched off), token overlap and name similarity |
| Location (0 to 100) | `100 x e^(-distance_km / 10)`; falls back to text comparison of place names |

- **Total:** `0.5 image + 0.3 text + 0.2 location`. Without both photos: `0.6 text + 0.4 location`.
- A pair is saved when the total is at least 40. Pairs with clearly different categories and a text score under 25 are skipped.
- Matching runs immediately, inside the report request.

**Why this design:** it needs no labelled dataset, and each score can be shown to the user. The weights and threshold are fixed in the code and have not been tuned on data.

**Evaluation:** no accuracy, precision or recall figures exist, and there is no baseline comparison. The sample records contain stored example scores (84, 90, 90, total 87) entered in the SQL script; these are not a measurement. Recomputing the seeded pair with the current code gives image 87.08, text 100, location 90.48, total 91.64. One easy pair says nothing about general accuracy.

**Likely mistakes:** different items that look and are described alike (two black wallets), the same item photographed under different lighting or background, and place names that cannot be located.

**Reproducibility:** the scoring is deterministic for the same files and library versions. `requirements.txt` sets minimum versions rather than exact pins.
