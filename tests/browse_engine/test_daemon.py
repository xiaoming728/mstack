"""R-003. Adapted from Browser Use v0.1.16 tests/unit/test_daemon.py.
Copyright (c) 2026 Browser Use. See skills/browse/scripts/browser_harness/LICENSE.
"""

import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/browse/scripts"))
from browser_harness import daemon


class _Browser:
    """A fake browser: pages by target id, sessions, and every CDP call it received."""

    def __init__(self, *pages):
        self.calls = []  # (method, params, session_id)
        self.pages = dict(pages)  # target_id -> url
        self.stale = set()  # sessions Chrome no longer knows
        self.fail = {}  # method -> exception raised once
        self.n = 0

    def info(self, tid):
        return {"targetId": tid, "type": "page", "url": self.pages[tid], "title": tid}

    async def send_raw(self, method, params=None, session_id=None):
        params = params or {}
        self.calls.append((method, params, session_id))
        if session_id in self.stale:
            raise RuntimeError("{'code': -32001, 'message': 'Session with given id not found'}")
        if method in self.fail:
            raise self.fail.pop(method)
        tid = params.get("targetId")
        if method in ("Target.getTargetInfo", "Target.attachToTarget") and tid not in self.pages:
            raise RuntimeError("No target with given id found")
        if method == "Target.getTargets":
            return {"targetInfos": [self.info(t) for t in self.pages]}
        if method == "Target.getTargetInfo":
            return {"targetInfo": self.info(tid)}
        if method == "Target.createTarget":
            self.n += 1
            self.pages[f"tab-{self.n}"] = params["url"]
            return {"targetId": f"tab-{self.n}"}
        if method == "Target.attachToTarget":
            self.n += 1
            return {"sessionId": f"s{self.n}-{tid}"}
        if method == "Target.attachToBrowserTarget":
            return {"sessionId": "browser-session"}
        if method == "Target.closeTarget":
            self.pages.pop(tid, None)
        if method == "Target.detachFromTarget":
            self.stale.add(params["sessionId"])
        return {}

    def sent(self, method):
        return [s for m, _p, s in self.calls if m == method]

    def tab_of(self, session):
        return session.split("-", 1)[1]


def _daemon(*pages):
    d = daemon.Daemon()
    d.cdp = _Browser(*pages)
    d.info = {t: d.cdp.info(t) for t in d.cdp.pages}
    return d


def _run(d, *reqs):
    async def go():
        return [await d.handle(r) for r in reqs]

    return asyncio.run(go())


def _idle():
    """A last-seen time just past OWNER_IDLE: idle, but far from OWNER_FORGET."""
    return time.time() - daemon.OWNER_IDLE - 1


def cmd(owner, method="Input.insertText", **params):
    return {"owner": owner, "method": method, "params": params or {"text": "x"}}


def meta(owner, kind, **fields):
    return {"owner": owner, "meta": kind, **fields}


PERSON = ("person-tab", "https://mail.example/")


# --- owners and their tabs ---


def _frames(d, *frames):
    """Iframe targets as Chrome reports them: (target id, url, parent frame id or None)."""
    for tid, url, parent in frames:
        d.cdp.pages[tid] = url  # attachable in the fake browser
        d.info[tid] = {
            "targetId": tid,
            "type": "iframe",
            "url": url,
            **({"parentFrameId": parent} if parent else {}),
        }


