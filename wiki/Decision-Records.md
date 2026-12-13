# Decision Records
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page holds the decision records of process-tree-guard version 1.0.0. Each entry states one decision with its reason, the alternative that the decision rejects, and what keeps the decision in force. The page records why the product has its present shape.

## Contents

- [The form](#the-form)
- [The criterion](#the-criterion)
- [Index by area](#index-by-area)
- [Speed](#speed)
- [Security](#security)
- [Design](#design)
- [Seam](#seam)
- [Suite](#suite)
- [Organization](#organization)

## The form

Each entry has a title that states the decision in one sentence. The **Decision** part states what the tree does, with the file or page that holds it. The **Alternative** part states the choice that a competent reader might predict instead. The **Reason** part states the principle or the measurement that makes the decision right. The **Held by** part names the code, the test or the page that keeps the decision. An entry with no mechanical hold states "held by this record".

[↑ Back to Contents](#contents)

## The criterion

A decision earns an entry when three conditions hold. First, the tree differs from the default that a competent reader predicts from the problem alone. Second, the reason does not stand in the code and the documents alone. Third, a silent reversal breaks a claim of the product. A decision that fails one condition earns no entry.

[↑ Back to Contents](#contents)

## Index by area

| Area | Entries |
|---|---|
| Speed | SPEED-01 to SPEED-07 |
| Security | SECURITY-01 to SECURITY-07 |
| Design | DESIGN-01 to DESIGN-08 |
| Seam | SEAM-01 to SEAM-05 |
| Suite | SUITE-01 to SUITE-05 |
| Organization | ORG-01 to ORG-11 |

[↑ Back to Contents](#contents)

## Speed

### SPEED-01: The hook reads the payload with a streaming scanner

**Decision:** A streaming scanner in `src/hook/scanner.rs` reads the payload in one pass and gives the verdict. It builds no data tree.

**Alternative:** Parse the whole payload into a value tree, then decide.

**Reason:** A verdict needs a small set of facts from the payload, not the payload as a structure. The cost of the scanner follows the payload it must read, and the hook program creates no thread.

**Held by:** The differential tests in `tests/tests/test_scanner_differential.py`, which compare the scanner with the reference form in `tests/tests/scanner_reference.py`, and the hook table of [Measurement](Measurement.md).

### SPEED-02: A hook decision writes its lines at once and starts no thread

**Decision:** A hook decision writes to the standard handles through the raw line writer in `src/cli_process/`. No thread starts for it.

**Alternative:** Hand the decision to a writer thread.

**Reason:** A thread is standing machinery for a one-line act. The synchronous write gives the same bytes with no start cost and no queue.

**Held by:** The counted census of the hook path in [Measurement](Measurement.md), which records no thread created.

### SPEED-03: Work is paid only on the path that uses it

**Decision:** Help calls and the context vendors skip the hardening of the process (`skip_hardening` in `src/cli_process.rs`). No host acts on what they return. The waitable timer is created at the first blocking wait. The environment block of the command is built only for an extendable run.

**Alternative:** Pay for every mechanism at entry, before the form of the call is known.

**Reason:** A cost that no consumer reads is loss on the fast path. Deferred construction keeps each mechanism and removes its price from the paths that do not use it.

**Held by:** The counted census in [Measurement](Measurement.md), where each path lists exactly the calls it makes.

### SPEED-04: A role is an explicit kind, not a function pointer

**Decision:** The entry of each program passes an explicit `Role` value, which the shared code stores and compares (`src/lib.rs` and `src/cli_process.rs`).

**Alternative:** Find the role by comparing function pointers.

**Reason:** An address taken is a link kept. A role program that compares addresses links the machinery of every role. An explicit kind lets each role program leave out what it never calls.

**Held by:** The four small entry files in `src/bin/` and `src/main.rs`, which hold no logic of their own.

### SPEED-05: The plain run path carries no approval machinery

**Decision:** The engine core is generic over a `Decisions` set (`src/engine.rs`). The plain path compiles with the set that asks nothing and serves nothing. The extendable path compiles with the set that asks and serves.

**Alternative:** One shared path that checks at run time whether an approval can arise.

**Reason:** A capability belongs on the path that uses it. The contain role can never ask for an approval, so its image holds no approval code. Behaviour does not change on either path.

**Held by:** The compile-time shape of `run_job_core` in `src/engine.rs`.

### SPEED-06: Speed is a counted census and a measured distance above a floor

**Decision:** The guard carries a counted census of its named native calls in [Measurement](Measurement.md). Measured speed comes only from the benchmark tools. A speed result is a distance above the floor of two minimal tools under one harness.

**Alternative:** Report a single timing, or treat a count of operations as a time.

**Reason:** A count is exact and repeats on any machine. A time is local and noisy. Neither stands in for the other, and a race against a floor measures the floor.

**Held by:** [Measurement](Measurement.md), [Testing](Testing.md) and [Benchmark](Benchmark.md), which keep the two kinds of result apart.

### SPEED-07: Hardening reads the access list directly and loads no extra library

**Decision:** Self-hardening reads and writes the access list of the process and thread through `GetKernelObjectSecurity` and `SetKernelObjectSecurity` (`src/cli_process/harden.rs`). It uses a stack buffer that spills to the heap only for a large descriptor. Ordinary runs import their security and registry calls through Application Programming Interface (API) set contracts and load `advapi32.dll` only on demand.

**Alternative:** `GetSecurityInfo` and `SetSecurityInfo`.

**Reason:** The first call to either of those loads the access-control provider library, a cost that every invocation would pay before its command starts. The kernel calls return the same list and store the same list for a kernel object.

**Held by:** The hardening tests in `src/cli_process/harden.rs` and the hook and run tables of [Measurement](Measurement.md).

[↑ Back to Contents](#contents)

## Security

### SECURITY-01: Every worker thread is hardened before its payload runs

**Decision:** Each worker thread's payload sits behind a successful hardening call. The call is `harden_worker` in `src/cli_process/`, used by `src/auth/` and `src/extend/`. It is also applied to the diagnostic writer in `src/cli_process/harden.rs`. On a hardening failure, the prompt is unavailable, the operation reports not started, or the optional output is dropped.

**Alternative:** Harden the process and let its threads run with the default access list.

**Reason:** The guard cannot claim a hardened process while its own threads run outside the hardening, and one thread carries user credentials. The failure forms are closed: each gives less, never more.

**Held by:** The unit tests of `src/auth/` and `src/extend/`.

### SECURITY-02: An unclassifiable PowerShell payload is denied

**Decision:** The `powershell-auto` vendor denies a payload that it cannot classify or safely rewrite (`powershell_deny` in `src/plugins/powershell_auto.rs`). It follows the one rule of the tree for a repeated key.

**Alternative:** Give no decision, which lets the host run the call.

**Reason:** A pass with no decision is a run with no enforcement. Two rules for one field would let a repeated key choose the weaker rule.

**Held by:** The hook tests of `tests/plugins_antigravity.rs` and `src/plugins.rs`.

### SECURITY-03: The access-list hardening reads before it writes

**Decision:** The guard first reads the existing access list from the object. It then places the deny entries in front of that list (`deny_acl` in `src/cli_process/harden.rs`).

**Alternative:** Write a fixed list without reading, which would save one call for each object.

**Reason:** A write without the read would destroy entries that the guard has no right to remove. A cheaper hardening that breaks the access rules of the host is wrong.

**Held by:** The hardening tests and the hook table of [Measurement](Measurement.md), which counts both reads.

### SECURITY-04: The audit file is held open and written through one handle

**Decision:** The audit log of an extendable run opens its file once and writes through that handle (`src/extend/log/audit.rs`). While the file cannot take the lines of the grants, the run grants nothing.

**Alternative:** Open the file for each write.

**Reason:** A held handle keeps a reader without the right to share from opening the file and refusing the guard's append. A grant that the record would not hold is a deadline moved by a request that is not in the record.

**Held by:** The log tests of `src/extend/tests.rs`.

### SECURITY-05: A teardown verdict comes only from an authoritative query

**Decision:** The cleanup verdict for a Job comes from a query of the Job at the decision instant (`src/engine/wait.rs`). A completion packet may wake the guard but never decides.

**Alternative:** Prove an empty Job from a completion packet.

**Reason:** A process inside the Job can forge a packet, so a packet cannot prove the Job empty. Kill on close is the backstop, and the query is the proof.

**Held by:** Battery case (o) in `tests/battery/drivers/case_o.py`.

### SECURITY-06: The same-user boundary is stated, not implied

**Decision:** Three places state the limits against a hostile process of the same user beside the promise itself. They are the file `README.md`, [Guarantees and Limits](Guarantees-and-Limits.md) and [Security Model](Security-Model.md#known-behaviour).

**Alternative:** State only the promise.

**Reason:** A guard that states its own limits cannot be trusted past them by accident, and cannot be blamed for a claim it never made.

**Held by:** [Security Model](Security-Model.md#known-behaviour) and this record.

### SECURITY-07: The vendor set is closed and a vendor outside the set is a usage error

**Decision:** The vendor set is closed at six names: `pretooluse`, `cursor`, `cursor-context`, `antigravity`, `antigravity-context` and `powershell-auto`. A vendor outside the set is refused as a usage error, exit code 125, before any payload is read. A malformed payload under a known vendor is denied.

**Alternative:** Accept an unknown name as a variant of a known one.

**Reason:** A hook event is a trust decision of a host. A name the guard does not know is not a variant of a name it knows.

**Held by:** The hook tests of `src/plugins.rs`, `tests/plugins_antigravity.rs` and the gate cases of `tests/battery.rs`.

[↑ Back to Contents](#contents)

## Design

### DESIGN-01: Containment is born into the job, and the guard refuses other systems

**Decision:** The command is created suspended inside the job object, with the job in the creation attribute list (`src/engine/attributes.rs`). The crate refuses to build for a target with no proven backend, with the reason in `src/lib.rs`.

**Alternative:** A portable shape over per-system backends.

**Reason:** Creation-time assignment has no assignment window and no breakaway, so kill on close covers every descendant at any depth. A process group on another system can be left by a new session or a double fork. A move to another system would carry the product's name on a weaker promise.

**Held by:** The refusal in `src/sys/mod.rs`, the descendant and breakaway tests of `tests/guard.rs`, and this record.

### DESIGN-02: Four roles, thin entry points, one shared core

**Decision:** The product ships four role programs: full, deadline, gate and contain. Each has a thin entry point. The short name `ptg` names the full program. The shared machinery lives in the library.

**Alternative:** One program with every role as a mode.

**Reason:** A role is a distinct promise to a distinct user. Separate programs keep each image, surface and failure form separate, which the decisions SPEED-04 and SPEED-05 depend on.

**Held by:** `src/dispatch.rs` and the entry files under `src/bin/`.

### DESIGN-03: The guard has zero dependencies

**Decision:** The crate depends on nothing outside the standard library and direct Windows system calls. [Contributing and Release](Contributing-and-Release.md#rules-for-changes) states the rule with its reason.

**Alternative:** Use crates for argument parsing, JavaScript Object Notation (JSON) or Windows bindings.

**Reason:** Every line that runs is in this repository, where it can be read, counted and argued about. Zero is also a supply-chain property: there is nothing to substitute.

**Held by:** `Cargo.toml`, which lists no dependency.

### DESIGN-04: Argument errors exit 125, a kept deadline exits 124, a hook denial exits 2

**Decision:** The exit contract of `src/cli/` gives these codes. A run that ends at its deadline exits 124. A guard error or a usage error exits 125. A hook denial exits 2. A run that ends by itself exits with the code of the command. The contract is fixed for the 1.x releases.

**Alternative:** Use 2 for argument errors, as many programs do.

**Reason:** A host reads 2 as a block. Each audience must read one code: a host, a shell and a person must never need one number to mean two things.

**Held by:** The contract tests of `tests/guard.rs` and `tests/battery.rs`.

### DESIGN-05: The policy file is product data, not documentation

**Decision:** [`POLICY.md`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/POLICY.md) is read and printed by the programs at run time. The context vendors print its text into host sessions. [Policy File and Layout](Policy-File-and-Layout.md) is its documentation view.

**Alternative:** Treat the file as one more document.

**Reason:** The wording is product surface: hosts show it to users. A change to its text is a change of the product and needs its own argument.

**Held by:** The context vendor tests of `tests/battery.rs` and this record.

### DESIGN-06: The Windows programs link the C runtime statically

**Decision:** `.cargo/config.toml` sets `target-feature=+crt-static` for every target of the Microsoft Visual C++ toolchain (MSVC). A build from a checkout, and every release ZIP, therefore carries the C runtime.

**Alternative:** Link the runtime dynamically and require the Visual C++ redistributable.

**Reason:** A guard that needs a redistributable fails before it can guard. A `cargo install` from crates.io does not read the repository configuration and links dynamically unless `RUSTFLAGS` carries the feature.

**Held by:** `.cargo/config.toml` and [Building From Source](Building-From-Source.md).

### DESIGN-07: A natural exit with a proven empty Job leaves the console input alone

**Decision:** A command that exits by itself, with its Job proven empty and without any termination, gets no flush of the launching consoles' input. The flush remains after every run that the guard ended and after every run whose cleanup it could not confirm. After a natural exit, a Job process list may count more members than it names. The guard then observes it again for at most 250 milliseconds before it terminates. A run that the guard ends is terminated at once.

**Alternative:** Flush after every run.

**Reason:** Input that the user typed ahead belongs to the user. The flush protects the console from processes that outlived a run, and a proven empty Job has none.

**Held by:** `src/cli_process.rs`, `src/engine/wait.rs` and [Guarantees and Limits](Guarantees-and-Limits.md).

### DESIGN-08: Releases are attested, checksummed and optionally signed

**Decision:** The release workflow runs at the tagged commit, for a commit on `main` whose Continuous Integration run passed. Every released file carries a build provenance attestation. `SHA256SUMS` lists each ZIP and each file inside it. The programs may be signed with Authenticode, with a signing record of the hashes before and after.

**Alternative:** Publish unsigned files with no provenance.

**Reason:** A reader must be able to tie each file to a commit and a run. A missing or partial signing configuration must stop the release rather than release unsigned programs unnoticed.

**Held by:** `.github/workflows/release.yml` and [Getting Started](Getting-Started.md#verify-the-release).

[↑ Back to Contents](#contents)

## Seam

### SEAM-01: All platform declarations live in exactly one module

**Decision:** One module holds one operating system's declarations: `src/sys/windows.rs`. Its child files `rng.rs` and `encoding.rs` under `src/sys/windows/` hold logic, not declarations.

**Alternative:** Declarations spread across the tree.

**Reason:** One home makes reach a question with an answer. Every other seam decision is a consequence of this shape.

**Held by:** The module structure in [Dependency Graph](Dependency-Graph.md) and this record.

### SEAM-02: Reach is judged file by file, and the pure set is named

**Decision:** The seam criterion of [The Seam Criterion](The-Seam-Criterion.md) judges reach for each production file. The files that reach nothing form the pure set, which `src/lib.rs` names.

**Alternative:** Judge platform reach by reading alone.

**Reason:** A claim that a file cannot reach the platform must be a claim that a reader can inspect. Naming the set makes any change to it a visible event.

**Held by:** The pure set in `src/lib.rs` and the checks that [The Seam Criterion](The-Seam-Criterion.md) lists.

### SEAM-03: No file receives platform names by a glob

**Decision:** Every production file imports the platform names that it uses from `crate::sys` explicitly, in its own text. No glob import or re-export of the backend exists. A private glob import inside the backend's own files is allowed.

**Alternative:** A glob import or a re-export that supplies platform names.

**Reason:** The seam claim is a claim about texts. A supply channel that leaves no trace in the text of a file voids the claim at exactly that file.

**Held by:** The imports of the tree, which a text search for `crate::sys::*` confirms.

### SEAM-04: Seam terms are defined from first principles

**Decision:** Each term of the seam is defined from one principle. A body of code depends on the platform exactly where it uses a platform mechanism. The terms are reach, wrapper, carriage and pure set. The definitions stand in [The Seam Criterion](The-Seam-Criterion.md) and the [Glossary](Glossary.md).

**Alternative:** Define the words by the program that applies them.

**Reason:** A criterion whose words mean what its program does is circular. Definitions that stand alone let a reader judge the program against the words.

**Held by:** This record.

### SEAM-05: There is no architecture axis in the shape

**Decision:** No architecture level exists in `src/sys/`. The declarations are width-clean. The Arm64 and 32-bit Windows targets stand at the type-and-borrow tier or at the release tier that [Platform Support](Platform-Support.md) states.

**Alternative:** A folder level for processor architecture.

**Reason:** An axis earns its place by the variance it organizes. Where no code varies, a folder is a claim that it does.

**Held by:** The structure of `src/sys/`.

[↑ Back to Contents](#contents)

## Suite

### SUITE-01: Every test is counted once, and the evidence states the count

**Decision:** The Python suite reports one counted-once total (`run_tests.py --count-only`) and one certificate for each test in a full run. A test that cannot run on its host is reported as skipped, never as passed.

**Alternative:** Add the counts of several harnesses.

**Reason:** A test that runs under two harnesses can be counted twice, and a total built that way certifies a suite that does not exist.

**Held by:** `tests/run_tests.py` and [Testing](Testing.md#counts).

### SUITE-02: Speed is reported as distance above the harness floor

**Decision:** The benchmark tools report the guard's difference from each rival. The floor arms of the plan are two minimal tools under the same harness. A saved session can be replayed from its rows.

**Alternative:** A raw median race against one rival.

**Reason:** Two independent minimal tools agree at one value on a given machine. That value is a floor of the machine and the harness. A race against a floor measures the floor.

**Held by:** `tests/campaign/plan.py`, `tests/benchmark/` and [Measurement](Measurement.md).

### SUITE-03: Tests take every program from the binaries built in the run

**Decision:** Tests take each program from `CARGO_BIN_EXE_*` and copy it to the names a test needs in a temporary folder. They never take a program by a file name in the build folder.

**Alternative:** Look for the programs in `target`.

**Reason:** A stale file left in the build folder is then never picked up. A test does not depend on the file name of the built guard.

**Held by:** The helpers in `tests/common/mod.rs` and [Contributing and Release](Contributing-and-Release.md#rules-for-changes).

### SUITE-04: No test shows a prompt to the person who runs it

**Decision:** The tests make no request for Windows Hello and show no credential dialog. The two tests that use the desktop method run only where `PROCESS_TREE_GUARD_RUN_DESKTOP_PROMPT_TEST` is set, and report that they were not asserted otherwise.

**Alternative:** Run the prompts in every test run.

**Reason:** A real prompt on the desktop of whoever runs the suite is a defect of the suite. The prompts have their own manual check in [Manual Prompt Check](Manual-Prompt-Check.md).

**Held by:** The test helpers and the document checks of `tests/battery.rs`.

### SUITE-05: A benchmark observes the guard from outside it

**Decision:** An independent controller owns deadlines, process-tree cleanup and timing in the benchmark. Collection runs under `tests/campaign/windows_slot_job.py`, which contains the driver in a Windows Job of its own.

**Alternative:** Let each guard under comparison supervise itself.

**Reason:** A guard that measures its own cleanup cannot be convicted by that measurement.

**Held by:** [`SPEC_Benchmark.md`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SPEC_Benchmark.md) and `tests/campaign/windows_slot_job.py`.

[↑ Back to Contents](#contents)

## Organization

### ORG-01: The platform axis is operating-system first

**Decision:** `src/sys/` is organized by operating system. Silicon and architecture are not levels of the axis.

**Alternative:** A silicon-first axis.

**Reason:** An axis must sort by the variance that exists. The operating system is where every platform fact in this product varies. The processor is where none does.

**Held by:** The structure of `src/sys/`.

### ORG-02: macOS is a named place, and Linux is an opt-in component

**Decision:** `src/sys/macos/` holds one `README.md` that names the place, states its tier as theory and states its revival condition. `src/sys/linux/` holds the opt-in components, the ordinary library and the separate service. They are built only with an explicit Cargo feature on a native Linux host that uses the `gnu` target environment.

**Alternative:** A placeholder backend, or Linux as a default backend.

**Reason:** A placeholder backend would build a guard that cannot keep the promise of DESIGN-01. The Linux components keep their own promises under their own evidence, and a default Linux build is still refused.

**Held by:** The compile error of `src/sys/mod.rs`, the opt-in checks of the Continuous Integration workflow and [Platform Support](Platform-Support.md).

### ORG-03: The `sys` root module holds selection and refusal only

**Decision:** `src/sys/mod.rs` selects the backend, includes the opt-in Linux ordinary library where its feature is on, and refuses every other target. It holds no declaration, no type and no forwarding use for Windows.

**Alternative:** A root module that also forwards declarations.

**Reason:** A root that forwards declarations becomes a second home for platform facts, and the one-home rule of SEAM-01 dies by convenience.

**Held by:** The 14 lines of `src/sys/mod.rs`.

### ORG-04: Integrations are a top-level axis, never under `sys/`

**Decision:** Adapters live at `src/plugins/`, a top-level axis beside the core and `src/sys/`.

**Alternative:** Integrations under the platform axis.

**Reason:** An integration is a protocol a host speaks, not a property of an operating system. Two axes that vary independently must not nest.

**Held by:** [Dependency Graph](Dependency-Graph.md) and this record.

### ORG-05: Adapters are families, not one file per vendor string

**Decision:** `src/plugins/` holds one file for each family of vendors that share one decision computation. `verdict.rs` serves the check vendors, `antigravity.rs` its two vendors, and `powershell_auto.rs` its one.

**Alternative:** One file per vendor string.

**Reason:** The unit of an integration is the decision of the protocol, not its spelling. Files drawn at the string would multiply the one place where a verdict rule must live.

**Held by:** The hook tests of `src/plugins.rs` and `tests/plugins_antigravity.rs`.

### ORG-06: A host with no adapter has a named place and no folder

**Decision:** No `integrations/codex/` folder ships. The host keeps a named place in [Hook Integrations](Hook-Integrations.md), served by the `pretooluse` vendor and its tests.

**Alternative:** Ship a wiring example for it.

**Reason:** A folder is a claim of support. A wiring example that is not tested against the host is an honest absence dressed as support.

**Held by:** This record.

### ORG-07: Dispatch and the help texts stand in their own files

**Decision:** Role dispatch lives in `src/dispatch.rs`, automatic mode in `src/cli/auto.rs`, and the usage constants with their one selector `usage_for` in `src/cli/help.rs`.

**Alternative:** One large file for `lib.rs` and `cli.rs` with the choice of the usage text repeated at each call site.

**Reason:** A file that does one thing can be reviewed in one sitting and changed for one reason. A choice that has three homes can drift.

**Held by:** [Dependency Graph](Dependency-Graph.md).

### ORG-08: The test helpers are not shipped programs

**Decision:** The test programs `testkit` and `testkit-headless` live under `tests/support/` and build only with the `testkit` feature. `src/bin/` holds role programs and the opt-in Linux entry points.

**Alternative:** Place the helpers in `src/bin/`.

**Reason:** A folder's membership is a claim about what the product is, and test machinery belongs with the tests.

**Held by:** `Cargo.toml` (`required-features = ["testkit"]`).

### ORG-09: Wiring examples live under `integrations/`

**Decision:** Host wiring lives in `integrations/`, one folder for each vendor, with a full-role file and a gate-role file.

**Alternative:** An `examples/` folder.

**Reason:** An example is read as a model to adapt. These files are the supported wiring of named hosts, and the absence of a host from the folder is itself information.

**Held by:** [`integrations/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/integrations/README.md) and [Hook Integrations](Hook-Integrations.md#wiring-examples).

### ORG-10: Documentation lives in three homes

**Decision:** The repository root holds the door, a `README.md` file. The wiki holds the teaching and reference set as flat pages whose file names are their titles. Repository documents hold what the platform or the version puts in the repository. Every section of every wiki page ends with a link back to the contents of the page.

**Alternative:** One document that is a door, a manual and a reference at once.

**Reason:** A reader arrives with one job. A home for each job lets the door be short and the teaching full.

**Held by:** The wiki pages and this record.

**Extended by:** ORG-11, which fixes the one home of reference text and limits the repository documents to what packaging, the platform or law puts there.

### ORG-11: Reference text has one home, in the wiki; a repository document holds only what packaging, the platform or law puts there

**Decision:** A statement of reference stands once, on one wiki page. A repository document holds only what packaging, the platform or law puts there. The documents are `README.md`, `POLICY.md`, `NOTICE`, `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md` and `SPEC_Benchmark.md`. The deployment `README.md` of the Linux separate service and `assets/sponsors/SOURCES.md` also stay. Every other folder `README.md` is one line with a link to its wiki page. The folder `wiki/` stays in the repository, so a page and the code it describes change in one commit.

The folder `wiki/` at each release tag holds the pages of that release.

**Alternative:** Keep the reference text in the repository documents and in the wiki at once, in three copies that each document states in full.

**Reason:** A statement that stands in several places can disagree with itself. The three copies also made each kept document long, which hid the few facts that packaging or law requires. One home lets a statement change once and keeps each kept document to its own purpose.

**Held by:** The documentation checks of `tests/battery.rs`, which fail when a required statement stands in more than one file, and this record.

[↑ Back to Contents](#contents)
