"""Gate suite (design D5, AC-5.2): the code-owned check set `foundry gate` runs.

Each submodule is an importable `check(repo_root) -> (ok, findings)` function — no sys.exit,
no argv parsing. `board`, `prose`, and `knowledge` port the v1 gate tools' CHECK behavior
(`src/foundry/templates/verbatim/scripts/{check-board,prose-lint,knowledge}.py`); `generated`
checks spec-studio's generated blocks against their models; `folds` checks that a Done roadmap
card's feature delta is folded. `suite.run` composes them with the repo's `[gate].commands`.
"""
