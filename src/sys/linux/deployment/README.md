# Linux separate-service deployment

The opt-in archive contains the service executable, three client entry points
and inactive deployment files.

- `process-tree-guard-root` is the systemd service executable. The supplied
  unit runs it at `/usr/libexec/process-tree-guard-root --service`.
- `process-tree-guard`, `ptg`, and `process-tree-guard-client` request
  a finite deadline in the separate service context. Each requires
  `--separate-service-context` as its first argument.
- The socket, service unit and polkit template are inactive files. Deployment
  requires administrative configuration. The protected delegation policy
  denies requests unless it explicitly grants the caller's numeric UID.
  The separate polkit reference template grants nothing until configured.

On an already deployed system, an authorized user can verify the client with
`/usr/bin/true`.

```sh
process-tree-guard-client --separate-service-context --timeout 10 -- /usr/bin/true
```

## Staged Linux product entry

Current source adds a typed original-deadline cause to the strict private PTGOUTC2 result and a fixed CLI-only `PROCESS_TIMEOUT` notice after all required joins. Natural payload exits 124 and 125 remain unmarked. Capture-time expiry is separately typed as no launch. Notice I/O remains best effort under the unchanged timer, with one readiness poll and at most one write; the library performs no I/O. Exact c2f64084 passed 11 ordinary native build/link steps and the same 12 tests (0 failed or ignored), including pure classification, strict-wire and post-join controls. The 91 preserved artifacts do not establish a privileged C2 root/client lifecycle, emitted CLI marker or G18 result; those remain unqualified. Cleanup verified the 83 build and 8 unit-test artifacts, removed both exact owned scratch roots and confirmed both original scopes absent; local artifacts remain preserved. Service, socket, authorization, native C, Windows and default dispatch are unchanged.

## Last qualified predecessor smoke

One fixed genuine acknowledged separate-service normal-exit smoke passed under mode 2. The client returned 0 without a timeout in 6.09 seconds with empty standard output and error. A persisted unassisted pre-stop witness proved the original guard family empty while the fixture remained live, before cleanup. Independent audits verified all 211 artifacts totaling 123,415 bytes. Exact owned temporary rule removal and the original bounded host process-tree stop and join passed. This is one basic entry and native-join contract; default Linux dispatch remains off.

Under exact audited code, a client exit of 0 requires native settlement and the original service, domain, retained-manager and reference-release checks. The internal raw native frame, product manager tuple and completion branch were not exported; the pre-stop product-unit map was empty. Collector retirement refers only to the administrative bootstrap. This does not establish the prior failure's cause, sole-grant causality, future revocation, mode 0, the kernel floor, the full matrix, timeout exit 124 or performance and ranking qualification. There are zero qualified competitive measurements.

These are product source entry points, not installed services or a test framework.
The normal cross-platform selector remains fail-closed for Linux. Exact db383 positional completion-reader source passed 11 ordinary compile/link steps and the same 12 existing tests (0 failed or ignored). Read-only descriptor and pure assertions passed, with all 91 artifacts preserved and verified. Cleanup 018 subsequently verified the 83 build artifacts and 8 unit-test artifacts, removed both exact owned scratch roots, and confirmed both original scopes absent before publication. The full privileged matrix and explicit product-retirement-branch controls remain unqualified. The earlier failed predecessor run progressed beyond RefUnit acquisition then failed125 at an undifferentiated completion-event read;164files remain failed, with no PRESTOP or full lifecycle success. Exact syscall/stage/cause is unproven.

Historical validation: Historical d16 source passed11 ordinary build/link steps and12 tests. An actual run reached PID1 Started, then failed125 at ordinary public RefUnit before private presentation. Exact4b34 diagnostic/ref-template/socket-warning source passed11 ordinary build/link steps and12 existing tests (0 failed/ignored). The added formatter/ABI assertions are pure;44 actual-template decisions used mocked polkit objects only. All91 artifacts were preserved/verified; Cleanup017 had not executed at this metadata-preparation checkpoint, so no cleanup postcondition is claimed. Live rule loading/authorization/configured grants and full native lifecycle remain unqualified.

- `src/bin/process-tree-guard-linux-root.rs` builds the protected root-service executable installed as
  `/usr/libexec/process-tree-guard-root`. Its only accepted role is `--service`.