class OwnerTests(unittest.TestCase):
    def setUp(self):
        runs = Path(__file__).resolve().parents[2] / ".worktrees/runs"
        runs.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=runs)
        self.addCleanup(folder.cleanup)
        daemon.STATE = Path(folder.name) / "state.json"
        daemon.LOG = str(Path(folder.name) / "daemon.log")
        os.environ["BH_CDP_DENY"] = "off"

    def test_fresh_owner_gets_its_own_background_tab_never_the_persons(self):
        """Flipped on purpose: the default daemon used to drive the person's first tab."""
        d = _daemon(PERSON)

        [r] = _run(d, cmd("a"))

        assert r == {"result": {}}
        assert [p for m, p, _s in d.cdp.calls if m == "Target.createTarget"] == [
            {"url": "about:blank", "background": True}
        ]
        assert [d.cdp.tab_of(s) for s in d.cdp.sent("Input.insertText")] == ["tab-1"]
        assert d.tab_owner == {"tab-1": "a"}

    def test_each_owner_drives_only_its_own_tab(self):
        d = _daemon(PERSON)

        _run(d, cmd("a"), cmd("b"), cmd("a"), cmd("b"))

        assert [d.cdp.tab_of(s) for s in d.cdp.sent("Input.insertText")] == ["tab-1", "tab-3", "tab-1", "tab-3"]
        assert d.tab_owner == {"tab-1": "a", "tab-3": "b"}

    def test_concurrent_first_commands_of_one_owner_open_one_tab(self):
        d = _daemon()

        async def go():
            return await asyncio.gather(d.handle(cmd("a")), d.handle(cmd("a")))

        asyncio.run(go())

        assert len(d.cdp.sent("Target.createTarget")) == 1
        assert len(d.cdp.sent("Target.attachToTarget")) == 1

    def test_switch_tab_takes_a_free_tab_in_the_background(self):
        d = _daemon(PERSON)

        [r] = _run(d, meta("a", "switch_tab", target_id="person-tab"))

        assert r["target_id"] == "person-tab" and d.tab_owner == {"person-tab": "a"}
        assert d.cdp.sent("Target.activateTarget") == []
        enabled = {m for m, _p, s in d.cdp.calls if s == r["session_id"] and m.endswith(".enable")}
        assert enabled == {"Page.enable", "DOM.enable", "Runtime.enable", "Network.enable"}

    def test_switch_tab_activates_only_when_asked(self):
        d = _daemon(PERSON)

        _run(d, meta("a", "switch_tab", target_id="person-tab", activate=True))

        assert [p for m, p, _s in d.cdp.calls if m == "Target.activateTarget"] == [{"targetId": "person-tab"}]

    def test_switch_to_another_owners_tab_is_tab_taken_and_attaches_nothing(self):
        d = _daemon(PERSON)
        _run(d, meta("a", "switch_tab", target_id="person-tab"))
        attaches = len(d.cdp.sent("Target.attachToTarget"))

        [r] = _run(d, meta("b", "switch_tab", target_id="person-tab"))

        assert r["error"].startswith("tab-taken: tab person-tab is driven by another agent. Nothing was sent.")
        assert len(d.cdp.sent("Target.attachToTarget")) == attaches
        assert d.tab_owner == {"person-tab": "a"}

    def test_tab_closed_during_a_switch_is_tab_closed_and_keeps_your_current_tab(self):
        """Found by the soak: c closes its tab while b's switch_tab awaits the tab info."""
        d = _daemon()
        _run(d, cmd("b"), cmd("c"))
        real = d.cdp.send_raw

        async def close_meanwhile(method, params=None, session_id=None):
            r = await real(method, params, session_id)
            if method == "Target.getTargetInfo" and params["targetId"] == "tab-3":
                d.cdp.pages.pop("tab-3")
                d._record_event("Target.targetDestroyed", {"targetId": "tab-3"})
            return r

        d.cdp.send_raw = close_meanwhile

        switched, after = _run(d, meta("b", "switch_tab", target_id="tab-3"), cmd("b"))

        assert switched["error"].startswith("tab-closed: your tab tab-3")
        assert d.owners["b"].current == "tab-1" and list(d.owners["b"].tabs) == ["tab-1"]
        assert after == {"result": {}} and d.tab_owner == {"tab-1": "b"}

    def test_tab_closed_right_after_attach_is_tab_closed_not_a_zombie(self):
        """Attach reply and targetDestroyed arrive in one read (an OAuth popup closing itself)."""
        d = _daemon(("popup", "https://login.example/"))
        _run(d, cmd("a"))
        real = d.cdp.send_raw

        async def attach_then_destroy(method, params=None, session_id=None):
            r = await real(method, params, session_id)
            if method == "Target.attachToTarget" and params["targetId"] == "popup":
                d.cdp.pages.pop("popup")
                d._record_event("Target.targetDestroyed", {"targetId": "popup"})
            return r

        d.cdp.send_raw = attach_then_destroy

        switched, after = _run(d, meta("a", "switch_tab", target_id="popup"), cmd("a", "Storage.clearCookies"))

        assert switched["error"].startswith("tab-closed: your tab popup")
        assert d.owners["a"].tabs.keys() == {"tab-1"} and d.owners["a"].current == "tab-1"
        assert [d.cdp.tab_of(s) for s in d.cdp.sent("Storage.clearCookies")] == ["tab-1"]

    def test_switch_tab_with_a_moved_url_is_tab_changed(self):
        d = _daemon(PERSON)

        [r] = _run(d, meta("a", "switch_tab", target_id="person-tab", url="https://mail.example/old"))

        assert r["error"].startswith("tab-changed: tab person-tab now shows https://mail.example/")
        assert d.tab_owner == {}

    def test_switching_to_your_own_tab_never_fails_tab_changed(self):
        """t = current_tab(); the page redirects; switch_tab(t) must still work."""
        d = _daemon()
        _run(d, cmd("a"))
        d.cdp.pages["tab-1"] = "https://x.example/after-redirect"

        [r] = _run(d, meta("a", "switch_tab", target_id="tab-1", url="about:blank"))

        assert r["target_id"] == "tab-1"

    def test_close_tab_without_a_tab_says_so(self):
        d = _daemon()

        [r] = _run(d, meta("a", "close_tab"))

        assert r == {"error": "close_tab: you have no current tab. Your tabs: none."}

    def test_a_dialog_goes_away_with_its_tab(self):
        d = _daemon()
        _run(d, cmd("a"), meta("a", "new_tab"))
        d._record_event("Page.javascriptDialogOpening", {"message": "leave?"}, d.owners["a"].tabs["tab-1"])

        before, _, after = _run(
            d, meta("a", "pending_dialog"), meta("a", "close_tab", target_id="tab-1"), meta("a", "pending_dialog")
        )

        assert before == {"dialog": {"message": "leave?"}} and after == {"dialog": None}

    def test_switch_to_a_missing_tab_is_tab_closed(self):
        d = _daemon()

        [r] = _run(d, meta("a", "switch_tab", target_id="gone-tab"))

        assert r["error"].startswith("tab-closed: tab gone-tab does not exist.")

    def test_raw_attach_session_belongs_to_its_owner(self):
        d = _daemon(("frame", "https://ads.example/"))
        [r] = _run(d, cmd("a", "Target.attachToTarget", targetId="frame", flatten=True))
        sid = r["result"]["sessionId"]

        a, b = _run(
            d,
            {**cmd("a", "Runtime.evaluate", expression="1"), "session_id": sid},
            {**cmd("b", "Runtime.evaluate", expression="1"), "session_id": sid},
        )

        assert a == {"result": {}}
        assert b["error"].startswith(f"tab-taken: session {sid} is driven by another agent.")

    def test_another_agents_tab_shows_no_url_or_title_even_to_raw_cdp(self):
        """Hiding was client-side only."""
        d = _daemon(PERSON)
        _run(d, cmd("a"), cmd("b"))
        d.cdp.pages["tab-3"] = "https://secret.example/token=abc"
        d.info["frame"] = {
            "targetId": "frame",
            "type": "iframe",
            "url": "https://secret.example/pay",
            "parentFrameId": "tab-3",
        }

        tabs, targets, info, own = _run(
            d,
            meta("a", "tabs"),
            cmd("a", "Target.getTargets"),
            cmd("a", "Target.getTargetInfo", targetId="tab-3"),
            cmd("b", "Target.getTargetInfo", targetId="tab-3"),
        )

        assert "secret" not in json.dumps([tabs, targets, info]) and "secret" in json.dumps(own)
        assert {t["targetId"]: t["url"] for t in tabs["tabs"]} == {
            "person-tab": "https://mail.example/",
            "tab-1": "about:blank",
            "tab-3": "",
        }
        assert [
            t for t in targets["result"]["targetInfos"] if "example" in t["url"]
        ]  # keys stay, so filters keep working
        assert d._visible("a", d.info["frame"]) == {
            "targetId": "frame",
            "type": "iframe",
            "url": "",
            "title": "",
            "parentFrameId": "tab-3",
        }
        assert d._visible("b", d.info["frame"])["url"] == "https://secret.example/pay"

    def test_an_iframe_is_reachable_only_from_a_tab_known_to_contain_it(self):
        """Its tab must be yours: by Chrome's parent chain, or because your current tab owns the frame."""
        d = _daemon(PERSON)
        _run(d, cmd("a"), cmd("b"))  # a: tab-1, b: tab-3
        _frames(
            d,
            ("in-a", "https://pay.example/a", "tab-1"),
            ("deep-a", "https://pay.example/deep", "in-a"),
            ("in-b", "https://pay.example/b", "tab-3"),
            ("in-person", "https://pay.example/p", "person-tab"),
            ("orphan", "https://pay.example/o", "some-local-frame"),
            ("no-parent", "https://pay.example/n", None),
        )
        real = d.cdp.send_raw

        async def frame_owner(method, params=None, session_id=None):
            if method == "DOM.getFrameOwner":  # only a's current tab has an iframe element owning "no-parent"
                d.cdp.calls.append((method, params, session_id))
                if d.cdp.tab_of(session_id) == "tab-1" and params["frameId"] == "no-parent":
                    return {"backendNodeId": 7}
                raise RuntimeError("Frame with the given id was not found.")
            return await real(method, params, session_id)

        d.cdp.send_raw = frame_owner
        attach = lambda who, tid: cmd(who, "Target.attachToTarget", targetId=tid, flatten=True)

        results = _run(
            d,
            *(attach("a", t) for t in ("in-a", "deep-a", "no-parent", "in-b", "in-person", "orphan")),
            attach("b", "no-parent"),
        )
        found = _run(
            d,
            meta("a", "iframe_target", url="pay.example/deep"),
            meta("a", "iframe_target", url="pay.example/n"),
            meta("a", "iframe_target", url="pay.example/b"),
            meta("a", "iframe_target", url="pay.example/p"),
            meta("b", "iframe_target", url="pay.example/n"),
            meta("c", "iframe_target", url="pay.example"),
        )

        assert ["sessionId" in r.get("result", {}) for r in results] == [
            True,
            True,
            True,
            False,
            False,
            False,
            False,
        ]
        assert results[3]["error"].startswith("tab-taken:")
        assert all(r["error"].startswith("frame-not-yours: iframe") for r in results[4:])
        assert [r["target_id"] for r in found] == ["deep-a", "no-parent", None, None, None, None]
        assert {tid: d._visible("a", i)["url"] != "" for tid, i in d.info.items() if i["type"] == "iframe"} == {
            "in-a": True,
            "deep-a": True,
            "in-b": False,
            "in-person": False,
            "orphan": False,
            "no-parent": False,
        }

    def test_raw_attach_to_a_free_tab_takes_it(self):
        """A raw-attached the person's tab, B took it with switch_tab, A kept driving it."""
        d = _daemon(PERSON, ("frame", "https://ads.example/"))
        d.info["frame"]["type"] = "iframe"

        attached, b_switch, b_attach, b_frame = _run(
            d,
            cmd("a", "Target.attachToTarget", targetId="person-tab", flatten=True),
            meta("b", "switch_tab", target_id="person-tab"),
            cmd("b", "Target.attachToTarget", targetId="person-tab", flatten=True),
            cmd("b", "Target.attachToTarget", targetId="frame", flatten=True),
        )

        assert "sessionId" in attached["result"] and d.tab_owner == {"person-tab": "a"}
        assert d.owners["a"].current is None  # taken, but not made current
        assert b_switch["error"].startswith("tab-taken:") and b_attach["error"].startswith("tab-taken:")
        assert (
            b_frame["error"].startswith("frame-not-yours:") and "frame" not in d.tab_owner
        )  # an iframe is never a tab

    def test_close_tab_closes_only_your_tabs(self):
        d = _daemon(PERSON)
        _run(d, cmd("a"))

        other, person, own = _run(
            d,
            meta("b", "close_tab", target_id="tab-1"),
            meta("b", "close_tab", target_id="person-tab"),
            meta("a", "close_tab"),
        )

        assert other["error"].startswith("tab-taken:")
        assert person["error"] == "tab person-tab is not yours; switch_tab() to it first"
        assert own == {"closed": "tab-1"}
        assert list(d.cdp.pages) == ["person-tab"]

    def test_after_closing_your_tab_the_next_command_is_tab_closed_once(self):
        """Nothing is sent to any other tab; the command after that opens a fresh tab."""
        d = _daemon(PERSON)
        _run(d, cmd("a"))

        _, gone, fresh = _run(
            d, meta("a", "close_tab"), cmd("a", "Page.navigate", url="https://x.example/"), cmd("a")
        )

        assert gone["error"].startswith("tab-closed: your tab tab-1")
        assert d.cdp.sent("Page.navigate") == []
        assert fresh == {"result": {}} and d.tab_owner == {"tab-3": "a"}

    def test_person_closing_your_tab_is_tab_closed_once(self):
        d = _daemon(PERSON)
        _run(d, cmd("a"))
        d.cdp.pages.pop("tab-1")
        d._record_event("Target.targetDestroyed", {"targetId": "tab-1"})

        [r] = _run(d, cmd("a"))

        assert r["error"].startswith("tab-closed: your tab tab-1")
        assert [d.cdp.tab_of(s) for s in d.cdp.sent("Input.insertText")] == ["tab-1"]

    def test_crash_is_tab_crashed_once(self):
        d = _daemon()
        _run(d, cmd("a"))
        d._record_event("Target.targetCrashed", {"targetId": "tab-1"})

        crashed, after = _run(d, cmd("a"), cmd("a"))

        assert crashed["error"].startswith("tab-crashed: your tab tab-1")
        assert after == {"result": {}}
        assert len(d.cdp.sent("Input.insertText")) == 2

    def test_new_tab_reuses_an_empty_current_tab_only_for_a_url(self):
        d = _daemon(("blank", "data:text/html,"))
        _run(d, meta("a", "switch_tab", target_id="blank"))

        reused, fresh = _run(d, meta("a", "new_tab", reuse=True), meta("a", "new_tab", reuse=False))

        assert reused["target_id"] == "blank"
        assert fresh["target_id"] == "tab-2"
        assert [p for m, p, _s in d.cdp.calls if m == "Target.createTarget"] == [
            {"url": "about:blank", "background": True}
        ]

    def test_new_tab_clears_a_pending_tab_closed(self):
        d = _daemon()
        _run(d, cmd("a"), meta("a", "close_tab"))

        _, r = _run(d, meta("a", "new_tab"), cmd("a"))

        assert r == {"result": {}}

    def test_popup_belongs_to_its_openers_owner(self):
        d = _daemon()
        _run(d, cmd("a"))

        d._record_event(
            "Target.targetCreated",
            {"targetInfo": {"targetId": "popup", "type": "page", "url": "", "openerId": "tab-1"}},
        )

        assert d.tab_owner["popup"] == "a"
        assert d.owners["a"].current == "tab-1"

    def test_events_and_dialogs_belong_to_their_owner(self):
        d = _daemon()
        _run(d, cmd("a"), cmd("b"))
        sa, sb = d.owners["a"].tabs["tab-1"], d.owners["b"].tabs["tab-3"]

        d._record_event("Network.requestWillBeSent", {"requestId": "1"}, sa)
        d._record_event("Page.javascriptDialogOpening", {"message": "hi"}, sb)
        d._record_event(
            "Browser.downloadWillBegin", {"frameId": "tab-1", "guid": "g", "url": "https://a.example/report.pdf"}
        )
        d._record_event("Browser.downloadProgress", {"guid": "g", "state": "completed"})
        d._record_event("Browser.downloadProgress", {"guid": "someone-elses", "state": "inProgress"})
        d._record_event("Network.requestWillBeSent", {"requestId": "2"}, "unknown-session")

        ea, eb, da, db = _run(
            d,
            meta("a", "drain_events"),
            meta("b", "drain_events"),
            meta("a", "pending_dialog"),
            meta("b", "pending_dialog"),
        )
        assert [e["method"] for e in ea["events"]] == [
            "Network.requestWillBeSent",
            "Browser.downloadWillBegin",
            "Browser.downloadProgress",
        ]
        assert [e["method"] for e in eb["events"]] == ["Page.javascriptDialogOpening"] and d.downloads == {}
        assert da == {"dialog": None} and db == {"dialog": {"message": "hi"}}

    def test_auto_attached_child_sessions_belong_to_their_owner(self):
        d = _daemon()
        _run(d, cmd("a"))
        sa = d.owners["a"].tabs["tab-1"]

        d._record_event(
            "Target.attachedToTarget", {"sessionId": "iframe-session", "targetInfo": {"targetId": "f"}}, sa
        )

        assert d.session_owner["iframe-session"] == "a"

    def test_tabs_meta_shows_you_taken_or_free(self):
        d = _daemon(PERSON)
        _run(d, cmd("a"), cmd("b"))

        [r] = _run(d, meta("a", "tabs"))

        assert {t["targetId"]: t["owner"] for t in r["tabs"]} == {
            "person-tab": None,
            "tab-1": "you",
            "tab-3": "taken",
        }

    def test_detached_session_reattaches_the_same_tab_on_next_use(self):
        d = _daemon()
        _run(d, cmd("a"))
        d._record_event(
            "Target.detachedFromTarget", {"sessionId": d.owners["a"].tabs["tab-1"], "targetId": "tab-1"}
        )

        _run(d, cmd("a"))

        assert [p["targetId"] for m, p, _s in d.cdp.calls if m == "Target.attachToTarget"] == ["tab-1", "tab-1"]

    def test_current_tab_meta_passes_the_owners_target_id(self):
        """Regression for issue #304: Target.getTargetInfo needs the targetId."""
        d = _daemon(PERSON)
        _run(d, meta("a", "switch_tab", target_id="person-tab"))

        [r] = _run(d, meta("a", "current_tab"))

        assert r == {"targetId": "person-tab", "url": "https://mail.example/", "title": "person-tab"}
        assert [p for m, p, s in d.cdp.calls if m == "Target.getTargetInfo"][-1] == {"targetId": "person-tab"}

    def test_mark_tab_only_marks_your_tabs_with_a_known_mark(self):
        d = _daemon(PERSON)
        _run(d, cmd("a"), cmd("b"))

        ok, taken, free, bad, tabs, cleared = _run(
            d,
            meta("a", "mark_tab", target_id="tab-1", mark="deliverable"),
            meta("a", "mark_tab", target_id="tab-3", mark="handoff"),
            meta("a", "mark_tab", target_id="person-tab", mark="handoff"),
            meta("a", "mark_tab", mark="keep"),
            meta("a", "tabs"),
            meta("b", "mark_tab", mark=None),
        )

        assert ok == {"target_id": "tab-1", "mark": "deliverable"}
        assert taken["error"].startswith("tab-taken:")
        assert free["error"] == "tab person-tab is not yours; switch_tab() to it first"
        assert bad["error"].startswith("mark_tab: mark must be one of ['deliverable', 'handoff']")
        assert {t["targetId"]: t["mark"] for t in tabs["tabs"]} == {
            "person-tab": None,
            "tab-1": "deliverable",
            "tab-3": None,
        }
        assert cleared == {"target_id": "tab-3", "mark": None} and d.owners["a"].marks == {"tab-1": "deliverable"}

    def test_close_tab_closes_the_tab_the_agent_opened(self):
        d = _daemon(PERSON)
        _run(d, cmd("a"))

        [r] = _run(d, meta("a", "close_tab"))

        assert r == {"closed": "tab-1"} and list(d.cdp.pages) == ["person-tab"] and d.tab_owner == {}

    def test_borrowed_tab_never_closed(self):
        d = _daemon(PERSON)
        _, close, raw, released = _run(
            d,
            meta("a", "switch_tab", target_id="person-tab"),
            meta("a", "close_tab"),
            cmd("a", "Target.closeTarget", targetId="person-tab"),
            meta("a", "release_tabs"),
        )
        self.assertIn("error", close)
        self.assertIn("error", raw)
        self.assertTrue(released["released"])
        self.assertIn("person-tab", d.cdp.pages)

    def test_deny_mode_is_enforced_before_sending(self):
        d = _daemon()
        d.deny = "tokens"
        [result] = _run(d, cmd("a", "Page.navigate", url="chrome://settings"))
        self.assertIn("error", result)
        self.assertEqual([], d.cdp.calls)


if __name__ == "__main__":
    unittest.main()
