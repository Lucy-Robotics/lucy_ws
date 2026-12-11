"""Tests for keeping slow status probes off the launcher's UI thread.

Readiness checks come from launcher_config.json as arbitrary shell, and core's
takes seconds (a shell probe behind a Pixi activation). Running them between getch()
calls freezes the TUI for the length of the slowest probe: a keypress lands only
once every probe has returned.
"""

import threading
import time

import pytest

from launcher import StatusPoller


class FakeState:
    """Stands in for LauncherState with a probe of controllable duration."""

    def __init__(self, probe_seconds=0.0):
        self.probe_seconds = probe_seconds
        self.probes = 0
        self.probe_threads = []

    def probe_snapshot(self):
        self.probes += 1
        self.probe_threads.append(threading.current_thread())
        time.sleep(self.probe_seconds)
        return {"core": {"probes": self.probes}}


def _wait_for(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_probes_run_off_the_calling_thread():
    state = FakeState(probe_seconds=0.2)
    poller = StatusPoller(state, interval=0.05)
    try:
        assert _wait_for(lambda: poller.take() is not None)
        assert all(t is not threading.current_thread() for t in state.probe_threads)
    finally:
        poller.stop()


def test_take_does_not_block_on_a_slow_probe():
    """The UI calls take() every frame; a probe in flight must not stall it."""
    state = FakeState(probe_seconds=30.0)
    poller = StatusPoller(state, interval=0.05)
    try:
        started = time.time()
        for _ in range(50):
            poller.take()
        assert time.time() - started < 1.0
    finally:
        poller.stop()


def test_snapshot_is_consumed_once():
    state = FakeState()
    poller = StatusPoller(state, interval=0.05)
    try:
        assert _wait_for(lambda: poller.take() is not None)
        assert poller.take() is None
    finally:
        poller.stop()


def test_request_refresh_discards_a_probe_started_before_it():
    """apply_changes() sets packages optimistically; a snapshot describing the
    world before that change would roll the display back to the old state."""
    state = FakeState(probe_seconds=0.3)
    poller = StatusPoller(state, interval=30.0)
    try:
        assert _wait_for(lambda: state.probes == 1)
        poller.request_refresh()
        time.sleep(0.5)
        stale, fresh = None, None
        for _ in range(200):
            got = poller.take()
            if got is not None:
                stale, fresh = fresh, got
            time.sleep(0.01)
        assert stale is None, "a snapshot from before request_refresh() was served"
        assert fresh is not None and fresh["core"]["probes"] > 1
    finally:
        poller.stop()


def test_idle_interval_stops_probing():
    state = FakeState()
    poller = StatusPoller(state, interval=0.05)
    try:
        assert _wait_for(lambda: state.probes >= 2)
        poller.set_interval(None)
        assert _wait_for(lambda: True)
        time.sleep(0.3)
        settled = state.probes
        time.sleep(0.5)
        assert state.probes == settled
        poller.request_refresh()
        assert _wait_for(lambda: state.probes > settled)
    finally:
        poller.stop()


def test_exit_prompt_survives_a_redraw_tick():
    """The prompt is loop state, not a blocking read.

    The loop repaints on a sub-second tick so live statuses stay current. A
    prompt that only existed between one getch() and the next was wiped by the
    following repaint, long before it could be read, let alone answered."""
    from launcher import confirm_exit_action

    assert confirm_exit_action(ord("y")) == "confirm"
    assert confirm_exit_action(ord("Y")) == "confirm"


def test_exit_prompt_stands_while_navigating():
    """Answering must stay possible after the selection moves under the prompt."""
    curses = pytest.importorskip("curses")

    from launcher import confirm_exit_action

    assert confirm_exit_action(curses.KEY_UP) == "keep"
    assert confirm_exit_action(curses.KEY_DOWN) == "keep"


def test_exit_prompt_is_dismissed_by_anything_else():
    """No stray keystroke may confirm a teardown of the running stack."""
    pytest.importorskip("curses")

    from launcher import confirm_exit_action

    for key in (ord("n"), ord("N"), 27, ord(" "), ord("\n"), ord("q"), ord("x"), -1):
        assert confirm_exit_action(key) == "dismiss", f"key {key!r} did not dismiss"
