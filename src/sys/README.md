<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/sys

## Contents

- [src/sys](#srcsys)
- [Contents of this folder](#contents-of-this-folder)

This folder is the platform axis of the guard. It holds the backend selector and one folder for each operating system name. The proven backend at version 1.0.0 is Windows. The Linux components are opt-in through Cargo features and are not a default backend. macOS has no backend.

**Belongs here:** The selection module and one folder per backend or named place.

**Does not belong here:** Platform declarations outside a backend. A declaration outside its backend is a defect.

[↑ Back to Contents](#contents)

## Contents of this folder

| Path | Subject |
|---|---|
| `mod.rs` | Selects the backend and declares nothing. On Windows it selects `windows.rs`. It exposes the opt-in ordinary Linux library only on x86-64 GNU's Not Unix (GNU) Linux with the `linux-ordinary-library` feature. Any other target without the opt-in separate-service build stops with the compile error `this build has no proven backend for its target; the proven backend at this version is Windows`. |
| `windows.rs` | The Windows backend module: every declaration for Windows. See the [windows folder](windows/README.md). |
| [windows](windows/README.md) | The parts of the Windows backend that stand as their own files. |
| [linux](linux/README.md) | The opt-in Linux components. They are not a default backend. |
| [macos](macos/README.md) | A named place. It holds a README and no code. |

**Next:** The [windows folder](windows/README.md) states the one proven backend. The wiki [Platform Support](../../wiki/Platform-Support.md) page states the tier of each backend and named place.

[↑ Back to Contents](#contents)
