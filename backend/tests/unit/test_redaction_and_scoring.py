from app.evaluators.base import verdict


def test_verdict_detail_is_bounded_to_200_characters():
    assert len(verdict("x", True, "d" * 500).detail) == 200
