# 11. Database Design

## 11.1 Database Choice

We use a relational database (MySQL or MariaDB, InnoDB, utf8mb4). Reports, matches, verifications and messages are closely linked, and foreign keys and unique constraints keep them consistent, for example one match per lost and found pair. A document database would leave these rules to application code.

## 11.2 ER Diagram

![ER diagram](diagrams/er-diagram.png)

All thirteen tables in `backend/database/findback.sql`. Lines show foreign key relationships.

## 11.3 Data Dictionary


### 11.3.1 users

Accounts and roles.

| Column | Type | Constraints | Description |
|---|---|---|---|
| user_id | INT | PK, auto increment | Account number |
| name | VARCHAR(100) | NOT NULL | Full name |
| email | VARCHAR(150) | NOT NULL; unique | Login email |
| phone | VARCHAR(20) | NULL | Optional phone number |
| password_hash | VARCHAR(255) | NOT NULL | bcrypt hash |
| role | ENUM('owner','finder','admin') | NOT NULL; default 'owner' | Account role |
| status | ENUM('active','suspended') | NOT NULL; default 'active' | Active or suspended |
| trust_points | INT | NOT NULL; default 0 | Available points |
| upi_id | VARCHAR(100) | NULL | UPI ID for cashback |
| failed_logins | INT | NOT NULL; default 0 | Reserved, not used |
| locked_until | DATETIME | NULL | Reserved, not used |
| created_at | DATETIME | NOT NULL | Registration time |

### 11.3.2 items

Lost and found reports.

| Column | Type | Constraints | Description |
|---|---|---|---|
| item_id | INT | PK, auto increment | Report number |
| tracking_id | VARCHAR(20) | NOT NULL; unique | Public reference |
| user_id | INT | NOT NULL; FK to users.user_id | Reporter |
| type | ENUM('lost','found') | NOT NULL | Lost or found |
| item_name | VARCHAR(150) | NOT NULL | Short name |
| category | VARCHAR(100) | NOT NULL | Item category |
| description | TEXT | NOT NULL | Public description |
| event_at | DATETIME | NULL | When lost or found |
| location | VARCHAR(255) | NOT NULL | Place as typed |
| latitude | DECIMAL(9,6) | NULL | Latitude if known |
| longitude | DECIMAL(9,6) | NULL | Longitude if known |
| status | ENUM('active','matched','recovered','closed') | NOT NULL; default 'active' | Report state |
| created_at | DATETIME | NOT NULL | Submission time |

### 11.3.3 item_images

Report photos.

| Column | Type | Constraints | Description |
|---|---|---|---|
| image_id | INT | PK, auto increment | Photo number |
| item_id | INT | NOT NULL; FK to items.item_id (cascade delete) | Report |
| file_path | VARCHAR(255) | NOT NULL | File name in uploads |
| mime_type | VARCHAR(50) | NOT NULL | File type |
| features | TEXT | NULL | OpenCV features as JSON |
| created_at | DATETIME | NOT NULL | Upload time |

### 11.3.4 item_private_clues

Private ownership clues.

| Column | Type | Constraints | Description |
|---|---|---|---|
| clue_id | INT | PK, auto increment | Clue number |
| item_id | INT | NOT NULL; FK to items.item_id (cascade delete); unique with slot | Lost report |
| slot | INT | NOT NULL; unique with item_id | Position 1 to 4 |
| clue_type | ENUM('mcq','text') | NOT NULL | Multiple choice or text |
| question | VARCHAR(255) | NOT NULL | Question shown at verification |
| answer_cipher | TEXT | NOT NULL | AES-256-GCM encrypted answer |
| answer_hmac | CHAR(64) | NOT NULL | Keyed hash of the answer |
| created_at | DATETIME | NOT NULL | Creation time |

### 11.3.5 ai_matches

Suggested pairs.

