"""Run everything CI runs on a clean copy of the commit being pushed.

The git hook `pre-push` runs it. The working tree may hold changes not committed, files
not tracked, the athlete's `private/` and `data/` folders and settings in the
environment: a check run there could pass where a clean checkout fails. So the commit is
checked out in a worktree of its own, kept between pushes so its installed dependencies
are reused, cleaned of every file git does not track but those, and checked with an
environment holding only what the tools need.
"""

import os
import subprocess  # nosec B404
import sys
from pathlib import Path

PUSHED_COMMIT_ENV = "PRE_COMMIT_TO_REF"
"""Variable pre-commit sets to the commit a push sends."""

REPOSITORY = Path(__file__).resolve().parents[1]
"""Root of the repository the push comes from."""

CHECKOUT = Path.home() / ".cache" / "mycoach" / "pushed-check"
"""Worktree the pushed commit is checked in, outside the repository."""

KEPT_UNTRACKED = (".venv", "web/node_modules")
"""Installed dependencies kept between pushes; the install brings them to the lockfiles."""

KEPT_VARIABLES = frozenset(
    {
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "TERM",
        "LANG",
        "LC_ALL",
        "TMPDIR",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "XDG_RUNTIME_DIR",
        "DOCKER_HOST",
    }
)
"""Variables the tools need; the product's settings and every key are left out."""

GIT = "git"
"""Program of git, found on the `PATH` as the hook finds it."""

CURRENT_COMMIT = "HEAD"
"""Revision checked when the script runs outside a push."""

INSTALL_TASK = "install:deps"
"""Task installing the dependencies from the lockfiles, without touching the git hooks."""

CHECK_TASK = "ci"
"""Task running everything CI runs."""


def _run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    """Run a command, stopping the check when it fails.

    Args:
        command: Program and arguments.
        cwd: Folder it runs in.
        env: Environment, the current one when `None`.

    Raises:
        subprocess.CalledProcessError: The command failed.
    """
    subprocess.run(command, cwd=cwd, env=env, check=True)  # noqa: S603  # nosec B603


def _clean_environment(repository: Path) -> dict[str, str]:
    """Build the environment the check runs in.

    Args:
        repository: Root of the repository the push comes from, whose virtual
            environment must not leak into the check.

    Returns:
        The kept variables, a `PATH` without the repository's folders, and the
        worktree trusted by mise.
    """
    env = {name: value for name, value in os.environ.items() if name in KEPT_VARIABLES}
    folders = os.environ.get("PATH", "").split(os.pathsep)
    outside = [folder for folder in folders if not Path(folder).is_relative_to(repository)]
    env["PATH"] = os.pathsep.join(outside)
    env["MISE_TRUSTED_CONFIG_PATHS"] = str(CHECKOUT)
    return env


def _check_out(repository: Path, commit: str) -> None:
    """Put the commit in the worktree, with no file git does not track but the kept ones.

    Args:
        repository: Root of the repository the push comes from.
        commit: Commit being pushed.
    """
    _run([GIT, "worktree", "prune"], repository)
    if not (CHECKOUT / ".git").exists():
        CHECKOUT.parent.mkdir(parents=True, exist_ok=True)
        _run([GIT, "worktree", "add", "--detach", str(CHECKOUT), commit], repository)
        return
    _run([GIT, "checkout", "--detach", "--force", commit], CHECKOUT)
    excluded = [argument for kept in KEPT_UNTRACKED for argument in ("-e", kept)]
    _run([GIT, "clean", "-fdx", *excluded], CHECKOUT)


def _resolve(revision: str) -> str:
    """Name a revision of the repository by its commit, as the worktree cannot read it.

    Args:
        revision: Commit, branch or `HEAD` of the repository the push comes from.

    Returns:
        Its full commit hash.
    """
    answer = subprocess.run(  # noqa: S603  # nosec B603
        [GIT, "rev-parse", "--verify", f"{revision}^{{commit}}"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    return answer.stdout.strip()


def main() -> int:
    """Check the pushed commit as CI would.

    Returns:
        Process exit code: an error when a step of the check fails.
    """
    try:
        commit = _resolve(os.environ.get(PUSHED_COMMIT_ENV) or CURRENT_COMMIT)
        print(f"Checking {commit} in {CHECKOUT}, as CI would", file=sys.stderr)
        _check_out(REPOSITORY, commit)
        env = _clean_environment(REPOSITORY)
        _run(["mise", "run", INSTALL_TASK], CHECKOUT, env)
        _run(["mise", "run", CHECK_TASK], CHECKOUT, env)
    except subprocess.CalledProcessError as error:
        print(f"The pushed commit fails the check: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
