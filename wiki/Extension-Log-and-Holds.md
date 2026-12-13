# Extension Log and Holds
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states what the log of an extendable run records, which limits the channel applies, and when the log is evidence. [Extendable Runs](Extendable-Runs.md) teaches the run. [Approval Above the Cap](Approval-Above-the-Cap.md) states the approval of a cap over six hours.

## Contents

- [What the log records](#what-the-log-records)
- [Hold and rate limits](#hold-and-rate-limits)
- [The reply that is not taken](#the-reply-that-is-not-taken)
- [Library calls inside a run](#library-calls-inside-a-run)
- [Turn-over of the audit file](#turn-over-of-the-audit-file)
- [When the file cannot take lines](#when-the-file-cannot-take-lines)
- [Standard error as the only record](#standard-error-as-the-only-record)
- [What the file proves](#what-the-file-proves)
- [Known behaviour of the channel](#known-behaviour-of-the-channel)

## What the log records

- Every request and every grant is a line in the log.
- Without `--extension-log` the log is standard error. With `--extension-log PATH` the lines go to the file named `PATH`, called the audit file here. Standard error has every line either way.
- Refusals are within stated limits. A refusal is a line as a stated decision of the guard. The refusals of one process are coalesced and counted.
- The first refusal of a process for the rate is a line. It opens a window of 10 seconds. The rest of that window is one line with a count, written when the window ends, also while the process goes on asking. After that, the next refusal opens a window of its own.
- All clients outside the job count as one process. The count of the window that is open when the guard is killed is lost.
- At most 24 refusal lines are written in any 10 seconds.
- The deadline never moves later without a line.

[↑ Back to Contents](#contents)

## Hold and rate limits

- One process cannot hold more than 8 deadlines, all its holds together, whatever their numbers. A ninth is refused with the reason "this process holds too many deadlines (8 for one process)". The refusal keeps one process from filling the table of holds.
- The table of holds has 256 places. Processes of the job can still fill it between them. Each stays within its 8 holds and its 12 requests in 10 seconds, and 32 processes are enough.
- Then every other request, and the start of every nested guard, is refused with "too many processes hold the deadline". The refusal lasts until those holds end. Each hold ends at most the cap from its grant, and at the latest when its process exits.
- That is a denial of the channel to the processes of the run by processes of the run. It never moves the deadline. Every grant is in the log.
- A process is limited to 12 requests per 10 seconds. A request over the rate is refused with a reason. Each admitted library call counts as one request.
- The table that tells processes apart for the rate limit holds 1,024 live processes. A process that has exited is forgotten when the table is full. Any number of short-lived processes can therefore ask in turn.
- A new process is refused, with a reason of its own, while 1,024 others are live.
- The guard verifies a client before it answers. The client must be alive, in the job, and started before the connection.
- A client outside the job has an allowance of 12 connections in 10 seconds, all such clients together. It is refused and logged for those first 12 connections in a window. It is disconnected at once after that.
- Every request is capped. A hold, or a nested guard's start, that exceeds `--max-extension` is refused. The guard exits with 125 in that case.

[↑ Back to Contents](#contents)

## The reply that is not taken

The client and the run agree about whether a hold exists. The guard sets a hold. Then it sends the reply and waits half a second for the client to read it. For a process over its share, the guard waits a quarter of a second.

The pipe has no outgoing buffer. The write therefore completes only when the client has read the reply.

A grant whose reply the client does not take within half a second is withdrawn. The log says so with `decision=withdrawn`. The line follows the `granted` line.

- A client that sends a valid request and reads later than that gets an error and no reply.
- The hold goes back to what it was before the request. The deadline is recalculated.
- A nested guard that did not get its reply exits with 125 and runs nothing. The program `extend` exits with 125 too.
- A reply to a release that is not taken leaves the hold ended. That is what the client asked for.
- The window between the grant and the withdrawal is up to half a second. It is the only time that the run holds a deadline that its client was not told of. The hold in it is within the cap and in the log.

[↑ Back to Contents](#contents)

## Library calls inside a run

Each returning library call (`run`, `run_shell`, `run_auto`) made inside a run asks the enclosing run for a hold of its own. The call retires its lifetime marker before it returns, or during unwind. It does not wait for a release exchange.

- The authority of the call over its hold is ended when the call returns.
- The supervisor checks for retirement during authority decisions and through its existing wake and backstop sampling.
- When the supervisor observes the retirement of a delivered hold, the guard queues a line with `decision=released`. That observation does not establish that any process has stopped.
- Calls that overlap in one process keep separate holds. A call never replaces or releases the hold of another call. The hold that `extend` made is another hold.
- The run waits for the latest of the holds. Each is at most the cap from its grant.
- Each admitted call counts as one request against the limit of 12 per process in 10 seconds. A host that makes more calls inside a run is refused for the rest, with the reason. The command of a refused call does not run.
- Explicit `extend` holds and holds of the guard program keep their lifetime behaviour. Such a hold ends with its process.
- The library call holds the process that makes it.

Returning calls need an enclosing run that supports the lifetime protocol `V2`. A present incompatible peer produces an error. The client does not fall back to an unfenced hold, and the call holds nothing. Calls outside an enclosing run keep their existing behaviour with an optional channel.

The Windows extension client shares eight custody slots per host process. The slots serve returning `V2` calls and intentional `V1` requests.

- Unconfirmed native input and output keeps its original storage and handles.
- A missing `V2` lookup receipt keeps the original retired mapping, possibly until the host exits.
- A slot can stay occupied until the process exits.
- Exhaustion returns an explicit error before a request is submitted.
- Exchanges that complete normally recycle their slots.
- A `V1` transport error can leave an intentional hold in effect.

[↑ Back to Contents](#contents)

## Turn-over of the audit file

The audit file is bounded by one mebibyte (MiB) and one rotation. The guard turns the file over by renaming it to `PATH.1`. The bound is a bound on disk space. It is not a promise to keep lines.

A program that follows the file can stop the rename. A program that holds the file open without `FILE_SHARE_DELETE` does so. PowerShell `Get-Content -Wait` is one such program.

- The earlier lines are not discarded for that. The guard copies the file to `PATH.1` and empties it instead.
- If that fails too, the file grows past one mebibyte, toward twice that. A notice in the file says that the turn over failed.
- The guard tries again once a second, whether or not a line comes. Standard error has every line.
- The guard does not hold `PATH.1` open.
- Any process in the job can stop both ways of turning the file over. It opens `PATH.1` for reading and shares reading only. Read access is all it needs, and it is the default of .NET `File.OpenRead`. No setting of the folder prevents that.

A process in the job can turn the log file over within minutes. Refusals alone cannot do it, because of the limit of 24 refusal lines in any 10 seconds.

- Grants are not budgeted. Each grant is a line of its own.
- A process is limited to 12 grants per 10 seconds, but processes are cheap.
- A process that starts many short-lived processes, each asking once, writes the file and its one rotation full in a few minutes. A fast spawner needs about a minute.
- Every earlier line is then gone from both files. The refusals are among them.

The file is evidence of what happened before such a flood only if it is copied off the machine promptly. Read it while the run goes on, or keep the run short.

A collector that follows the file needs `FILE_SHARE_WRITE` and `FILE_SHARE_DELETE` when it opens the file. The guard holds the file open for appending for the whole run. A reader that does not share writing is refused when it opens the file. The default of .NET `File.OpenRead` and `FileStream` for reading shares reading only.

[↑ Back to Contents](#contents)

## When the file cannot take lines

The run does not carry on and lose lines for it. Two weaknesses are at stake. One is Common Weakness Enumeration (CWE) entry CWE-778. The other is a control of National Institute of Standards and Technology (NIST) Special Publication (SP) 800-53. The control is `AU-5`, response to audit processing failures.

- The run grants nothing when the file cannot be turned over and has less than 64 kibibytes (KiB) left before twice its limit.
- The run grants nothing when the lines of the file cannot be written.
- Every request that would move a deadline is refused, with the reason that the audit file cannot take lines. The refusal lasts until a turn over or a write works.
- Deadlines already granted stand. The deadline never moves later without a line.
- A run started with a file that is past its limit, cannot be turned over and has no such room does not start. It exits with 125.
- The 64 KiB is room for the lines on their way at that moment. A grant is in the file unless more than that was queued behind it.

A reader that opened the file before the run began stops the guard at its start, with 125. A reader that opens the file during the run cannot make the appends of the guard fail by holding it.

A write can fail all the same. The folder can go away, or a handle can be opened by another route. The failure is not silent.

- The guard tells standard error at once.
- The guard keeps the lines, up to 256.
- The guard tries again every half second and writes the lines in order when the file takes lines.
- The guard then puts a notice with the counts in the file and on standard error.
- Lines past the 256 are counted in the notice. The end of a run says how many lines the file never got.

A process that can only read the file can hold it open. It cannot erase lines by doing so. It cannot make the appends fail while the guard holds the file open. A write that fails is recorded by the notices and stops the grants as above. Standard error has every line either way.

[↑ Back to Contents](#contents)

## Standard error as the only record

When there is no audit file, standard error is the only record, and the guard holds its grants to it.

- A run does not start when standard error is closed or is the null device and `--extension-log` was not given.
- A grant is made only once its line has been written to standard error.
- The guard waits at most half a second for the write. When the write fails or does not finish, the guard takes the grant back with a `withdrawn` line. The refusal reads "the audit file (or standard error, when there is no audit file) cannot take lines".
- After a write has failed, the run grants nothing until one works.

The guard cannot tell a standard error that records from one that keeps nothing. A pipe or a file whose reader keeps nothing, or reads and discards, looks the same. The rule that a deadline moves only by a logged request therefore holds without `--extension-log` only as far as the launcher keeps standard error.

A launcher that needs the log as evidence passes `--extension-log` and reads the file. It needs this when a refusal where nothing can be written is not enough. The terms are those of [What the file proves](#what-the-file-proves).

[↑ Back to Contents](#contents)

## What the file proves

The file is evidence only against a process that cannot open it. The guard and the processes in the job run as the same account.

- A process in the job opens the file with the access of the guard.
- It can append a line in the exact form of a grant.
- It can delete or replace the file.
- A folder that the job cannot write to is one that the guard cannot write to either. No setting of the folder prevents these actions.

Rely on the file only where a boundary of another kind keeps the command from it. The command can run as another user, in a container or in a virtual machine. Rely on it also where a collector ships the lines off the machine as they are written. Copy the file off the machine promptly in either case.

A process in the job shares standard error with the guard. It can print a line in the form of a log line. The copy of the log on standard error is therefore not evidence. The file named by `--extension-log` is better evidence. It is evidence only on the terms above, because a process in the job can write to it too.

The log is an audit record, not a control.

[↑ Back to Contents](#contents)

## Known behaviour of the channel

These items describe how the channel behaves. A hostile process of the same user inside the job can do the things listed here. They are not vulnerabilities.

### Who may use the channel

- Access by another process of the same user is not a security boundary. The name of the channel is in the environment of every process in the run. A process of the same user can read it, or read the memory of a process that has it.
- Four things limit such a process. They are the verification by the guard before it answers, the cap on every request, the rate limit and the limit on holds. The log is the fifth.
- A process of the same user outside the job is refused and logged for its first 12 connections in a window. It is disconnected at once after that.
- A client does not check which process serves the channel. A process that can set `PROCESS_TREE_GUARD_CHANNEL` in the environment of a client can point it at a pipe of its own.
- The client accepts a reply only when it is well formed and its numbers are in range. The seconds must be finite and from 0 to 86400, and the time must be one that a clock can show. The client refuses anything else with exit code 125.
- A reply from such a server can make `extend` report a grant that no run made. It cannot move the deadline of any run. The state of the guard that owns the job holds the deadline, and the process that reported the grant stays bounded by that job.

### The deadline and the hold

- Any verified process in the job can hold the deadline up. It can replace the hold of its parent through the `extend` program, which asks for the process that ran it.
- A chain of requests, each within the cap, keeps a run alive for as long as a process keeps asking. Renewal without end is the intended mechanism. There is no limit on the whole life of a run.
- Each request is capped, in the log and made by a verified process in the job. At every moment the deadline is no more than the cap ahead.
- A run whose processes stop asking, or hang, ends at the latest hold.
- A launcher that wants a run to end by a given time sets `--max-extension` and `--timeout` to it. A run that nothing renews ends at its `--timeout`.
- The deadline is measured with `GetTickCount64`. It counts the time the machine is asleep and does not follow changes of the clock.
- A value of `PROCESS_TREE_GUARD_CHANNEL` that names no channel, or one that is gone, is read as no run around the guard. The guard keeps its own fixed deadline. It runs its command, as before extendable runs. No setting of that variable can stop the guards of a host from running commands. A user or project environment setting is an example. A stale shell is another.
- The program `extend` and the contain role refuse such a value, because they have no run to ask.
- A value that names a pipe that is there and is not an answering run ends the guard that reads it with 125. A run that stalls, or answers with something that is not understood, is not an answering run. That is a denial of that one command to a process that can set the variable in the environment of the guard. It cannot give the command more time.

### The channel under load

- The channel is four instances of a pipe. A thread of its own serves each instance.
- The guard settles who a client is before it waits for its message. A client outside the job that has used its allowance is disconnected at once, with no wait and no reply.
- Any other connection costs an instance at most a quarter of a second to send and half a second to take the reply. For a process in the job that is over its share, the limits are a tenth of a second and a quarter of a second.
- A connection that sends nothing is charged to its share and logged.
- A process in the job can still stall. A handful of processes that connect and send nothing, or do not read the refusal, can keep all four instances busy.
- The request of another process then waits, up to the five seconds a client waits for the channel, and fails. That is a denial of the channel to the processes of the run by a process of the run. It never moves the deadline.
- A client never delays the deadline of the run. A client waits at most five seconds for the reply. It gives up with a reason if the run does not answer.
- A standard error that nobody reads blocks neither the answers nor the deadline. The log is written from bounded queues by threads of its own. A full queue drops lines, and a notice counts them.
- The guard ends the tree before it writes anything to standard error. Its own notice is abandoned after half a second.

### Which process a hold belongs to

- `process-tree-guard extend` holds the process that ran it. Under Git Bash that process is the shell that made a short-lived copy of itself to run the program. The guard finds it by looking through copies of `bash.exe` or `sh.exe` with the same image path.
- A launcher that is not recognised, and that runs the program through an intermediate process that ends with it, holds that process. The hold ends with it.
- The check that a client started before it connected compares its creation time with the system (wall) clock. The time it compares with is when the thread that serves the instance of the pipe noticed the connection. It is taken as soon as the wait of that thread returns, not at the instant the client connected.
- A process can take the identifier of a client that had connected, written its request and exited. If that process was created in the gap between the connection and that moment, the comparison does not tell it apart. The weaknesses at stake are CWE-367 and CWE-362.
- The gap is the time the serving thread took to run. It is short on an idle machine. It is tens of milliseconds or more under load. It is the whole time since the connection when the client connected before the thread was waiting. Windows reuses process identifiers readily.
- The guard closes that gap with a second check. It makes the check after it has read the request and before it decides. It asks the pipe whether the end of the client is still open (`PeekNamedPipe`), and refuses a request whose end is closed as not verified.
- A client waits for its reply with its end open. A client that wrote and exited has closed its end. The process that took its identifier is therefore refused, whenever it was created.
- What remains is a client that gave a duplicate of its end to another process before it exited. The end is then still open and the check passes. A process created inside the job in the gap, with the identifier of the client, can be taken for the client.
- That process would get the hold of the client, within the cap, in the log and ending with that process. It would get the share of the client of the rate and of the log line. The client would need a second process that stays, and the identifier would have to be reused inside the gap.
- A step of the system clock backwards across the start of a client makes its creation time later than the connection time. The client is refused as not verified, and the refusal is logged. The deadline is not affected.

The scope of a vulnerability report on the channel stands in [Security Model](Security-Model.md#scope-of-the-extendable-run-channel).

[↑ Back to Contents](#contents)