| Column | Type | Constraints | Description |
|---|---|---|---|
| match_id | INT | PK, auto increment | Match number |
| lost_item_id | INT | NOT NULL; FK to items.item_id; unique with found_item_id | Lost report |
| found_item_id | INT | NOT NULL; FK to items.item_id; unique with lost_item_id | Found report |
| image_score | DECIMAL(5,2) | NULL | 0 to 100, empty without photos |
| text_score | DECIMAL(5,2) | NOT NULL | 0 to 100 |
| location_score | DECIMAL(5,2) | NOT NULL | 0 to 100 |
| total_score | DECIMAL(5,2) | NOT NULL | Weighted total |
| distance_km | DECIMAL(7,2) | NULL | Distance if known |
| status | ENUM('potential','verified','locked','restricted','recovered') | NOT NULL; default 'potential' | Match state |
| created_at | DATETIME | NOT NULL | Match time |

### 11.3.6 verifications

Ownership attempts.

| Column | Type | Constraints | Description |
|---|---|---|---|
| verification_id | INT | PK, auto increment | Attempt number |
| match_id | INT | NOT NULL; FK to ai_matches.match_id; unique | Match |
| claimant_id | INT | NOT NULL; FK to users.user_id | User verifying |
| attempt_count | INT | NOT NULL; default 0 | Attempts used |
| max_attempts | INT | NOT NULL; default 1 | Attempts allowed |
| status | ENUM('pending','passed','failed','admin_cleared') | NOT NULL; default 'pending' | Result |
| challenge_json | TEXT | NOT NULL | Questions, options and correct answers |
| mcq_passed | TINYINT | NULL | 1 if choices correct |
| text_passed | TINYINT | NULL | 1 if text correct |
| started_at | DATETIME | NOT NULL | Start time |
| completed_at | DATETIME | NULL | Submit time |

### 11.3.7 messages

Chat messages.

| Column | Type | Constraints | Description |
|---|---|---|---|
| message_id | INT | PK, auto increment | Message number |
| match_id | INT | NOT NULL; FK to ai_matches.match_id | Match |
| sender_id | INT | NOT NULL; FK to users.user_id | Author |
| message_text | TEXT | NOT NULL | Message |
| sent_at | DATETIME | NOT NULL | Send time |

### 11.3.8 handovers

Meetup, receipt and reward.

| Column | Type | Constraints | Description |
|---|---|---|---|
| handover_id | INT | PK, auto increment | Handover number |
| match_id | INT | NOT NULL; FK to ai_matches.match_id; unique | Match |
| meetup_location | VARCHAR(255) | NULL | Chosen public point |
| proposed_by | INT | NULL; FK to users.user_id | User who chose it |
| status | ENUM('pending','completed','cancelled') | NOT NULL; default 'pending' | Handover state |
| reward_amount | DECIMAL(10,2) | NOT NULL; default 0.00 | Reward in rupees |
| reward_method | ENUM('none','upi','cash') | NOT NULL; default 'none' | None, UPI or cash |
| reward_upi | VARCHAR(100) | NULL | Receiving UPI ID |
| reward_utr | VARCHAR(64) | NULL | UPI reference |
| reward_status | ENUM('none','pending','paid') | NOT NULL; default 'none' | Reward state |
| confirmed_by | INT | NULL; FK to users.user_id | User confirming receipt |
| confirmed_at | DATETIME | NULL | Confirmation time |
| created_at | DATETIME | NOT NULL | Creation time |

### 11.3.9 admin_reviews

Reviews of failed claims.

| Column | Type | Constraints | Description |
|---|---|---|---|
| review_id | INT | PK, auto increment | Review number |
| verification_id | INT | NOT NULL; FK to verifications.verification_id | Failed attempt |
| admin_id | INT | NULL; FK to users.user_id | Deciding administrator |
| decision | ENUM('pending','restricted','cleared') | NOT NULL; default 'pending' | Outcome |
| reason | VARCHAR(255) | NOT NULL | Why it was opened |
| notes | TEXT | NULL | Decision notes |
| created_at | DATETIME | NOT NULL | Opened |
| decided_at | DATETIME | NULL | Decided |

### 11.3.10 audit_logs

Activity trail.

