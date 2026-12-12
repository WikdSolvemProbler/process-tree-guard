// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

use crate::{base64::decode_command, deadline::invalid_seconds, GuardError};
use std::borrow::Cow;
use std::ffi::OsString;

#[derive(Debug)]
pub(super) struct Request<'a> {
    pub(super) automatic: bool,
    pub(super) seconds: f64,
    // Direct commands share the original argv until the synchronous launch returns.
    pub(super) argv: Cow<'a, [OsString]>,
}

fn duration(value: &std::ffi::OsStr) -> Result<f64, GuardError> {
    value
        .to_str()
        .and_then(|s| s.parse::<f64>().ok())
        .filter(|&n| !invalid_seconds(n))
        .ok_or_else(|| GuardError("expected a finite timeout in (0, 86400] seconds".into()))
}

fn auto_seconds(mut lookup: impl FnMut(&str) -> Option<OsString>) -> Result<f64, GuardError> {
    for key in [
        "PROCESS_TREE_GUARD_AUTO_TIMEOUT",
        "PROCESS_GUARD_AUTO_TIMEOUT",
        "HARNESS_AUTO_TIMEOUT",
    ] {
        if let Some(value) = lookup(key) {
            return duration(&value);
        }
    }
    Ok(7200.0)
}

// Match the automatic entry's help before any PATH lookup, also when
// selected by argv[0]. An explicit -- stops option processing.
pub(super) fn wants_help(args: &[OsString], leased: bool, auto_name: bool) -> bool {
    let args = match args {
        [ack, rest @ ..] if leased && ack == "--leased-uid" => rest,
        _ => args,
    };
    let (automatic, tail) = match args {
        [mode, rest @ ..] if mode == "auto" => (true, rest),
        _ => (auto_name, args),
    };
    (automatic || tail.len() == 1)
        && tail
            .first()
            .is_some_and(|opt| opt == "--help" || opt == "-h")
}

