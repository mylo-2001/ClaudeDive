"""A browser of ClaudeDive's own, for work that needs no mouse: Chrome, Edge or Chromium with a profile of its own, without the accounts of the person. It is spoken to through two pipes,
so no port is open for others. On Windows it lives on a desktop that nobody sees; on a server it has no window at all. Nothing here needs Windows, except where it says so."""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import queue
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

WIDE, TALL = 1280, 860
# What can be used on the page, with a number for each. It runs in a world of its own: the page cannot see or change it.
LOOK = r"""(() => { const out=[], els=[]; const vis=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>3&&r.height>3&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth&&c.visibility!='hidden'&&c.display!='none'&&+c.opacity>.05};
const walk=(root,f)=>{for(const e of root.querySelectorAll('*')){f(e);if(e.shadowRoot)walk(e.shadowRoot,f)}};
const say=s=>(s||'').replace(/\s+/g,' ').trim();
walk(document,e=>{ if(els.length>150)return; const t=e.tagName,role=e.getAttribute('role')||''; const can=/^(A|BUTTON|INPUT|TEXTAREA|SELECT|SUMMARY)$/.test(t)&&!(t=='A'&&!e.href)||/^(button|link|menuitem|tab|option|checkbox|radio|switch|combobox|textbox|searchbox)$/.test(role)||e.isContentEditable&&!(e.parentElement||{}).isContentEditable;
 if(!can||e.disabled||e.type=='hidden'||!vis(e))return; const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2; let h=document.elementFromPoint(Math.min(innerWidth-1,Math.max(0,x)),Math.min(innerHeight-1,Math.max(0,y))); while(h&&h.shadowRoot&&h.shadowRoot.elementFromPoint(x,y)&&h.shadowRoot.elementFromPoint(x,y)!=h)h=h.shadowRoot.elementFromPoint(x,y);
 if(h&&h!=e&&!e.contains(h)&&!h.contains(e)&&!(e.labels&&[...e.labels].some(l=>l.contains(h))))return;
 const label=e.getAttribute('aria-label')||(e.labels&&e.labels[0]&&e.labels[0].innerText)||e.innerText||e.placeholder||e.title||(e.querySelector&&e.querySelector('img')||{}).alt||e.name||''; els.push(e);
 const kind=t=='INPUT'?(e.type||'text'):t=='A'?'link':t.toLowerCase()=='summary'?'button':role||t.toLowerCase();
 out.push({n:els.length,kind,name:say(label).slice(0,90),value:kind=='password'?'':say(String(e.value||'')).slice(0,60),on:!!e.checked,auto:(e.autocomplete||'')+' '+(e.name||'')+' '+(e.id||''),choices:t=='SELECT'?[...e.options].slice(0,25).map(o=>say(o.text).slice(0,40)):undefined,box:[Math.round(x),Math.round(y),Math.round(r.width),Math.round(r.height)],form:!!e.form||!!(e.closest&&e.closest('form')),fields:(f=>f?[...f.elements].filter(i=>(i.tagName=='TEXTAREA'||i.tagName=='INPUT'&&/^(text|search|email|tel|url|number|password)$/.test(i.type))&&vis(i)).length:0)(e.form||e.closest&&e.closest('form')),href:t=='A'?e.href.slice(0,1500):undefined,own:/^(INPUT|TEXTAREA|SELECT)$/.test(t)&&!/^(submit|button|image|reset|file)$/.test(e.type)||t=='A'&&/^https?:/.test(e.href)&&!role&&!e.closest('form'),to:(f=>{try{return f?new URL((e.getAttribute('formaction')||f.getAttribute('action')||location.href),document.baseURI).hostname:''}catch(x){return ''}})(e.form||e.closest&&e.closest('form'))}); });
globalThis.cdEls=els; const text=(document.body?document.body.innerText:'').replace(/[ \t]+/g,' ').replace(/\n\s*\n+/g,'\n'); return {url:location.href,title:document.title.slice(0,140),things:out,text:text.slice(0,60000),y:Math.round(scrollY),tall:Math.round(document.documentElement.scrollHeight)}; })()"""