- `src/bin/process-tree-guard-linux-client.rs` builds the ordinary standalone client. It captures the
  original parent/all-ancestor capabilities and absolute BOOTTIME cutoff before
  activation, then sets NNP only on its own process. It requires the explicit
  first flag `--separate-service-context`; no default context acknowledgment exists.
- `run_library` refuses125 before capture/settings/activation because transparent
  caller confinement/resource inheritance is not implemented. The distinct
  `run_library_delegated(command,seconds,mode,SeparateService::Acknowledged)`
  requires existing NNP=1 and never changes the caller's process policy. It keeps
  the original requester plus manual parent or complete auto ancestor set.
  Acknowledgment discloses a separate service context; it grants no authority.
- `process-tree-guard.socket` and `process-tree-guard@.service` are exact checked
  runtime configuration sources. They have no installation hooks. PID1 owns the
  activation listener; each accepted connection creates one finite Type=notify
  service. The supervisor/watchdog subgroup and payload leaves remain inside the
  same held managed unit.

The service adopts the kernel-transferred requester pidfd before deciding any
caller identity, validates real procfs/nsfs and protected installation authority,
queries authenticated PID1 effective configuration, arms its sticky self timer,
and binds the original cutoff before it creates any watchdog or payload child.
It creates one private root listener for the same live requester and full request.
The fixed15s bootstrap timer stays armed during the checked STARTING→RUNNING handoff. Only after the original sticky cleanup timer is confirmed may the held protected `/run/systemd/notify` channel send nonblocking `READY=1`; same-unit RUNNING readback precedes private admission or child creation. Type=notify/NotifyAccess=main, startup20s, stop5s, static RuntimeMax86430s and recursive SIGKILL are checked. The static runtime is only a ceiling: exact original deadline+5s kernel timer ownership survives through result writes and `_exit`. No loaded-unit property setter, extension message or timer reset is used.
No root-manager bus descriptor is transferred to the ordinary client. The client
uses its own authenticated public manager connection. Property reads do not grant
RefUnit: a separate explicit administrator ref-only authorization is required.

Completion requires a matching settled root frame, exact service pidfd terminal,
original unit empty or narrowly proved retired, and retained manager invocation,
ExecMainPID, ExecMainCode/Status and Result. ENODEV alone, a missing pathname,
manager ControlGroup becoming empty, nlink and a replacement cgroup never imply
completion. The retired branch requires the previously live original held event's
raw ENODEV plus exact same-parent/name ENOENT under revalidated original mount and
protected ancestry; it proves no live tasks/online child group in that original
retired domain, not child-reaping or all CSS references released.

Completion snapshots retain the same authenticated held read-only cgroup.events capability, CGROUP2 identity/mount/name checks and original unit ancestry. Owned duplicates use FileExt.read_at from explicit0 plus accumulated length to EOF/4097; no lseek, mutable cursor or pathname replacement is used. Any read Err sets a private read_failed bit while retaining raw errno or None. Complete/UTF8/parser predicates still apply. Only an actual read fault19 after original service terminal and prior live adoption may enter the unchanged same-parent/nameENOENT retirement proof; empty EOF, missing errno, parse and truncation never do. Static bounded failure-only stage/errno/flag/length diagnostics format only on returned failure, never success or accepted retirement. The readonly semantic regression executed within the same12-test suite: realSCM ABcursor1/readerrepeat/aliasesstill1,4097 cap/O_PATHerror and pure parser/rawNone/diagnostic checks passed. It opens no cgroup or privileged fixture and proves no livecgroup retirement, payload or guard0 result.

Cargo now exposes the root/client component binaries through the explicit
`linux-separate-service` feature on native x86-64 or AArch64 GNU/Linux:

```sh
cargo build --release --features linux-separate-service --bin process-tree-guard-root --bin process-tree-guard-client
```

Cargo packages the C/headers and deployment units; the build script compiles six
C objects into the native archive. The default Linux guard selector remains
unsupported. Native AArch64 GNU build, 12 component tests, source package and
extracted-source build checks passed with Rust 1.99. A separate native ARM64 GNU
Linux run with Rust 1.88 built both release binaries and passed the 12 existing
client tests. [Rust 1.88 evidence](../../../../tests/evidence/linux-rust-1-88-arm64-20261118-summary.json).
Native GNU Linux x86-64 CI built both release binaries and passed all 12 existing client tests with Rust 1.88. [Native x86-64 CI](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/44432517131/job/135253169938). Full privileged lifecycle qualification remains pending.

