# 12. GUI Design

## 12.1 Approach

These are screenshots of the running application with sample data. Each role sees its own menu. The application has no dedicated loading indicators; this is listed in section 14.4.

## 12.2 Screens

### 12.2.1 Home

![Home](screens/home.png)

- **Who and why:** Guest and members. Entry point and recent found items.
- **Main elements:** Hero buttons, how-it-works cards, recent found reports.
- **States and validation:** Feed shows the latest open found items; report buttons ask a guest to log in.
- **Endpoints:** GET public/feed, auth/me.

### 12.2.2 Login

![Login](screens/login-error.png)

![Login, second state](screens/register.png)

- **Who and why:** Guest. Log in or create an account.
- **Main elements:** Tabs for user login, administrator and register; password reset link.
- **States and validation:** Wrong credentials show a message under the button. Second image: registration form.
- **Endpoints:** POST auth/login, auth/register, auth/forgot, auth/reset.

### 12.2.3 Dashboard: new member

![Dashboard: new member](screens/dashboard-empty.png)

- **Who and why:** Member. First visit.
- **Main elements:** Four counters, matches panel, report table.
- **States and validation:** Empty state with messages in place of matches and reports.
- **Endpoints:** GET dashboard.

### 12.2.4 Dashboard: owner

![Dashboard: owner](screens/dashboard-owner.png)

- **Who and why:** Owner. Track own reports and matches.
- **Main elements:** Counters, loyalty cashback card, match cards, history table.
- **States and validation:** A match shows its score and state.
- **Endpoints:** GET dashboard, notifications.

### 12.2.5 Report lost item

![Report lost item](screens/report-lost.png)

![Report lost item, second state](screens/report-lost-invalid.png)

- **Who and why:** Member (lost reporter). Record a lost item.
- **Main elements:** Public fields, location and map, photo, private clue vault.
- **States and validation:** Second image: submitting an incomplete form shows an error. Map preview is blank in these captures because it needs internet access.
- **Endpoints:** GET meta; POST items/lost.

### 12.2.6 Report found item

![Report found item](screens/report-found.png)

- **Who and why:** Member (found reporter). Record a found item.
- **Main elements:** Public fields, location, photo.
- **States and validation:** Required fields are checked before saving; see section 7.5 for the photo defect.
- **Endpoints:** GET meta; POST items/found.

### 12.2.7 Match and score breakdown

![Match and score breakdown](screens/matches.png)

- **Who and why:** Both sides. Compare a suggested pair.
- **Main elements:** Overall score, both reports, weighted breakdown, verification button.
- **States and validation:** The finder identity stays masked until verification.
- **Endpoints:** GET matches.

### 12.2.8 Ownership verification

![Ownership verification](screens/verification-quiz.png)

![Ownership verification, second state](screens/verification-incomplete.png)

- **Who and why:** Owner. Prove private knowledge.
- **Main elements:** Warning, three multiple-choice questions, one text question.
- **States and validation:** Second image: missing answers are rejected. A browser confirmation box (not captured) asks before the single attempt is used.
- **Endpoints:** POST verify/start, verify/submit.

### 12.2.9 Claim locked

![Claim locked](screens/verification-locked.png)

- **Who and why:** Owner. Result of a failed attempt.
- **Main elements:** Locked badge and message.
- **States and validation:** The claim cannot be retried.
- **Endpoints:** GET matches.

### 12.2.10 Chat locked

![Chat locked](screens/chat-locked.png)

- **Who and why:** Member. Explain why chat is unavailable.
- **Main elements:** Lock message and link to verification.
- **States and validation:** Shown when no match is unlocked.
- **Endpoints:** GET matches.

### 12.2.11 Chat and handover

![Chat and handover](screens/chat-empty.png)

![Chat and handover, second state](screens/chat-handover.png)

- **Who and why:** Both sides. Agree and complete the handover.
- **Main elements:** Messages, meetup list, optional reward, confirm button.
- **States and validation:** First image: no messages yet. Second: conversation with an email address hidden and a meetup chosen.
- **Endpoints:** GET chat/messages, handover/upi_qr; POST chat/send, handover/meetup, handover/reward, handover/confirm.

### 12.2.12 Recovered

![Recovered](screens/chat-recovered.png)

- **Who and why:** Both sides. Completed handover.
- **Main elements:** Recovered badge, disabled inputs.
- **States and validation:** Chat is closed. Confirmation uses a browser dialog.
- **Endpoints:** GET chat/messages.

### 12.2.13 Finder dashboard

![Finder dashboard](screens/dashboard-finder.png)

![Finder dashboard, second state](screens/cashback-claim.png)

- **Who and why:** Finder. See points and claim cashback.
- **Main elements:** Cashback card, UPI ID, claim window.
- **States and validation:** The claim button is available from 50 points with an eligible match.
- **Endpoints:** GET cashback/summary; POST cashback/upi, cashback/claim.

### 12.2.14 Cashback request to owner

![Cashback request to owner](screens/dashboard-cashback-request.png)

- **Who and why:** Owner. Pay or decline a request.
- **Main elements:** Request table with approve button.
- **States and validation:** A UTR is required to mark paid and a reason to decline.
- **Endpoints:** POST cashback/owner_pay.

### 12.2.15 Admin: flagged claims

![Admin: flagged claims](screens/admin-reviews.png)

![Admin: flagged claims, second state](screens/admin-decision.png)

- **Who and why:** Administrator. Decide failed claims.
- **Main elements:** Counters, tabs, review table, decision window.
- **States and validation:** Second image: notes are mandatory before confirming.
- **Endpoints:** GET admin/overview, admin/reviews; POST admin/review.

### 12.2.16 Admin: matches and reports

![Admin: matches and reports](screens/admin-matches.png)

![Admin: matches and reports, second state](screens/admin-items.png)

- **Who and why:** Administrator. Inspect matches and reports.
- **Main elements:** Score table and report table.
- **States and validation:** Recovered reports have no action.
- **Endpoints:** GET admin/matches, admin/items; POST admin/item_status.

### 12.2.17 Admin: users and audit

![Admin: users and audit](screens/admin-users.png)

![Admin: users and audit, second state](screens/admin-audit.png)

- **Who and why:** Administrator. Control accounts and review activity.
- **Main elements:** User table with suspend button, audit list.
- **States and validation:** Suspending asks for confirmation; administrators cannot be suspended.
- **Endpoints:** GET admin/users, admin/audit; POST admin/user_status.

### 12.2.18 Admin: cashback

![Admin: cashback](screens/admin-cashback.png)

- **Who and why:** Administrator. Monitor cashback requests.
- **Main elements:** Request table.
- **States and validation:** View only.
- **Endpoints:** GET admin/cashback.
