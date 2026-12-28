# 10. UML Diagrams

## 10.1 Class Diagram (Domain Types)

![Class diagram](diagrams/class-diagram.png)

The backend is written with plain functions, so this shows domain types and their relationships, not Python classes. Unlike the ER diagram in section 11, it shows concepts and enumerations and leaves out keys and supporting tables such as resets, notifications and logs.

## 10.2 Use Case Diagram

![Use case diagram](diagrams/use-case.png)

"Owner" and "Finder" mean the two sides of a match; see section 8.1.

## 10.3 Sequence: Report and Match

![Report and match sequence](diagrams/sequence-report-match.png)

How a report is stored and compared (sections 6.4 and 6.9).

## 10.4 Sequence: Ownership Verification

![Verification sequence](diagrams/sequence-verification.png)

The most critical flow, including failure and administrator review (section 6.5).

## 10.5 Sequence: Handover

![Handover sequence](diagrams/sequence-handover.png)

From first message to recovery (section 6.6).

## 10.6 Activity: Item Recovery

![Recovery activity diagram](diagrams/activity-recovery.png)

The full business workflow with its decisions.
