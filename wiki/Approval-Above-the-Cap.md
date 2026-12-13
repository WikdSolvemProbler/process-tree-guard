# Approval Above the Cap
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states how a cap over six hours is approved, refused and recorded. It also states what the approval resists and which flaws a report can name. [Extendable Runs](Extendable-Runs.md) teaches the run. [Extension Log and Holds](Extension-Log-and-Holds.md) states the log and the limits of the channel. [Manual Prompt Check](Manual-Prompt-Check.md) is the check that a person makes before a release.

## Contents

- [When approval is needed](#when-approval-is-needed)
- [What the approval resists](#what-the-approval-resists)
- [Runs that are refused before any prompt](#runs-that-are-refused-before-any-prompt)
- [Windows Hello](#windows-hello)
- [The password check](#the-password-check)
- [The console prompt](#the-console-prompt)
- [The text of the prompt](#the-text-of-the-prompt)
- [Attempts, waits and the retry budget](#attempts-waits-and-the-retry-budget)
- [The record](#the-record)
- [The password in memory](#the-password-in-memory)
- [Scope of a vulnerability report](#scope-of-a-vulnerability-report)

## When approval is needed

The exception above the cap is a `--max-extension` over 21600 seconds, which is six hours. The default cap is 21600. The cap is at most 86400.

- A cap over the default needs the signed-in user's approval at the start of the run.
- The approval is the consent of Windows Hello, or the signed-in user's password where Windows Hello is not available or with the console method.
- `--authenticate desktop` is the default method. It asks Windows Hello first. The credential dialog asks for the password only where Windows Hello is not available.
- `--authenticate console` asks for the password at the console prompt.
- A cap at or below 21600 prompts for nothing.
- A deadline of up to 24 hours without `--extendable` and renewal without end by a run at the default cap or below need no password. They need no Windows Hello either.
- `--timeout` takes at most 86400 seconds.
- The approval gates only a `--max-extension` over 21600, which is the size of one request. It is not a limit on how long a run may last.
- An approval is a log line with `decision=exception-approved`. A refusal is a log line with `decision=exception-refused`.
- A run is given at most 3 attempts. A prompt waits at most 300 seconds. A desktop prompt in session 0 is refused.
- The run's own deadline starts when the command starts, after the approval.
- The wait for the prompt is bounded at 300 seconds for each of at most 3 attempts. A run may wait for the person, and the person may refuse by leaving the prompt unanswered.
- A nested guard, the contain role and automatic mode never ask. The hook program never asks.

[↑ Back to Contents](#contents)

## What the approval resists

The exception above the cap resists accidents and agents that do not have the password. With Windows Hello it resists agents that cannot present the Personal Identification Number (PIN), the fingerprint or the face of the user.

A face, and on some devices a fingerprint, is matched with no act by the user. An agent can get a run past the two tests that refuse a run another guard started, while the user sits at the screen. The run can then be approved without the user having read the message. A password would not allow that. [Runs that are refused before any prompt](#runs-that-are-refused-before-any-prompt) states the two tests.

The exception does not resist an attacker who runs as the same user and can tamper with the guard process.

- Such a process can suspend the guard, write to its memory, or patch the check.
- It can start its own copy of the guard with the check removed.
- The signed-in user's password is typed into a program that this attacker can impersonate or alter. The reference is National Institute of Standards and Technology (NIST) Special Publication (SP) 800-63B, verifier impersonation resistance.

The prompt itself is in scope. The flaws listed under [Scope of a vulnerability report](#scope-of-a-vulnerability-report) are vulnerabilities. A same-user attacker's tampering with the guard is not a vulnerability.

The exception is a deterrent and a record. It is not a boundary against that attacker. A host that must resist one runs the command as another user, in a container or in a virtual machine.

- To keep the exception, the guard must run as the person who approves.
- Note that the guard itself must stay with the signed-in person. The password is that of the account the guard runs as.
- The guard can run as an account that the agent also runs as. The agent can also obtain the password of some accounts. A service account, or `runas` with a stored password, is an example. In both cases the exception gives no protection against that agent.
- The approval is of the text shown, not of the content of the program, which can change between the prompt and the start.
- A job with a shorter deadline can hold the run. The guard may not recognise that job as a guard. The run then ends with that deadline, whatever cap was approved.
- The prompt names a parent. The launcher chooses the parent and can make it name another process. A process of the same user can name a long-lived parent such as `explorer.exe` when it starts the guard. The list is therefore information, not proof of who started the run.

[↑ Back to Contents](#contents)

## Runs that are refused before any prompt

A refusal of a cap that was not approved is a line with `decision=exception-refused` and the exit code 125. It covers a run where the approval was refused, the prompt failed, or nobody could be asked (see "Nobody could be asked").

Every refusal counts an attempt except for the last four items of this list. Those four are refused before any attempt (`attempt=0`).

1. The approval was refused, or the person cancelled.
2. The prompt failed.
3. Nobody could be asked.
4. The guard cannot watch the process that started it. The reason is "the process that started the run cannot be watched".
5. Another guard started the run.
6. The guard does not run as the user signed in to the session.
7. The desktop is not the one that receives the input of the user.

### Nobody could be asked

- A desktop prompt shown by a process with no interactive window station is refused. A desktop prompt in session 0 is refused.
- A console prompt answered from a standard input that is not a console is refused. A pipe, a file and the null device are not consoles.
- The console prompt is accepted only when standard input is a console input buffer. `GetConsoleMode` and `GetNumberOfConsoleInputEvents` must both succeed on it. The second call rejects the screen buffer of a console, which also answers `GetConsoleMode`. The prompt reads the console itself, and a pipe is controlled by whoever starts the guard.
- A run inside an extendable run is refused as nested, before anyone is asked.

### Runs that another guard started

A guard that another guard started is not asked. The reason of the refusal is "an exception above the cap is not asked for by a run that another guard started", with `attempt=0`. The refusal comes before any prompt, lock or logon.

- The contain role never asks, and automatic mode never asks. Automatic mode refuses a leading `--authenticate` with the other extension options ("automatic mode is never extendable").
- The hook program does not ask. It denies a line that carries the options, or wraps it whole as the command text of the automatic wrapper.
- Note that the guard that the wrapper then runs was started by a guard and is refused before anything is shown.
- Note that the envelope check does not accept a line that carries them as an envelope.
- An agent can start a guard as a command, under automatic mode or under a guard that is not extendable. That guard was started by a guard and is refused before any prompt, lock or logon.
- Take a host whose shell commands are all wrapped. An agent there that runs a guard with a cap over the default as a command does not start a prompt. It also does not use the console method to guess the password. This depends on the commands of the agent being started by a guard and being seen to be, by the two tests.
- The reason of the refusal names the cause. The cause is either the file name of the program found above the guard, or the job that kills its processes when it closes. A refusal can therefore be traced to the test that made it.

The refusal is made by two tests.

**The first test is by file name.** The guard looks at the live processes above it that its search reaches, nearest first.

- It looks for a program of the guard.
- It looks for any file name ending in `-auto`, which selects automatic mode.
- The search follows the parent chain while each parent is alive and started before its child.
- The search stops at one of six programs.
- They are `explorer.exe`, `services.exe`, `wininit.exe`, `winlogon.exe`, `svchost.exe` and `smss.exe`, each at its system path (`explorer.exe` in the Windows folder, the other five in `System32`).
- A program with one of those names in any other folder is a copy that a process of the user may be able to make. A copy under the Windows folder is included. The search walks past such a copy like any other process.
- The search goes for at most 32 levels, and a parent that has already exited ends it.
- A command started through a launcher that exits before the guard runs is therefore not seen to be under a guard by this test. A launcher can name a parent of its choice.
- A copy of the guard under a file name that does not end in `-auto` is not recognised by this test. Only a process of the same user can make such a copy. This page does not defend against that process.

**The second test is by job.** Every job a guard makes kills its processes when it closes.

- A process whose innermost job does so is refused, however its chain of parents looks.
- The exception is a process that has put itself in a job of its own. Any process of the user can do this with three calls. Nested jobs are allowed, and the test programs of the repository do it.
- The test refuses commands that were not written to avoid it.
- The test also refuses any guard started from inside a host that puts its terminal in a job of that kind. Continuous integration runners and some editor terminals do so. Such a guard cannot use an exception. It must start from an ordinary terminal.

An agent that runs as the same user can still summon a prompt; the approval is still required. This holds in these cases.

- The agent runs outside a guard job.
- The agent puts its own process in a job of its own, and starts the guard from a process whose parent has exited. A nested job replaces the innermost job that the job test reads.
- The agent can set its own parent.
- The agent can open a terminal of its own that is not under a guard job.
- The agent leaves an intermediate process to exit, and runs outside a guard job.

Each agent in this list is a process of the same user. This page does not defend against such a process. The weaknesses at stake are the Common Weakness Enumeration (CWE) entries CWE-799 (improper control of interaction frequency) and CWE-307 (improper restriction of excessive authentication attempts).

### The process that started the guard

The guard opens the process that started it before the first prompt. The process is watched while any wait goes on. The waits are the prompt and the check by the system. If the process exits, the run is refused. A prompt is therefore not answered for a run that nobody started.

- A process is taken as the starter only if it started before the guard did, as a parent must have.
- A process that took the identifier of a starter that had gone is not taken for it when the guard opens it.
- The handle that was watched during the prompt is the one the run is watched against afterwards. The identifier is not looked up again.
- A starter that cannot be opened, or that started after the guard, refuses the run. The reason is "the process that started the run cannot be watched", with `attempt=0`.
- A prompt left open, or answered for, after the starter has exited is a flaw.

### Other refusals

- The guard refuses to open a prompt while another prompt of its own is open in the same session. [Attempts, waits and the retry budget](#attempts-waits-and-the-retry-budget) states the lock.
- A guard that does not run as the user signed in to the session is refused before any request. The reason names both accounts. [Windows Hello](#whose-windows-hello) states the comparison.
- The desktop is looked at before any request. A guard on another desktop, a locked screen and a running screen saver are refused. [Windows Hello](#where-the-request-is-read) states why.

[↑ Back to Contents](#contents)

## Windows Hello

Windows Hello is the default method (`--authenticate desktop`, where Windows Hello is available).

### What it verifies

- Windows Hello verifies that the user who is signed in to the session is present. The user presents a PIN, a fingerprint or a face.
- It does not verify the program that asked or the content of the command. The approval is of the text the guard shows.
- A face can be matched as soon as the prompt appears, with no deliberate act by the user. On some devices a fingerprint can be matched in the same way.
- A result of `Verified` therefore shows that the signed-in user was present. It does not show that the user read the message. The guard cannot tell the two apart. Compare authentication intent in NIST SP 800-63B-4.
- The message begins with how to refuse. The words are the first thing the user sees.
- Where the machine has a Trusted Platform Module (TPM), the TPM limits the guessing of a PIN. No program of the user can reset that limit.
- Windows Hello keeps its own count of tries and its own lockout. It uses the retry limit of the operating system.
- That the system asks again for every request, and does not reuse a verification that a recent request gave, is not established. Step 12 of the manual check records it.
- The guard makes one request for a run. It accepts only a result of `Verified`.
- A cancel, `RetriesExhausted` and every other result refuse the run, and no password is asked for instead. `Canceled`, `DeviceBusy`, `DeviceNotPresent`, `NotConfiguredForUser` and `DisabledByPolicy` are among them. An error of the system and no answer refuse the run too. Each exits with 125.
- A consent that was asked for and not given is never answered by the password dialog or the console prompt.
- A second request of Windows Hello in one run is a flaw.
- The log line of a run that Windows Hello decided has `method="hello"`.

### Whose Windows Hello

- Windows Hello verifies the user who is signed in to the session. That user is not necessarily the account the guard runs as.
- The guard approves only when its own account is that user. It compares the domain and the user name of the session (`WTSQuerySessionInformationW`) with the name of the account the guard runs as. It compares the security identifiers when the names are not written alike.
- A guard started as another account (`runas`, a service account) cannot borrow the Windows Hello of the user at the screen. It is refused before any request, with a reason that names both accounts.
- Where the system says that Windows Hello is not available to that account, the credential dialog asks for the password of that account instead. It does so for any account.
- A program that runs as the same user is the same user for this check, as for everything in this page.

### Where the request is read

A face can be matched with no act by the user. A request that is placed where the user cannot read it would therefore be answered by presence alone. The weakness is Common Weakness Enumeration, CWE-451, user interface misrepresentation of critical information.

- The guard asks only when the desktop it runs on is the desktop that receives the input of the user (`OpenInputDesktop`).
- The guard refuses before any request a guard that a program of the user started on another desktop of the window station.
- The guard refuses before any request a run while the screen is locked or the screen saver runs.
- This does not make the prompt unspoofable. The system chooses the placement of the prompt on that desktop. A program of the same user can still cover it.
- The guard looks at the desktop once, before the request. It does not look again while the request is open. Where the prompt of Windows Hello is shown is not established (step 12 of the manual check).
- A screen that is locked and unlocked during the 300 seconds is therefore not noticed. A face that is matched at the unlock can answer a request that is still open.

### What stays out of scope

A program of the same user that can tamper with the guard is out of scope here, as for the password. It can patch the check or the call. It can start its own copy of the guard without it.

- The prompt of Windows Hello is not known to be on the secure desktop. A program of the same user may be able to see or cover it.
- Step 12 of the manual check records where the prompt appears. It also records whether the prompt comes in front of the windows of the user.
- A window of the guard that is never shown owns the request. The system chooses the placement of the prompt.
- A program of the same user can post messages to that window. The guard drops the timer messages posted to the window or to its thread. `DispatchMessageW` is documented to call the function that such a message names. The weakness is CWE-422, unprotected Windows messaging channel.
- The unit test that makes the owner window records whether the system itself calls that function for a timer that the thread did not set. It did not on Windows 11, build 10.0.26200. The drop is therefore defence in depth for systems that might.
- The guard serves at most 256 posted messages between two looks at the request. A flood of posted messages cannot then keep the guard from cancelling the request at its limit (CWE-834).
- A message that another process sends to the window is handled by the system when the guard reads its queue. The guard does not count it.
- A flood of sent messages can delay the look at the request. The guard then gives up on the cancel after 3 seconds and refuses the run all the same. That is a loss of availability and not an approval.
- The guard takes the result from the Windows Runtime and cannot check which component produced it. Whether a program of the same user can put another component in the place of one that Windows Hello uses has not been tried. The route would be the registry hive or the profile of the user.
- If a program can do this, that is tampering of the kind above. It needs a program that runs as the user.

### Cancel and time

The request waits up to 300 seconds with the starter watched. When the time is up, or the starter exits, the guard cancels the operation (`IAsyncInfo::Cancel`). It waits up to 3 seconds for the system to report the cancel. It then exits at once with 125.

What the system does with a prompt that is still open then is recorded by the manual check (steps 5 and 12). This page does not claim it.

### The message

The message is shorter than that of the credential dialog. It is kept to 512 16-bit units.

- It begins with how to refuse.
- Then come the command line (100 characters once written out), the program (40), the account (30) and the process that started the guard (40).
- Then come the cap and the deadline the run starts with. They are written out and framed as in the credential dialog.
- It ends with how to refuse again.
- A longer text is cut further. A text that would still not fit is refused.
- How the system clips it is not established; step 12 of the manual check records it. The limits are defaults that the manual check adjusts.

### The fallback

Windows Hello can be unavailable for these reasons.

- It is not set up.
- A policy disables it.
- There is no device, or the device is busy.
- The Windows Runtime is missing.
- The question is not answered within 5 seconds.

The credential dialog then asks for the password as before. The record says why in every line. The reason of each line ends with `(Windows Hello was not available: NAME)`.

The fallback holds the clear password in memory for a short time. The dialog can return a password in a protected form. The guard unprotects it with `CredUnprotectW` into a buffer that is wiped like the others. The exposure is that of the console prompt. [The password in memory](#the-password-in-memory) states it.

[↑ Back to Contents](#contents)

## The password check

The guard calls `LogonUserW` with the interactive logon type. That is the check Windows sign-in makes. The password is that of the account the guard runs as, which is the signed-in user in the usual case.

### Logon type and cost

- The logon works with cached domain credentials.
- The cost is a logon session (event 4624, logon type 2). The guard ends it at once by closing the token. The interactive logon type caches the logon information as a sign-in does.
- Each wrong password writes a failed-logon event (4625) on the machine, or on the domain controller for a domain account. It counts toward the lockout threshold, which writes a lockout event (4740). Monitoring will see them, at most three per run.
- Three attempts per run can equal the lockout threshold of a hardened machine.
- The setting of the Defense Information Systems Agency (DISA) Windows Security Technical Implementation Guide (STIG) is a threshold of 3 or fewer. One run in which three wrong passwords are typed then locks the account out of Windows. For a domain account, the failures also count toward the threshold of the domain.
- Set the threshold to at least 5 on the machines that use an exception, or enter the password with care.

### Name forms

- The look up of the name that comes before the logon is local when the name is the account name of the guard. The name must be as the system writes it, which the guard reads with `GetUserNameExW`.
- A name in another form may contact a domain controller. A user principal name of a domain account is such a name. Where none answers, the run is refused with the error of the system.
- The tests do not assert an approval with the domain controller out of reach. The manual check has a step for it.
- The tests do not assert the form of the user name that comes back for a Microsoft account. They do not assert it for an Azure Active Directory (Azure AD) account either. `AzureAD\Name` is split into the domain `AzureAD` and the user `Name`.
- The guard may refuse a right password if the system does not take that form. Each try counts toward lockout. The manual check records it.

### Names that are not the account of the guard

- The console prompt shows the account name of the guard and asks for the password alone, and the name cannot be changed there.
- A name that comes back from the desktop prompt is looked up before any logon is tried. So is a name typed at the console prompt when the guard cannot read its own account name.
- A name that is not that account is not tried. A guess therefore does not count toward the lockout of another account.
- The reason given is the same text for an unknown name, a wrong password and another account's. The log does not tell them apart.
- An empty password has a reason of its own. It is not a secret, and no logon is tried for it. The log does not record a rejection by the system of a credential that was never sent.

### Errors that give a guess away

An account that lacks the right to log on locally cannot approve. The check fails with 1385, or with 1380, which has the same text. The run is refused.

Windows returns some errors of the logon only for a correct password. These are 1327, 1328, 1329, 1330, 1331, 1380, 1385, 1793 and 1907.

- 1327 is an account restriction.
- 1328 is invalid logon hours.
- 1329 is an invalid workstation.
- 1330 is an expired password.
- 1331 is a disabled account.
- 1380 and 1385 are an account without the right to log on at this computer.
- 1793 is an expired account.
- 1907 is a password that must be changed.

A refusal that named them would tell a program that drives the console that its guess was right. The weakness is CWE-204, observable response discrepancy, and NIST SP 800-63B section 5.2.2.

- At the console prompt they are given the reason of a password that is not accepted. This holds in the error and in the log.
- Each uses an attempt.
- Only at the desktop prompt, which a program cannot answer, is the error shown.
- A locked out account (1909) is given whatever the password, and stays named.

### Answers that cannot approve at the credential dialog

The credential dialog is the fallback.

- A fingerprint, a face or a smart card is not expected to unpack to a password. The manual check records what each does.
- An account that signs in with a smart card alone, or with no password, is therefore expected not to be able to approve.
- Note that an empty password is never accepted.
- A PIN may be answered by the dialog with the password of the account in a protected form. The manual check records it. The guard unprotects that form as described below.
- With a retry slot available, a nonempty password under the account's own name is sent to `LogonUserW`. It counts toward the lockout of the account.
- An answer that cannot be read as a name and a password is an attempt used, with no logon tried.
- The system can hand back a password in a protected form (`CredIsProtectedW`). The guard unprotects it with `CredUnprotectW` and then checks it like a typed one.
- A password that cannot be unprotected is an attempt used with no logon tried. So is one whose clear text is longer than a password can be.
- The guard reads the answer of the dialog with a buffer of up to 4096 characters when the system asks for a larger one.
- The tests do not assert that the secure prompt returns clear text, or a protected form that unprotects, for each type of account. The manual check records it.

[↑ Back to Contents](#contents)

## The console prompt

The console prompt (`--authenticate console`) needs a real console. It is shown only to a program that has a console. Note that a pseudo console, which a process of the same user can create, also passes this test. A program of the same user that drives a console can start the guard in it and answer the prompt.

- The process in the pseudo console still has to type the password, which it does not have. If it has the password, the exception is no protection against it.
- The prompt is shown even when a generic credential is stored under the name of the product (`CREDUI_FLAGS_ALWAYS_SHOW_UI`). A stored credential does not stand in for the person. The manual check confirms it.
- A program that can start the guard in a console it drives can supply password guesses.
- The shared retry budget limits checks made through the guard, and relies on the integrity of the user profile. Windows account lockout applies to sign-in attempts from other programs as well. Run agents under a standard account.
- The console method types the password into whatever hosts the console. A terminal inside an agent application sees the keystrokes. So does a pseudo console that an agent drives. The console method should not be used there.
- The credential dialog of the desktop method is on the secure desktop. The prompt of Windows Hello is not known to be.

### Keys and refusal

The console prompt is not known to have a cancel key. What Esc, Ctrl+C and Ctrl+Z with Enter do has not been tried.

- Esc and Ctrl+Z with Enter are expected to leave it waiting or to give an empty answer, which uses an attempt.
- Ctrl+C may end the guard, which also refuses the run.
- Step 6 of the manual check records which.
- The message therefore tells the user to refuse by leaving the prompt unanswered for 300 seconds or by closing the console.
- Three empty answers refuse the run too.
- The tests do not assert what Esc, Ctrl+C and Ctrl+Z with Enter do at the console prompt (the manual check, step 6, records it).

### Echo, history and threads

- The prompt switches the console to no echo while it reads. The guard puts the mode back when the prompt returns or its wait gives up.
- While the prompt reads, the guard puts the mode back on a control event that ends the guard. Ctrl+C, Ctrl+Break and closing the console are such events.
- The guard cannot put the mode back when it is ended from outside, for example by Task Manager. A wait that gives up on a read that goes on cannot be known to leave the console as it was. The manual check looks at both.
- The line that is typed may reach the command history of the console. The console host keeps that history for the executable name. A process attached to the same console can read it. The weaknesses at stake are CWE-312 and CWE-316.
- After every console prompt, on every path, the guard clears the history kept for its own executable name. It ignores the result. Step 6 of the manual check looks at F7 to see that no password line is left.
- All the calls of the console prompt of a run are made on one thread. In the test with a pseudo console, a call made on a new thread was cancelled at once with nothing shown. The thread of the first call had ended.
- The desktop prompt is the same library. It makes all its calls on one thread too. The second and third attempt are then shown and are not cancelled at once. The guard would read such a cancel as the user refusing the run.
- No automated test can show the desktop prompt. Step 2 of the manual check is where it is seen.

[↑ Back to Contents](#contents)

## The text of the prompt

The text puts first what the person must check, in this order. The order is the command line, the program, the account whose password it asks for and the parent process as the system reports it. The parent is the nearest one.

After them, the text says what the cap means. The cap is the size of each request of the processes of the run, which may renew without a total limit. The text gives it in hours, rounded up to two decimals. It gives the seconds beside the figure when the figure is not exact. Then come the deadline the run starts with, and how to refuse.

A dialog that clips or scrolls long text loses its end first. The end is therefore the explanation and not a field that a launcher influences.

- Each field is framed in square brackets. No bracket can occur in a field.
- Each field is cut to a limit of its own once written out. The command line is cut to 140 characters, the program to 80, the account to 40 and the parent to 80.
- The command line keeps its start. The other fields keep their end, which holds the file name or the user.
- A count of what was cut stands in the text.
- The whole message stays under 1,024 characters, the limit of the dialog. A longer message would refuse the run rather than reach the dialog.
- Every character that is not printable basic Latin is written as `\u{..}`.
- This holds for the letters and digits of other scripts, which can look like Latin ones, such as a Cyrillic o for the Latin o.
- It holds for the blanks and spaces of other scripts, the marks that stack over the text, and the control and format characters.
- The message says so when a field has a character outside basic Latin.

[↑ Back to Contents](#contents)

## Attempts, waits and the retry budget

### Attempts and waits

A failed `LogonUserW` counts toward the lockout of the account. A run is therefore given at most 3 attempts. After a name or a password that was not accepted, the guard waits 2 seconds before it asks again. A loop of guards that guesses pays that wait for every try. The wait slows such a loop and does not stop it.

A run may wait up to 1095 seconds, a little over 18 minutes, before it starts. The run's own deadline starts after the approval. The 1095 seconds are the sum of these waits.

- 3 prompts of 300 seconds.
- 3 checks of at most 60 seconds.
- 2 waits of 2 seconds.
- 5 seconds for the name of the account.
- 5 seconds for the write of the message, with the console method.
- A wait of half a second for the record of the approval on standard error.

With the desktop method, the question whether Windows Hello is available adds up to 5 seconds before the credential dialog. A run that falls back may therefore wait up to 1100 seconds.

A run that Windows Hello decides waits under 319 seconds. The parts are these.

- 5 seconds for the question.
- 5 seconds for the user of the session.
- 5 seconds for the name of the account.
- 300 seconds for the request.
- 3 seconds for a cancel that is asked for.
- Half a second for the record.

### The retry budget across runs

Console and desktop password checks share three slots per Windows account on this machine. This is the shared retry budget.

- A check reserves its slot in the user registry for 15 minutes before the guard calls `LogonUserW`.
- Only a successful check whose token identifies the same account returns that slot.
- An unsuccessful check keeps its slot. A check interrupted before verification keeps its slot too. A failed or unfinished check keeps it for 15 minutes from reservation, across runs.
- A native password check also needs a slot. The guard refuses the check while three failed or unfinished reservations occupy the budget of the account.
- The times of the attempts stand in the registry value `Attempts` under `HKEY_CURRENT_USER\Software\ProcessTreeGuard\PasswordBudget`. The value holds no password and no account name.
- The guard stores timestamps in the loaded registry hive of the verified security identifier.
- The guard refuses the password check if that hive or the retry lock is unavailable. It refuses the check if it cannot read or write the budget. It refuses the check if the clock is behind a stored timestamp.
- Windows enforces its own account lockout policy. The budget relies on the integrity of the user profile.
- Windows Hello uses the retry limit of the operating system, and not this budget.

### Prompts that stack and a loop of runs

A loop of runs can still request prompts. Each prompt waits up to 300 seconds. An agent that starts runs over the cap again and again can lock the account out. It can also fill the screen of the user with prompts. The shared budget limits the password checks that go to Windows. The limit of 3 attempts is per run, not per day.

The guard refuses to open a prompt in two cases.

- Another prompt of its own is open in the same session.
- A refusal that followed a prompt happened less than 10 seconds before.

The guard keeps the right to a prompt for those 10 seconds before it returns. A starter that has exited cuts the wait short. A prompt that was left open for 300 seconds is refused, and the guard exits at once with no such wait. The dialog or the console read is then left to end with the process. Nothing typed into it is lost to a run that is already refused.

These rules keep prompts from stacking and slow runs that follow one another. They do not stop a loop of runs from opening a prompt every 10 seconds or so.

The lock that keeps two prompts apart is a named object of the session (`Local\ProcessTreeGuardPrompt`). A process of the same user that holds that name keeps every run over the cap in that session from asking. Those runs are refused with the reason "another sign-in prompt of the guard is open or was refused less than 10 seconds ago, or another program holds its lock name". That denies the exception and approves nothing.

[↑ Back to Contents](#contents)

## The record

Every attempt and the outcome is a line. The line names these items.

- The account the guard runs as (`account=`, as the system writes it).
- The command line that was shown (`command=`).
- How the user was asked (`method=`). The value `hello` means that Windows Hello decided. The value `desktop` stands for the credential dialog and for the refusals that come before the choice. The value `console` stands for the console prompt.
- The deadline the run starts with (`timeout=`).
- The nearest process that started the guard, as the prompt shows it (`started_by=`).
- The hours of the cap (`hours=`) in the line of an approval, rounded up to two decimals.

An approval can therefore be read afterwards for what it was, for whom and by what. The image of the line is always the guard's own file name. It says nothing of who asked. Neither the password nor anything that was typed is in a line.

The command line is in the line. It is cut to the first 140 characters once written out, as the prompt shows them. A secret passed as an argument is therefore written to the audit file and to standard error. An agent host may feed standard error back to the agent. To avoid this, pass secrets by environment variable or file, not by argument (CWE-532, insertion of sensitive information into a log file).

For a run that Windows Hello decided, the line cuts the command line and the starter as the message of Windows Hello cuts them. These are 100 and 40 characters once written out. They are fewer where that message had to be cut further. A line never shows more than the user was shown.

An approval stands only if its line is recorded.

- With an audit file, the guard waits for the file to write the line. A file that cannot take the line refuses the run.
- Without an audit file, the guard waits for standard error.
- A refusal line is queued and the guard gives the file 500 milliseconds to take it before it returns. A file that hangs can lose a refusal line while the run is refused.
- Note that the refusal itself is also the error on standard error and the exit code 125.
- An approved run can fail to start. The job cannot be made, or the command cannot be started. The guard then writes a notice line, `the approved run did not start: ` with the reason. The record then does not show a cap approved for a command that never ran.

[↑ Back to Contents](#contents)

## The password in memory

The password lives only in buffers that are zeroed with volatile writes when they are dropped.

- The release profile aborts on a panic without running destructors. A panic hook therefore zeroes every buffer that holds the password before the abort. The authentication buffer of the prompt, the protected form of a password and the larger buffer that its unpacking may need are among those buffers.
- Windows Hello hands the guard no password, only a result.
- The password can still reach a crash dump of the guard taken at another moment. Windows Error Reporting local dumps are such dumps. It can reach the page file or the hibernation file, because the buffers are not locked in memory. The weaknesses at stake are CWE-316, CWE-528 and CWE-591.
- The system keeps its own copies of the credentials outside the guard. The guard zeroes the authentication buffer over its whole size and frees it. What Windows keeps inside is not the guard's to wipe.

[↑ Back to Contents](#contents)

## Scope of a vulnerability report

A report on the exception above the cap is in scope when it shows one of these flaws. [Security Model](Security-Model.md) states the rest of the scope.

### Approval without the check

- A run with a cap over the default starts its command, where the approval is a password's. The password was not checked as the signed-in user's.
- The check is that `LogonUserW` accepts the password. The security identifier of the logon token must also equal that of the token of the guard.
- A run with a cap over the default starts its command, whichever the approval, without an `exception-approved` line in the log. A run whose approval could not be recorded does not start. A refusal is an `exception-refused` line.
- A run starts its command on an answer of Windows Hello other than `Verified`.
- A run starts its command on an answer that came after the 300 seconds, or after the starter had exited.
- A run starts its command for a guard that does not run as the user signed in to its session. The same holds for a guard that does not run on the desktop that receives the input of that user.
- A second request of Windows Hello in one run.
- A consent that was asked for and not given is answered by the credential dialog or the console prompt instead.

### A prompt that should not be shown

- A prompt shown, or a password asked for, by the contain role.
- A prompt shown, or a password asked for, by automatic mode, which refuses the options.
- A prompt shown, or a password asked for, by the hook program.
- A prompt in a run inside an extendable run, which is refused as nested before anyone is asked.
- A prompt in a run that another guard started, which is refused before anything is shown.
- A desktop prompt shown by a process with no interactive window station, or in session 0.
- A console prompt answered from a standard input that is not a console.
- More than 3 attempts in one run.
- A native password check while three failed or unfinished reservations occupy the shared account budget.
- A prompt opened beside another prompt of the guard in the same session.
- A prompt left open, or answered for, after the process that started the guard has exited.
- A stub, or a way to skip or answer the prompt, in a program that is released. An argument, an environment variable and a file are such ways.

### Password and prompt text

- A password that is logged, echoed or put in a string on a path the guard controls. The weaknesses are CWE-316, cleartext storage of sensitive information in memory, and CWE-532.
- A buffer that holds the password and is left unzeroed on a path the guard controls.
- A command line in the prompt that can forge or reorder the text around it (CWE-451 and CWE-117), or that is not bounded.
- A wait of the prompt, or of the check of the credentials, that has no end.
- An empty password that approves.
- A logon tried for a name that is not the account the guard runs as.

[↑ Back to Contents](#contents)
