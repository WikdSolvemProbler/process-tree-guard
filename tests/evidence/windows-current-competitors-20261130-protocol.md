# Windows direct comparison preregistration

This is one prospective, exploratory execution of the existing full direct Windows campaign under the [benchmark specification](../../SPEC_Benchmark.md). It does not certify parity, comprehensive product readiness, or consistent superiority. The prior [q307 result](./windows-current-competitors-q307-20261129-summary.json), including all 52 standing findings and the original floor disagreement, remains unchanged.

## Fixed inputs and schedule

Use the feature-free Windows x64 MSVC release guard built from commit `8a3a1a88bce64f0f0a312fa47f86cc84d08ceaf0`. Its exact image has 849,408 bytes and SHA-256 `f9b6bb628c1164ac7c371f5c57a1b4288d689e1909250d26ef4ffdcf9853c94f`. Its separate G60 run checked that exact guard image using the retained older observer and its matching TestKit. The q307 configuration changes only the guard executable binding. The rendered configuration SHA-256 is `acfe4d8636e9beb9f9332ecb26b6f8afede7f46c99b98b98b315961f934e6f95`.

| Retained input | Bytes | SHA-256 |
| --- | ---: | --- |
| ProcessKit 0.3.4 | 3,508,736 | `a79542cfe449f6916921845c2d7e02ea425c496c1a12d6359f7ca6b5f75141bb` |
| nuewframe/timeout 1.0.0 | 1,276,928 | `765a364afd529c10b58b7cfa1cd9f13cf955e7a053f1e4a2d467038f064d16e9` |
| SysPrims 0.5.1 | 7,119,925 | `1663257bbfae52b9207e1f4a05a2a978d4e083b5183a0e11784d4e135008797b` |
| TestKit workload fixture | 630,272 | `346ca22737701fb5e2a7188d0ad9aadca07a496984ca83c7e34747997324f8a3` |
| Survivor probe | 2,570 | `5858ad7e97c93e95941965c4c15ae295f147f091c3cedb482d68257a16733433` |

These peer versions are frozen inputs for this run.

Use seed 20261029 and the existing full direct plan. Execute 36 controls, 224 warmups, and 1,680 measured slots, for 1,940 campaign slots, plus 54 separately identified pricing rows. Retain both NO_WINDOW and DETACHED row contexts, the existing relay streams and exit oracles, four scale shapes and six malformed inputs. All kill and scale rows retain the two-second subject deadline. The five-second fixture pilot remains separate. Each deep-40 row must report actual distinct fixture presentations and survivor observations separately. A partial presentation does not establish a complete 40-descendant oracle, even when no survivor was reported among observed identities.

## Execution and accounting

Run the existing direct campaign driver, runner and reporter from the pinned source commit `8a3a1a88bce64f0f0a312fa47f86cc84d08ceaf0`. The configuration and schedule follow q307, with the current harness, SlotJob and per-pricing Job implementation. Keep the existing elapsed endpoints and verdict rules. Elapsed time includes the existing in-path survivor probes where applicable and excludes the later outer SlotJob drain. Preserve each original terminal, stream and accounting observation where obtained. Forced drain is harness cleanup and receives no natural cleanup credit or descendant-generation claim.

All pricing shapes use the new full guard image and the retained workload fixture. Preserve the existing console, owner and resolver shapes. The loaded owner shape uses its existing Python recording launcher, which adds one level. The retained cmd /c field adds no level. The current controller writes pricing receipts after the batch returns.

Run on the as-used PC in a verified nonvisible private station, with the existing affinity mask 0xf000. There is no CPU, RAM or AC admission criterion, OS resource change or desktop-wide visibility claim. The inner driver Job has a 6,920-second cap, the private carrier waits up to 7,000 seconds plus its five-second stop/join allowance, host observation and stream completion share a 7,030-second cap, and the enclosing process tree has a 7,100-second cap. No detached handoff is part of the launch.

Retain all attempts, failures, missing receipts and original prefixes. No adaptive rescheduling, retry or favorable selection. A complete capture and a complete formal verdict are distinct. Existing floor, correctness, resource and profile gates remain in force. Interactive evidence and prior unresolved scope remain separate. Since both the controller revision and private-station context differ from q307, comparing those captures cannot attribute a speed effect to the guard image alone.

## Sealed dispatch

- Execution plan SHA-256 `ea038c3ea141c5e48c3024d249b3959ed9e900339424b362b2b5f075c3cc8b5a`
- Exact launch SHA-256 `0ac2929bbc35364c2ab7027a636f9b6c5d440b4a270188557af6d2afb4243210`
- Retained separate q413 G60 qualification summary SHA-256 `70648cd6e08e9c5ab7be4f82355e5e39948cfe92f790f4fe49db6680d2b78273`
