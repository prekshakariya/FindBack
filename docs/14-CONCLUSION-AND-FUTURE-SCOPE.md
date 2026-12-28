# 14. Conclusion and Future Scope

## 14.1 Summary

FindBack is a working local web application that takes an item from report to recovery: matching, private verification, chat, handover, rewards and administrator oversight.

## 14.2 Objectives Achieved

| Objective (section 2.2) | Result | Covered in |
|---|---|---|
| 1. Reporting | Achieved | 6.4, 12 |
| 2. Automatic matching | Achieved; accuracy not measured | 6.9 |
| 3. Private ownership check | Partly achieved; see gaps 1 and 3 | 6.5, 7.4 |
| 4. Chat and handover | Achieved | 6.6 |
| 5. Trust points and rewards | Achieved; payments not verified | 6.7 |
| 6. Administrator review and audit | Achieved | 6.8, 13 |

## 14.3 Testing and Quality Assurance

**Approach:** integration tests call the API against a real database that is rebuilt for each test. They focus on the areas where a bug would cause most harm: access control, verification, chat locking, recovery points and cashback refunds.

**Tools:** pytest, Flask test client, pytest-cov.

**Result:** 14 tests passed; line coverage of `app.py` was 47%.

```text
============================== 14 passed ===============================
app.py     816 statements     434 missed     47%
```

**Run:** `cd backend && python -m pytest` (see README).

**Not covered:** photo upload and image scoring, password reset, email sending, notifications, most administrator lists, and the browser code. Screens in section 12 were captured by driving the application in a browser, which is not an automated test. There is no matching-quality evaluation (section 6.9).

## 14.4 Limitations

- The security gaps and defects in sections 7.4 and 7.5
- Matching weights and threshold are untuned
- Location list centres on Ahmedabad
- No mobile app, exports, report filters or loading indicators
- Payment references are not verified
- Not deployed

## 14.5 Future Scope

1. Have the finder or a custodian confirm clues against the physical item.
2. Remove the on-screen reset code, encrypt challenge answers, add login rate limiting.
3. Collect labelled pairs, measure precision and recall, compare with a text-only baseline, then tune.
4. Try pretrained image embeddings.
5. Split `app.py` into modules and move matching to a background job.
6. Add CSV export, filters and a mobile client.

## 14.6 Key Learnings

**TO FILL by the team.** Write two or three points from your own experience of building the project.
