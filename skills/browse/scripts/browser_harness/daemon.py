"""One local CDP websocket per Chrome, shared across scripts and tab owners."""

import asyncio
import json
import os
import re
import signal
import time
from collections import deque
from dataclasses import dataclass, field

from . import _ipc as ipc
from . import chrome, paths

NAME = os.environ.get("BU_NAME", "default")
LOG = str(ipc.log_path(NAME))
STATE = ipc.state_path(NAME)  # owner -> tabs, so tabs survive a daemon restart
BUF = 500
GUARDED = ("Target.attachToTarget", "Target.closeTarget", "Target.activateTarget")  # never on another owner's tab
INTERNAL = ("chrome://", "chrome-untrusted://", "devtools://", "chrome-extension://", "about:")
OWNER_IDLE = float(os.environ.get("BH_OWNER_IDLE", 1800))  # seconds before an idle owner's tabs are released
OWNER_FORGET = float(
    os.environ.get("BH_OWNER_FORGET", 86400)
)  # seconds before an idle owner's last tab is given back too
SWEEP_EVERY = max(1, min(60, OWNER_IDLE, OWNER_FORGET))
GONE = {  # why an owner lost a tab -> (typed error, what happened)
    "closed": ("tab-closed", "was closed"),
    "taken": ("tab-released", "was taken by another agent while you were idle"),
    "idle": (
        "tab-released",
        "was given back while you were idle; it is still open and switch_tab(tab) takes it again",
    ),
}
MARKS = {"deliverable": "\U0001f4cc", "handoff": "✋"}  # pin: stays for the person; raised hand: person acts now


def tab_marker_enabled():
    """Whether the cosmetic controlled-tab title marker should be added."""
    return os.environ.get("BH_TAB_MARKER", "").strip().lower() not in {"0", "false", "no", "off"}


def tab_marker_js(prefix):
    """Replace any earlier marker ("\U0001f434<label><mark> ") at the start of the title with `prefix`."""
    return f"(p=>{{const t=document.title.replace(/^\\u{{1F434}}\\S* /u,'');if(document.title!==p+t)document.title=p+t}})({json.dumps(prefix)})"


# BH_CDP_DENY=tokens: browser tokens swap real values into requests outside the
# daemon. This narrows what model-driven CDP through the daemon can reach; it is
# a speed bump, not an isolation boundary (code with host access can open its
# own CDP socket). It fails closed:
#   - only allowlisted domains/methods pass (unknown or new domains are refused),
#   - privileged targets (devtools:, chrome:, extensions, browser UI) cannot be
#     attached or driven, even after a tab navigates there,
#   - local file reads/writes go only through BH_UPLOAD_DIR / BH_DOWNLOAD_DIR,
#   - events that carry on-the-wire request headers never reach drain_events.
_TOKENS_DOMAINS = frozenset(
    {
        "Accessibility",
        "Animation",
        "CSS",
        "CacheStorage",
        "Console",
        "DOM",
        "DOMDebugger",
        "DOMSnapshot",
        "DOMStorage",
        "Debugger",
        "DeviceOrientation",
        "Emulation",
        "HeapProfiler",
        "IndexedDB",
        "Input",
        "Inspector",
        "LayerTree",
        "Log",
        "Media",
        "Memory",
        "Network",
        "Overlay",
        "Page",
        "Performance",
        "PerformanceTimeline",
        "Profiler",
        "Runtime",
        "Schema",
        "Storage",
        "WebAudio",
        "WebAuthn",
    }
)
# Methods allowed from otherwise refused domains (Browser.* and Target.* hold
# openDevTools, createBrowserContext, setAutoAttach, executeBrowserCommand...).
_TOKENS_METHODS = frozenset(
    {
        "Browser.getVersion",
        "Browser.getWindowForTarget",
        "Browser.getWindowBounds",
        "Browser.setWindowBounds",
        "Browser.grantPermissions",
        "Browser.resetPermissions",
        "Browser.setPermission",
        "Browser.setDownloadBehavior",
        "Browser.cancelDownload",
        "Target.getTargets",
        "Target.getTargetInfo",
        "Target.getBrowserContexts",
        "Target.attachToTarget",
        "Target.detachFromTarget",
        "Target.activateTarget",
        "Target.closeTarget",
        "Target.createTarget",
    }
)
# Refused even inside allowed domains: interception, browser-side resource loads
# (read back through IO.*, which is refused too), cookie reads, response/post bodies, history
# jumps that can land on chrome:// entries, legacy file choosers.
_TOKENS_DENIED_METHODS = frozenset(
    {
        "Network.setRequestInterception",
        "Network.loadNetworkResource",
        "Network.getResponseBody",
        "Network.getCookies",
        "Network.getAllCookies",
        "Storage.getCookies",  # HttpOnly cookies page JS cannot read
        "Network.getResponseBodyForInterception",
        "Network.takeResponseBodyForInterceptionAsStream",
        "Network.searchInResponseBody",
        "Network.streamResourceContent",
        "Network.replayXHR",
        "Network.getRequestPostData",
        "Page.getResourceContent",
        "Page.searchInResource",
        "Page.navigateToHistoryEntry",
        "Page.handleFileChooser",
    }
)
_DENY_URL_METHODS = {"Page.navigate", "Target.createTarget"}
_DENY_SCHEMES = {
    "chrome",
    "chrome-untrusted",
    "chrome-extension",
    "chrome-search",
    "edge",
    "brave",
    "devtools",
    "file",
    "view-source",
    "isolated-app",
}
_ATTACH_TYPES = {"page", "iframe", "worker", "shared_worker", "service_worker"}
_DOWNLOAD_METHODS = {"Browser.setDownloadBehavior", "Page.setDownloadBehavior"}
# Network events whose payload is what actually went on the wire, after any
# interceptor rewrote it (the swapped real value), or interception traffic.
_TOKENS_DROPPED_EVENTS = ("Network.requestIntercepted", "Network.webSocketWillSendHandshakeRequest")
_WIRE_HEADER_KEYS = {"requestHeaders", "requestHeadersText"}


