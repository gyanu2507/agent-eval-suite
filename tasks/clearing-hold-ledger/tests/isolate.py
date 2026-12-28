"""Run a submission where it can't reach the grader.

Harbor grades in its own container, so the agent's shell never touches the
grader. The submitted code still has to run there. This module runs it as
`nobody` in a separate process, with the grader's files readable only by root,
and passes plain values back over a pipe.

grade.py uses the same worker outside a container. There the submission has
its own process but still runs as you, so it can read and write your files.

The original is scripts/harbor/isolate.py. sync.py copies it into every task's
tests/ folder, because Harbor builds each grading image from that folder alone.
"""

from __future__ import annotations

import ast
import contextlib
import json
import os
import pwd
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

MAX_LINE = 10_000_000
MAX_PROCESSES = 64

# Runs in the submission's process. The pipe ends move to private descriptors
# first, so a stray print() can't corrupt a reply.
WORKER = r"""
import ast, importlib, os, sys
from decimal import Decimal
from fractions import Fraction

requests, replies = os.fdopen(os.dup(0), "r"), os.fdopen(os.dup(1), "w")
null = os.open(os.devnull, os.O_RDWR)
os.dup2(null, 0)
os.dup2(null, 1)


def plain(x):
    if x is None:
        return None
    for kind in (bool, int, float, str, bytes):
        if isinstance(x, kind):
            return kind(x)
    if isinstance(x, (Decimal, Fraction)):
        return float(x)
    if isinstance(x, (bytearray, memoryview)):
        return bytes(x)
    if isinstance(x, dict):
        return {plain(k): plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [plain(v) for v in x]
    if isinstance(x, tuple):
        return tuple(plain(v) for v in x)
    raise TypeError(f"can't return a {type(x).__name__}")


app, module, name = sys.argv[1:4]
sys.path.insert(0, app)
objects = {}
target = getattr(importlib.import_module(module), name)
for line in requests:
    action, key, method, args = ast.literal_eval(line)
    try:
        if action == "call":
            value = plain(target(*args))
        elif action == "new":
            objects.clear()
            objects[key] = target(*args)
            value = None
        else:
            value = plain(getattr(objects[key], method)(*args))
        reply = (True, value)
    except Exception as exc:
        reply = (False, repr(exc)[:400])
    replies.write(repr(reply) + "\n")
    replies.flush()
"""


class SubmissionError(RuntimeError):
    """The submission crashed, hung or answered with something unreadable."""


def _as_nobody() -> dict[str, Any]:
    """Popen arguments for untrusted code. Outside a container (not root) the user stays the same."""
    options: dict[str, Any] = {"start_new_session": True}
    if os.geteuid() == 0:
        nobody = pwd.getpwnam("nobody")

        def limit() -> None:
            import resource

            resource.setrlimit(resource.RLIMIT_NPROC, (MAX_PROCESSES, MAX_PROCESSES))

        options.update(user=nobody.pw_uid, group=nobody.pw_gid, extra_groups=[], preexec_fn=limit)
    return options


def _environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    return {"PATH": os.environ.get("PATH", os.defpath), "HOME": "/tmp", "LANG": "C.UTF-8", **(extra or {})}


def _stop(proc: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGKILL)
    proc.kill()
    proc.wait()
    stop_leftovers()


def stop_leftovers() -> None:
    """Kill anything the submission left running, including processes that changed session."""
    if os.geteuid() != 0 or not Path("/proc").is_dir():
        return
    nobody = pwd.getpwnam("nobody").pw_uid
    for _ in range(100):
        alive = []
        for entry in Path("/proc").iterdir():
            with contextlib.suppress(OSError, ValueError):
                pid = int(entry.name)
                state = (entry / "stat").read_text().rsplit(")", 1)[1].split()[0]
                if entry.stat().st_uid == nobody and state != "Z":
                    alive.append(pid)
        if not alive:
            return
        for pid in alive:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        time.sleep(0.02)
    raise RuntimeError("submission processes would not stop")


