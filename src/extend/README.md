<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/extend

## Contents

- [src/extend](#srcextend)
- [Files](#files)
- [Subfolders](#subfolders)

This folder holds the parts of the extend module that stand as their own files. The parent file `src/extend.rs` holds the rest of the module. The extend mechanism grants holds that extend a run past its first deadline, under a cap. A run started with `--extendable` serves a private named pipe, and a process in the job of the run can ask on it for a hold.

**Belongs here:** The client, the codec, the descriptor, the lease, the server, the serve loop and the published snapshot of one extendable run.

**Does not belong here:** The log form and the run state beyond the files below. Each has its own subfolder here.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `client.rs` | The client of an extendable run: finding the channel, connecting, and exchanging one request and one reply. |
| `client/lease_exchange.rs` | Bounded native custody for one request and reply exchange. |
| `codec.rs` | The wire form of an exchange: the fixed-size request and reply messages. A pure file. |
| `descriptor.rs` | The security descriptor of the channel, built from the identifier of the current user. |
| `lease.rs` | A per-call lifetime byte and the server's retained read-only view of it. |
| `server.rs` | The extension server: the settings of a run, and the running channel with its pipes, threads and deadline. |
| `serve.rs` | Serving the channel: the pipe threads, their overlapped input and output, and the monitor that reports a job exit. |
| `snapshot.rs` | Published extension authority. The pipe ledger has one serialized writer, and the supervising thread reads a published snapshot without acquiring that ledger. |
| `log.rs` | The audit log of an extendable run: its sinks, their threads, and the file that is turned over at its limit. |
| `state.rs` | The state of a run: the processes it opened, the holds it granted and the rate limit it keeps. |
| `tests.rs` | The module tests of the extend mechanism. |

[↑ Back to Contents](#contents)

## Subfolders

- [log](log/README.md) holds the two pure parts of the log: the audit file and the line form.
- [serve](serve/README.md) holds the decision side of the server.
- [state](state/README.md) holds the process record and the rate limit.

**Next:** The wiki [Extendable Runs](../../wiki/Extendable-Runs.md) page teaches the hold concept end to end.

[↑ Back to Contents](#contents)