def clean() -> dict:
    """The surroundings of the browser: no keys and tokens that other programs left there."""
    return {k: v for k, v in os.environ.items() if not re.search(r"ANTHROPIC|CLAUDE|OPENROUTER|KEY|TOKEN|SECRET|PASSW|CREDENTIAL|^(?:AWS|AZURE|GOOGLE|GH|GITHUB|NPM)_", k, re.I)}


class Trouble(Exception):
    pass


def where() -> str:
    if os.name == "nt":
        for a in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            for b in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
                if (f := Path(os.environ.get(a) or "C:/none") / b).is_file():
                    return str(f)
    if sys.platform == "darwin":
        for a in (Path("/Applications"), Path.home() / "Applications"):
            for n in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
                if (f := a / f"{n}.app/Contents/MacOS/{n}").is_file():
                    return str(f)
    return next((x for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "microsoft-edge-stable", "brave-browser") if (x := shutil.which(n)) and not snap(x)), "")


def snap(exe: str) -> bool:
    """A browser from a snap may not read hidden folders, where our page and its profile are. On Ubuntu chromium-browser is only a small script that starts one."""
    try:
        f = Path(exe).resolve()
        return "/snap" in str(f) or exe.startswith("/snap/") or f.stat().st_size < 20_000 and b"/snap/bin" in f.read_bytes()
    except OSError:
        return True


def public(url: str) -> bool:
    """A page on the open internet. The router, this computer and the rest of the home network are not for a browser that reads what strangers write."""
    try:
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or (u.port or 443) not in (80, 443, 8080, 8443):
            return False
        return bool(reach(u.hostname, u.port or (443 if u.scheme == "https" else 80)))
    except (ValueError, OSError):
        return False


HOME: list = [0.0, []]


def home() -> list:
    """The IPv6 networks of this computer. At home every device has an address of the open internet in there, also the router."""
    if time.time() - HOME[0] > 60:
        some = set()
        try:
            some |= {a[4][0].split("%")[0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET6)}
        except OSError:
            pass
        try:
            with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as x:  # asks only which address would be used; nothing is sent
                x.connect(("2001:4860:4860::8888", 53))
                some.add(x.getsockname()[0].split("%")[0])
        except OSError:
            pass
        HOME[:] = [time.time(), [ipaddress.ip_network(a + "/56", strict=False) for a in some if ipaddress.ip_address(a).is_global]]
    return HOME[1]


def outside(a: str) -> bool:
    x = ipaddress.ip_address(a)
    return x.is_global and not x.is_multicast and not (x.version == 6 and (x.is_site_local or x in ipaddress.ip_network("::/96") or x in ipaddress.ip_network("64:ff9b::/96") or any(x in n for n in home())))


PINS: dict[str, list[str]] = {}  # as long as this browser lives


