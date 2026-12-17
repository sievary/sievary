"""Run agent CLIs inside bwrap with every claim store hidden.

Blind reviewers must not be able to read the claim under review from disk.
Directories that hold claims, reviews, transcripts or mail are replaced by empty
tmpfs mounts, including the run store that holds every earlier packet and report.
Only the current packet directory is mounted back (read-write), plus, read-only,
any interpreter environment the packet names that lies inside a hidden store.
"""

from pathlib import Path

HOME = Path.home()

# Places on this machine that hold candidate claims, reviews, agent transcripts or mail.
HIDDEN_DIRS = [
    HOME / "sievary",
    HOME / "scientific-correctness",
    HOME / "scientific-correctness-audit",
    HOME / "scientific-software-audit",
    HOME / "bugs",
    HOME / "sc-review" / "runs",
    HOME / ".claude" / "projects",
    HOME / ".codex" / "sessions",
    HOME / ".codex2" / "sessions",
    HOME / ".codex3" / "sessions",
    HOME / ".config" / "codex-context",
    HOME / ".local" / "share" / "cops",
    HOME / "cops-worktrees",
    Path("/tmp/claude-1000"),
]
# Hidden as well for agent reviewers (blind=True); script runs such as g6.py need these stores.
AGENT_HIDDEN_DIRS = [
    HOME / ".local" / "share" / "sievary",  # every gate run's packet, report and agent output
    HOME / ".cache" / "sievary-w5-20261205",  # W5's checks, calibration artifacts and environments
]
HIDDEN_FILES = [
    HOME / "sc-review" / "AUDIT-NOTES.md",
]
# The owner's global agent instructions (mail, memory, other projects) must not reach reviewers.
AGENT_HIDDEN_FILES = [
    HOME / ".codex" / "AGENTS.md",
    HOME / ".codex2" / "AGENTS.md",
    HOME / ".codex3" / "AGENTS.md",
    HOME / ".claude" / "CLAUDE.md",
]


def tilde(path) -> str:
    """Record a local path without the account name: /home/<user>/x becomes ~/x."""
    s, home = str(path), str(Path.home())
    return "~" + s[len(home):] if s == home or s.startswith(home + "/") else s


def env_root(python) -> Path:
    """The environment directory of an interpreter path such as <env>/bin/python (not resolved through symlinks)."""
    path = Path(python).expanduser()
    return path.parent.parent if path.parent.name == "bin" else path.parent


def bwrap_prefix(workdir: Path, python=None, blind=False) -> list[str]:
    """Return the bwrap argv prefix that hides claim stores and binds workdir (and the packet's interpreter env)."""
    workdir = workdir.resolve()
    args = ["bwrap", "--dev-bind", "/", "/", "--die-with-parent"]
    seen = set()
    # bwrap cannot mount over a symlink; hide the real directory instead (the link then points into an empty tmpfs).
    # Stores that contain the workdir are hidden too; the workdir alone is mounted back below.
    for directory in (d.resolve() for d in HIDDEN_DIRS + (AGENT_HIDDEN_DIRS if blind else []) if d.exists()):
        if directory.is_dir() and directory not in seen and (blind or not workdir.is_relative_to(directory)):
            seen.add(directory)
            args += ["--tmpfs", str(directory)]
    for path in (p.resolve() for p in HIDDEN_FILES + (AGENT_HIDDEN_FILES if blind else []) if p.exists()):
        if path.is_file():
            args += ["--ro-bind", "/dev/null", str(path)]
    if python:
        for root in {env_root(python), env_root(python).resolve(), env_root(Path(python).expanduser().resolve())}:
            if root.is_dir() and any(root.is_relative_to(d) for d in seen):
                args += ["--ro-bind", str(root), str(root)]
    args += ["--bind", str(workdir), str(workdir), "--chdir", str(workdir)]
    return args
