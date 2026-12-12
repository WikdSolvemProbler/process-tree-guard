<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/auth/hello

## Contents

- [src/auth/hello](#srcauthhello)
- [Files](#files)

This folder holds two parts of the Windows Hello approval. The parent file `src/auth/hello.rs` holds the rest of the Hello module: the availability check and the request for the consent of the signed-in user, asked through the Windows Runtime.

**Belongs here:** The operation that asks for consent and reads the answer, and the pure text of the request.

**Does not belong here:** Approval policy. The auth group owns the policy around this operation.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `operation.rs` | The Windows Runtime operation of a request for Windows Hello: the thread it is waited on, the loop that drives it, and the window that owns it. A request that is left open is cancelled before the process ends. |
| `text.rs` | The counted text of the request: the fixed words and the fields, with the length in 16-bit Unicode Transformation Format (UTF-16) units counted as the text is built. A pure file. |

**Next:** The [auth README](../README.md) states the approval layout.

[↑ Back to Contents](#contents)
