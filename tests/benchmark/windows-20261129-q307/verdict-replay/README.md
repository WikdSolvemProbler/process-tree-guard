# Replay the Windows campaign verdict

The frozen report rendered the sanitized q307 input and reproduced the incomplete verdict with 52 findings, zero freeze failures and one unevaluated freeze gate. The replay retained all 1,940 ordered slots and 54 pricing observations, including the recorded failures and forced outer drains. It did not launch the benchmark.

[replay-data.tar.gz](replay-data.tar.gz) contains six JSON and JSONL inputs. [expected-report.txt](expected-report.txt) is the exact offline renderer output. [summary.json](summary.json) records file hashes and the replay comparison. The report matches the original except for five lines containing synthetic executable paths and one terminal line break added by printing. All findings, scope decisions, pricing rows and report tables are preserved by the replay.

## Run the existing report

On Windows, unpack the archive in a fresh directory. From that directory, use the supplied controller.exe as the 60-second whole-tree launcher and use the frozen controller source from the parent campaign packet. Substitute absolute paths for the supplied controller, Python, the fresh Python cache and the frozen controller source.

    & "<absolute-controller.exe>" --timeout 60 -- "<absolute-python.exe>" -I -S -B -X utf8 -X "pycache_prefix=<fresh-cache-path>" "<frozen-controller-source>/tests/campaign/harness.py" report --out .

The renderer's zero exit means it finished. Read the formal verdict in the report. The synthetic paths and process IDs are report inputs. The historical execution claims and independent access to the original capture remain governed by the original private receipts.

The report and archive are exact byte artifacts. A text checkout must preserve the report's original CRLF line endings.