def _deny_marker():
    """Per-daemon file that keeps tokens mode across respawns without the env var."""
    return ipc.deny_path(NAME)


def cdp_deny_mode():
    """'tokens' when BH_CDP_DENY=tokens or this daemon name was last started in
    tokens mode; None when unset or BH_CDP_DENY=off. Anything else raises, so a
    typo never silently runs the daemon unprotected."""
    v = os.environ.get("BH_CDP_DENY", "").strip().lower()
    if v == "off":
        return None
    if v == "tokens":
        return v
    if v:
        raise ValueError(f"BH_CDP_DENY={v!r} is not supported; use 'tokens', 'off', or leave it unset")
    marker = _deny_marker()
    try:
        sticky = marker.read_text().strip()
    except FileNotFoundError:
        return None
    if sticky == "tokens":
        return sticky
    raise ValueError(f"{marker} holds {sticky!r}; delete it or set BH_CDP_DENY")


def persist_cdp_deny_mode(mode):
    """Make tokens mode sticky for this daemon name; BH_CDP_DENY=off clears it."""
    marker = _deny_marker()
    if mode:
        marker.write_text(mode)
        return
    marker.unlink(missing_ok=True)


def _blocked(what):
    return f"{what} is blocked by BH_CDP_DENY=tokens (browser tokens are active)"


def _url_scheme(url):
    # Mirror Chrome's URL parser: trim C0/space at the ends, drop tab/CR/LF anywhere.
    url = "".join(c for c in url.strip("".join(map(chr, range(33)))) if c not in "\t\r\n")
    scheme, sep, _ = url.partition(":")
    return scheme.lower() if sep else ""


def _paths_under(files, root):
    """True when root is set and every entry is an absolute path inside it."""
    if not root or not isinstance(files, list):
        return False
    root = os.path.realpath(os.path.expanduser(root))
    for f in files:
        if not isinstance(f, str) or not os.path.isabs(f):
            return False
        if os.path.commonpath([root, os.path.realpath(f)]) != root:
            return False
    return True


def cdp_denied(method, params):
    """Error string if BH_CDP_DENY=tokens refuses this call, else None."""
    if not isinstance(method, str):
        return _blocked("non-string method")
    if not isinstance(params, dict):
        return _blocked(f"{method} with non-object params")
    domain = method.partition(".")[0]
    if method in _TOKENS_DENIED_METHODS or not (domain in _TOKENS_DOMAINS or method in _TOKENS_METHODS):
        return _blocked(method)
    if method in _DENY_URL_METHODS:
        url = params.get("url", "")
        if not isinstance(url, str):
            return _blocked(f"{method} with a non-string url")
        scheme = _url_scheme(url)
        if scheme in _DENY_SCHEMES:
            return _blocked(f"{method} to {scheme}: URLs")
    if method == "DOM.setFileInputFiles" and not _paths_under(
        params.get("files"), os.environ.get("BH_UPLOAD_DIR")
    ):
        return _blocked(f"{method} outside BH_UPLOAD_DIR")
    if method == "Input.dispatchDragEvent":
        data = params.get("data")
        if data is not None and (not isinstance(data, dict) or data.get("files")):
            return _blocked(f"{method} with files")
    if method in _DOWNLOAD_METHODS and params.get("behavior") not in ("deny", "default"):
        if not _paths_under([params.get("downloadPath")], os.environ.get("BH_DOWNLOAD_DIR")):
            return _blocked(f"{method} outside BH_DOWNLOAD_DIR")
    return None


def target_denied(info, method=None):
    """Error string if tokens mode refuses to attach to / drive this target.
    Page.navigate stays allowed on page targets so a chrome:// tab (New Tab
    Page) can still leave; the url itself is checked by cdp_denied."""
    ttype = info.get("type")
    url = info.get("url")
    scheme = _url_scheme(url if isinstance(url, str) else "")
    if ttype not in _ATTACH_TYPES:
        return _blocked(f"{method or 'Target.attachToTarget'} on a {ttype or 'unknown'} target")
    if scheme in _DENY_SCHEMES and not (method == "Page.navigate" and ttype == "page"):
        return _blocked(f"{method or 'Target.attachToTarget'} on a {scheme}: target")
    return None


def scrub_event(method, params):
    """(keep, params) for the drain_events buffer in tokens mode. Drops
    *ExtraInfo and interception events, strips wire request headers."""
    if method.endswith("ExtraInfo") or method.startswith("Fetch.") or method in _TOKENS_DROPPED_EVENTS:
        return False, None
    if not isinstance(params, dict):
        return True, params
    hits = [
        k
        for k in ("response", "redirectResponse")
        if isinstance(params.get(k), dict) and _WIRE_HEADER_KEYS & params[k].keys()
    ]
    if not hits:
        return True, params
    params = dict(params)
    for k in hits:
        params[k] = {kk: vv for kk, vv in params[k].items() if kk not in _WIRE_HEADER_KEYS}
    return True, params


def log(msg):
    with open(LOG, "a", encoding="utf-8", errors="replace") as file:
        file.write(f"{msg}\n")


async def _silent(coro):
    try:
        await coro
    except Exception:
        pass


def is_real_page(t):
    return t["type"] == "page" and not is_blank(t.get("url", "")) and not t.get("url", "").startswith(INTERNAL)


