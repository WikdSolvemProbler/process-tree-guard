# Protected-intake signal witness source

These are the unchanged guest witness and host receipt parser from the [qualified Linux signal-permission case](../../../evidence/linux-protected-intake-signal-permission-20261129-summary.json). The manifest records the exact source bytes.

The recorded case used an isolated x86-64 GNU/Linux guest, an enrolled ordinary Manual caller and helper from protected-intake revision 004, the pinned natural-exit payload, systemd, cgroup v2, and original pidfds. The test account’s UID and GID 2000 are guest fixture values. A separate guest process with the ordinary workload credentials used supplied original pidfds to check the specified signal permissions, then joined before natural payload release. The parser validates the framed serial receipt and the original custody, outcome, and cleanup checks.

The witness uses administrative authority inside its disposable fixture guest to install and retire the test enrollment and shut down that guest. The host receipt module parses evidence. This directory provides test source for inspection. Reconstructing the complete VM run also requires guest image, launcher, artifact and enrollment material, and raw receipts. The host-specific environment and raw receipts remain private. The observed result applies to the exact enrollment, credentials, handles, and signals in the linked record.
