# 0008: Concurrent writes to the stores

- **Status:** Accepted
- **Date:** 2026-11-26, accepted the same day
- **Related needs:** N-08, N-14
- **Related:** ADR 0007 (the server and the commands write the same files), ADR 0002 (final data location, open), ADR 0003 (D-5, D-6), ADR 0004 (Docker, tooling), [Data](../architecture/data.md), [Deployment](../architecture/deployment.md), NFR-A1, NFR-C1

> **TL;DR**
> - The athlete may run MyCoach on Linux, macOS or Windows, and its data may later live on a NAS or in the cloud (ADR 0002). So no Linux-only mechanism, and no mechanism that silently fails on a shared folder or a network file system.
> - Decided, in four parts: every process may write (1.1); a cross-platform lock library, filelock, on one lock file (2.3, 3.1); a lock inside the server for its threads (4); and a check, before every read-modify-write is stored, that the file has not changed, so that a failed lock raises an error instead of losing an update (5.1).
> - To check on each platform, not to assume: CI runs the lock tests on Linux, macOS and Windows (on macOS and Windows when the lock changes, ADR 0013).

## Context

ADR 0007 runs one long-running server beside the commands. Both write the same files, and the server writes from several threads (requests and jobs). Without coordination:
- two appends to a JSON Lines file can interleave and leave a broken line;
- two read-modify-write sequences can overlap and lose an update: accepting a memory proposal (rewrites `private/constraints.json`), removing facts (rewrites `facts.jsonl`).

How the stores write today ([Data](../architecture/data.md)):
- Appends of one JSON line: messages, outcomes, facts, plans, memory proposals, decisions and changes, token usage.
- Rewrites through a temporary file and a rename: the facts file, the constraints file. Removing facts already checks that the facts are still those the athlete chose (it raises `JournalChangedError` otherwise); accepting a proposal applies it to the file as it is when accepted.
- Overwrites of one activity payload or file when it is fetched again.