def is_blank(url):
    """An empty tab: safe to reuse instead of opening another one."""
    return url in ("", "about:blank", "data:text/html,") or url.startswith(
        ("about:blank#", "chrome://newtab", "chrome://new-tab-page", "edge://newtab", "about:newtab")
    )


@dataclass
class Owner:
    """One agent: the tabs it may drive, its current tab, its events and dialog."""

    tabs: dict = field(default_factory=dict)  # target_id -> session_id, None until first use
    current: str | None = None
    events: deque = field(default_factory=lambda: deque(maxlen=BUF))
    dialog: dict | None = None
    dialog_session: str | None = None  # the tab session showing `dialog`
    gone: str | None = None  # typed error returned once on the owner's next command
    seen: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    name: str | None = None  # from name_session(), shown in the owner's tab titles
    marks: dict = field(default_factory=dict)  # target_id -> "deliverable" | "handoff"
    created: set = field(default_factory=set)  # tabs this owner opened; release_tabs() closes the unmarked ones
    released: set = field(
        default_factory=set
    )  # tabs given back while it was idle, to explain them when it returns


class Daemon:
    """One browser connection shared by many owners. A tab has at most one owner."""

    def __init__(self):
        self.deny = cdp_deny_mode()  # BH_CDP_DENY: the daemon's, so it covers every owner
        self.session_target = {}
        self.session_parent = {}
        # Chrome may publish targetCreated before it answers createTarget. A tab
        # must not become claimable during that gap or while it is being returned.
        self.ownership = asyncio.Lock()
        self.cdp = None
        self.owners = {}  # owner key -> Owner
        self.tab_owner = {}  # target_id -> owner key
        self.session_owner = {}  # session_id -> owner key
        self.info = {}  # target_id -> latest targetInfo
        self.downloads = {}  # download guid -> owner key, while the download runs
        self.login_owner = None
        self.busy = 0
        self.stop = None  # asyncio.Event, set inside start()
        self.browser_sessions = set()  # sessions from Target.attachToBrowserTarget: browser-wide, like no session

    def owner(self, key):
        o = self.owners.setdefault(key, Owner())
        o.seen = time.time()
        return o

    def _bind(self, sid, tid):
        self.session_target[sid] = tid

    def _unbind(self, sid):
        for child, parent in list(self.session_parent.items()):
            if parent == sid:
                self._unbind(child)
        self.session_parent.pop(sid, None)
        self.browser_sessions.discard(sid)
        tid = self.session_target.pop(sid, None)
        owner = self.owners.get(self.session_owner.pop(sid, None))
        if owner is None:
            return
        if owner.tabs.get(tid) == sid:
            owner.tabs[tid] = None
        if owner.dialog_session == sid:
            owner.dialog = owner.dialog_session = None

    def _session_denied(self, sid, method):
        """Tokens mode: refuse sessions this daemon did not attach, and sessions whose target is
        (now) privileged. A destroyed target passes so Chrome's own error comes back."""
        if not isinstance(sid, str):
            return _blocked(f"{method} with a non-string session_id")
        tid = self.session_target.get(sid)
        if sid not in self.session_owner or tid is None:
            return _blocked(f"{method} on a session not attached through this daemon")
        info = self.info.get(tid)
        return target_denied(info, method) if info is not None else None

    async def _attach_denied(self, tid, method=None):
        """Tokens mode: check the live target before the daemon attaches to it, or before a raw
        Target.activateTarget / closeTarget on it (`method`)."""
        if not isinstance(tid, str) or not tid:
            return _blocked(f"{method or 'Target.attachToTarget'} without a targetId")
        try:
            info = (await self.cdp.send_raw("Target.getTargetInfo", {"targetId": tid}))["targetInfo"]
        except Exception as e:
            return str(e) or type(e).__name__
        if not isinstance(info, dict) or info.get("targetId") != tid:
            return _blocked("Target.attachToTarget on an unknown target")
        return target_denied(info, method)

    def _yours(self, o):
        tabs = ", ".join(f"{t} {self.info.get(t, {}).get('url', '')}".strip() for t in o.tabs)
        return f"Your tabs: {tabs or 'none'}."

    def _root(self, tid):
        """The outermost known frame above a target: its tab when Chrome reports every parent."""
        for _ in range(16):
            parent = self.info.get(tid, {}).get("parentFrameId")
            if not parent:
                break
            tid = parent
        return tid

    def _holder(self, tid):
        """Who holds the tab now; an iframe or worker counts as its tab. A tab whose owner has
        been idle for OWNER_IDLE is free to take."""
        key = self.tab_owner.get(self._root(tid))
        return key if key and time.time() - self.owners[key].seen <= OWNER_IDLE else None

    def _visible(self, key, info):
        """Target info as this owner may see it. Another agent's tab, and any iframe not known
        to sit in one of this owner's tabs, keeps its keys but shows an empty url and title."""
        tid = info.get("targetId")
        hidden = self._holder(tid) not in (None, key)
        if info.get("type") == "iframe":
            hidden = self.tab_owner.get(self._root(tid)) != key
        return {**info, "url": "", "title": ""} if hidden else info

    async def _frame_tab(self, key, o, tid):
        """The tab of this owner that an iframe target sits in, or None when that cannot be shown."""
        tid = self._root(tid)
        if tid in self.tab_owner:
            return tid if self.tab_owner[tid] == key else None
        # No tab above it is known: its parent is a same-process frame, or Chrome sent no parent.
        # The owner's current tab can still vouch for a frame that one of its iframe elements owns.
        sid = o.tabs.get(o.current)
        try:
            return (
                o.current
                if sid and await self.cdp.send_raw("DOM.getFrameOwner", {"frameId": tid}, session_id=sid)
                else None
            )
        except Exception:
            return None

    async def _take(self, key, tid, **how):
        """Own a free tab. If an idle owner still held it, that owner learns it on its next
        command and its session on the tab is detached, so it cannot keep driving the tab."""
        old = self.tab_owner.get(tid, key)
        sid = self.owners[old].tabs.get(tid) if old != key else None
        if old != key:
            self._drop(tid, "taken")
        self._own(key, tid, **how)
        if sid:
            await _silent(self.cdp.send_raw("Target.detachFromTarget", {"sessionId": sid}))

    def _taken(self, o, tid, what="tab"):
        return {"error": f"tab-taken: {what} {tid} is driven by another agent. Nothing was sent. {self._yours(o)}"}

    def _closed(self, o, tid, why="closed"):
        url = self.info.get(tid, {}).get("url", "")
        kind, what = GONE[why]
        return f"{kind}: your tab {tid}{' ' + url if url else ''} {what}. Nothing was sent. {self._yours(o)} Call new_tab(url) or switch_tab(tab)."

    def _mine(self, key, o, tid):
        """None when the owner holds tid, else the error to return."""
        if self.tab_owner.get(tid) == key:
            return None
        if self._holder(tid):
            return self._taken(o, tid)
        if tid in o.released:
            return {"error": self._closed(o, tid, "idle")}
        return {"error": f"tab {tid} is not yours; switch_tab() to it first"}

    def _own(self, key, tid, current=True, created=False):
        o = self.owners[key]
        self.tab_owner[tid] = key
        o.tabs.setdefault(tid, None)
        o.released.discard(tid)
        if created:
            o.created.add(tid)
        if current:
            o.current = tid
        self._save()

    def _drop(self, tid, why="closed"):
        """Forget a tab. If it was the owner's current tab, its next command learns it once."""
        key = self.tab_owner.pop(tid, None)
        if key is None:
            return
        o = self.owners[key]
        o.tabs.pop(tid, None)
        for sid, target in list(self.session_target.items()):
            if target == tid or self._root(target) == tid:
                self._unbind(sid)
        o.marks.pop(tid, None)
        o.created.discard(tid)
        if o.current == tid:
            o.current, o.gone = None, self._closed(o, tid, why)
        self._save()

    def _save(self):
        state = {
            k: {
                "tabs": list(o.tabs),
                "current": o.current,
                "name": o.name,
                "marks": o.marks,
                "created": sorted(o.created),
            }
            for k, o in self.owners.items()
            if o.tabs
        }
        tmp = STATE.with_name(f"{STATE.name}.tmp")
        tmp.write_text(json.dumps(state), encoding="utf-8")
        paths.replace(tmp, STATE)

    def _load(self, pages):
        """Owners keep their tabs, names and marks across daemon restarts."""
        try:
            state = json.loads(STATE.read_text())
            for key, saved in state.items():
                o = self.owner(key)
                o.name = saved.get("name")
                # Hydrate without calling _own: it saves a partially restored
                # snapshot and can erase marks before the next restart.
                current = saved.get("current")
                for tid in saved.get("tabs", []):
                    if tid not in pages or tid in self.tab_owner:
                        continue
                    self.tab_owner[tid] = key
                    o.tabs[tid] = None
                    if tid in saved.get("created", []):
                        o.created.add(tid)
                    if saved.get("marks", {}).get(tid) in MARKS:
                        o.marks[tid] = saved["marks"][tid]
                if current in o.tabs:
                    o.current = current
                if current and current not in o.tabs:
                    o.gone = self._closed(o, current)
        except FileNotFoundError:
            pass
        except Exception as e:  # a damaged file must never keep the daemon from starting
            log(f"load owners: {e!r}")

    async def _create_tab(self):
        params = {"url": "about:blank", "background": True}
        return (await self.cdp.send_raw("Target.createTarget", params))["targetId"]

    async def _current(self, key, o):
        """The owner's current tab. A fresh owner gets its own background tab, never the person's."""
        if o.current is not None:
            return o.current
        async with self.ownership, o.lock:
            if o.current is None:
                self._own(key, await self._create_tab(), created=True)
            return o.current

    async def _session(self, key, o, tid, method=None):
        """The owner's session on its tab, attached once on first use. A gone tab raises tab-closed.
        Tokens mode never attaches a privileged tab, except for `method` Page.navigate to leave it."""
        async with o.lock:
            sid = o.tabs.get(tid)
            if tid in o.tabs and sid is None:
                if (
                    self.deny
                    and (denied := await self._attach_denied(tid, method))
                    and "No target with given id" not in denied
                ):  # a gone tab: the attach below drops it
                    raise RuntimeError(denied)
                try:
                    sid = (await self.cdp.send_raw("Target.attachToTarget", {"targetId": tid, "flatten": True}))[
                        "sessionId"
                    ]
                except RuntimeError as e:
                    if "No target with given id" not in str(e):
                        raise
                    self._drop(tid)  # closed after it was taken, before first use
                if tid in o.tabs:  # not closed while attaching
                    o.tabs[tid], self.session_owner[sid] = sid, key
                    self._bind(sid, tid)
                    await self._enable_default_domains(sid)
                    self._mark(key, tid)
            if tid not in o.tabs:
                o.gone = None
                raise RuntimeError(self._closed(o, tid))
            return sid  # never None: a command without a session would run at browser level

    async def _switch(self, key, o, tid):
        """Attach tid if needed and make it the owner's current tab, in one round of calls.
        Only the current tab streams Network events, so a busy background tab cannot push the
        current tab's events out of the owner's ring. The current tab moves only on success."""
        old = o.tabs.get(o.current) if o.current != tid else None

        async def network(verb, sid):
            if sid:
                await _silent(asyncio.wait_for(self.cdp.send_raw(f"Network.{verb}", session_id=sid), timeout=2))

        sid, *_ = await asyncio.gather(
            self._session(key, o, tid),
            network("disable", old),
            network("enable", old and o.tabs.get(tid)),
            return_exceptions=True,
        )
        if isinstance(sid, BaseException):
            await network("enable", old)
            raise sid
        o.current = tid
        self._save()
        return sid

    def _mark(self, key, tid, prefix=None):
        """Show in the tab title which agent holds it and its mark, off the synchronous IPC path."""
        o = self.owners[key]
        if not tab_marker_enabled() or not o.tabs.get(tid):
            return None
        if prefix is None:
            # A session id is no name: it would put id fragments into titles, history and page JS.
            label = o.name or (
                "" if key == "default" or re.fullmatch(r"[0-9a-fA-F-]{16,}", key) else re.sub(r"\W", "", key)[:12]
            )
            prefix = f"\U0001f434{label}{MARKS.get(o.marks.get(tid), '')} "
        return asyncio.create_task(
            _silent(
                asyncio.wait_for(
                    self.cdp.send_raw(
                        "Runtime.evaluate", {"expression": tab_marker_js(prefix)}, session_id=o.tabs[tid]
                    ),
                    timeout=2,
                )
            )
        )

    async def _release(self, key, o, how="idle"):
        """idle (OWNER_IDLE): the owner's current tab is left alone; its other tabs are given
        back, detached and left open, unmarked ones with a clean title.
        forget (OWNER_FORGET): the current tab is given back the same way.
        done (release_tabs): everything is given back, and the unmarked tabs the owner opened
        itself are closed, never the browser's last real page. BH_CLOSE_IDLE_TABS=1 closes
        those on idle too, except the current tab."""
        for tid, sid in list(o.tabs.items()):
            if tid == o.current and how == "idle":
                continue
            close = how == "done" or (os.environ.get("BH_CLOSE_IDLE_TABS") == "1" and tid != o.current)
            other_page = any(other != tid and is_real_page(info) for other, info in self.info.items())
            closed = close and tid in o.created and tid not in o.marks and other_page
            if closed:
                result = await self.cdp.send_raw("Target.closeTarget", {"targetId": tid})
                if result.get("success") is False:
                    raise RuntimeError("Chrome refused to close the tab")
                self.info.pop(tid, None)
            elif sid:
                if tid not in o.marks and (task := self._mark(key, tid, prefix="")):
                    await task  # a marked tab keeps its title for the person
                await _silent(self.cdp.send_raw("Target.detachFromTarget", {"sessionId": sid}))
            if self.tab_owner.get(tid) == key:
                self._drop(tid, "idle")
            if not closed and how != "done":
                o.released.add(tid)
        if how == "done":
            o.gone = None  # it gave its current tab back itself

    async def sweep(self):
        """Release owners idle longer than OWNER_IDLE, and their last tab after OWNER_FORGET;
        forget idle owners that hold nothing.
        """
        for key, o in list(self.owners.items()):
            idle = time.time() - o.seen
            if idle <= OWNER_IDLE:
                continue
            if not o.tabs:
                if not o.gone or idle > 2 * OWNER_FORGET:  # keep what a late returner must be told
                    del self.owners[key]
                continue
            async with self.ownership, o.lock:  # never under a command that is attaching or opening a tab
                idle = time.time() - o.seen  # the owner may have come back meanwhile
                if idle > OWNER_IDLE:
                    await self._release(key, o, "forget" if idle > OWNER_FORGET else "idle")

    async def _enable_default_domains(self, session_id):
        """Enable Page/DOM/Runtime/Network on a CDP session, in parallel, each bounded.

        Each fresh session starts with all domains disabled; without Network,
        wait_for_network_idle() silently sees no events. Auto-attach makes Chrome
        report each out-of-process iframe of the tab as Target.attachedToTarget on
        this session, so wait_for_network_idle() can stop waiting for requests that
        finish on the iframe's target. The children are not paused and get no domains enabled."""

        async def send(method, params=None):
            try:
                await asyncio.wait_for(self.cdp.send_raw(method, params, session_id=session_id), timeout=4)
            except Exception as e:
                log(f"{method} on {session_id}: {e}")

        await asyncio.gather(
            *(send(f"{d}.enable") for d in ("Page", "DOM", "Runtime", "Network")),
            send("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True}),
        )

    def _record_event(self, method, params, session_id=None):
        try:  # an error here would end the websocket reader and with it the daemon
            self._route_event(method, params, session_id)
        except Exception as e:
            log(f"event {method}: {e!r}")

    def _route_event(self, method, params, session_id=None):
        key = self.session_owner.get(session_id)
        if method == "Target.detachedFromTarget" and session_id:
            self._unbind(params["sessionId"])
        if method == "Target.attachedToTarget" and key:
            self.session_parent[params["sessionId"]] = session_id
            self.session_owner[params["sessionId"]] = key  # auto-attached iframes and workers
            if isinstance(info := params.get("targetInfo"), dict) and info.get("targetId"):
                self._bind(params["sessionId"], info["targetId"])  # an extension iframe stays refused
                self.info.setdefault(info["targetId"], info)
        if method.startswith("Target.") and not session_id:
            return self._target_event(method, params)
        if not session_id or session_id in self.browser_sessions:
            # browser-level, such as downloads (also on a browser session that set the download behavior):
            # only for the owner of the tab it came from
            key = self.tab_owner.get(self._root(params.get("frameId"))) or self.downloads.get(params.get("guid"))
            if key and "guid" in params:
                self.downloads[params["guid"]] = key
                if params.get("state") in ("completed", "canceled"):
                    del self.downloads[params["guid"]]
        if key not in self.owners:  # unknown session, or its owner was forgotten
            return
        if self.deny:
            keep, params = scrub_event(method, params)
            if not keep:
                return
        o = self.owners[key]
        o.events.append({"method": method, "params": params, "session_id": session_id})
        if method == "Page.javascriptDialogOpening":
            o.dialog, o.dialog_session = params, session_id
        elif method == "Page.javascriptDialogClosed" and session_id == o.dialog_session:
            o.dialog = o.dialog_session = None
        elif method in ("Page.loadEventFired", "Page.domContentEventFired"):
            for tid, sid in o.tabs.items():
                if sid == session_id:
                    self._mark(key, tid)

    def _target_event(self, method, p):
        info = p.get("targetInfo") or {}
        tid = info.get("targetId") or p.get("targetId")
        if method in ("Target.targetCreated", "Target.targetInfoChanged"):
            self.info[tid] = info
            opener = self.tab_owner.get(info.get("openerId"))
            if method == "Target.targetCreated" and opener and info.get("type") == "page":
                self._own(
                    opener, tid, current=False
                )  # a popup belongs to its opener's owner; the person may have opened it
        elif method == "Target.targetDestroyed":
            self._drop(tid)
            self.info.pop(tid, None)
        elif method == "Target.targetCrashed" and (key := self.tab_owner.get(tid)):
            o = self.owners[key]
            if o.current == tid:
                o.gone = f"tab-crashed: your tab {tid} {self.info.get(tid, {}).get('url', '')} crashed. Nothing was sent. Call goto_url(url) to reload it or new_tab(url)."
        elif method == "Target.detachedFromTarget":
            self._unbind(p["sessionId"])

    async def start(self, endpoint, profile):
        from cdp_use.client import CDPClient

        self.stop = asyncio.Event()
        self.profile = profile
        self.cdp_label = endpoint.split("/", 3)[2]
        self.cdp = CDPClient(endpoint)
        try:
            if NAME == "main":
                # Upstream PatientCDPClient: leave one handshake pending while
                # the person decides. Never retry or approve on their behalf.
                import websockets
                self.cdp.ws = await websockets.connect(endpoint, open_timeout=None, proxy=None,
                                                        max_size=self.cdp.max_ws_frame_size)
                self.cdp._message_handler_task = asyncio.create_task(self.cdp._handle_messages())
            if NAME != "main":
                await self.cdp.start()
        except Exception as exc:
            if NAME == "main":
                raise RuntimeError("permission-blocked: 请在本人 Chrome 确认 Allow，未重连") from exc
            raise RuntimeError("无法连接专用或隔离 Chrome") from exc
        if NAME != "main":
            try:
                args = (await self.cdp.send_raw("Browser.getBrowserCommandLine"))["arguments"]
            except RuntimeError as exc:
                if "--enable-automation" not in str(exc):
                    raise
                raise RuntimeError(
                    "旧版或其他 Chrome 占用调试端口，无法确认归属。请先结束原任务并退出旧专用实例，勿关闭本人 Chrome。"
                ) from exc
            if f"--user-data-dir={profile}" not in args:
                raise RuntimeError("Chrome 配置目录与请求不符，已停止连接")
        self.headless = "Headless" in (await self.cdp.send_raw("Browser.getVersion"))["userAgent"]
        if NAME == "dedicated" and not self.headless:
            self.login_owner = ipc.owner()
        orig = self.cdp._event_registry.handle_event

        async def tap(method, params, session_id=None):
            self._record_event(method, params, session_id)
            return await orig(method, params, session_id)

        self.cdp._event_registry.handle_event = tap
        targets = (await self.cdp.send_raw("Target.getTargets"))["targetInfos"]
        self.info = {t["targetId"]: t for t in targets}
        await self.cdp.send_raw("Target.setDiscoverTargets", {"discover": True})
        if self.deny:
            log("BH_CDP_DENY=tokens active")
        self._load({t["targetId"] for t in targets if t["type"] == "page"})
        log("connected")

    async def handle(self, req):
        expected = ipc.expected_token()
        if expected is not None and req.get("token") != expected:
            return {"error": "unauthorized"}
        meta = req.get("meta")
        login_busy = self.login_owner is not None and self.login_owner != req.get("owner")
        if meta == "ping":
            active = sum(
                key != req.get("owner") and bool(o.tabs) and time.time() - o.seen < OWNER_IDLE
                for key, o in self.owners.items()
            )
            return {
                **chrome.identity(NAME, self.profile),
                "pong": True,
                "pid": os.getpid(),
                "active": active,
                "cdp": {"label": self.cdp_label},
                "busy": self.busy,
                "login_busy": login_busy,
                "cdp_deny": self.deny,
                "headless": self.headless,
            }
        if login_busy:
            return {"error": "专用窗口正在等待其他任务登录"}
        if meta == "lease":
            self.busy += 1
            return {"ok": True}
        if meta in {"close_managed", "shutdown"}:
            if self.busy or any(o.tabs and key != req.get("owner") for key, o in self.owners.items()):
                return {"error": "仍有任务使用中，请先释放标签"}
        if meta == "close_managed":
            if NAME == "main":
                return {"error": "当前浏览器不能关闭"}
            asyncio.get_running_loop().call_soon(asyncio.create_task, _silent(self.cdp.send_raw("Browser.close")))
            return {"ok": True}
        if meta == "shutdown":
            self.stop.set()
            return {"ok": True}
        key = req.get("owner") or "default"
        o = self.owner(key)
        try:
            method = req.get("method")
            mutates_tabs = meta in {"switch_tab", "close_tab", "new_tab", "release_tabs", "mark_tab"}
            if mutates_tabs or method in GUARDED or method in {"Target.createTarget", "Page.close"}:
                async with self.ownership:
                    return await (self._meta(key, o, meta, req) if meta else self._send(key, o, req))
            return await (self._meta(key, o, meta, req) if meta else self._send(key, o, req))
        except Exception as e:
            return {"error": str(e)}

    async def _meta(self, key, o, meta, req):
        if meta == "drain_events":
            out = list(o.events)
            o.events.clear()
            return {"events": out}
        if meta == "pending_dialog":
            return {"dialog": o.dialog}
        if meta == "tabs":
            pages = [
                t for t in (await self.cdp.send_raw("Target.getTargets"))["targetInfos"] if t["type"] == "page"
            ]
            return {
                "tabs": [
                    {
                        **self._visible(key, t),
                        "owner": "you"
                        if self.tab_owner.get(t["targetId"]) == key
                        else "taken"
                        if self._holder(t["targetId"])
                        else None,
                        "mark": o.marks.get(t["targetId"]),
                    }
                    for t in pages
                ]
            }
        if meta == "iframe_target":
            for tid, info in list(self.info.items()):
                if (
                    info.get("type") == "iframe"
                    and req["url"] in info.get("url", "")
                    and o.current
                    and await self._frame_tab(key, o, tid) == o.current
                ):
                    return {"target_id": tid}
            return {"target_id": None}
        if meta == "release_tabs":
            async with o.lock:
                await self._release(key, o, "done")
            return {"released": True}
        if meta == "name_session":
            o.name = re.sub(r"\s+", "-", str(req.get("name") or "").strip())[:16] or None
            for tid in o.tabs:
                self._mark(key, tid)
            self._save()
            return {"name": o.name}
        if meta == "mark_tab":
            tid, mark = req.get("target_id") or o.current, req.get("mark")
            if mark not in (None, *MARKS):
                return {"error": f"mark_tab: mark must be one of {sorted(MARKS)} or None, not {mark!r}"}
            if err := self._mine(key, o, tid):
                return err
            if mark:
                o.marks[tid] = mark
            if not mark:
                o.marks.pop(tid, None)
            self._mark(key, tid)
            self._save()
            return {"target_id": tid, "mark": mark}
        if meta == "connection_status":
            await self.cdp.send_raw("Browser.getVersion")  # raises when the browser connection is dead
            page = None
            if o.current:
                info = (await self.cdp.send_raw("Target.getTargetInfo", {"targetId": o.current}))["targetInfo"]
                if is_real_page(info):
                    page = {
                        "targetId": o.current,
                        "title": info.get("title") or "(untitled)",
                        "url": info.get("url") or "",
                    }
            return {"target_id": o.current, "session_id": o.tabs.get(o.current), "page": page}
        if meta == "close_tab":
            tid = req.get("target_id") or o.current
            if tid is None:
                return {"error": f"close_tab: you have no current tab. {self._yours(o)}"}
            if err := self._mine(key, o, tid):
                return err
            if tid not in o.created:
                return {"error": "borrowed-tab: use release_tabs() to return this tab"}
            await self.cdp.send_raw("Target.closeTarget", {"targetId": tid})
            self._drop(tid)
            return {"closed": tid}
        if meta == "switch_tab":
            tid = req["target_id"]
            try:
                info = (await self.cdp.send_raw("Target.getTargetInfo", {"targetId": tid}))["targetInfo"]
            except Exception:
                return {
                    "error": f"tab-closed: tab {tid} does not exist. Nothing was sent. {self._yours(o)} Call list_tabs()."
                }
            if self._holder(tid) not in (None, key):
                return self._taken(o, tid)
            if self.deny and (denied := target_denied(info, "switch_tab")):
                return {"error": denied}
            if req.get("url") and info.get("url") != req["url"] and self.tab_owner.get(tid) != key:
                return {
                    "error": f"tab-changed: tab {tid} now shows {info.get('url')}, not {req['url']}. Nothing was sent. Call list_tabs() and pick again."
                }
            o.gone = None
            await self._take(key, tid, current=False)
            sid = await self._switch(key, o, tid)
            if req.get("activate"):
                await self.cdp.send_raw("Target.activateTarget", {"targetId": tid})
            return {"target_id": tid, "session_id": sid}
        if meta == "new_tab":
            o.gone = None
            reuse = req.get("reuse") and o.current and is_blank(self.info.get(o.current, {}).get("url", "-"))
            tid = o.current if reuse else await self._create_tab()
            self._own(key, tid, current=False, created=not reuse)
            return {"target_id": tid, "session_id": await self._switch(key, o, tid)}
        if meta not in ("session", "current_tab"):
            return {
                "error": f"unknown request {meta!r}: this daemon speaks protocol {ipc.PROTOCOL}; check the browse skill version"
            }
        if o.gone:
            gone, o.gone = o.gone, None
            return {"error": gone}
        tid = await self._current(key, o)
        if meta == "session":
            return {"session_id": await self._session(key, o, tid)}
        info = (await self.cdp.send_raw("Target.getTargetInfo", {"targetId": tid}))["targetInfo"]
        return {"targetId": tid, "url": info.get("url", ""), "title": info.get("title", "")}

    async def _send(self, key, o, req):
        method, params, sid = req["method"], req.get("params") or {}, req.get("session_id")
        if self.deny and (denied := cdp_denied(method, params)):
            return {"error": denied}
        if method == "Page.close" and (self.session_target.get(sid) if sid else o.current) not in o.created:
            return {"error": "borrowed-tab: use release_tabs()"}
        if method == "Browser.close":
            return {"error": "Use --isolated NAME --close for a managed test browser"}
        if method == "Target.detachFromTarget" and self.session_owner.get(params.get("sessionId")) != key:
            return self._taken(o, params.get("sessionId"), "session")
        if method.startswith("Target."):  # browser-level; never routed through a tab session
            if method == "Target.attachToTarget" and params.get("targetId") not in self.info:
                info = (await self.cdp.send_raw("Target.getTargetInfo", {"targetId": params["targetId"]}))["targetInfo"]
                self.info[params["targetId"]] = info
            if method in GUARDED and self._holder(params.get("targetId")) not in (None, key):
                return self._taken(o, params.get("targetId"))
            if method == "Target.closeTarget" and params.get("targetId") not in o.created:
                return {"error": "Only tabs created by your task may be closed"}
            if (
                method == "Target.attachToTarget"
                and self.info.get(params.get("targetId"), {}).get("type") == "iframe"
                and await self._frame_tab(key, o, params["targetId"]) is None
            ):
                return {
                    "error": f"frame-not-yours: iframe {params['targetId']} is not known to be inside a tab you hold. "
                    "Nothing was sent. switch_tab() to its tab, then use iframe_target(url)."
                }
            if (
                self.deny
                and method in GUARDED
                and (
                    denied := await self._attach_denied(
                        params.get("targetId"), None if method == "Target.attachToTarget" else method
                    )
                )
            ):
                return {"error": denied}
            result = await self.cdp.send_raw(method, params)
            if method == "Target.detachFromTarget":
                self._unbind(params["sessionId"])
            if method == "Target.createTarget":
                self._own(key, result["targetId"], current=False, created=True)
            if method == "Target.attachToBrowserTarget":
                self.session_owner[result["sessionId"]] = key
                self.browser_sessions.add(result["sessionId"])
            elif method == "Target.attachToTarget":
                if self._holder(params.get("targetId")) not in (None, key):
                    await _silent(self.cdp.send_raw("Target.detachFromTarget", {"sessionId": result["sessionId"]}))
                    return self._taken(o, params["targetId"])
                self.session_owner.setdefault(result["sessionId"], key)
                self._bind(result["sessionId"], params.get("targetId"))
                if self.info.get(params.get("targetId"), {}).get("type") == "page":
                    await self._take(
                        key, params["targetId"], current=False
                    )  # a raw attach takes the tab like switch_tab
            elif method == "Target.getTargets":
                result = {**result, "targetInfos": [self._visible(key, t) for t in result.get("targetInfos", [])]}
            elif method == "Target.getTargetInfo":
                result = {**result, "targetInfo": self._visible(key, result.get("targetInfo", {}))}
            return {"result": result}
        if sid:  # an explicit session gets exactly that session, never a redirect
            if self.session_owner.get(sid) != key:
                return self._taken(o, sid, "session")
            if self.deny and (denied := self._session_denied(sid, method)):
                return {"error": denied}
            return {"result": await self.cdp.send_raw(method, params, session_id=sid)}
        if o.gone:
            gone, o.gone = o.gone, None
            return {"error": gone}
        tid = await self._current(key, o)
        if self.deny and (info := self.info.get(tid)) and (denied := target_denied(info, method)):
            return {"error": denied}  # a tab that landed on a privileged page: only Page.navigate leaves it
        sid = await self._session(key, o, tid, method)
        return {"result": await self.cdp.send_raw(method, params, session_id=sid)}


def _ipc_handler(d):
    async def handler(reader, writer):
        held = False
        try:
            line = await ipc.read_request(reader)
            if not line:
                return
            req = json.loads(line)
            resp = await d.handle(req)
            held = req.get("meta") == "lease" and resp.get("ok")
            writer.write((json.dumps(resp, default=str) + "\n").encode())
            await writer.drain()
            if held:
                await reader.read(1)
        except Exception as e:
            log(f"conn: {type(e).__name__}")
            try:
                writer.write((json.dumps({"error": str(e)}) + "\n").encode())
                await writer.drain()
            except Exception:
                pass
        finally:
            if held:
                d.busy -= 1
            writer.close()

    return handler


async def serve(d):
    async def sweeper():
        while True:
            await asyncio.sleep(SWEEP_EVERY)
            await _silent(d.sweep())

    tasks = {
        asyncio.create_task(ipc.serve(NAME, _ipc_handler(d))),
        asyncio.create_task(d.stop.wait()),
        asyncio.create_task(sweeper()),
        asyncio.create_task(_watch_cdp(d)),
    }
    _stop_on_signals(d)
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.result()  # surfaces a serve crash
    finally:
        for t in tasks:
            t.cancel()
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass
        ipc.cleanup_endpoint(NAME)


async def _watch_cdp(d):
    task = getattr(d.cdp, "_message_handler_task", None)
    if task is None:
        return
    await asyncio.wait({task})  # never cancels the CDP reader itself
    ws = getattr(d.cdp, "ws", None)
    log(f"CDP connection closed (code={getattr(ws, 'close_code', None)})")
    d.stop.set()


def _stop_on_signals(d):
    loop = asyncio.get_running_loop()

    def on_signal(sig):
        log(f"received {signal.Signals(sig).name}; shutting down")
        loop.remove_signal_handler(sig)
        d.stop.set()

    for name in ("SIGTERM", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            loop.add_signal_handler(sig, on_signal, sig)
        except (NotImplementedError, RuntimeError, ValueError):
            pass  # Windows event loops


async def main(endpoint, profile):
    with chrome.browser_lock(NAME, profile):
        daemon = Daemon()
        persist_cdp_deny_mode(daemon.deny)
        await daemon.start(endpoint, profile)
        try:
            await serve(daemon)
        finally:
            await daemon.cdp.stop()
