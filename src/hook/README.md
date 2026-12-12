<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/hook

## Contents

- [src/hook](#srchook)
- [Files](#files)

This folder holds the core hook mechanism. A hook run reads one payload, decides, and prints one answer. The parent file `src/hook.rs` holds the shared pieces: the payload size limit of 16 mebibytes (MiB) and the one output primitive.

**Belongs here:** The envelope check, the payload scanner, the JavaScript Object Notation (JSON) reader and the path rules.

**Does not belong here:** Vendor rules. One vendor is one adapter in `src/plugins/`.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `envelope.rs` | The envelope check: whether a watched command string is exactly the envelope form of the guard, checked as it decodes. |
| `scanner.rs` | The streaming scanner: a payload is walked through one window, and its watched strings are decoded straight into their checkers. It never builds a second form of the payload. A pure file. |
| `json.rs` | The value tree of the parsed verdict, and the writer that the answers of the hook are built with. A pure file. |
| `paths.rs` | The paths of the hook: the program names and family, and the automatic copy and policy file that it looks for beside itself. |

**Next:** The [plugins README](../plugins/README.md) states the vendor side of a hook run.

[↑ Back to Contents](#contents)
