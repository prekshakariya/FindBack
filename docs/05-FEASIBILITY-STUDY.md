# 5. Feasibility Study

## 5.1 Technical Feasibility

The system uses mature open-source libraries and runs on one machine. A working version with automated tests exists, which shows that the design can be built. Matching quality on real data has not been measured (section 6.9).

## 5.2 Economic Feasibility

All libraries and the database are free and open source, and local development has no running cost. A public deployment would add hosting, a domain and an email service. Map and geocoding services have usage policies that must be checked before real use.

## 5.3 Operational Feasibility

Reporting uses ordinary web forms. Administrators only act when a verification fails. The main operational risk is that the service is useful only if both finders and owners use it, so a campus is a sensible first setting.

## 5.4 Schedule Feasibility

| Phase | Work | Dates |
|---|---|---|
| 1 | Requirements and design | **TO FILL** |
| 2 | Database and user accounts | **TO FILL** |
| 3 | Reporting and matching | **TO FILL** |
| 4 | Verification, chat and handover | **TO FILL** |
| 5 | Rewards and administrator dashboard | **TO FILL** |
| 6 | Testing and documentation | **TO FILL** |

## 5.5 Legal and Ethical Feasibility

- The system stores names, emails, phone numbers, UPI IDs, locations, photos, chat messages and IP addresses. A real deployment needs a privacy notice, consent, a retention period and a way to delete data, in line with India's data protection law.
- Photos of documents can expose identity details. Users should be told to cover them.
- A match is only a suggestion, and the interface says so.
- Rewards are optional and paid directly between users.

## 5.6 Risks and Mitigation

| Risk | Mitigation | Status |
|---|---|---|
| False claim of ownership | One-attempt clue check, administrator review | Partly addressed (section 7.4) |
| Wrong match suggestions | Show score breakdown; matching never unlocks chat | Implemented |
| Leak of private clues | Encryption at rest | Partly addressed (section 7.4) |
| Unsafe meeting | Fixed list of public meetup points | Implemented |
| Account guessing | Login rate limiting | Planned |

## 5.7 Conclusion

The project is feasible to build and demonstrate as a local academic system. It is not yet ready for public use; the security items in section 7.4 come first.
