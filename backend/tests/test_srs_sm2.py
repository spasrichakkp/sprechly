"""SM-2 review scheduling of the Karten."""

from datetime import date, timedelta
from types import SimpleNamespace

from app.services.srs.sm2 import MIN_EASE_FACTOR, sm2_update


def card(**fields):
    return SimpleNamespace(**{"repetitions": 0, "interval": 0, "ease_factor": 2.5, "next_review": None, **fields})


def test_correct_reviews_lengthen_the_interval_1_6_then_by_the_ease_factor():
    c = card()
    sm2_update(c, 4)
    assert (c.repetitions, c.interval) == (1, 1)
    sm2_update(c, 4)
    assert (c.repetitions, c.interval) == (2, 6)
    sm2_update(c, 5)
    assert c.repetitions == 3 and c.interval == round(6 * 2.5)
    assert c.next_review == date.today() + timedelta(days=c.interval)


def test_a_failed_review_restarts_the_card_and_lowers_the_ease_but_not_below_the_minimum():
    c = card(repetitions=5, interval=40, ease_factor=1.35)
    sm2_update(c, 1)
    assert (c.repetitions, c.interval) == (0, 1)
    assert c.ease_factor == MIN_EASE_FACTOR
    assert c.next_review == date.today() + timedelta(days=1)
