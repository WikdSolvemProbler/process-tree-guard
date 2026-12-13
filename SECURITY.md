# Security policy
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

## Contents

- [Supported versions](#supported-versions)
- [Reporting a vulnerability](#reporting-a-vulnerability)
- [Scope, known behaviour and release verification](#scope-known-behaviour-and-release-verification)
- [Response](#response)

## Supported versions

Security fixes are made for the latest release only. Update to the latest release before reporting. The project has one maintainer, who handles every report. The programs are tested on Windows 11 and built for Windows 10 and later, for x64 and Arm64. A report names the Windows version that it was found on.

The programs open no network connection and send no data. The wiki page [Network use and stored data](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model#network-use-and-stored-data) states what they store and where.

[↑ Back to Contents](#contents)

## Reporting a vulnerability

Report vulnerabilities privately through the private vulnerability reporting of GitHub. Open the **Security** tab of the repository and choose **Report a vulnerability**. Do not open a public issue for a vulnerability.

Include the release or commit, the Windows version, the exact command line or hook payload, what you expected, and what happened. A minimal reproduction is the most useful thing that you can send.

[↑ Back to Contents](#contents)

## Scope, known behaviour and release verification

The wiki holds three statements. Each stands in the folder `wiki/` of the repository.

- [In scope and out of scope](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model#in-scope) states what a report can cover.
- [Known behaviour](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model#known-behaviour) states what is not a vulnerability.
- [Verify the release](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Getting-Started#verify-the-release) states how to check a download.

The copy of the security scope in the repository at the release tag governs. The published wiki can lag behind it. The folder `wiki/` at each tag holds the pages of that release.

[↑ Back to Contents](#contents)

## Response

Reports are acknowledged within seven days. A fix, or an explanation of why the report is not a vulnerability, follows as soon as the issue is understood. Reporters are credited in the release notes unless they ask not to be.

[↑ Back to Contents](#contents)
