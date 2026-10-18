"""Server-owned limits that end abandoned or overlong live calls."""

import asyncio

import pytest

from app.core.config import Settings
from app.services.live.pipecat import limits as mira_pipecat
from app.services.live.pipecat.limits import LiveCallLimits


def _limits(events: list, ended: list, **overrides) -> LiveCallLimits:
    async def send(event):
        events.append(event)

    async def end_call():
        ended.append(True)

    options = {"idle_timeout_secs": 0.2, "max_duration_secs": 60, "poll_secs": 0.01}
    options.update(overrides)
    return LiveCallLimits(session_id="limits", send_event=send, end_call=end_call, **options)


@pytest.mark.asyncio
async def test_idle_call_is_warned_then_ended_with_a_reason(monkeypatch):
    monkeypatch.setattr(mira_pipecat, "CALL_IDLE_WARNING_SECS", 0.1)
    events, ended = [], []
    limits = _limits(events, ended)
    limits.start()
    await asyncio.sleep(0.4)

    assert [e["type"] for e in events] == ["session_idle_warning", "session_ended"]
    assert events[1]["reason"] == "idle"
    assert "ohne Sprechen beendet" in events[1]["message"]
    assert ended == [True]
    assert limits.ended_reason == "idle"


@pytest.mark.asyncio
async def test_learner_activity_keeps_the_call_open(monkeypatch):
    monkeypatch.setattr(mira_pipecat, "CALL_IDLE_WARNING_SECS", 0.05)
    events, ended = [], []
    limits = _limits(events, ended)
    limits.start()
    for _ in range(6):
        await asyncio.sleep(0.07)
        limits.touch()
    limits.stop()

    assert ended == []
    assert all(e["type"] != "session_ended" for e in events)


@pytest.mark.asyncio
async def test_no_idle_warning_while_mira_is_speaking(monkeypatch):
    monkeypatch.setattr(mira_pipecat, "CALL_IDLE_WARNING_SECS", 0.1)
    events, ended = [], []
    limits = _limits(events, ended, idle_timeout_secs=0.1)
    limits.response_started()
    limits.start()
    await asyncio.sleep(0.25)
    assert events == [] and ended == []

    limits.response_finished()  # the idle clock starts once she has finished
    await asyncio.sleep(0.25)
    assert ended == [True]


@pytest.mark.asyncio
async def test_interrupted_or_lost_reply_end_does_not_disable_the_idle_limit(monkeypatch):
    monkeypatch.setattr(mira_pipecat, "CALL_IDLE_WARNING_SECS", 0.05)
    events, ended = [], []
    limits = _limits(events, ended, idle_timeout_secs=0.1)
    limits.on_response("start")
    limits.on_response("interrupted")  # learner barged in; no "done" will follow
    limits.start()
    await asyncio.sleep(0.3)
    assert ended == [True]

    monkeypatch.setattr(mira_pipecat, "CALL_REPLY_MAX_SECS", 0.1)
    events, ended = [], []
    stuck = _limits(events, ended, idle_timeout_secs=0.1)
    stuck.start()
    stuck.on_response("start")  # its end frame never arrives
    await asyncio.sleep(0.4)
    assert ended == [True]


@pytest.mark.asyncio
async def test_maximum_length_waits_for_mira_to_finish_her_reply(monkeypatch):
    monkeypatch.setattr(mira_pipecat, "CALL_MAX_DURATION_GRACE_SECS", 5)
    events, ended = [], []
    limits = _limits(events, ended, idle_timeout_secs=60, max_duration_secs=0.1)
    limits.response_started()
    limits.start()
    await asyncio.sleep(0.25)
    assert ended == []  # still speaking past the limit

    limits.response_finished()
    await asyncio.sleep(0.05)
    assert ended == [True]
    assert events[-1]["type"] == "session_ended"
    assert events[-1]["reason"] == "max_duration"


@pytest.mark.asyncio
async def test_closed_socket_does_not_prevent_ending_the_call():
    ended = []

    async def closed_socket(event):
        raise RuntimeError("socket closed")

    limits = LiveCallLimits(
        session_id="limits", send_event=closed_socket, end_call=lambda: ended.append(True),
        idle_timeout_secs=0.05, max_duration_secs=60, poll_secs=0.01,
    )
    limits.start()
    await asyncio.sleep(0.2)
    assert ended == [True]


def test_call_limits_default_to_three_idle_minutes_and_thirty_minutes_total():
    # Field defaults, so a developer's .env cannot change the result.
    assert Settings.model_fields["MIRA_CALL_IDLE_TIMEOUT_SECS"].default == 180
    assert Settings.model_fields["MIRA_CALL_MAX_DURATION_SECS"].default == 1800
