"""Tests for the parts where a bug would hurt most: access control, ownership verification and recovery."""
import json

import app as findback

CORRECT_TEXT = "Ahmedabad Metro card"


def solve_challenge(correct=True):
    row = findback.query("SELECT challenge_json FROM verifications WHERE match_id=1", one=True)
    ch = json.loads(row["challenge_json"])
    answers = ch["answers"] if correct else [(a + 1) % 4 for a in ch["answers"]]
    return {"match_id": 1, "answers": answers, "text_answer": CORRECT_TEXT}


def status_of_match():
    return findback.query("SELECT status FROM ai_matches WHERE match_id=1", one=True)["status"]


def test_clue_encryption_round_trip():
    assert findback.decrypt_clue(findback.encrypt_clue("Blue stripes")) == "Blue stripes"


def test_cashback_tier_boundaries():
    tiers = [findback.cashback_tier(p)["tier"] for p in (49, 50, 149, 150, 299, 300)]
    assert tiers == ["Locked", "Bronze", "Bronze", "Silver", "Silver", "Gold"]


def test_post_without_csrf_token_is_rejected(anon):
    res = anon.http.post("/api?r=auth/login", json={"email": "a@b.c", "password": "x"})
    assert res.status_code == 403


def test_wrong_password_is_rejected(anon):
    res = anon.post("auth/login", json={"email": "prem@example.com", "password": "wrong-password"})
    assert res.status_code == 401


def test_member_cannot_use_admin_routes(owner):
    assert owner.get("admin/overview").status_code == 403


def test_chat_is_locked_before_verification(owner):
    assert owner.get("chat/messages", match_id=1).status_code == 403


def test_finder_cannot_verify_ownership(finder):
    assert finder.post("verify/start", json={"match_id": 1}).status_code == 403


def test_challenge_response_does_not_include_answers(owner):
    body = owner.post("verify/start", json={"match_id": 1}).get_json()
    assert set(body["challenge"]) == {"mcq", "text"}


def test_failed_verification_locks_claim_and_opens_review(owner):
    owner.post("verify/start", json={"match_id": 1})
    res = owner.post("verify/submit", json=solve_challenge(correct=False))
    assert res.status_code == 403
    assert status_of_match() == "locked"
    review = findback.query("SELECT decision FROM admin_reviews", one=True)
    assert review["decision"] == "pending"
    assert owner.post("verify/start", json={"match_id": 1}).status_code == 403


def test_admin_can_clear_a_locked_claim(owner, admin):
    owner.post("verify/start", json={"match_id": 1})
    owner.post("verify/submit", json=solve_challenge(correct=False))
    review_id = admin.get("admin/reviews").get_json()["reviews"][0]["review_id"]
    res = admin.post("admin/review", json={"review_id": review_id, "decision": "cleared", "notes": "Checked ID"})
    assert res.status_code == 200
    assert owner.get("chat/messages", match_id=1).status_code == 200


def test_successful_recovery_awards_points_once(owner, finder):
    owner.post("verify/start", json={"match_id": 1})
    assert owner.post("verify/submit", json=solve_challenge()).get_json()["passed"] is True
    assert finder.post("handover/confirm", json={"match_id": 1}).status_code == 403
    assert owner.post("handover/confirm", json={"match_id": 1}).status_code == 200
    assert owner.post("handover/confirm", json={"match_id": 1}).status_code == 400
    points = findback.query("SELECT trust_points FROM users WHERE user_id=2", one=True)["trust_points"]
    assert points == 50
    assert status_of_match() == "recovered"


def test_email_addresses_are_masked_in_chat(owner, finder):
    owner.post("verify/start", json={"match_id": 1})
    owner.post("verify/submit", json=solve_challenge())
    assert owner.post("chat/send", json={"match_id": 1, "text": "mail me at a@b.com"}).get_json()["masked"]
    messages = finder.get("chat/messages", match_id=1).get_json()["messages"]
    assert messages[0]["text"] == "mail me at [email hidden]"


def test_lost_report_needs_four_different_clues(owner):
    form = {"item_name": "Bag", "category": "Bag", "description": "Blue bag", "location": "Law Garden",
            "clue1": "same", "clue2": "same", "clue3": "other", "clue4": "more"}
    assert owner.post("items/lost", data=form).status_code == 400


def test_declined_cashback_returns_the_points(owner, finder):
    owner.post("verify/start", json={"match_id": 1})
    owner.post("verify/submit", json=solve_challenge())
    owner.post("handover/confirm", json={"match_id": 1})
    claim = finder.post("cashback/claim", json={"points": 50, "upi_id": "prem@okbank", "match_id": 1}).get_json()
    assert claim["amount_inr"] == 25.0
    res = owner.post("cashback/owner_pay",
                     json={"reward_id": claim["reward_id"], "decision": "rejected", "notes": "Not agreed"})
    assert res.status_code == 200
    points = findback.query("SELECT trust_points FROM users WHERE user_id=2", one=True)["trust_points"]
    assert points == 50
