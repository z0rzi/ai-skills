"""A page open in headless Brave, with no network: for checking a drawing before the owner sees it.

Brave is driven through its debugging pipe. `--dump-dom` is not used: it prints nothing and never
exits here. Each page gets a browser profile of its own, thrown away with it.
"""

import json
import os
import select
import signal
import subprocess
import tempfile
import time

# How long Brave has to start, then the page to answer. Both together take about a second.
SECONDS = 5

BRAVE = [
    "brave",
    "--headless",
    "--no-first-run",
    "--remote-debugging-pipe",
    "--host-resolver-rules=MAP * ~NOTFOUND",
]
# Brave reads its commands on file descriptor 3 and answers on 4.
ON_PIPES = ["sh", "-c", 'exec "$@" 3<&0 4>&1 </dev/null >/dev/null 2>&1', "sh"]


class Failed(Exception):
    """The page could not be opened, or a script on it failed."""


class Hung(Failed):
    """Brave works, and the page it opened does not answer."""


class Page:
    def __init__(self, path, seconds=SECONDS):
        self.seconds = seconds
        self.start_clock(Failed)
        self.profile = tempfile.TemporaryDirectory(
            prefix="sketch-brave-", ignore_cleanup_errors=True
        )
        self.brave = subprocess.Popen(
            [*ON_PIPES, *BRAVE, f"--user-data-dir={self.profile.name}", "about:blank"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            start_new_session=True,
        )
        self.received = b""
        self.sent = 0
        self.session = None
        try:
            self.open(path)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def start_clock(self, late_error):
        """Starts the time Brave has to answer, after which `late_error` is raised."""
        self.deadline = time.monotonic() + self.seconds
        self.late_error = late_error

    def open(self, path):
        target = self.send("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.send("Target.attachToTarget", targetId=target, flatten=True)[
            "sessionId"
        ]
        self.send("Page.enable")
        self.start_clock(Hung)
        self.send("Page.navigate", url=path.as_uri())
        while self.receive().get("method") != "Page.loadEventFired":
            pass

    def evaluate(self, expression):
        """The value of a JavaScript expression on the page, once its promise settles."""
        answer = self.send(
            "Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True
        )
        if "exceptionDetails" in answer:
            thrown = answer["exceptionDetails"]
            raise Failed(thrown.get("exception", {}).get("description", thrown["text"]))
        return answer["result"].get("value")

    def send(self, method, **params):
        self.sent += 1
        message = {"id": self.sent, "method": method, "params": params}
        if self.session:
            message["sessionId"] = self.session
        try:
            self.brave.stdin.write(json.dumps(message).encode() + b"\0")
            self.brave.stdin.flush()
        except BrokenPipeError:
            raise Failed("headless Brave stopped") from None
        while True:
            answer = self.receive()
            if answer.get("id") == self.sent:
                if "error" in answer:
                    raise Failed(answer["error"]["message"])
                return answer["result"]

    def receive(self):
        pipe = self.brave.stdout.fileno()
        while b"\0" not in self.received:
            left = self.deadline - time.monotonic()
            if left <= 0 or not select.select([pipe], [], [], left)[0]:
                raise self.late_error(f"headless Brave was killed: no answer after {self.seconds} seconds")
            read = os.read(pipe, 1 << 20)
            if not read:
                raise Failed("headless Brave stopped")
            self.received += read
        message, self.received = self.received.split(b"\0", 1)
        return json.loads(message)

    def close(self):
        os.killpg(self.brave.pid, signal.SIGKILL)
        self.brave.wait()
        self.brave.stdin.close()
        self.brave.stdout.close()
        self.profile.cleanup()