No installer, daemon, sudoers rule or permanent listener is created here. Native
entry/bootstrap/unit and full lifecycle qualification remains pending. Temporary
qualification must independently bound the socket, template, services and cleanup;
it cannot introduce an unreviewed socket drop-in because the current source checks
exact configuration provenance. The Linux 5.14 compatibility floor remains open
until actual entry qualification on supported kernels. Generic or unproved native-timer errors remain125. A Rust-only arming repair now
records typed original-deadline proof and independent authenticated-peer vetoes;
its exact40a implementation passed11 ordinary build/link steps and12 tests,
including pure branch/veto/reducer checks. No native arming/payload/release/EXE1
or privileged lifecycle was executed; complete native timeout124 parity remains open.

Prior failed attempts retain their original outcomes. Public evidence requires
privacy review; raw host/account/SSH transport artifacts stay local.

Every synchronous post-bind refusal attempts exact private socket unlink and retains primary plus cleanup errors. PID1 owns the per-instance RuntimeDirectory and removes its remaining socket after stop, including abrupt self-timer death; the service verifies the effective directory/preserve/mode settings and holds its protected directory identity. This cleanup behavior still requires actual native entry qualification.

The prior847 checkpoint returned incomplete owning125 quarantine without a post-presentation cancellation/join. Cancellation v2 below implements the missing path; unconfirmed outcomes still retain quarantine and runtime qualification remains required.

Cancellation v2 is now present in source: the same accepted private connection is directly watched by the native watchdog and terminal controller, with a first-cancellation cause and bounded client shutdown/join. The prior quarantine gap remains historical; the predecessor behavior compiled and passed its ordinary tests; this successor passed ordinary compilation/tests but native lifecycle remains pending; native lifecycle qualification remains required. Only a valid native frame plus exact service/domain/manager join can complete a failed call; otherwise the125 outcome retains quarantine.

The previous d6 source passed11 ordinary build/link steps and10 tests, including read-only caller-thread umask capture and three parent-only gate mappings. Child umask/watchdog/terminal/root-client lifecycles remain unexecuted. Tested78 adds deny-default administrative delegation and PTGEX6 acknowledgment; its11 build/link steps and12 ordinary tests passed. Parser/default-refusal/IPC checks did not open a real /etc policy or exercise privileged enforcement. Nothing installs or activates a socket/service.

The fixed policy `/etc/process-tree-guard/delegation.policy` is at most4096 bytes:
`PTG-DELEGATION-1\ncontext separate-service\n` followed by0..64 strictly increasing
`uid N\n` lines, canonical decimal1..4294967294. Empty grants deny; comments, CR,
unknown text, duplicates and wildcards refuse. The service retains the protected
root-owned nofollow directory/file chain and exact bytes. The actual authenticated
requester UID must be granted before READY, private listener or
provisioning; the same held snapshot is revalidated before provision, payload
creation and permit. Snapshot changes refuse admission/release, not an atomic
promise to revoke an already executing run. Both requests bind byte7=1 in the
40-byte PTGEX6 header; mask remains at38.

The service reads all 16 numeric resource limits from the authenticated
original caller's procfs entry before starting a payload. It applies the lower
observed value from the caller and the child's inherited service limits and
verifies each change while the child's credentials are still protected.
Payloads can later adjust soft limits within their resulting hard limits.

A deployment must allow the service to read the requester's kernel limits
file. An unavailable or invalid file causes refusal before payload creation.
The kernel can still refuse payload setup or execution under the resulting
limits. These initial numeric caps do not preserve the caller's resource
accounting context. Seccomp, LSM, Landlock, and cgroup ancestry still
follow the separate-service context. Transparent caller context and default
Linux dispatch remain open.

The mode2 CORE-window source compiles and its12 ordinary tests pass; its actual native protection remains unqualified: it accepts host2 only through the reviewed family/protected-current-ELF/hard-limit gate and protected credential choreography. No sysctl or caller/parent limit is changed. The existing private runtime001 capsule remains frozen0-only and is incompatible with the observed host2 until root explicitly reviews/replaces its inputs after qualification. No installation is authorized by this source work.


## Explicit unit-reference authorization

The inactive [50-process-tree-guard-ref.rules.in](50-process-tree-guard-ref.rules.in) template grants nothing until an administrator configures both constants. It is a separate capability from /etc/process-tree-guard/delegation.policy, which still controls numeric requester admission. The application does not install or configure the rule. Existing compatible OS polkit/systemd support is required; no daemon, package, authentication agent or global policy is added. Package presence or PID1 Started does not establish effective authorization or a qualified lifecycle.