| Column | Type | Constraints | Description |
|---|---|---|---|
| log_id | INT | PK, auto increment | Entry number |
| user_id | INT | NULL; FK to users.user_id | Actor, empty for system |
| action | VARCHAR(60) | NOT NULL | Action code |
| details | TEXT | NOT NULL | Description |
| severity | ENUM('info','success','warning','danger') | NOT NULL; default 'info' | Level |
| ip_address | VARCHAR(45) | NULL | Client address |
| created_at | DATETIME | NOT NULL | Time |

### 11.3.11 password_resets

Reset codes.

| Column | Type | Constraints | Description |
|---|---|---|---|
| reset_id | INT | PK, auto increment | Request number |
| user_id | INT | NOT NULL; FK to users.user_id (cascade delete) | Account |
| otp_hash | VARCHAR(255) | NOT NULL | bcrypt hash of code |
| expires_at | DATETIME | NOT NULL | Expiry |
| used | TINYINT | NOT NULL; default 0 | 1 once used |
| attempts | INT | NOT NULL; default 0 | Wrong tries |
| created_at | DATETIME | NOT NULL | Request time |

### 11.3.12 notifications

In-app alerts.

| Column | Type | Constraints | Description |
|---|---|---|---|
| notification_id | INT | PK, auto increment | Alert number |
| user_id | INT | NOT NULL; FK to users.user_id (cascade delete) | Recipient |
| match_id | INT | NULL | Related match, not a foreign key |
| title | VARCHAR(150) | NOT NULL | Heading |
| message | TEXT | NOT NULL | Text |
| link_view | VARCHAR(30) | NOT NULL; default 'dashboard' | Screen to open |
| is_read | TINYINT | NOT NULL; default 0 | 1 once read |
| created_at | DATETIME | NOT NULL | Time |

### 11.3.13 cashback_rewards

Cashback requests.

| Column | Type | Constraints | Description |
|---|---|---|---|
| reward_id | INT | PK, auto increment | Request number |
| user_id | INT | NOT NULL; FK to users.user_id (cascade delete) | Finder |
| owner_id | INT | NULL; FK to users.user_id | Owner asked to pay |
| match_id | INT | NULL; FK to ai_matches.match_id | Related match |
| points_used | INT | NOT NULL | Points redeemed |
| rate_per_pt | DECIMAL(5,2) | NOT NULL | Rupees per point |
| tier_name | VARCHAR(20) | NOT NULL | Tier at request |
| amount_inr | DECIMAL(10,2) | NOT NULL | Amount |
| upi_id | VARCHAR(100) | NOT NULL | Receiving UPI ID |
| utr_ref | VARCHAR(64) | NULL | Payment reference |
| status | ENUM('pending','paid','rejected') | NOT NULL; default 'pending' | Request state |
| admin_id | INT | NULL; FK to users.user_id | Not set by current code |
| notes | TEXT | NULL | Decline reason |
| created_at | DATETIME | NOT NULL | Request time |
| paid_at | DATETIME | NULL | Payment time |

## 11.4 Relationships and Indexes

- A user has many reports; a report has photos and, if lost, four clues.
- A match joins one lost and one found report, and has at most one verification and one handover, and many messages.
- A failed verification creates an administrator review.

| Index | Table | Columns |
|---|---|---|
| idx_items_type_status | items | type, status |
| idx_items_user | items | user_id |
| idx_images_item | item_images | item_id |
| idx_messages_match | messages | match_id, message_id |
| idx_audit_created | audit_logs | created_at |
| idx_notifications_user | notifications | user_id, is_read, notification_id |
| idx_cashback_user | cashback_rewards | user_id, status |
| idx_cashback_owner | cashback_rewards | owner_id, status |

## 11.5 Design Notes

- **Clues** are in their own table and are not joined into public queries. They are encrypted because the quiz needs the original text. `answer_hmac` is stored but the current verification does not use it.
- **challenge_json** keeps the same options if the quiz is reopened. It also holds the answers in plain text (gap 3, section 7.4).
- **Scores** are stored with each match, so later code changes do not alter old results.
- **Trust points** are a running balance on `users`; there is no separate points ledger.
- The application also creates or alters a few reward columns at start-up, to upgrade older databases.
