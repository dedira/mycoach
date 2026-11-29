"""Run everything CI runs on a clean copy of the commit being pushed.

The git hook `pre-push` runs it. The working tree may hold changes not committed, files
not tracked, the athlete's `private/` and `data/` folders and settings in the
environment: a check run there could pass where a clean checkout fails. So the commit is
checked out in a worktree of its own, kept between pushes so its installed dependencies
are reused, cleaned of every file git does not track but those, and checked with an
environment holding only what the tools need. pre-commit hands the hook one pushed
commit: a push of several branches checks the first one only. The check runs on Linux
and macOS; on Windows it stops and says to push from WSL.
"""

import os
import shutil
import subprocess  # nosec B404
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

PUSHED_COMMIT_ENV = "PRE_COMMIT_TO_REF"
"""Variable pre-commit sets to the commit a push sends."""

REPOSITORY = Path(__file__).resolve().parents[1]
"""Root of the repository the push comes from."""

CHECKOUT = Path.home() / ".cache" / "mycoach" / "pushed-check"
"""Worktree the pushed commit is checked in, outside the repository."""

CHECKOUT_LOCK = CHECKOUT.with_name("pushed-check.lock")
"""File locked for the length of a check, so two pushes never share the worktree."""

KEPT_UNTRACKED = (".venv", "web/node_modules")
"""Installed dependencies kept between pushes; the install brings them to the lockfiles."""

KEPT_VARIABLES = frozenset(
    {
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "TERM",
        "TMPDIR",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "XDG_RUNTIME_DIR",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "no_proxy",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
        "NODE_EXTRA_CA_CERTS",
    }
)
"""Variables the tools need to run, download and trust certificates."""

RUNNER_VARIABLES = {"TZ": "UTC", "LANG": "C.UTF-8", "CI": "true"}
"""Time zone, locale and CI flag of the GitHub runners, so a test that depends on them
fails here as it would in CI. The locale matches the runners on Linux only: macOS has no
`C.UTF-8` and falls back to `C`, still reading and writing UTF-8."""

UNSUPPORTED_PLATFORM = "win32"
"""Platform whose file locks the check cannot take."""

KEPT_PREFIXES = ("DOCKER_", "PLAYWRIGHT_", "PNPM_")
"""Prefixes of the tools' own settings; the product's settings and its keys have none."""

KEPT_MISE_VARIABLES = frozenset(
    {
        "MISE_DATA_DIR",
        "MISE_CACHE_DIR",
        "MISE_CONFIG_DIR",
        "MISE_STATE_DIR",
        "MISE_GLOBAL_CONFIG_FILE",
    }
)
"""Where mise keeps its tools; the variables mise sets for a running task are left out,
since they name the athlete's working tree."""

MISE_TRUSTED_ENV = "MISE_TRUSTED_CONFIG_PATHS"
"""Variable listing the folders whose mise configuration runs without a prompt."""

GIT_PREFIX = "GIT_"
"""Prefix of the variables git hands its hooks, which would point git at the athlete's
working tree instead of the worktree of the check."""

GIT = "git"
"""Program of git, found on the `PATH` as the hook finds it."""

CURRENT_COMMIT = "HEAD"
"""Revision checked when the script runs outside a push."""

INSTALL_TASK = "install:deps"
"""Task installing the dependencies from the lockfiles, without touching the git hooks."""

CHECK_TASK = "ci"
"""Task running everything CI runs."""


def _run(command: list[str], cwd: Path, env: dict[str, str]) -> None:
    """Run a command, stopping the check when it fails.

    Args:
        command: Program and arguments.
        cwd: Folder it runs in.
        env: Environment it runs with.

    Raises:
        subprocess.CalledProcessError: The command failed.
    """
    subprocess.run(command, cwd=cwd, env=env, check=True)  # noqa: S603  # nosec B603


def _read(command: list[str], cwd: Path, env: dict[str, str]) -> str:
    """Run a command and read what it prints.

    Args:
        command: Program and arguments.
        cwd: Folder it runs in.
        env: Environment it runs with.

    Returns:
        Its standard output, stripped.

    Raises:
        subprocess.CalledProcessError: The command failed.
    """
    answer = subprocess.run(  # noqa: S603  # nosec B603
        command, cwd=cwd, env=env, capture_output=True, text=True, check=True
    )
    return answer.stdout.strip()


def _git_environment() -> dict[str, str]:
    """Build the environment of every git command of the check.

    Returns:
        The current environment without the variables git handed the hook, so that a
        command run in the worktree acts on the worktree only.
    """
    return {name: value for name, value in os.environ.items() if not name.startswith(GIT_PREFIX)}


