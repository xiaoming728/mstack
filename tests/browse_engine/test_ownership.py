"""R-003: tab and session ownership across release, detach and daemon restart."""

import asyncio
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_daemon import PERSON, _daemon, _run, cmd, daemon, meta


def _open_page(d, owner="a"):
    [tab] = _run(d, meta(owner, "new_tab"))
    tid = tab["target_id"]
    d.cdp.pages[tid] = f"https://example.test/{tid}"
    d._record_event("Target.targetInfoChanged", {"targetInfo": d.cdp.info(tid)})
    return tid


def _restart(d):
    restored = _daemon(*d.cdp.pages.items())
    restored._load(set(restored.cdp.pages))
    return restored


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        runs = Path(__file__).resolve().parents[2] / ".worktrees/runs"
        runs.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=runs)))
        self.enterContext(patch.multiple(daemon, STATE=root / "state.json", LOG=str(root / "daemon.log")))
        self.enterContext(patch.dict(os.environ, BH_CDP_DENY="off", BH_TAB_MARKER="0"))

    def test_release_revokes_raw_session_and_auto_attached_descendants(self):
        d = _daemon(PERSON)
        [attached] = _run(d, cmd("a", "Target.attachToTarget", targetId=PERSON[0], flatten=True))
        root = attached["result"]["sessionId"]
        sessions = (root, "child", "grandchild")
        for parent, child in zip(sessions, sessions[1:]):
            info = {"type": "iframe", "targetId": f"frame-{child}"}
            d._record_event("Target.attachedToTarget", {"sessionId": child, "targetInfo": info}, parent)
        writes = [{**cmd("a"), "session_id": sid} for sid in sessions]
        self.assertEqual(_run(d, *writes), [{"result": {}}] * 3)
        released, taken, _ = _run(
            d,
            meta("a", "release_tabs"),
            meta("b", "switch_tab", target_id=PERSON[0]),
            meta("a", "drain_events"),
        )
        self.assertTrue(released["released"])
        self.assertEqual(taken["target_id"], PERSON[0])
        for sid in sessions:
            d._record_event("Network.requestWillBeSent", {"requestId": sid}, sid)
        for reply in _run(d, *writes):
            self.assertIn("error", reply)
        self.assertEqual(d.cdp.sent("Input.insertText"), list(sessions))
        self.assertEqual(_run(d, meta("a", "drain_events")), [{"events": []}])

    def test_page_close_checks_explicit_session_even_when_current_tab_is_ours(self):
        d = _daemon(PERSON)
        borrowed, current = _run(d, meta("a", "switch_tab", target_id=PERSON[0]), meta("a", "new_tab"))
        self.assertNotEqual(current["target_id"], PERSON[0])
        [reply] = _run(d, {**cmd("a", "Page.close"), "session_id": borrowed["session_id"]})
        self.assertIn("error", reply)
        self.assertEqual(d.cdp.sent("Page.close"), [])

    def test_marked_pages_survive_two_restarts_and_release(self):
        d = _daemon(PERSON)
        marks = {}
        for mark in ("deliverable", "handoff"):
            tid = _open_page(d)
            marks[tid] = mark
            _run(d, meta("a", "mark_tab", target_id=tid, mark=mark))
        d = _restart(_restart(d))
        tabs, released = _run(d, meta("a", "tabs"), meta("a", "release_tabs"))
        self.assertEqual({t["targetId"]: t["mark"] for t in tabs["tabs"] if t["owner"] == "you"}, marks)
        self.assertTrue(released["released"])
        self.assertEqual(set(d.cdp.pages), {PERSON[0], *marks})

    def test_windows_transient_state_file_lock_does_not_lose_marks(self):
        d = _daemon()
        tid = _open_page(d)
        replace = os.replace
        attempts = []

        def locked_once(source, target):
            attempts.append(target)
            if len(attempts) == 1:
                raise PermissionError("temporarily in use")
            return replace(source, target)

        with patch.object(daemon.paths.sys, "platform", "win32"), patch.object(os, "replace", locked_once):
            _run(d, meta("a", "mark_tab", target_id=tid, mark="handoff"))
        self.assertEqual(_restart(d).owners["a"].marks, {tid: "handoff"})

    def test_missing_current_tab_after_restart_stops_first_write(self):
        d = _daemon()
        _open_page(d)
        missing = _open_page(d)
        del d.cdp.pages[missing]
        d = _restart(d)
        [reply] = _run(d, cmd("a"))
        self.assertIn(f"tab-closed: your tab {missing}", reply["error"])
        self.assertEqual(d.cdp.sent("Input.insertText"), [])

    def test_raw_detach_and_session_only_event_both_revoke_and_reattach(self):
        d = _daemon()
        [tab] = _run(d, meta("a", "new_tab"))
        old = tab["session_id"]
        detached, rejected, fresh = _run(
            d,
            cmd("a", "Target.detachFromTarget", sessionId=old),
            {**cmd("a"), "session_id": old},
            meta("a", "session"),
        )
        self.assertIn("result", detached)
        self.assertIn("error", rejected)
        sid = fresh["session_id"]
        self.assertNotEqual(sid, old)
        d._record_event("Target.detachedFromTarget", {"sessionId": sid})
        rejected, sent = _run(d, {**cmd("a"), "session_id": sid}, cmd("a"))
        self.assertIn("error", rejected)
        self.assertIn("result", sent)
        [new] = d.cdp.sent("Input.insertText")
        self.assertNotIn(new, (old, sid))
        self.assertEqual(d.cdp.tab_of(new), tab["target_id"])

    def test_late_dialog_close_does_not_clear_new_dialog(self):
        d = _daemon()
        first, second = _run(d, meta("a", "new_tab"), meta("a", "new_tab"))
        for tab in (first, second):
            d._record_event("Page.javascriptDialogOpening", {"message": tab["target_id"]}, tab["session_id"])
        d._record_event("Page.javascriptDialogClosed", {}, first["session_id"])
        [pending] = _run(d, meta("a", "pending_dialog"))
        self.assertEqual(pending["dialog"], {"message": second["target_id"]})

    def test_raw_create_reserves_tab_until_creator_releases_it(self):
        d = _daemon(PERSON)
        [created] = _run(d, cmd("a", "Target.createTarget", url="https://example.test/"))
        tid = created["result"]["targetId"]
        other, released = _run(d, meta("b", "switch_tab", target_id=tid), meta("a", "release_tabs"))
        self.assertTrue(other["error"].startswith("tab-taken:"))
        self.assertTrue(released["released"])
        self.assertEqual(list(d.cdp.pages.items()), [PERSON])

    def test_temporary_blank_closes_but_cannot_replace_last_real_page(self):
        d = _daemon()
        real = _open_page(d)
        [blank] = _run(d, meta("a", "new_tab"))
        d._record_event("Target.targetCreated", {"targetInfo": d.cdp.info(blank["target_id"])})
        [released] = _run(d, meta("a", "release_tabs"))
        self.assertTrue(released["released"])
        self.assertNotIn(blank["target_id"], d.cdp.pages)
        self.assertEqual(list(d.cdp.pages), [real])

    def test_close_failure_does_not_report_release(self):
        for failure in (RuntimeError("close failed"), {"success": False}):
            with self.subTest(failure=failure):
                d = _daemon(PERSON)
                tid = _open_page(d)
                send = d.cdp.send_raw

                async def fail_close(method, params=None, session_id=None):
                    if method != "Target.closeTarget":
                        return await send(method, params, session_id)
                    if isinstance(failure, Exception):
                        raise failure
                    return failure

                d.cdp.send_raw = fail_close
                [reply] = _run(d, meta("a", "release_tabs"))
                self.assertIn("error", reply)
                self.assertFalse(reply.get("released"))
                self.assertIn(tid, d.cdp.pages)

    def test_simultaneous_releases_keep_exactly_one_real_page(self):
        d = _daemon()
        pages = {_open_page(d, owner) for owner in ("a", "b")}
        send = d.cdp.send_raw

        async def yield_before_close(method, params=None, session_id=None):
            if method == "Target.closeTarget":
                await asyncio.sleep(0)
            return await send(method, params, session_id)

        async def release_both():
            return await asyncio.gather(*(d.handle(meta(owner, "release_tabs")) for owner in ("a", "b")))

        d.cdp.send_raw = yield_before_close
        self.assertEqual(asyncio.run(release_both()), [{"released": True}] * 2)
        self.assertEqual(len(pages.intersection(d.cdp.pages)), 1)
        self.assertEqual(d.tab_owner, {})
