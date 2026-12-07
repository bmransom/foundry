# Changelog

## [0.2.10](https://github.com/bmransom/foundry/compare/v0.2.9...v0.2.10) (2026-12-07)


### Features

* **spec:** design structs before interfaces, persisted in the diagrams ([#98](https://github.com/bmransom/foundry/issues/98)) ([a11f3d6](https://github.com/bmransom/foundry/commit/a11f3d6071e6776bf858438fec32ee5b812395b9))
* **spec:** keep the contract gate, make design questions advisory (seed v6) ([#100](https://github.com/bmransom/foundry/issues/100)) ([dce40ba](https://github.com/bmransom/foundry/commit/dce40ba0d5e6d10028db0e863e0a9064a389ba84))
* **studio:** spec-studio — a design-review IDE over a feature's design model ([#102](https://github.com/bmransom/foundry/issues/102)) ([a251226](https://github.com/bmransom/foundry/commit/a2512262f7e0bd92ad5b90fa1509ea2f8a861830))


### Bug Fixes

* **bootstrap:** pin the release tag, not the bare version ([#101](https://github.com/bmransom/foundry/issues/101)) ([f11877d](https://github.com/bmransom/foundry/commit/f11877d2597b9b500d4bbc6e897150c713c8b99f))

## [0.2.9](https://github.com/bmransom/foundry/compare/v0.2.8...v0.2.9) (2026-07-04)


### Features

* **knowledge:** bounded contexts + alphabetical glossary conventions ([#96](https://github.com/bmransom/foundry/issues/96)) ([3c194a6](https://github.com/bmransom/foundry/commit/3c194a694dbdda4d061a8f7ff68aa0a68c94337f))


### Bug Fixes

* **bootstrap:** stamp the registry head, not a stale convention ([#94](https://github.com/bmransom/foundry/issues/94)) ([5a93afe](https://github.com/bmransom/foundry/commit/5a93afec71e1369810ce1e928968a42e293c4434))

## [0.2.8](https://github.com/bmransom/foundry/compare/v0.2.7...v0.2.8) (2026-07-04)


### Bug Fixes

* **skills:** tighten performance/design-patterns/naming-standards triggering ([#92](https://github.com/bmransom/foundry/issues/92)) ([8cd0011](https://github.com/bmransom/foundry/commit/8cd00118e7efc11a2fc2e828b049b57992850ed1))

## [0.2.7](https://github.com/bmransom/foundry/compare/v0.2.6...v0.2.7) (2026-07-04)


### Features

* **eval:** harness-agnostic triggering eval (claude|codex) ([#89](https://github.com/bmransom/foundry/issues/89)) ([77152cb](https://github.com/bmransom/foundry/commit/77152cba2f50bb0b33ca2b099321566f81984b02))


### Bug Fixes

* **skills:** tighten code + handoff descriptions (codex triggering signal) ([#91](https://github.com/bmransom/foundry/issues/91)) ([b1bab36](https://github.com/bmransom/foundry/commit/b1bab368784e554cfe85d26c4b724e93701c13f3))

## [0.2.6](https://github.com/bmransom/foundry/compare/v0.2.5...v0.2.6) (2026-07-04)


### Features

* **skills:** restore the interactive skill layer + foundry rubric printer ([#87](https://github.com/bmransom/foundry/issues/87)) ([e444997](https://github.com/bmransom/foundry/commit/e44499730aa1ba81cd59d9470c8a0a9b46ffe3be))

## [0.2.5](https://github.com/bmransom/foundry/compare/v0.2.4...v0.2.5) (2026-07-04)


### Features

* **materializer:** .foundry/bin/foundry shim + conv-6 migration ([#85](https://github.com/bmransom/foundry/issues/85)) ([c1eca1f](https://github.com/bmransom/foundry/commit/c1eca1fa579493afe38f3fa44c828208cd1c483c))

## [0.2.4](https://github.com/bmransom/foundry/compare/v0.2.3...v0.2.4) (2026-07-03)


### Features

* **update:** pin sync — the config pin drives the hook and CI gate lines ([#83](https://github.com/bmransom/foundry/issues/83)) ([9a1d756](https://github.com/bmransom/foundry/commit/9a1d75669b2a4db3b3860a3b85c11bd27cc17fc6))

## [0.2.3](https://github.com/bmransom/foundry/compare/v0.2.2...v0.2.3) (2026-07-03)


### Bug Fixes

* **gate:** board parsers honor GFM escaped pipes ([#81](https://github.com/bmransom/foundry/issues/81)) ([e63713f](https://github.com/bmransom/foundry/commit/e63713fa91d6f623402202adf16d1c53c636193c))
* **update:** regenerate knowledge/index.md when the knowledge template refreshes ([#80](https://github.com/bmransom/foundry/issues/80)) ([a6538cb](https://github.com/bmransom/foundry/commit/a6538cbdf1aaa6f6247e9223e25419ad8a81ff73))

## [0.2.2](https://github.com/bmransom/foundry/compare/v0.2.1...v0.2.2) (2026-07-03)


### Bug Fixes

* **gate:** run consumer commands in the repo's env, not foundry's venv ([#78](https://github.com/bmransom/foundry/issues/78)) ([11342ab](https://github.com/bmransom/foundry/commit/11342abeff6790174d8543e210da2822780b15dd))

## [0.2.1](https://github.com/bmransom/foundry/compare/v0.2.0...v0.2.1) (2026-07-03)


### Features

* **driver:** gate feedback — failed gates feed evidence into retried stage prompts ([#76](https://github.com/bmransom/foundry/issues/76)) ([92f6b93](https://github.com/bmransom/foundry/commit/92f6b932dbbdd1c8e6f2e5eabd186438c6551082))

## [0.2.0](https://github.com/bmransom/foundry/compare/v0.1.11...v0.2.0) (2026-07-03)


### Features

* **cli:** foundry v2 package skeleton — pyproject, config, run ledger (Wave 0) ([#66](https://github.com/bmransom/foundry/issues/66)) ([aa56fcd](https://github.com/bmransom/foundry/commit/aa56fcd836b9b7c1840e3efdd4ad87aa7a0c3770))
* **driver:** stage state machine, adapters, rubrics, foundry run e2e (Wave 1) ([#73](https://github.com/bmransom/foundry/issues/73)) ([01c8dde](https://github.com/bmransom/foundry/commit/01c8dde914688c82608b4725ed4c145fb775d9d7))
* **eval:** harness×model eval matrix, discrimination-graded, live-proven (Wave 5a) ([#71](https://github.com/bmransom/foundry/issues/71)) ([b5ac112](https://github.com/bmransom/foundry/commit/b5ac11279f5621996cc624454fbee693e3ca171c))
* **gate:** gate suite + doctor + pinned-run migration (Wave 3) ([#69](https://github.com/bmransom/foundry/issues/69)) ([87ca714](https://github.com/bmransom/foundry/commit/87ca7146d2779c7edc9aa2b845d0e8fd63d0b272))
* **knowledge:** lifecycle-aware listings, okf_version in index, README dead-link fix ([#61](https://github.com/bmransom/foundry/issues/61)) ([fc9399c](https://github.com/bmransom/foundry/commit/fc9399c589e513f668e39bd6b68e4b70fba843b4))
* **loop-doctrine:** absorb loop-kickoff doctrine into foundry mechanisms ([#64](https://github.com/bmransom/foundry/issues/64)) ([e1dbb1b](https://github.com/bmransom/foundry/commit/e1dbb1bafd35325ddf315fa2dce1f00bc1292b05))
* **materializer:** bootstrap + update as code; the v1 chassis deleted (Wave 4) ([#70](https://github.com/bmransom/foundry/issues/70)) ([46b6784](https://github.com/bmransom/foundry/commit/46b678450bed844fd3cc16c86f19bdc621c72cb3))
* **review:** foundry review &lt;pr&gt; — anchored PR comments, gh whitelist (Wave 5b) ([#72](https://github.com/bmransom/foundry/issues/72)) ([6e82727](https://github.com/bmransom/foundry/commit/6e82727640c7a5e5823c81816efb24c5518769eb))
* **routing:** codex adapter + per-stage routing, live-proven on both harnesses (Wave 2) ([#68](https://github.com/bmransom/foundry/issues/68)) ([18b597d](https://github.com/bmransom/foundry/commit/18b597d4fd9541b87c73e7d0c672d1da0cd4e86a))


### Miscellaneous

* kick the 0.2.0 release ([#75](https://github.com/bmransom/foundry/issues/75)) ([f9c7b2c](https://github.com/bmransom/foundry/commit/f9c7b2cd1bfe619323fd6e3ea4dc1a18055d6128))

## [0.1.11](https://github.com/bmransom/foundry/compare/v0.1.10...v0.1.11) (2026-06-29)


### Features

* **code-review:** coverage beyond the diff — ripple, dead, duplicate ([#55](https://github.com/bmransom/foundry/issues/55)) ([6052721](https://github.com/bmransom/foundry/commit/6052721ca2b9ac4696955d706be4cd5370d298c1))
* **code-review:** defaults dimension checks placement (default at the boundary) ([#50](https://github.com/bmransom/foundry/issues/50)) ([8a0828e](https://github.com/bmransom/foundry/commit/8a0828edc70cb69577e586faa7054fbfe1c95346))
* **code-review:** verify-by-execution — run the check, don't just read it ([#58](https://github.com/bmransom/foundry/issues/58)) ([7ab4bf6](https://github.com/bmransom/foundry/commit/7ab4bf6ff4d62cbf71c266495906c1bde0b2c063))
* **knowledge:** knowledge skill — KB-maintenance judgment, progressive disclosure, OKF differences ([#48](https://github.com/bmransom/foundry/issues/48)) ([8658ff6](https://github.com/bmransom/foundry/commit/8658ff6a3260c2c3bd2b94377d7efe4019e7f961))
* **update-gate-sync:** gate tools self-declare; bootstrap+update wire them; card-ids migration; self-host lint ([#46](https://github.com/bmransom/foundry/issues/46)) ([dd99019](https://github.com/bmransom/foundry/commit/dd99019366551b570d21903d622f14bc8cc4977e))
* **verify-by-execution:** live lldb eval — native executor is real, reproduce-or-drop proven ([#59](https://github.com/bmransom/foundry/issues/59)) ([9139217](https://github.com/bmransom/foundry/commit/9139217d1c6640aac518196187b2c7954182dc04))

## [0.1.10](https://github.com/bmransom/foundry/compare/v0.1.9...v0.1.10) (2026-06-29)


### Features

* **debug:** debug skill — drive lldb to localize native-code faults ([#43](https://github.com/bmransom/foundry/issues/43)) ([94dd081](https://github.com/bmransom/foundry/commit/94dd0815c75ed74d84a8ab2725ef9efdee09a10c))

## [0.1.9](https://github.com/bmransom/foundry/compare/v0.1.8...v0.1.9) (2026-06-29)


### Features

* **board:** card-ids — Id column + check-board.py gate lint ([#31](https://github.com/bmransom/foundry/issues/31)) ([8c25660](https://github.com/bmransom/foundry/commit/8c25660e3ed46214e15a874971d314cbfe4dd3a9))
* **lifecycle:** worktree-per-card + Done = merged ([#34](https://github.com/bmransom/foundry/issues/34)) ([74b5f59](https://github.com/bmransom/foundry/commit/74b5f5936c74952607f11690a788fc0771afe144))
* **review:** review-convergence — severity-gated, blind, prose-lint + cross-family abstraction ([#37](https://github.com/bmransom/foundry/issues/37)) ([edb01b3](https://github.com/bmransom/foundry/commit/edb01b327b2ac75195cc6b95c24d71ce6772b1ca))

## [0.1.8](https://github.com/bmransom/foundry/compare/v0.1.7...v0.1.8) (2026-06-28)


### Features

* **code-review:** standalone convergence-cycle code-review skill ([#27](https://github.com/bmransom/foundry/issues/27)) ([cf767cb](https://github.com/bmransom/foundry/commit/cf767cbca9d8f1829b9752a9b92f79125edbdcb7))
* lifecycle autonomy dial + e2e dogfood + Codex compatibility ([#28](https://github.com/bmransom/foundry/issues/28)) ([4dbd17f](https://github.com/bmransom/foundry/commit/4dbd17f8ba99b24a33c875f01e5b9faa9644508c))
* skill-triggering eval + reference-reachability lint ([#29](https://github.com/bmransom/foundry/issues/29)) ([9bc04d2](https://github.com/bmransom/foundry/commit/9bc04d2fab5efbf53d7d934b7a56c96555ed1c78))

## [0.1.7](https://github.com/bmransom/foundry/compare/v0.1.6...v0.1.7) (2026-06-23)


### Features

* **code-review:** add a performance/efficiency review dimension ([#21](https://github.com/bmransom/foundry/issues/21)) ([72767c4](https://github.com/bmransom/foundry/commit/72767c4e784ad376c02fc4bbc583d559f87b9ac7))
* **code-review:** docs-sync flags a design.md missing Metrics ([#26](https://github.com/bmransom/foundry/issues/26)) ([82f81d9](https://github.com/bmransom/foundry/commit/82f81d9287a3689fb597416282dd699eb05327eb))
* **code:** spec stage considers all five skills, N/A if not applicable ([#24](https://github.com/bmransom/foundry/issues/24)) ([74ddb45](https://github.com/bmransom/foundry/commit/74ddb45e719896a39dd496b989dad0f42c23e0d8))
* **workflow:** spec-time metrics + branch/worktree on roadmap pickup ([#25](https://github.com/bmransom/foundry/issues/25)) ([9e1a384](https://github.com/bmransom/foundry/commit/9e1a384d49ab4e0646ea62aba5a72f8eeb2b215e))

## [0.1.6](https://github.com/bmransom/foundry/compare/v0.1.5...v0.1.6) (2026-06-23)


### Features

* **code-review:** the green-but-wrong review skill + numbered Review stage ([#10](https://github.com/bmransom/foundry/issues/10)) ([4134c5f](https://github.com/bmransom/foundry/commit/4134c5fbca39c498bd7bd7d07808e01159246b84))
* **spawn-isolation:** reserved foundry- prefix on skill-spawned tmux sessions ([#19](https://github.com/bmransom/foundry/issues/19)) ([cd0e24b](https://github.com/bmransom/foundry/commit/cd0e24b80cf1ffdd9fbab8b99d40d544ebfaa924))

## [0.1.5](https://github.com/bmransom/foundry/compare/v0.1.4...v0.1.5) (2026-06-23)


### Features

* **spec-convergence:** hook-driven spec-review loop with deterministic verdict + eval ([#17](https://github.com/bmransom/foundry/issues/17)) ([691ae96](https://github.com/bmransom/foundry/commit/691ae96c5620731360f44b004aad1dba6b813470))

## [0.1.4](https://github.com/bmransom/foundry/compare/v0.1.3...v0.1.4) (2026-06-22)


### Features

* **harness-deliberation:** split round budget default + tmux viewer panes, chat mediation ([#15](https://github.com/bmransom/foundry/issues/15)) ([2c4717b](https://github.com/bmransom/foundry/commit/2c4717b244105965da77d8b4b0e57c06b230ca08))


### Bug Fixes

* **spawn-isolation:** make fresh-session failmode test hermetic to ambient TMUX ([#14](https://github.com/bmransom/foundry/issues/14)) ([b8ff636](https://github.com/bmransom/foundry/commit/b8ff636b12e7084f866b52e3e39bf274c9b3c0fb))

## [0.1.3](https://github.com/bmransom/foundry/compare/v0.1.2...v0.1.3) (2026-06-20)


### Features

* **harness-deliberation:** cross-round peer finals + failed-turn raw envelope ([35fe644](https://github.com/bmransom/foundry/commit/35fe644fd256d3dfb58897f4321dfd50b5c207b4))
* **harness-deliberation:** real start/tmux panes + tty-aware --attach ([67da976](https://github.com/bmransom/foundry/commit/67da9762491ace7523de73eafcd2a38655b8c5c2))
* **harness-deliberation:** round drift check + decide/snapshot reconciliation ([9791046](https://github.com/bmransom/foundry/commit/9791046594dcd17ba476de5bade886257a23e37d))
* **spawn-isolation:** isolate every spawned session in its own git worktree — the parallel-safety enabler ([#8](https://github.com/bmransom/foundry/pull/8), [0057800](https://github.com/bmransom/foundry/commit/0057800f37f5a1f0fb1da5497449d7823f175114))


### Bug Fixes

* **harness-deliberation:** decode timeout output (issue [#6](https://github.com/bmransom/foundry/issues/6)) ([53f177e](https://github.com/bmransom/foundry/commit/53f177eacd29b670bf268c05c59d635fb0614f10))
* **rules:** point spec-conventions at the spec-review skill ([097895e](https://github.com/bmransom/foundry/commit/097895eeb27c22e2a2e07287fd45eb81386fb21d))
* **evals:** clear the leaked git env in check-fast so a gate run can no longer corrupt the repo's `.git/config` ([#8](https://github.com/bmransom/foundry/pull/8), [0057800](https://github.com/bmransom/foundry/commit/0057800f37f5a1f0fb1da5497449d7823f175114))
* **evals:** repoint reviewer-eval at the spec-review skill ([#7](https://github.com/bmransom/foundry/pull/7), [5ed75b8](https://github.com/bmransom/foundry/commit/5ed75b85c1f0bf8e5d31b48fd1a27716014f7f7a))


### Documentation

* open Epic 6 (self-improving loop): spawn-isolation + code-review specs and the design-diagram convention ([#7](https://github.com/bmransom/foundry/pull/7), [5ed75b8](https://github.com/bmransom/foundry/commit/5ed75b85c1f0bf8e5d31b48fd1a27716014f7f7a))

## [0.1.2](https://github.com/bmransom/foundry/compare/v0.1.1...v0.1.2) (2026-06-20)


### Features

* **harness-deliberation:** add two-harness mediated design session ([54c3d7e](https://github.com/bmransom/foundry/commit/54c3d7e500761e3e93893f0ece4a3c70bc1a1c25))
* **harness-deliberation:** wire round + discriminating evals (Wave 8) ([3a18d36](https://github.com/bmransom/foundry/commit/3a18d36fe7bd8536ced0322bdbf2abdefc54092b))


### Bug Fixes

* **eval:** grade the wide-event instruction, not a specific library ([61532f5](https://github.com/bmransom/foundry/commit/61532f5bbe50c3db9d53f45ca9b53253235f2b0f))

## [0.1.1](https://github.com/bmransom/foundry/compare/v0.1.0...v0.1.1) (2026-06-16)


### Features

* **harness-agnostic:** add harness term and harness map ([3e3f563](https://github.com/bmransom/foundry/commit/3e3f563d001e5f706ef4424213328b75d776574c))
* **harness-agnostic:** bootstrap emits multi-harness setups (Axis B core) ([9c807a9](https://github.com/bmransom/foundry/commit/9c807a99c8e314fdfceebabd73bf2749361ba02d))
* **harness-agnostic:** convention-3 migration + harness add/remove (Axis C) ([5df7062](https://github.com/bmransom/foundry/commit/5df7062c5f1e41c702b3744d7f915f38382499ff))
* **harness-agnostic:** run foundry under Codex (Axis A) ([e311ba0](https://github.com/bmransom/foundry/commit/e311ba03853f391f9aa8c42a852e00c628ebb1d7))
* **update:** migrate repos across convention breaks ([39316bb](https://github.com/bmransom/foundry/commit/39316bb9380230f2cb555ed67a41862e945a5a7f))


### Bug Fixes

* **harness-agnostic:** Codex reads its own manifests, never .claude-plugin/ ([9610e90](https://github.com/bmransom/foundry/commit/9610e90ca6cd95faab4d6c56cd8625828921876a))
* **harness-agnostic:** drop redundant .codex-plugin manifests ([7917989](https://github.com/bmransom/foundry/commit/79179895ebb49feda11c4c606723360ccb30b41b))

## 0.1.0 (2026-06-15)


### ⚠ BREAKING CHANGES

* **knowledge:** concept frontmatter field is `type` (was `kind`); the tool is `scripts/knowledge.py` (was `docs.py`) with config `knowledge-config.json`.

### Features

* **evals:** navigation eval with cost/correctness visualization ([03592f8](https://github.com/bmransom/foundry/commit/03592f8b94694c3d7a12608cfa1bdbdec87bba9b))
* **knowledge:** align to OKF: type field, knowledge/concept vocabulary, generated index + log ([0f57589](https://github.com/bmransom/foundry/commit/0f57589c4880ae089601e4d7117e5e39f064cd7c))


### Bug Fixes

* **evals:** scope bootstrap-eval 'all' to bootstrap fixtures; run L3 on dispatch only ([e9efe52](https://github.com/bmransom/foundry/commit/e9efe52a1294b4e77ba697cdd9f6bf4b6955f33d))


### Miscellaneous

* adopt 0.x versioning until the knowledge format stabilizes ([a7069a3](https://github.com/bmransom/foundry/commit/a7069a3fcb81551498b15a07f0ae727bf07bcc2e))