class Worker:
    """Calls a function, or methods on an object, that live in the submission's process."""

    def __init__(self, app: Path, module: str, name: str, timeout: float = 60) -> None:
        self._proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", WORKER, str(app), module, name],
            cwd=app,
            env=_environment(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            **_as_nobody(),
        )
        self._deadline = time.monotonic() + timeout
        self._unread = b""
        self._made = 0

    # Reads and writes watch the clock themselves. Killing the submission isn't
    # enough to end them, because a child it left behind can hold the pipes open.
    def _wait(self, readers: list, writers: list) -> None:
        left = self._deadline - time.monotonic()
        if left <= 0 or not any(select.select(readers, writers, [], left)):
            raise TimeoutError

    def _send(self, text: str) -> None:
        data = text.encode()
        while data:
            self._wait([], [self._proc.stdin])
            data = data[os.write(self._proc.stdin.fileno(), data[: select.PIPE_BUF]) :]

    def _receive(self) -> str:
        while b"\n" not in self._unread:
            self._wait([self._proc.stdout], [])
            chunk = os.read(self._proc.stdout.fileno(), 1 << 16)
            if not chunk or len(self._unread) > MAX_LINE:
                raise ValueError
            self._unread += chunk
        line, _, self._unread = self._unread.partition(b"\n")
        return line.decode()

    def _ask(self, *request: Any) -> Any:
        try:
            self._send(repr(request) + "\n")
            ok, value = ast.literal_eval(self._receive())
        except (OSError, ValueError, TypeError, SyntaxError, MemoryError, RecursionError) as exc:
            raise SubmissionError(f"no usable answer from the submission ({type(exc).__name__})") from None
        if not ok:
            raise SubmissionError(str(value))
        return value

    def call(self, *args: Any) -> Any:
        return self._ask("call", None, None, args)

    def new(self, *args: Any) -> Remote:
        self._made += 1
        self._ask("new", self._made, None, args)
        return Remote(self, self._made)

    def close(self) -> None:
        _stop(self._proc)
        self._proc.stdin.close()
        self._proc.stdout.close()


@contextlib.contextmanager
def single_file(submission: Path, name: str, timeout: float = 60) -> Iterator[Worker]:
    """A worker for a one-file submission, run from a folder that holds nothing else."""
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)
        copy = Path(tmp) / "submission.py"
        shutil.copyfile(submission, copy)
        os.chmod(copy, 0o644)
        worker = Worker(Path(tmp), copy.stem, name, timeout)
        try:
            yield worker
        finally:
            worker.close()


class Remote:
    """Stands in for one object in the submission's process."""

    def __init__(self, worker: Worker, key: int) -> None:
        self._worker, self._key = worker, key

    def __getattr__(self, method: str) -> Any:
        return lambda *args: self._worker._ask("method", self._key, method, args)


def _regular(path: Path) -> bool:
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except OSError:
        return False


def _drop_special_files(tree: Path) -> None:
    for folder, dirs, files in os.walk(tree):
        for name in dirs + files:
            path = Path(folder) / name
            mode = path.lstat().st_mode
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                path.unlink()


def _give(tree: Path, uid: int, gid: int) -> None:
    for folder, dirs, files in os.walk(tree):
        for path in [Path(folder), *(Path(folder) / f for f in dirs + files)]:
            os.chown(path, uid, gid, follow_symlinks=False)


def run(cmd: list[str], *, cwd: Path, env: dict[str, str], timeout: float, **_: Any) -> subprocess.CompletedProcess:
    """subprocess.run for a submitted script that writes files into cwd."""
    cwd = Path(cwd)
    root = os.geteuid() == 0
    if root:
        nobody = pwd.getpwnam("nobody")
        os.chmod(cwd.parent, 0o755)
        _give(cwd, nobody.pw_uid, nobody.pw_gid)
    # A file, not a pipe: a background child holding a pipe open would block the read.
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            [cmd[0], "-B", *cmd[1:]],
            cwd=cwd,
            env=_environment({"APP_DIR": env["APP_DIR"]}),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            **_as_nobody(),
        )
        try:
            code = proc.wait(timeout)
        finally:
            _stop(proc)
        log.seek(max(0, log.seek(0, os.SEEK_END) - 2000))
        tail = log.read().decode(errors="replace")
    if root:
        _give(cwd, 0, 0)
    _drop_special_files(cwd)
    return subprocess.CompletedProcess(cmd, code, "", tail)


@contextlib.contextmanager
def collected(submitted: Path) -> Iterator[Path]:
    """A copy of the submitted app holding only its regular files, so no link can point into the grader."""
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)
        app = Path(tmp) / "app"
        app.mkdir()
        if not submitted.is_symlink():
            for folder, dirs, files in os.walk(submitted):
                here = app / Path(folder).relative_to(submitted)
                dirs[:] = [d for d in dirs if d != "__pycache__" and not (Path(folder) / d).is_symlink()]
                for name in dirs:
                    (here / name).mkdir()
                for name in files:
                    if _regular(Path(folder) / name):
                        shutil.copyfile(Path(folder) / name, here / name)
        for folder, _, files in os.walk(app):
            os.chmod(folder, 0o755)
            for name in files:
                os.chmod(Path(folder) / name, 0o644)
        yield app


def unchanged(app: Path, pristine: Path, names: list[str]) -> bool:
    return all(_regular(app / n) and (app / n).read_bytes() == (pristine / n).read_bytes() for n in names)


def write_reward(out: Path, result: dict[str, Any]) -> None:
    """Leave the reward for Harbor, after nothing else can write there."""
    stop_leftovers()
    out.mkdir(parents=True, exist_ok=True)
    for name in ("reward.txt", "reward.json", "checks.json"):
        (out / name).unlink(missing_ok=True)
    (out / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "reward.txt").write_text(f"{int(result['pass'])}\n")
    print(json.dumps(result, indent=2))