def reach(host: str, port: int) -> list[tuple[str, int]]:
    """The addresses behind a name, or [] when even one of them is not on the open internet."""
    if port not in (80, 443, 8080, 8443):
        return []
    try:
        if host.lower() in PINS:  # a name keeps the address it had first, or a page could give its own name to a device at home
            return [(a, port) for a in PINS[host.lower()]]
        some = list(dict.fromkeys(a[4][0].split("%")[0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
        if not some or not all(map(outside, some)):
            return []
        PINS[host.lower()] = some
        return [(a, port) for a in some]
    except (ValueError, OSError):
        return []


class Filter(socketserver.ThreadingTCPServer):
    """Everything the browser asks for goes through here, also WebSockets. The address that was checked is the address that is connected, so a name cannot change its meaning in between."""
    daemon_threads = True

    def __init__(self):
        PINS.clear()
        super().__init__(("127.0.0.1", 0), Pipe)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, *a) -> None:
        pass


class Pipe(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        me = self.request
        me.settimeout(20)
        b = b""
        while b"\r\n\r\n" not in b:
            x = me.recv(8192)
            if not x or len(b) > 100_000:
                return
            b += x
        head, rest = b.split(b"\r\n\r\n", 1)
        first, *lines = head.split(b"\r\n")
        how, to, _ = first.decode("latin-1").split(" ", 2)
        tunnel = how == "CONNECT"
        u = urllib.parse.urlsplit("//" + to if tunnel else to)
        if not u.hostname or not tunnel and u.scheme != "http":
            return me.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        out = None
        for a in reach(u.hostname, u.port or (443 if tunnel else 80)):
            try:
                out = socket.create_connection(a, timeout=12)
                break
            except OSError:
                continue
        if not out:
            return me.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        with out:
            if tunnel:
                me.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
                if rest:
                    out.sendall(rest)
            else:  # one request for one connection, or the next one could be meant for another place
                path = urllib.parse.urlunsplit(("", "", u.path or "/", u.query, ""))
                keep = [x for x in lines if not re.match(rb"(?:proxy-[\w-]+|connection|keep-alive):", x, re.I)]
                out.sendall(b"\r\n".join([f"{how} {path} HTTP/1.1".encode("latin-1"), *keep, b"Connection: close"]) + b"\r\n\r\n" + rest)
            end = threading.Thread(target=self.flow, args=(me, out), daemon=True)
            end.start()
            self.flow(out, me)

    @staticmethod
    def flow(a: socket.socket, b: socket.socket) -> None:
        try:
            a.settimeout(300)
            while x := a.recv(65536):
                b.sendall(x)
        except OSError:
            pass
        finally:
            for s in (a, b):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


def near(a: str, b: str) -> bool:
    """Two names of one site, like api.shop.gr and www.shop.gr."""
    a, b = a.removeprefix("www."), b.removeprefix("www.")
    return bool(a and b) and (a == b or a.endswith("." + b) or b.endswith("." + a) or a.count(".") > 1 and a.split(".", 1)[1] == b.split(".", 1)[-1] and len(a.split(".", 1)[1]) > 6)


class Chrome:
    def __init__(self, profile: Path, exe: str = "", desktop: str = "ClaudeDive work"):
        exe = exe or where()
        if not exe:
            raise Trouble("no Chrome, Edge or Chromium here")
        profile.mkdir(parents=True, exist_ok=True)
        self.filter, self.free, self.held, self.lost, self.strict, self.pressed, self.site = Filter(), (0.0, ""), "", "", False, 0.0, ""
        self.n, self.q, self.waits, self.lock, self.page, self.world, self.gone, self.pages, self.known, self.rooms = 0, queue.Queue(), {}, threading.Lock(), "", 0, False, [], {}, {}
        flags = [f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check", "--remote-debugging-pipe", "--disable-features=CalculateNativeWinOcclusion,Translate,MediaRouter,OptimizationHints",
                 "--disable-background-networking", f"--proxy-server=http://127.0.0.1:{self.filter.server_address[1]}", "--proxy-bypass-list=<-loopback>", "--disable-quic", "--disable-sync", "--disable-extensions", "--mute-audio", "--webrtc-ip-handling-policy=disable_non_proxied_udp", "--deny-permission-prompts", f"--window-size={WIDE},{TALL}", "--force-device-scale-factor=1"]
        (self.windows if os.name == "nt" else self.other)(exe, flags, desktop)
        threading.Thread(target=self.read, daemon=True).start()
        try:
            self.call("Browser.setDownloadBehavior", behavior="deny")
            self.call("Target.setDiscoverTargets", discover=True)
            self.call("Target.setAutoAttach", autoAttach=True, waitForDebuggerOnStart=True, flatten=True)  # every page and frame waits until its addresses are watched
        except Trouble:
            self.close()
            raise
        end = time.time() + 10
        while not self.pages and time.time() < end:
            time.sleep(.05)
        if not self.pages:
            self.close()
            raise Trouble("the browser did not open a page")
        self.turn_to(self.pages[-1])

    def windows(self, exe: str, flags: list[str], desktop: str) -> None:
        import ctypes
        import msvcrt

        import win32con
        import win32job
        import win32pipe
        import win32process
        import win32security
        import win32service
        ours = win32security.SECURITY_ATTRIBUTES()
        ours.bInheritHandle = 1
        r1, w1 = win32pipe.CreatePipe(ours, 0)
        r2, w2 = win32pipe.CreatePipe(ours, 0)
        for h in (w1, r2):
            ctypes.windll.kernel32.SetHandleInformation(ctypes.c_void_p(int(h)), 1, 0)
        si = win32process.STARTUPINFO()
        if desktop:  # without a name: where the person is, like the window of /battle
            self.desk = win32service.CreateDesktop(desktop, 0, win32con.GENERIC_ALL, None)
            si.lpDesktop = desktop
        line = subprocess.list2cmdline([exe, *flags, f"--remote-debugging-io-pipes={int(r1)},{int(w2)}", *([] if any(x.startswith("--app=") for x in flags) else ["about:blank"])])
        p, t, self.pid, _ = win32process.CreateProcess(exe, line, None, None, True, 0x4 | 0x400, clean(), None, si)
        self.job = win32job.CreateJobObject(None, "")  # when ClaudeDive ends, however it ends, this browser ends too
        i = win32job.QueryInformationJobObject(self.job, 9)
        i["BasicLimitInformation"]["LimitFlags"] = 0x2000
        win32job.SetInformationJobObject(self.job, 9, i)
        win32job.AssignProcessToJobObject(self.job, p)
        win32process.ResumeThread(t)
        self.p = p
        r1.Close()
        w2.Close()
        self.w = os.fdopen(msvcrt.open_osfhandle(w1.Detach(), 0), "wb", 0)
        self.r = os.fdopen(msvcrt.open_osfhandle(r2.Detach(), os.O_RDONLY), "rb", 0)

    def other(self, exe: str, flags: list[str], _: str) -> None:
        a, b = os.pipe()
        c, d = os.pipe()

        def ends() -> None:  # Chromium reads from 3 and writes to 4
            x, y = os.dup(a), os.dup(d)
            os.dup2(x, 3)
            os.dup2(y, 4)
        self.p = subprocess.Popen([exe, *([] if any(x.startswith("--app=") for x in flags) else ["--headless=new", "about:blank"]), "--disable-dev-shm-usage", *(["--no-sandbox"] if os.environ.get("CLAUDEDIVE_NO_SANDBOX") == "1" else []), *flags], preexec_fn=ends, pass_fds=(3, 4), env=clean(), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(a)
        os.close(d)
        self.w, self.r = os.fdopen(b, "wb", 0), os.fdopen(c, "rb", 0)

    # ---- the wire
    def read(self) -> None:
        b = b""
        try:
            while x := self.r.read(65536):
                b += x
                while b"\0" in b:
                    m, b = b.split(b"\0", 1)
                    self.heard(json.loads(m))
        except (OSError, ValueError):
            pass
        self.gone = True
        for q in list(self.waits.values()):
            q.put({"error": {"message": "the browser is closed"}})

    def heard(self, m: dict) -> None:
        if (q := self.waits.get(m.get("id"))) is not None:
            return q.put(m)
        what, x = m.get("method"), m.get("params") or {}
        if what in ("Target.targetCreated", "Target.targetInfoChanged") and x["targetInfo"]["type"] == "page" and x["targetInfo"]["targetId"] not in self.pages:
            self.pages.append(x["targetInfo"]["targetId"])
        elif what == "Target.targetDestroyed" and x.get("targetId") in self.pages:
            self.pages.remove(x["targetId"])
        elif what == "Target.attachedToTarget":
            sid, kind = x["sessionId"], x["targetInfo"]["type"]
            self.rooms[x["targetInfo"]["targetId"]] = sid
            self.send("Fetch.enable", sid, patterns=[{"urlPattern": "*"}])
            self.send("Network.enable", sid)
            self.send("Network.setBypassServiceWorker", sid, bypass=True)  # a worker of the site would send the request itself, past the gate
            self.send("Target.setAutoAttach", sid, autoAttach=True, waitForDebuggerOnStart=True, flatten=True)
            if kind == "page":
                self.send("Page.enable", sid)
            self.send("Runtime.runIfWaitingForDebugger", sid)
        elif what == "Page.javascriptDialogOpening":  # a question of the page is never answered with yes
            self.send("Page.handleJavaScriptDialog", m.get("sessionId"), accept=False)
        elif what == "Fetch.requestPaused":
            threading.Thread(target=self.gate, args=(x, m.get("sessionId")), daemon=True).start()

    def gate(self, x: dict, session: str) -> None:
        """Every address of a page, also after a redirect, before anything is asked from it."""
        url = x["request"]["url"]
        u = urllib.parse.urlsplit(url)
        host, place, kept = (u.hostname or "").lower(), f"{u.scheme}://{u.netloc}", False
        if url.startswith(("data:", "blob:", "about:")):
            good = True
        else:
            at, good = self.known.get(place, (0, False))
            if time.time() - at > 60:
                good = public(url)
                self.known[place] = time.time(), good
            good = good and url.startswith(("http://", "https://"))
            form = x.get("resourceType") == "Document"
            if good and (form or self.strict) and x["request"].get("method") not in ("GET", "HEAD", "OPTIONS"):
                with self.lock:  # what sends something leaves only after a yes, and only to the place that the person saw: one form, or what the script of the page sends for this press
                    until, to = self.free
                    if form:
                        self.free = (0.0, "")
                if time.time() > until or not (host == to or not form and host.endswith("." + to.removeprefix("www."))):
                    good, kept = False, True
                    if form or time.time() - self.pressed < 8 and near(host, self.site):
                        self.held = host
                    else:  # mostly counters of visitors
                        self.lost = host
        self.send("Fetch.continueRequest" if good else "Fetch.failRequest", session, requestId=x["requestId"], **({} if good else {"errorReason": "Aborted" if kept else "BlockedByClient"}))

    def send(self, method: str, session: str | None = None, **a) -> int:
        with self.lock:
            self.n += 1
            n = self.n
            try:
                self.w.write(json.dumps({"id": n, "method": method, "params": a, **({"sessionId": session} if session else {})}).encode() + b"\0")
            except (OSError, ValueError):
                self.gone = True
        return n

    def call(self, method: str, session: str | None = None, wait: float = 20, **a) -> dict:
        q: queue.Queue = queue.Queue()
        with self.lock:
            n = self.n = self.n + 1
            self.waits[n] = q
            try:
                self.w.write(json.dumps({"id": n, "method": method, "params": a, **({"sessionId": session} if session else {})}).encode() + b"\0")
            except (OSError, ValueError):
                self.waits.pop(n)
                raise Trouble("the browser is closed") from None
        try:
            got = q.get(timeout=wait)
        except queue.Empty:
            raise Trouble("the page does not answer") from None
        finally:
            self.waits.pop(n, None)
        if "error" in got:
            raise Trouble(str(got["error"].get("message"))[:160])
        return got.get("result", {})

    # ---- the page
    def turn_to(self, target: str) -> None:
        end = time.time() + 5
        while target not in self.rooms:
            if time.time() > end:
                raise Trouble("the page did not open")
            time.sleep(.03)
        self.at, self.page = target, self.rooms[target]
        self.call("Emulation.setDeviceMetricsOverride", self.page, width=WIDE, height=TALL, deviceScaleFactor=1, mobile=False)

    def newest(self) -> None:
        """A link that opened a page of its own: go on there. A page that was closed: back to one that is left."""
        if self.pages and self.pages[-1] != self.at:
            old = self.at
            self.turn_to(self.pages[-1])
            if old in self.pages:
                self.send("Target.closeTarget", targetId=old)

    def go(self, url: str) -> None:
        if not public(url):
            raise Trouble("this address is not on the open internet")
        self.let()
        if e := self.call("Page.navigate", self.page, wait=40, url=url).get("errorText"):
            raise Trouble(e)
        self.rest()

    def run(self, code: str) -> object:
        frame = self.call("Page.getFrameTree", self.page)["frameTree"]["frame"]["id"]
        world = self.call("Page.createIsolatedWorld", self.page, frameId=frame, worldName="claudedive")["executionContextId"]
        got = self.call("Runtime.evaluate", self.page, expression=code, contextId=world, returnByValue=True, awaitPromise=True)
        self.world = world
        if "exceptionDetails" in got:
            raise Trouble("the page could not be read")
        return got.get("result", {}).get("value")

    def rest(self, most: float = 8) -> None:
        """Until the page is there and has been quiet for a moment."""
        end, last, same = time.time() + most, None, 0
        time.sleep(.25)
        while time.time() < end and same < 2:
            try:
                now = self.run("document.readyState+'|'+location.href+'|'+(document.body?document.body.innerText.length:0)")
            except Trouble:
                now = None
            same = same + 1 if now and now == last and now.startswith(("complete", "interactive")) else 0
            last = now
            time.sleep(.25)

    def let(self, host: str = "") -> None:
        """The person said yes: one form may leave, to this host."""
        with self.lock:
            self.free = (time.time() + 12, host.lower()) if host else (0.0, "")

    def careful(self, on: bool = True) -> None:
        """Something was filled in here: from now on nothing that sends leaves without a yes, whatever way the page has for it."""
        self.strict = bool(on)

    def look(self) -> dict:
        self.newest()
        held, self.held = self.held, ""
        lost, self.lost = self.lost, ""
        got = self.run(LOOK)
        if not isinstance(got, dict):
            raise Trouble("the page could not be read")
        got = json.loads(json.dumps(got, ensure_ascii=False).encode("utf-8", "replace"))  # half a letter in a name must not break what comes after
        self.site = (urllib.parse.urlsplit(got["url"]).hostname or "").lower()
        return got | {"held": held, "lost": lost}

    def picture(self, quality: int = 70) -> bytes:
        return base64.b64decode(self.call("Page.captureScreenshot", self.page, format="jpeg", quality=quality)["data"])

    def click(self, x: float, y: float) -> None:
        self.pressed = time.time()
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", self.page, type=kind, x=x, y=y, **({} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}))

    def key(self, name: str) -> None:
        code = {"Enter": 13, "Tab": 9, "Escape": 27, "Backspace": 8, "PageDown": 34, "PageUp": 33, "ArrowDown": 40, "ArrowUp": 38}[name]
        self.pressed = time.time()
        for kind in ("keyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", self.page, type=kind, key=name, code=name, windowsVirtualKeyCode=code, **({"text": "\r"} if name == "Enter" and kind == "keyDown" else {}))

    def write(self, text: str) -> None:
        self.call("Input.insertText", self.page, text=text)

    def close(self) -> None:
        if f := getattr(self, "filter", None):  # a window of ours has none
            threading.Thread(target=lambda: (f.shutdown(), f.server_close()), daemon=True).start()
        if not self.gone:
            try:
                self.call("Browser.close", wait=3)
            except Trouble:
                pass
        if os.name == "nt":
            self.job = None  # the last handle: whatever is left ends now
        elif self.p.poll() is None:
            self.p.kill()


def view(page: Path, home: Path) -> bool:
    """A finished page in a window without any way out: no internet, no home network, no accounts. A page that was made from strange material could carry something away otherwise."""
    if not (exe := where()):
        return False
    home.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([exe, f"--app={page.resolve().as_uri()}", f"--user-data-dir={home}", "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-sync", "--disable-extensions",
                      "--disable-component-update", "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>", "--host-resolver-rules=MAP * ~NOTFOUND", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                      "--webrtc-ip-handling-policy=disable_non_proxied_udp", "--deny-permission-prompts", "--dns-prefetch-disable", "--window-size=1200,820", *([] if os.name == "nt" else ["--password-store=basic", "--use-mock-keychain"])],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **({} if os.name == "nt" else {"start_new_session": True}))
    return True


class Page(Chrome):
    """A window of ours: one page from our own folder in Chrome or Edge, without internet and without the accounts of the person.
    No other address can be opened in it. What it says comes through the pipe to heard_page, and tell() answers; there is no open port."""

    def __init__(self, page: Path, home: Path, said, name: str, place: tuple = (1000, 720, None, None)):
        self.n, self.waits, self.lock, self.page, self.gone, self.up = 0, {}, threading.Lock(), "", False, threading.Event()
        self.url, self.said, self.name, self.target = page.as_uri(), said, name, ""
        exe = where()
        if not exe:
            raise Trouble("no Chrome, Edge or Chromium here")
        home.mkdir(parents=True, exist_ok=True)
        wide, high, left, top = place
        flags = [f"--app={self.url}", f"--user-data-dir={home}", "--no-first-run", "--no-default-browser-check", "--remote-debugging-pipe", "--disable-background-networking", "--disable-sync", "--disable-extensions", "--disable-component-update",
                 "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>", "--autoplay-policy=no-user-gesture-required", "--disable-features=Translate,MediaRouter,OptimizationHints,msEdgeSidebarV2", f"--window-size={round(wide)},{round(high)}",
                 *([] if left is None else [f"--window-position={round(left)},{round(top)}"]), *([] if os.name == "nt" else ["--password-store=basic", "--use-mock-keychain", "--class=claudedive"])]
        (self.windows if os.name == "nt" else self.other)(exe, flags, "")
        threading.Thread(target=self.read, daemon=True).start()
        self.send("Browser.setDownloadBehavior", behavior="deny")
        self.send("Target.setDiscoverTargets", discover=True)

    def heard(self, m: dict) -> None:
        what, x = m.get("method"), m.get("params") or {}
        if (q := self.waits.get(m.get("id"))) is not None:
            q.put(m)
        elif what == "Target.targetCreated" and x["targetInfo"]["type"] == "page":
            if self.page or x["targetInfo"]["url"] not in (self.url, "", "about:blank"):
                self.send("Target.closeTarget", targetId=x["targetInfo"]["targetId"])
            else:
                self.page = "-"
                self.target = x["targetInfo"]["targetId"]
                self.send("Target.attachToTarget", targetId=self.target, flatten=True)
        elif what == "Target.targetDestroyed" and x.get("targetId") == self.target:
            self.gone = True
        elif what == "Target.attachedToTarget":
            self.page = x["sessionId"]
            for one in ("Page.enable", "Runtime.enable"):
                self.send(one, self.page)
            self.send("Runtime.addBinding", self.page, name="cd")
            self.up.set()
        elif what == "Page.frameNavigated" and x["frame"].get("url") not in (self.url, "about:blank", ""):
            self.gone = True  # something else was opened here, like a file dropped on the window
        elif what == "Runtime.bindingCalled" and x.get("name") == "cd" and len(x.get("payload", "")) < 8000:
            try:
                self.said(json.loads(x["payload"]))
            except ValueError:
                pass

    def ready(self, wait: float = 20) -> bool:
        end = time.time() + wait
        if not self.up.wait(wait):
            return False
        while time.time() < end:
            try:
                if self.call("Runtime.evaluate", self.page, wait=5, expression=f"typeof {self.name}==='object'&&document.readyState==='complete'", returnByValue=True)["result"].get("value"):
                    return True
            except Trouble:
                pass
            time.sleep(.05)
        return False

    def tell(self, x: dict) -> None:
        self.send("Runtime.evaluate", self.page, expression=f"{self.name}.on({json.dumps(x)})")