pub(super) fn parse<'a>(
    args: &'a [OsString],
    leased: bool,
    auto_name: bool,
    lookup: impl FnMut(&str) -> Option<OsString>,
) -> Result<Request<'a>, GuardError> {
    let args = if leased {
        match args {
            [ack, rest @ ..] if ack == "--leased-uid" => rest,
            _ => {
                return Err(GuardError(
                    "macOS requires --leased-uid and an exclusive enrollment".into(),
                ))
            }
        }
    } else {
        args
    };
    // An explicit auto subcommand takes precedence over the executable name.
    // After --, every byte belongs to the payload, even a known option.
    let (automatic, args) = match args {
        [mode, rest @ ..] if mode == "auto" => (true, rest),
        [mode, ..] if auto_name && (mode == "extend" || mode == "hook") => {
            return Err(GuardError("unsupported Unix subcommand".into()))
        }
        _ => (auto_name, args),
    };
    let (seconds, tail) = match args {
        [option, seconds, rest @ ..] if option == "--timeout" => (duration(seconds)?, rest),
        [option, rest @ ..]
            if automatic && option.as_encoded_bytes().starts_with(b"--timeout=") =>
        {
            let seconds = option
                .to_str()
                .and_then(|s| s.strip_prefix("--timeout="))
                .ok_or_else(|| GuardError("expected a numeric timeout".into()))?;
            (duration(seconds.as_ref())?, rest)
        }
        [option] if option == "--timeout" => {
            return Err(GuardError("missing timeout value".into()))
        }
        _ if automatic => (auto_seconds(lookup)?, args),
        _ => return Err(GuardError("expected --timeout SECONDS or auto".into())),
    };
    let argv: Cow<'_, [OsString]> = match tail {
        [shell, name, encoded, value] if shell == "--shell" && encoded == "--command-b64" => {
            let path = match name.to_str() {
                Some("sh") => "/bin/sh",
                Some("bash") => "/bin/bash",
                _ => return Err(GuardError("expected sh or bash".into())),
            };
            let text = value
                .to_str()
                .ok_or_else(|| GuardError("expected Base64 text".into()))?;
            Cow::Owned(vec![
                path.into(),
                "-c".into(),
                "--".into(),
                decode_command(text)?.into(),
            ])
        }
        [separator, rest @ ..] if separator == "--" => Cow::Borrowed(rest),
        [first, ..]
            if automatic && (first == "-h" || first.as_encoded_bytes().starts_with(b"--")) =>
        {
            return Err(GuardError("unsupported or duplicate auto option".into()))
        }
        _ if automatic => Cow::Borrowed(tail),
        _ => return Err(GuardError("expected -- before the command".into())),
    };
    if argv.first().is_none_or(|arg| arg.is_empty()) {
        return Err(GuardError("a nonempty program is required".into()));
    }
    Ok(Request {
        automatic,
        seconds,
        argv,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(words: &[&str]) -> Vec<OsString> {
        words.iter().map(OsString::from).collect()
    }

    #[test]
    fn invalid_requests_never_reach_a_backend() {
        for value in ["", "0", "-1", "NaN", "inf", "86401"] {
            assert!(parse(
                &args(&["--timeout", value, "--", "/bin/true"]),
                false,
                false,
                |_| None
            )
            .is_err());
        }
        for words in [
            &["--", "/bin/true"][..],
            &["--timeout", "1", "/bin/true"],
            &["--timeout", "1", "--", ""],
            &["--timeout", "1", "--shell", "sh", "--command-b64", "AA=="],
            &["--timeout", "1", "--shell", "sh", "--command-b64", "!!!!"],
            &[
                "--timeout",
                "1",
                "--shell",
                "sh",
                "--command-b64",
                "YQ==",
                "extra",
            ],
            &["auto", "--"],
        ] {
            assert!(parse(&args(words), false, false, |_| None).is_err());
        }
    }

    #[test]
    fn leased_account_requires_explicit_acknowledgment() {
        let request = args(&["--timeout", ".3", "--", "/bin/echo", "", "--", "a b"]);
        assert!(parse(&request, true, false, |_| None).is_err());
        let mut acknowledged = args(&["--leased-uid"]);
        acknowledged.extend_from_slice(&request);
        let parsed = parse(&acknowledged, true, false, |_| None).unwrap();
        assert_eq!(parsed.argv.as_ref(), &request[3..]);
        assert_eq!(parsed.seconds, 0.3);
        assert!(!parsed.automatic);
    }

    #[test]
    fn inherited_timeout_precedence_and_invalid_override() {
        let request = args(&["auto", "--", "/bin/true"]);
        let parsed = parse(&request, false, false, |_| None).unwrap();
        assert_eq!(parsed.seconds, 7200.0);
        assert!(parsed.automatic);
        assert!(parse(&request, false, false, |key| {
            Some(
                if key == "PROCESS_TREE_GUARD_AUTO_TIMEOUT" {
                    "0"
                } else {
                    "30"
                }
                .into(),
            )
        })
        .is_err());
        let alias = parse(&request[2..], false, true, |key| {
            (key == "HARNESS_AUTO_TIMEOUT").then(|| "15".into())
        })
        .unwrap();
        assert_eq!(alias.seconds, 15.0);
        assert_eq!(alias.argv.as_ref(), &request[2..]);
    }

    #[test]
    fn auto_timeout_never_becomes_a_program_or_overrides_payload_arguments() {
        for alias in [false, true] {
            for mut words in [
                args(&["auto", "--timeout", "3"]),
                args(&["auto", "--timeout=3"]),
            ] {
                words.extend(args(&["--", "/bin/echo", "--timeout", "17"]));
                let parsed =
                    parse(&words, false, alias, |_| panic!("explicit timeout wins")).unwrap();
                assert!(parsed.automatic);
                assert_eq!(parsed.seconds, 3.0);
                assert_eq!(
                    parsed.argv.as_ref(),
                    args(&["/bin/echo", "--timeout", "17"])
                );
            }
        }
        let leased = args(&["--leased-uid", "--timeout", "2", "--", "/bin/true"]);
        let parsed = parse(&leased, true, true, |_| None).unwrap();
        assert!(parsed.automatic);
        assert_eq!(parsed.seconds, 2.0);
        let literal = args(&["auto", "--", "--timeout", "0"]);
        assert_eq!(
            parse(&literal, false, false, |_| None)
                .unwrap()
                .argv
                .as_ref(),
            &literal[2..]
        );
        for words in [
            &["auto", "--timeout"][..],
            &["auto", "--timeout="],
            &["auto", "--timeout", "0", "/bin/true"],
            &["auto", "--timeout=1", "--timeout", "9", "/bin/true"],
            &["auto", "--extendable", "/bin/true"],
            &["auto", "--shell", "sh"],
            &["auto", "--command-b64=x"],
        ] {
            assert!(parse(&args(words), false, false, |_| None).is_err());
        }
        for name in ["extend", "hook"] {
            assert!(parse(&args(&[name]), false, true, |_| None).is_err());
        }
    }

    #[test]
    fn automatic_help_never_resolves_a_program() {
        for opt in ["-h", "--help"] {
            for alias in [false, true] {
                assert!(wants_help(&args(&["auto", opt, "unused"]), false, alias));
                assert!(wants_help(
                    &args(&["--leased-uid", "auto", opt]),
                    true,
                    alias
                ));
                assert!(wants_help(&args(&[opt]), true, alias));
                let literal = args(&["auto", "--", opt]);
                assert!(!wants_help(&literal, false, alias));
                let parsed = parse(&literal, false, alias, |_| None).unwrap();
                assert_eq!(parsed.argv.as_ref(), &literal[2..]);
                assert!(parse(
                    &args(&["auto", "--timeout", "1", opt]),
                    false,
                    alias,
                    |_| None
                )
                .is_err());
            }
            assert!(wants_help(&args(&[opt, "unused"]), false, true));
        }
    }

    #[test]
    fn automatic_encoded_commands_require_an_explicit_shell() {
        let text = "printf '%s' 'a leading space and 雪'";
        let encoded = crate::base64::base64_encode(text.as_bytes());
        for alias in [false, true] {
            let words = args(&[
                "auto",
                "--timeout",
                "9",
                "--shell",
                "sh",
                "--command-b64",
                &encoded,
            ]);
            let request = if alias { &words[1..] } else { &words[..] };
            let parsed = parse(request, false, alias, |_| None).unwrap();
            assert!(parsed.automatic);
            assert_eq!(parsed.seconds, 9.0);
            assert!(matches!(&parsed.argv, Cow::Owned(_)));
            assert_eq!(parsed.argv.as_ref(), args(&["/bin/sh", "-c", "--", text]));
            let incomplete = args(&["auto", "--command-b64", &encoded]);
            assert!(parse(&incomplete[usize::from(alias)..], false, alias, |_| None).is_err());
        }
    }

    #[test]
    fn shell_text_is_a_single_argument() {
        let encoded = crate::base64::base64_encode("printf '%s' '雪'".as_bytes());
        let request = args(&[
            "--timeout",
            "86400",
            "--shell",
            "sh",
            "--command-b64",
            &encoded,
        ]);
        let parsed = parse(&request, false, false, |_| None).unwrap();
        assert_eq!(
            parsed.argv.as_ref(),
            args(&["/bin/sh", "-c", "--", "printf '%s' '雪'"])
        );
    }

    #[test]
    fn shell_options_end_before_command_text() {
        for shell in ["sh", "bash"] {
            for text in ["-x", "+e", "--help"] {
                let encoded = crate::base64::base64_encode(text.as_bytes());
                let request = args(&[
                    "--timeout",
                    "1",
                    "--shell",
                    shell,
                    "--command-b64",
                    &encoded,
                ]);
                let parsed = parse(&request, false, false, |_| None).unwrap();
                assert_eq!(&parsed.argv[1..], args(&["-c", "--", text]));
            }
        }
    }

    #[cfg(unix)]
    #[test]
    fn direct_arguments_borrow_the_original_slice_including_non_utf8() {
        use std::os::unix::ffi::OsStringExt;
        for (mut request, leased, alias) in [
            (args(&["--timeout", "5", "--"]), false, false),
            (args(&["--leased-uid", "auto", "--"]), true, false),
            (args(&["auto"]), false, false),
            (Vec::new(), false, true),
        ] {
            let first = request.len();
            request.extend(args(&["/bin/echo", "", "--timeout"]));
            request.push(OsString::from_vec(vec![255]));
            let parsed = parse(&request, leased, alias, |_| None).unwrap();
            assert!(matches!(&parsed.argv, Cow::Borrowed(_)));
            assert!(std::ptr::eq(parsed.argv.as_ref(), &request[first..]));
            assert_eq!(parsed.argv[3].as_encoded_bytes(), &[255]);
        }
    }
}
