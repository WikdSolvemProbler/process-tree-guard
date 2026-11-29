# Experimental ordinary Linux source snapshot

These 33 flat native C, header and Rust adapter files form the experimental
ordinary Linux component. The historical source manifest pins the snapshot at
`932c12da9f770a6b609a6f9075ea1923fc2c270f`. Its earlier offline x86-64 Manual
deadline case returned 124 with the payload and detached descendant in the same
original cgroup, terminal original handles and a retirement receipt.

The current `lifecycle.c` repairs prebirth reservation recovery so it reuses
the first controller's cleanup cutoff. A fresh Cargo-built x86-64 Manual
deadline regression passed on November 29. That case reaches payload launch;
it does not exercise the repaired prebirth interleaving. See the
[repair and regression evidence](../../../evidence/linux-prebirth-first-stop-20261129-summary.json).

The watchdog retains the original reaper wait until the caller authenticates
retirement and acknowledges it inside the existing cutoff. It then consumes
the same native wait record. The first stop and original cutoff remain intact;
missing or invalid acknowledgment cannot produce success.

The Cargo package includes the 33 flat component source files in this directory
regardless of feature selection. Only the experimental
`linux-ordinary-library` feature compiles these inputs for the supported Linux
target. The reconstruction fixtures remain outside the Cargo package. See the
[ordinary component requirements](../../../../README.md#opt-in-linux-ordinary-component).
This does not enable the default Linux backend, install a helper, or qualify
a general returning-library context. The observed caller was
cooperative, enrolled and prepared as a single-threaded subreaper. The helper
and watchdog were per invocation; no product daemon was used.

SOURCE-MANIFEST.json records the historical code and dependency pins at the
commit above. The reconstruction keeps those original bytes intact. The current
lifecycle preimage, repaired hash and regression scope are recorded in the new
evidence summary.

The [reconstruction package](reproduction/README.md) includes the exact Rust
fixtures and a script that reproduces both historical source bundles from
the pinned Git trees. This remains a partial reproduction archive: complete
build and guest recipes and public raw execution evidence are separate.
The numerical result and evidence hashes are in
tests/evidence/linux-x64-ordinary-library-deadline-20261127-summary.json.
Earlier failed attempts retain their original outcomes. Installation,
owner-loss, fault, wider escape and platform qualification, default support,
and comparative performance remain open.
