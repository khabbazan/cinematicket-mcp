"""This module provides tests for the review digest.

The following test cases are included:
    - test_success_digest_counts_audience_share_and_orders_samples
    - test_success_digest_ignores_empty_and_tiny_comments
"""

from cinematicket_mcp.services.reviews import digest

from tests.factory import read_fixture


def test_success_digest_counts_audience_share_and_orders_samples() -> None:
    """"""
    comments = read_fixture("comments_9490.json")["results"]
    result = digest({"count": 284, "comments": comments}, rate=3.86, rates_count=221)
    audience = sum(1 for c in comments if c["user_is_audience"])
    assert result["analysed_comments"] == len(comments)
    assert result["audience_comments"] == audience
    assert result["audience_share_pct"] == round(100 * audience / len(comments))
    assert result["total_comments"] == 284 and result["rate"] == 3.86
    votes = [s["likes"] + s["dislikes"] for s in result["audience_samples"]]
    assert votes == sorted(votes, reverse=True)
    assert "data" in result["instruction"] and "نقاط ضعف" in result["instruction"]


def test_success_digest_ignores_empty_and_tiny_comments() -> None:
    """"""
    comments = [{"text": "ok", "user_is_audience": True}, {"text": "", "user_is_audience": False}]
    result = digest({"count": 2, "comments": comments}, rate=None, rates_count=None)
    assert result["audience_samples"] == [] and result["other_samples"] == []
    assert result["audience_comments"] == 1
