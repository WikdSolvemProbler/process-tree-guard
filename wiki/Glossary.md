# Glossary
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This glossary holds the product terms of process-tree-guard version 1.0.0. Each term stands here with its one approved word and its one meaning. The row also lists the words that the pages of this wiki do not use for that meaning. The machine-readable source stands in the wiki set at `wiki/dictionary.tsv`.

## Contents

- [The dictionary](#the-dictionary)
- [Terms](#terms)
- [Link colors](#link-colors)

## The dictionary

The wiki file `wiki/dictionary.tsv` and this page hold the same terms. A difference between this page and that file is a defect. The pages of this wiki use one word for one meaning and use the same term for the same thing on every page. For example, an Application Programming Interface (API) set contract is one term. A code span, a file path, a vendor string, a flag spelling and an exit code are artefacts, not terms.

[↑ Back to Contents](#contents)

## Terms

Each row gives one approved word and its one meaning. Each row gives the words that a writer does not use for that meaning.

| Approved word | One meaning | Do not use |
|---|---|---|
| adapter | The code in `plugins/` that speaks one vendor protocol. | plugin; handler |
| anchor | A fixed point that the seam criterion serves and that a reader reads the criterion by: the professor test (A1) and universality by refusal (A2). | reference point |
| API set contract | An Application Programming Interface (API) set contract is a named contract, such as `api-ms-win-security-base-l1-1-0`, through which a program imports system calls. Windows resolves the contract to the implementing library when the program loads. | none |
| arm | One side of a benchmark comparison: one tool under measurement, with its stated configuration. | none |
| attestation | A signed statement of build provenance that records the commit and the workflow run that produced a released file. | none |
| automatic copy | A copy of the full program or of the deadline role whose file name ends in `-auto`, and that therefore runs in automatic mode. | none |
| automatic mode | The form of operation in which a command runs under a default deadline, selected by the `auto` subcommand or by an `-auto` file name. | none |
| backend | The declaration module and mechanisms for one operating system. | port; platform |
| battery | A set of cases of the suite that each state one design question: the five decision cases of `tests/battery/`, which end in PASS or FAIL on a Windows run, and the Rust target `tests/battery.rs`. | test set |
| cap | The largest value that a rule allows. | limit; ceiling |
| carriage | A wrapper inside a value from the construction of that value. | storage |
| census | The counting that tests reach, file by file, channel by channel. | audit; profile |
| check | A hook kind that reads a payload and answers allow or deny. | kind (alone, for this) |
| checksum | A Secure Hash Algorithm (SHA) 256 value that a user compares against a file before first use. The files `SHA256SUMS` list them. | hash (alone, for this value) |
| client | The client part of an extendable run: the code that asks the server for a hold. | host (for this part) |
| command | The program and its arguments that a run executes. | job; task; workload |
| context | A hook kind that prints the installed policy and reads no payload. | kind (alone, for this) |
| counted census | The counted list of named native calls on a run path. | census (alone, for this list) |
| deadline | The fixed future time at which a run ends. | timeout (as the concept noun); limit; expiry |
| declaration | A name that the platform module states for a platform mechanism or its data. | definition (for this) |
| end | To stop a process so that the process cannot run again, by the close of the job. | kill; terminate; stop (for this act) |
| envelope | A command line that already names the guard in the valid form. | wrapper (for this form) |
| extendable run | A run started with `--extendable`, whose processes can ask for holds. | none |
| extension | The mechanism that grants holds; one granted instance is a hold. | hold (for the mechanism) |
| family | The set of vendors or tests that share one decision computation. | group; class (for this set) |
| fixture | Data that a test reads as given, whose exact state is part of the test condition. | sample (for this) |
| floor | The time that two minimal tools agree on under one harness on one machine. | baseline (for this value) |
| guard | The program and library as a whole, the thing that keeps the promise. | tool; utility; app; wrapper (for the product) |
| hold | An approved extension of the deadline of a run, recorded in the log. | extension (for one granted instance) |
| host | A program that calls the guard through a hook. | vendor (for a program); client |
| job handle | The Windows handle that names a job object in a call. | none |
| job object | The Windows object that holds the processes of a run. | group; container (for this mechanism) |
| kill on close | The job object flag that ends every process in the job when the last job handle closes. | none |
| mint | The closed set of names from which reach is judged. | source set |
| mode | A form of operation inside a role, such as automatic mode. | role (for this) |
| named place | A folder that holds only a `README.md` file that names the place, states its tier and states its revival condition. | stub; placeholder (for this) |
| notice | A line on standard error that reports the end of a run: `PROCESS_TIMEOUT` for a deadline end and `PROCESS_OWNER_EXITED` for an owner end. | none |
| opt-in component | A Linux component, the ordinary library or the separate service, that is built only with an explicit Cargo feature on a native Linux host that uses the `gnu` target environment. It is not a default backend. | none |
| owner | A process whose exit ends a run. | parent (for this role) |
| parent | A process or file that another process or file directly comes from, as a fact of birth or structure. | owner (for this fact) |
| payload | The data that a host sends to a hook on standard input. | input; request; body (for this) |
| pin | A recorded SHA-256 value that a supplied artefact must match exactly. | lock; freeze (for this) |
| platform mechanism | A capability that only one operating system provides, in the terms of that system. | feature (for this) |
| plugin | The whole four-part artefact of one integration: adapter, wiring, examples, and tests. | adapter (for the whole artefact) |
| policy file | `POLICY.md` as the program reads it at run time. | config (for this file) |
| process group | The Unix mechanism that holds a process and the processes it starts as one group, named only as a contrast to a process tree or a job object. | process tree; job object (for this) |
| process tree | A process and every process that starts from it, at any depth. | process group; children (for the whole set) |
| professor test | The shape test of anchor A1: a professor, shown the shape alone, can call that shape perfect. | none |
| pure file | A production file with a census count of zero on every channel. | clean file |
| pure set | The set of pure files that `src/lib.rs` names. | none |
| reach | The fact that code uses a declaration, or uses a thing that itself uses a declaration in one step. | dependence (for this fact) |
| revival | The named condition under which a named place becomes a backend, or under which a claim of purity for a file is judged again. | `TODO`; future work (for this) |
| rewrite | A hook kind that reads a payload and answers with a rewritten command or a denial. | kind (alone, for this) |
| role | One of the four program forms: full, deadline, gate, or contain. | mode (for a program form) |
| run | One guarded execution of one command. | job; session; invocation (for a run) |
| selector | The one function that chooses among a closed set of texts by role. | dispatcher; picker (for this) |
| signing record | The file `signing-record.json` of a signed release: the SHA-256 hash of each program before and after signing, its signer, the tag, and the continuous integration run that built it. | none |
| suite | The tests of the repository: the in-tree unit tests, the Rust integration targets and the Python suite under `tests/`. | test pack |
| sys | The one folder that holds the backends. | platform folder |
| tier | The evidence level of a claim: proven backend, opt-in execution, type-and-borrow, or theory. | level; status (for this) |
| token | A system object that states the identity and the rights of a process. | credential (for this object) |
| vendor | One hook protocol, named by its vendor string. | host (for a protocol); format (for the protocol itself) |
| verdict | The allow-or-deny answer that a hook gives. | decision (for the hook answer) |
| wrapper | A function or a method outside the backend module that itself reaches a platform mechanism. | helper (for this) |

[↑ Back to Contents](#contents)

## Link colors

Internal links go to a section on the same page. External links go to a different page or file. The convention states internal links in red and external links in blue. The rule is `a[href^="#"] { color: #C0392B; }` for internal links. The rule is `a:not([href^="#"]) { color: #1A5276; }` for external links.

The specification stands in the wiki set at `wiki/link-colors.css`. GitHub removes inline styles on its pages.

The convention therefore does not apply on github.com today. The set states the convention honestly and does not fake it.

[↑ Back to Contents](#contents)
