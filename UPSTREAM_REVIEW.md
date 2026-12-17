# Upstream update review

## New-machine channel

`setup.sh` is a separate, opt-in moving channel. The repository snapshot (`scripts/bootstrap.sh`) still reads submodule pins and [pi-packages.json](pi-packages.json). Do not treat an automatically fetched head as a reviewed pin.

- The new-machine installer follows the five allowlisted heads for Addy Osmani, Anthropic, goutoujunshi, AI Infra and Humanizer. It selects a stable tag for Last30Days. A changing branch can change the contents, instructions, dependencies or licensing of an existing skill. Selection checks cannot review that content.
- Matt Pocock stays at `3cca18b`: `0cf239c` drops `resolving-merge-conflicts` and `setup-pre-commit`, introduces four unselected skills and changes the glossary convention. Supervisor stays at `207bc6f`: `30759eb` relocates `drawio-reconstruction` and changes `figure-designer` from CC BY to CC BY-NC-SA. Karpathy remains excluded.
- Pi 1.10.0 includes native between-turn compaction. The legacy SDK hook is gone; the installer no longer patches the runtime. The six previously outdated npm extensions have been repinned. The goal extension still declares host modules as dependencies, risking duplicate modules; the MCP adapter disables the conflicting built-in on first load.
- Tested in a temporary macOS arm64 home with Node 26.15.0, Python 3.13, Pi 1.10.0, Codex 0.178.0 and `agy` 1.5.32. Pi RPC and Codex `skills/list` discovered all 58 shared skills. Antigravity ACP initialized, but session creation required login. No provider calls or user credentials were needed for these checks.

## Last30Days and Context Mode

| Layer | Reviewed release | Integration boundary |
| --- | --- | --- |
| L2 | [last30days-skill v4.10.0](https://github.com/mvanhorn/last30days-skill/tree/392dc4f4fb2b1a7ff8286b4481f17276a07f262b) (MIT) | Select only `skills/last30days`. Preserve the root license on copy. Python 3.12+ at runtime; provider setup, browser consent and optional CLIs are separate. |
| L3 | [context-mode 2.2.21](https://www.npmjs.com/package/context-mode/v/2.2.21) (Elastic-2.0) | Native Pi package, no separate MCP or Gateway. Node ≥24.15.0. Check the engine floor, hook behavior, local data retention and package-provided skills on upgrade. |

The L1 + L2 selection is now 58 skills, including eight manual-only skills. The Pi package provides three additional commands outside that count. Neither of these two projects tracks a moving branch. For the repository snapshot, review new versions explicitly; `scripts/bootstrap.sh` uses the repository's recorded versions, not the latest releases. Existing skill copies still require a deliberate refresh as described in [README](README.md#skills).

Checked command discovery together in an isolated Pi home, the copied engine's `--help`, and retrieval of synthetic tool output before and after a simulated `session_compact` event. This was not a live provider search or a full model-driven compaction test.

## Previous update batch

The following notes describe the earlier batch, before these two additions. No upstream hooks, installers, benchmarks, Office tools, MCP migrations, or deployment commands were executed during that batch.

### Decisions

| Source | Previous checkout | Reviewed remote head | Decision |
| --- | --- | --- | --- |
| addyosmani-agent-skills | `6ca0cd7db39b` | `8c99fa36d900` | Upgrade. Selected skills receive corrected examples, safer secret scanning, and skill-local performance/security references. Explicitly exclude new `accessibility-engineering` to avoid silently expanding selection. |
| anthropics-skills | `41bbe19d1a1a` | `e4bb5d960d87` | Upgrade. Office/PDF fixes, Apache-2.0 Office/PDF licensing, and MCP SDK guidance improvements. Compatibility caveats below. |
| goutoujunshi | `4ced1d575615` | `6db7354a4002` | Upgrade. Only README installation wording changed; skill behavior is unchanged. The README now names a different download URL; this repository retains its existing configured source. |
| mattpocock-skills | `3cca18b368ae` | `abeeaf9` | Hold. Upstream deletes selected `resolving-merge-conflicts`, renames CONTEXT conventions to GLOSSARY, and adds unreviewed skills that exclusion-based discovery would select. Handle that migration separately rather than changing the existing set incidentally. |
| supervisor-skills | `207bc6f7a1aa` | `364d96236dab` | Hold. `drawio-reconstruction` moves from `skills/` to `others/`; `figure-designer` frontmatter changes from CC-BY-4.0 to CC-BY-NC-SA-4.0. Resolve selection paths and licensing before upgrading. |
| ai-infra-auto-driven-skills | `8173704776db` | `548ef046a5e0` | Hold. Updates affect the excluded video skill and its tests, not the ten selected skills. Existing layout and licensing caveats in README still apply. |
| karpathy-guidelines | `2c606141936f` | `2c606141936f` | Unchanged; already current and excluded. |
| humanizer | `b48c832f0f80` | `a32f24407364` | Preserve the pre-existing local checkout change. Parent repository already recorded `a32f24407364`, while the user's working checkout was `b48c832f0f80`; do not silently reset or accept that unrelated pin change. |

The main repository's submodule entries record the complete revisions for the three upgrades. Commit the reviewed pins together with the selection and catalog changes so normal bootstrap restores the reviewed versions. The unrelated local `humanizer` checkout change is not part of this update.

### Compatibility and authorization notes

- Addy's examples include npm package downloads, browser audits, and a credentialed Vercel rollback with `--yes`. They are examples, not permission to install toolchains, deploy, or contact production. Repository/user authorization boundaries still govern execution. No such command ran here.
- Anthropic's `xlsx` recalculation now preserves workbook parts by transferring cached values from a recalculated copy. `status: success` does **not** mean every formula was computed: inspect `not_computed`, stale caches, and fallback values. Some unsupported XML structures are refused. Runtime checks with real Office applications were not performed in this batch.
- `mcp-builder` now distinguishes SDK v1/v2, defaults new projects to v2, and keeps existing v1 projects on v1 unless migration is requested. Verify package/API availability before using templates. The `@latest` migration codemod is not run automatically.
- PPTX text extraction now uses `python-pptx`; theme helpers may require `jszip` resolution. No optional dependencies were provisioned here.
- Office rendering/recalculation is not a network sandbox. Treat untrusted documents and external relationships accordingly.

### Added local capability

`skills/blast-radius/` is a compact, manually invoked adaptation, not a new pstack submodule or plugin installation. Attribution and the reviewed upstream revision are in [THIRD_PARTY.md](THIRD_PARTY.md). No `poteto-mode` or benchmark skill was added.

### Selection and local installation

The resulting set is 57 skills, including eight marked manual-only. See [SKILL_TRIGGERS.md](SKILL_TRIGGERS.md). Existing selection is preserved apart from the deliberate addition of `blast-radius`.

Before replacing the local Pi copies, the previous skills directory was backed up outside this repository under the Pi agent home's `backups/skills-before-upstream-update-*` directory. The installer then reconciled all selected skills, including ten AI infrastructure skills already selected in the manifest but previously missing locally. No Codex or Claude installation was changed. Reload or restart Pi to discover the new set.

### Verification

- Personal-skill validation.
- Catalog regeneration and consistency check.
- Installer dry-run, including explicit replacement preview.
- Repository unittest suite, including the updated selection count and manual-only set regression test.
- Post-install comparison of all selected source trees against their installed copies.

These checks verify repository selection and installation, not the end-to-end behavior of every upstream workflow, external SDK, GPU environment, or Office runtime.