The rule accepts only action org.freedesktop.systemd1.manage-units with verb=ref, the configured account, and a full canonical process-tree-guard@COUNTER-PID-UID.service name. Counter is unsigned32, PID is2..2147483647 and equals trusted subject.pid, UID is1..4294967294 and equals the configured decimal UID string. Every match consumes the full input; malformed, overlong, leading-zero, out-of-range or unconfigured product ref requests deny. Other actions/verbs/units receive no grant from this rule. YES is noncached; no KEEP, spawned lookup, shell or external helper is used.

Polkit exposes subject.user and subject.pid, not subject.uid. Before an explicit install, the administrator must use trusted OS account information to prove the configured username maps exactly to the selected numeric UID. Account rename/remapping requires revoke and regeneration. Preserve that mapping/configuration proof privately; the rule alone does not attest a numeric UID or an actual socket-created invocation.

For an explicitly authorized deployment, render only those two constants with proper string escaping and validate the exact reviewed bytes. The intended path is /etc/polkit-1/rules.d/50-process-tree-guard-ref.rules: protected root-owned nonwritable nofollow ancestry and a root-owned regular0644 file. Reject existing unknown files/symlinks, unprotected parents, malformed configuration or conflicting rules. Publish no-replace/atomically with an exact owned inode/hash ledger. Rules are ordered and monitored: verify actual load and narrow positive/negative authorization; file presence is insufficient and an earlier rule may decide first. Do not restart or install polkit automatically. Any future smoke grant is temporary and confined to an explicitly reviewed fresh disposable guest; no permanent host install is authorized here.

Revoke by removing only that exact original owned file after identity/hash verification, then verify removal and future narrow refusal. Do not remove unrelated rules. Revocation affects future grants; existing references persist until their same sender calls UnrefUnit or disconnects.

The grant has a resource-retention cost: Manager.RefUnit loads named template instances before handler authorization. Even with exact subject PID/UID matching, an authorized caller can fabricate many counters and retain manager objects. No per-PID quota, reference lease, actual InvocationID/provenance proof or all-resource confinement follows. The client holds the activation connection through private admission. On refusal before presenting a payload request it closes the activation and private connections and drops its dedicated unit reference. The service watches the activation connection during both private admission waits and refuses if it becomes unavailable, using the same exact socket cleanup and timers. After presentation, the client keeps the dedicated connection through the bounded join and closes it before returning, including after a failed join. Terminal settlement and a successful UnrefUnit still require their original verification. The existing timers bound the product invocation. Other account-held references depend on the lifetime of their own connections.

The client retains its same public-bus reference through the unchanged exact pidfd terminal, original group/native settlement and manager InvocationID/ExecMainPID/code/status/Result join, then releases it. It never treats unit GC as success or imports a privileged bus descriptor. RefUnit/UnrefUnit refusals retain125 and bounded escaped member/unit/error-name/error-message diagnostics with typed RAII freeing. UnrefUnit retains the existing original remaining/500ms call bound. RefUnit submits one asynchronous request within the immutable original execution deadline, excluding cleanup grace, while polling all original owner pidfds, the original service pidfd and an absolute CLOCK_BOOTTIME timer. It does not retry the request; observed owner/service loss, deadline expiry or an unverified native result vetoes a completed reply. Other manager calls retain their existing bounds. This internal RefUnit budget change is not a completed live RPC or backend lifecycle qualification.

Accept=yes now relies on implicit same-basename template activation. Only the redundant ignored Service=process-tree-guard@.service line was removed; all security/socket options remain unchanged. This warning correction does not explain the RefUnit failure. [systemd255 socket semantics](https://www.freedesktop.org/software/systemd/man/255/systemd.socket.html#Service=), [Ref authorization](https://github.com/systemd/systemd/blob/v255/src/core/dbus-unit.c#L584-L623), [polkit API](https://polkit.pages.freedesktop.org/polkit/polkit.8.html).

The completion-reader change follows [Linux6.8 kernfs seek semantics](https://github.com/torvalds/linux/blob/v6.8/fs/kernfs/file.c#L810-L833) and [positional read semantics](https://doc.rust-lang.org/std/os/unix/fs/trait.FileExt.html#tymethod.read_at). The upstream source explains a possible refusal path; it does not identify the actual predecessor errno or qualify vendor/runtime behavior.