def _clean_environment(repository: Path) -> dict[str, str]:
    """Build the environment the install and the checks run in.

    Args:
        repository: Root of the repository the push comes from, whose virtual
            environment must not leak into the check.

    Returns:
        The kept variables, a `PATH` without the repository's folders, and the
        worktree trusted by mise.
    """
    env = {
        name: value
        for name, value in os.environ.items()
        if name in KEPT_VARIABLES | KEPT_MISE_VARIABLES or name.startswith(KEPT_PREFIXES)
    }
    folders = os.environ.get("PATH", "").split(os.pathsep)
    outside = [
        folder
        for folder in folders
        if Path(folder).is_absolute()
        and not Path(folder).resolve().is_relative_to(repository.resolve())
    ]
    env.update(RUNNER_VARIABLES)
    env["PATH"] = os.pathsep.join(outside)
    trusted = [path for path in os.environ.get(MISE_TRUSTED_ENV, "").split(os.pathsep) if path]
    env[MISE_TRUSTED_ENV] = os.pathsep.join([*trusted, str(CHECKOUT)])
    return env


@contextmanager
def _checkout_locked() -> Iterator[None]:
    """Hold the worktree of the check for one push, waiting for another one to end.

    Yields:
        Nothing; the worktree is released on exit.
    """
    import fcntl  # noqa: PLC0415

    CHECKOUT_LOCK.parent.mkdir(parents=True, exist_ok=True)
    with CHECKOUT_LOCK.open("w", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Waiting for the check of another push to end", file=sys.stderr)
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _belongs_to(repository: Path, env: dict[str, str]) -> bool:
    """Tell whether the worktree of the check is one of this repository's.

    Args:
        repository: Root of the repository the push comes from.
        env: Environment of the git commands.

    Returns:
        `True` when the worktree exists and shares the repository's git folder; `False`
        when it is missing, half made, or left by another clone.
    """
    if not (CHECKOUT / ".git").is_file():
        return False
    common = [GIT, "rev-parse", "--path-format=absolute", "--git-common-dir"]
    try:
        theirs = _read(common, CHECKOUT, env)
    except subprocess.CalledProcessError:
        return False
    return Path(theirs).resolve() == Path(_read(common, repository, env)).resolve()


def _check_out(repository: Path, commit: str, env: dict[str, str]) -> None:
    """Put the commit in the worktree, with no file git does not track but the kept ones.

    Args:
        repository: Root of the repository the push comes from.
        commit: Commit being pushed.
        env: Environment of the git commands.
    """
    if not _belongs_to(repository, env):
        if CHECKOUT.exists():
            shutil.rmtree(CHECKOUT)
        _run([GIT, "worktree", "prune"], repository, env)
        _run([GIT, "worktree", "add", "--detach", str(CHECKOUT), commit], repository, env)
        return
    _run([GIT, "checkout", "--detach", "--force", commit], CHECKOUT, env)
    excluded = [argument for kept in KEPT_UNTRACKED for argument in ("-e", kept)]
    _run([GIT, "clean", "-fdx", *excluded], CHECKOUT, env)


def _resolve(revision: str, env: dict[str, str]) -> str:
    """Name a revision of the repository by its commit, as the worktree cannot read it.

    Args:
        revision: Commit, branch or `HEAD` of the repository the push comes from.
        env: Environment of the git commands.

    Returns:
        Its full commit hash.
    """
    return _read([GIT, "rev-parse", "--verify", f"{revision}^{{commit}}"], REPOSITORY, env)


def _setup_failed(error: Exception, said: str | None) -> int:
    """Say why the worktree of the check could not be set up.

    Args:
        error: What failed.
        said: What the failed command wrote on its error output, when it was read.

    Returns:
        The exit code of a failed check.
    """
    if said:
        print(said.strip(), file=sys.stderr)
    print(
        f"The check could not be set up in {CHECKOUT}: {error}."
        " Remove that folder if it is left broken, then push again.",
        file=sys.stderr,
    )
    return 1


def main() -> int:
    """Check the pushed commit as CI would.

    Returns:
        Process exit code: an error when a step of the check fails.
    """
    if sys.platform == UNSUPPORTED_PLATFORM:
        print(
            "The pre-push check runs on Linux and macOS only: push from WSL on Windows.",
            file=sys.stderr,
        )
        return 1
    git_env = _git_environment()
    with _checkout_locked():
        try:
            commit = _resolve(os.environ.get(PUSHED_COMMIT_ENV) or CURRENT_COMMIT, git_env)
            print(f"Checking {commit} in {CHECKOUT}, as CI would", file=sys.stderr)
            _check_out(REPOSITORY, commit, git_env)
            env = _clean_environment(REPOSITORY)
            _run(["mise", "run", INSTALL_TASK], CHECKOUT, env)
        except subprocess.CalledProcessError as error:
            return _setup_failed(error, error.stderr)
        except OSError as error:
            return _setup_failed(error, None)
        try:
            _run(["mise", "run", CHECK_TASK], CHECKOUT, env)
        except subprocess.CalledProcessError as error:
            print(f"The pushed commit fails the check: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