Where it runs, the forces:
- **Any host, not only Linux.** The athlete, or a tester, may use macOS or Windows. Today the product runs in a Linux container (ADR 0004), so the code always runs on Linux, but the files live on the host through bind mounts. On macOS and Windows, Docker Desktop shares host folders through a file-sharing layer (VirtioFS, gRPC FUSE, 9p). Its locking has had bugs: users reported that recent Docker Desktop releases on macOS did not make `flock` exclusive between containers on a bind mount ([docker/desktop-feedback #797](https://github.com/docker/desktop-feedback/issues/797), [#765](https://github.com/docker/desktop-feedback/issues/765)). The development tools (tests, scripts) run natively on the host.
- **Where the data finally lives is open** (ADR 0002): the athlete's disk, a NAS (SMB or NFS), or a cloud account. OS-level locks are known to be unreliable on many network file systems ([SQLite: file locking and network file systems](https://sqlite.org/useovernet.html)).
- **One athlete, a handful of writes a day:** contention is rare and short; correctness matters, throughput does not.
- **Little to maintain** (one maintainer with AI agents), no hosting cost (NFR-C1), every boundary replaceable (NFR-A1).

Five sub-decisions are independent and are decided separately: who may write (1), the mechanism between processes (2), what is locked (3), coordination inside the server (4), and how a lost update is detected (5).

## Options considered

### 1. Who may write

1. **Every process may write** (the server and each command), coordinated by a lock.
   - Pros: the commands keep working alone, with or without the server (ADR 0007); the functional tests keep driving them.
   - Cons: needs a lock that works between processes, and between containers, on every host.
2. **Only the server writes;** the commands become clients of the API.
   - Pros: no lock between processes at all, so no dependence on the file system or the host; one writer is the simplest correct design.
   - Cons: every command needs the server running; the functional tests need a server; contradicts ADR 0007 ("dropping the API leaves the commands working"). A later step if the commands become a thin client anyway.
3. **One process at a time:** the server holds an instance lock, and a command that writes refuses while it runs.
   - Pros: no fine-grained locking.
   - Cons: still needs a lock between processes (the instance lock), with the same portability problem as 1.1, plus a worse experience.

### 2. Mechanism between processes

| Option | Platforms | Network file systems | After a crash | Cost |
| --- | --- | --- | --- | --- |
| 2.1 `fcntl` (`flock` or `lockf`), standard library | Linux, macOS; **not Windows** (no `fcntl` module) | Unreliable on many NFS and SMB setups | Released by the OS | None |
| 2.2 Own code: `fcntl` on POSIX, `msvcrt.locking` on Windows | Linux, macOS, Windows | Same as the OS locks | Released by the OS | Own code to keep correct on three systems, with no Windows machine to try it on |
| 2.3 **filelock** (tox-dev): `FileLock` picks `fcntl` or `msvcrt`; `SoftFileLock` uses a marker file | Linux, macOS, Windows | `FileLock` as the OS; `SoftFileLock` works where creating a file is atomic | `FileLock` released by the OS; `SoftFileLock` leaves a marker, cleaned only from the same host | A small, widely used dependency (used by virtualenv, tox and the Hugging Face hub), permissive licence |
| 2.4 portalocker | Linux, macOS, Windows (`msvcrt` or pywin32) | Same as the OS locks; an optional Redis lock for several machines | Released by the OS | A dependency; Redis means a server to run |
| 2.5 Own marker file, created with `O_EXCL` | Any | Works where creating a file is atomic | Leaves a marker to remove by hand | Own code for timeouts and stale markers; containers have their own process ids and host names, so a stale marker cannot be told from a live one |
| 2.6 SQLite, as the lock or as the store | Any | Not safe on a network file system (its own documentation) | Released by the OS | Changes the storage decision (ADR 0003, D-6) for a locking need |
| 2.7 A lock service (Redis or similar) | Any | Not concerned | Expiry | A service to run and pay for, for one athlete |

Notes:
- **Windows locks are mandatory,** POSIX locks advisory: a locked file cannot be read by another process on Windows. Locking a separate lock file, never a data file, avoids blocking readers.
- **`fcntl` locks belong to the process,** not to the thread: threads of the server do not exclude each other with them, so the server needs its own lock between threads (4), whatever the mechanism between processes.
- **Appends are not atomic everywhere:** POSIX makes each `O_APPEND` write land at the end of the file, but Windows' C runtime does not, and a buffered write may be split. A lock held around each append covers both.

### 3. What is locked

1. **One lock for all writes**, on a lock file in `data/`, taken by every write and held across a whole read-modify-write, including the rewrite of `private/constraints.json`.
   - Pros: no ordering between locks, so no deadlock; one place to check; contention is negligible for one athlete.
   - Cons: a slow write blocks the others; none is slow today (writes are small, model calls happen outside the lock).
2. **One lock per file or per store.**
   - Pros: independent writes run together.
   - Cons: an operation that writes several files (accepting a proposal writes the constraints and the memory records) takes several locks in a fixed order; more to get right for no measurable gain.

### 4. Inside the server

A `threading.Lock` (or one per lock file) held together with the file lock, so the server's threads exclude each other whatever the file lock does within one process. Not optional; nothing to choose.

### 5. Detecting a lost update

1. **Check before storing:** a read-modify-write records what it read (content hash, or the expected records as removing facts already does) and, under the lock, refuses to store if the file changed, raising a domain error that says to try again.
   - Pros: catches a lock that silently did not exclude (a Docker Desktop bind mount, a network file system), whatever the mechanism; cheap; already the pattern of the journal.
   - Cons: an error the athlete may see in a rare race; one more check per rewrite.
2. **Trust the lock.**
   - Pros: nothing more to write.
   - Cons: a broken lock loses an update without a trace.

## Decision

Accepted by the athlete on 2026-11-26: **1.1, every process may write; 2.3, filelock's `FileLock`; 3.1, one lock file for all writes; 4, a lock inside the server; 5.1, a check before every rewrite.** filelock gives the native lock of each system behind one interface, so the same code runs in the Linux container, on a Mac and on Windows, and switching to its `SoftFileLock` for a network file system is a one-line change behind the same boundary. The check of 5.1 makes a failed lock visible instead of silent, which matters because the hosts the athlete may use include Docker Desktop on macOS, where a lock between containers was reported not exclusive in recent releases. 2.2 would avoid a dependency but put three systems' locking in our hands with no Windows machine to test it; 2.6 and 2.7 cost more than the problem.

## Consequences

- filelock is added with the lockfile; its licence is checked in its package metadata first.
- One module owns the write lock: the lock file `data/.write.lock` (ignored, never read as data), a timeout with a domain error naming the file, and the lock inside the process. Every store write and every read-modify-write in the application layer goes through it; model calls never run while it is held.
- The two rewrites check what they read before storing: removing facts keeps its check; accepting a memory proposal refuses if the constraints file changed since it was read.
- CI runs the lock's tests on Linux, macOS and Windows runners: two processes, one waits; a timeout raises the domain error. The rest of the suite stays on Linux. Since ADR 0013, macOS and Windows run them when a pull request changes the lock, its tests or the lockfile.
- Running the whole product natively on Windows is not claimed by this record: the stores fsync folders by opening them, which Windows does not allow. That is listed in [Deployment](../architecture/deployment.md) as a known limit, to fix if a native Windows run is wanted.
- [Data](../architecture/data.md) and [Deployment](../architecture/deployment.md) describe the lock, and that on Docker Desktop for macOS or Windows the check of 5.1 is what guarantees no lost update.

Reversal cost (NFR-A1): the lock sits behind one module. Moving to `SoftFileLock`, portalocker, or a single writer (1.2) changes that module or removes it; the stores do not change.

Still to decide, each in its own record or change:
- The final data location ([ADR 0002](0002-data-storage-location.md)). If it is a network file system, `SoftFileLock` replaces `FileLock`, and stale markers need a documented way out.
- Whether the commands become clients of the API (1.2), which would remove the lock between processes.
