# 7. Features of the System

## 7.1 Features by User

| User | Features |
|---|---|
| Guest | Recent found items, registration, login, password reset |
| Owner | Lost report with four private clues, match scores, one-attempt verification, chat, meetup choice, optional reward, receipt confirmation, paying or declining cashback |
| Finder | Found report, match alerts, chat, meetup choice, trust points, UPI ID, cashback request |
| Administrator | Headline counts, failed-claim review, match, report and user lists, suspend users, close reports, audit log, cashback list |

## 7.2 Platform-Wide Features

- Automatic matching when a report is submitted
- Notifications, checked periodically by the browser
- Tracking ID for every report
- Landmark presets and map preview
- Audit trail of important actions

## 7.3 Security Features

| Area | What is done |
|---|---|
| Authentication | bcrypt password hashes, minimum 8 characters, session cleared and re-issued at login |
| Authorisation | Server checks role for admin routes and match ownership for verification, chat and handover |
| CSRF | Token required on every POST |
| SQL injection | Parameterised queries |
| Cross-site scripting | The client escapes values before inserting them as HTML |
| Private clues | AES-256-GCM encryption at rest; answers are never sent to the browser |
| Uploads | Files are re-encoded as JPEG with random names; 5 MB limit |
| Chat privacy | Email addresses are replaced with `[email hidden]` |
| Secrets | Read from `.env`, which is excluded from Git |

## 7.4 Known Security Gaps

**Serious**

1. **Ownership check is self-referential.** The claimant is compared with clues they typed in their own lost report. The found item and the finder never confirm them. Someone who files a convincing false lost report can pass.
2. **Reset code on screen.** When SMTP is not configured, `auth/forgot` returns the code in the response, so anyone can reset any account.
3. **Plain-text answers in the database.** `verifications.challenge_json` stores the correct answers unencrypted, which undoes the encryption of `item_private_clues`.
4. **Debug mode** is on when the app is started with `python app.py`.
5. **Fallback secrets** exist in the code if `FLASK_SECRET_KEY` or `FB_APP_KEY` are not set.

**Other**

6. No rate limit or lockout on login; `failed_logins` and `locked_until` are unused.
7. Photos can be fetched by ID without logging in.
8. `auth/forgot` reveals whether an email is registered.
9. The chat screen says phone numbers are masked, but only email addresses are.
10. The login window can fill in the sample passwords, including the administrator's.
11. The upload size is checked only after the server has received the file.
12. The clue decoys come from fixed lists, so a real answer written in a different style may stand out.

## 7.5 Known Functional Defects

- An invalid or oversized photo returns an error, but the report has already been saved without it. Submitting again creates a duplicate.
- Tracking IDs use a random four-digit number, so a collision makes a submission fail.
- The administrator's "Items recovered" counts reports, so one recovery counts as two.
