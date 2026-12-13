# Contributing
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

Issues and pull requests are welcome. Report a vulnerability privately, as [SECURITY.md](SECURITY.md) describes, and not in an issue. Everyone who takes part keeps to the [code of conduct](CODE_OF_CONDUCT.md).

The folder `wiki/` at each tag holds the pages of that release. The links below go to the live wiki.

## Build and test

Build the programs, then run the library tests and the four integration targets, from the repository root:

```
cargo build --release --locked
cargo test --release --locked --lib
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

- [Contributing and Release](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Contributing-and-Release) states the requirements, the rules for changes, what continuous integration runs and how a release is made.
- [Testing](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Testing) states the suites, how to run them and what they cover.
- [Manual Prompt Check](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Manual-Prompt-Check) states the check of the prompts that a person makes before a release.

## License of contributions

By contributing you agree that your contributions are licensed under the Apache License, Version 2.0, as stated in section 5 of the [LICENSE](LICENSE).

Sign off every commit to certify the [Developer Certificate of Origin](https://developercertificate.org/):

```
git commit -s
```
