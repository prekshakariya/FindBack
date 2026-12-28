# 2. Project Definition

## 2.1 Problem Statement

Lost and found items are hard to reunite with their owners because reports are not searchable in one place, similar items must be compared by hand, and ownership claims are difficult to check without revealing the very details that prove them.

## 2.2 Objectives

1. Let users report lost and found items with a description, location and optional photo.
2. Suggest likely matches automatically from image, text and location similarity.
3. Protect ownership with private clues that are stored encrypted and checked in a single attempt.
4. Open private chat only after verification, and support handover at a public meetup point.
5. Recognise finders with trust points and optional rewards.
6. Give administrators a way to review failed claims and audit activity.

## 2.3 Scope

**In scope**

- Web application for reporting, matching, verification, chat and handover
- Trust points, cashback requests and a record of rewards paid by UPI or cash
- Administrator dashboard
- A landmark list focused on Ahmedabad

**Out of scope**

- Mobile application
- Payment processing: the system builds a UPI link and QR code, and users record the transaction reference themselves. No money passes through FindBack and no payment is confirmed with a bank.
- Legal proof of ownership
- Public deployment and integration with police or institutional systems

## 2.4 Assumptions and Constraints

- Users describe their items truthfully and have a modern browser with JavaScript.
- A MySQL or MariaDB server is available.
- The map preview and unknown place names need internet access (Google Maps, Nominatim).
- Image comparison uses hand-designed OpenCV features, not a trained model.
- The project runs on Flask's development server.

## 2.5 Deliverables

- Source code in `backend/` and `frontend/web/`
- Database schema with sample data
- Automated tests
- API specification and this report
