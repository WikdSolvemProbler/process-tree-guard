<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/extend/log

## Contents

- [src/extend/log](#srcextendlog)
- [Files](#files)

This folder holds the two pure parts of the extension log. The parent file `src/extend/log.rs` holds the rest of the log module.

**Belongs here:** The audit file form and the log line form.

**Does not belong here:** Grant decisions. The serve folder holds the decision side.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `audit.rs` | The audit file: lines are appended, and the file is turned over to `PATH.1` when a line would take it past its limit. A pure file. |
| `format.rs` | One audit line: how a request, a grant and a refusal are written into the text of the log. A pure file. |

Each file states one form and decides nothing.

**Next:** The [extend README](../README.md) states the extend layout.

[↑ Back to Contents](#contents)
