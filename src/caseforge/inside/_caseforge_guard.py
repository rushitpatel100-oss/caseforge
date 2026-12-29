"""Loaded first in every process that runs generated tests or the code under test.

Generated tests call real code with invented arguments. Without a guard, a test of a payment module could reach the
payment provider, and a test of a clean-up script could delete the user's files. The guard refuses network access,
other programs, and writes outside the project copy, and limits memory, so that a mutant cannot exhaust the machine.

This stops accidents. It is not a security sandbox: Python code that wants to get around an audit hook can.
Must not import caseforge: the project under test decides what is importable here.
"""

import os
import sys


def _real(path) -> str:
    return os.path.normcase(os.path.realpath(path))  # Windows: C:\\Temp and c:\\temp are one place


ALLOWED = set(os.environ.pop("CASEFORGE_ALLOW", "").split(","))
WRITABLE = [_real(p) for p in os.environ.pop("CASEFORGE_WRITABLE", "").split(os.pathsep) if p]
MEMORY = int(os.environ.pop("CASEFORGE_MEMORY", "0"))

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
NOWHERE = {_real(os.devnull), os.path.normcase(os.path.abspath(os.devnull)), os.path.normcase(os.devnull)}
PROGRAMS = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "pty.spawn"}
# event -> how many of its first arguments are paths that change
CHANGES = {"os.remove": 1, "os.rename": 2, "os.rmdir": 1, "os.mkdir": 1, "os.truncate": 1, "os.chmod": 1,
           "os.chown": 1, "shutil.rmtree": 1, "shutil.move": 2}


def _inside(path) -> bool:
    if isinstance(path, int):  # already open
        return True
    if os.path.normcase(os.fsdecode(path)) in NOWHERE:  # Windows: nul has several names
        return True
    path = _real(os.fsdecode(path))
    return path in NOWHERE or any(
        path == root or path.startswith(root.rstrip(os.sep) + os.sep) for root in WRITABLE)


def _local(host) -> bool:
    host = os.fsdecode(host) if isinstance(host, (str, bytes)) else ""
    return host in ("", "localhost", "::1", "0.0.0.0", "::") or host.startswith("127.")  # noqa: S104


def _refuse(kind: str, what: str) -> None:
    raise PermissionError(f"CaseForge blocked {kind}: {what}. Replace it with a fake in the test "
                          f"(or run with --allow {kind})")


def _watch(event: str, args: tuple) -> None:
    if event == "open" and "files" not in ALLOWED:
        path, mode, flags = args
        writes = any(c in mode for c in "wax+") if isinstance(mode, str) else bool((flags or 0) & WRITE_FLAGS)
        if writes and path is not None and not _inside(path):
            _refuse("files", f"writing {os.fsdecode(path)}")
    elif event in CHANGES and "files" not in ALLOWED:
        for path in args[:CHANGES[event]]:
            if not _inside(path):
                _refuse("files", f"{event} on {os.fsdecode(path)}")
    elif event in PROGRAMS and "programs" not in ALLOWED:
        _refuse("programs", f"starting {args[0]!r}")
    elif event in ("socket.connect", "socket.sendto") and "network" not in ALLOWED:
        address = args[1]  # a string is a Unix socket
        if isinstance(address, tuple) and not _local(address[0]):
            _refuse("network", f"connecting to {address[0]}")
    elif event == "socket.getaddrinfo" and "network" not in ALLOWED and not _local(args[0]):
        _refuse("network", f"looking up {args[0]}")


if MEMORY:
    try:  # Unix only, and macOS accepts it without enforcing it
        import resource

        _, hard = resource.getrlimit(resource.RLIMIT_DATA)
        resource.setrlimit(resource.RLIMIT_DATA, (MEMORY if hard < 0 else min(MEMORY, hard), hard))
    except (ImportError, OSError, ValueError):
        pass
sys.addaudithook(_watch)
