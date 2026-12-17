from __future__ import annotations

import importlib.util
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "install-skills.py"
SPEC = importlib.util.spec_from_file_location("install_skills", SCRIPT_PATH)
assert SPEC and SPEC.loader
install_skills = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install_skills
SPEC.loader.exec_module(install_skills)


class CuratedSkillSetTest(unittest.TestCase):
    def test_redundant_skills_are_excluded_from_default_install(self) -> None:
        skills, warnings = install_skills.discover_all(SCRIPT_PATH.parents[1])
        names = {skill.name for skill in skills}
        excluded = {
            "accessibility-engineering",
            "ask-matt",
            "benchmark-paper-template",
            "gpu_a-pod",
            "claude-handoff",
            "browser-testing-with-devtools",
            "code-review",
            "code-review-and-quality",
            "code-simplification",
            "context-engineering",
            "debugging-and-error-recovery",
            "documentation-and-adrs",
            "doubt-driven-development",
            "git-workflow-and-versioning",
            "incremental-implementation",
            "interview-me",
            "karpathy-guidelines",
            "planning-and-task-breakdown",
            "research",
            "source-driven-development",
            "spec-driven-development",
            "test-driven-development",
            "deep-research",
            "git-guardrails-claude-code",
            "grill-me",
            "idea-evaluator",
            "implement",
            "intro-drafter",
            "improve-codebase-architecture",
            "loop-me",
            "migrate-to-shoehorn",
            "paper-polish",
            "paper-writer",
            "pre-submission-reviewer",
            "scaffold-exercises",
            "setup-matt-pocock-skills",
            "setup-ts-deep-modules",
            "skill-creator",
            "tdd",
            "tech-paper-template",
            "to-questionnaire",
            "to-spec",
            "to-tickets",
            "triage",
            "using-agent-skills",
            "vibe-research-workflow",
            "wait-what",
        }

        self.assertEqual(warnings, [])
        self.assertTrue(excluded.isdisjoint(names))
        self.assertTrue(
            {"blast-radius", "drawio-reconstruction", "figure-designer", "teach"}.issubset(names)
        )
        self.assertEqual(len(skills), 58)

    def test_manual_skill_set_matches_trigger_guide(self) -> None:
        skills, warnings = install_skills.discover_all(SCRIPT_PATH.parents[1])
        self.assertEqual(warnings, [])
        self.assertEqual(
            {skill.name for skill in skills if install_skills.is_manual_only(skill)},
            {
                "blast-radius", "grill-with-docs", "wayfinder", "writing-beats",
                "writing-fragments", "writing-shape", "handoff", "teach",
            },
        )

    def test_ai_infra_source_includes_nested_skills_and_pr_history(self) -> None:
        root = SCRIPT_PATH.parents[1]
        source = next(
            source for source in install_skills.load_sources(root)
            if source.id == "ai-infra-auto-driven-skills"
        )
        skills = install_skills.discover_skills(source)
        self.assertEqual(
            {skill.name for skill in skills},
            {
                "llm-pipeline-analysis",
                "llm-serving-auto-benchmark",
                "llm-serving-capacity-planner",
                "llm-torch-profiler-analysis",
                "model-architecture-diagram",
                "model-compute-simulation",
                "model-pr-optimization-history",
                "sglang-model-day0-support",
                "sglang-prod-incident-triage",
                "torch-profiler-layer-track",
            },
        )
        paths = {skill.name: skill.path for skill in skills}
        self.assertEqual(
            paths["sglang-model-day0-support"],
            source.root / "skills/model-optimization/sglang-model-day0-support",
        )
        self.assertEqual(
            paths["model-pr-optimization-history"],
            source.root / "model-pr-optimization-history",
        )

    def test_humanizer_source_discovers_root_skill(self) -> None:
        root = SCRIPT_PATH.parents[1]
        source = next(
            source for source in install_skills.load_sources(root)
            if source.id == "humanizer"
        )
        skills = install_skills.discover_skills(source)
        self.assertEqual([skill.name for skill in skills], ["humanizer"])
        self.assertEqual(skills[0].path, root / "external/humanizer")
        self.assertTrue((skills[0].path / "LICENSE").is_file())
        self.assertTrue((skills[0].path / "agents/openai.yaml").is_file())
        self.assertIn("Rewrite AI-sounding text", install_skills.read_description(skills[0]))

    def test_last30days_copy_contains_engine_references_and_license_only_from_selected_skill(self) -> None:
        root = SCRIPT_PATH.parents[1]
        source = next(s for s in install_skills.load_sources(root) if s.id == "last30days-skill")
        self.assertEqual(source.include, {"last30days"})
        skill, = install_skills.discover_skills(source)
        self.assertEqual(skill.layer, "upstream")
        self.assertEqual(skill.path, root / "external/last30days-skill/skills/last30days")
        with tempfile.TemporaryDirectory() as temp_dir:
            dest = Path(temp_dir)
            install_skills.install_skill(skill, dest, "copy", False, False)
            installed = dest / "last30days"
            for resource in ("SKILL.md", "scripts/last30days.py", "references/runtime.md"):
                self.assertTrue((installed / resource).is_file(), resource)
            self.assertEqual((installed / "LICENSE").read_bytes(), (source.root.parent / "LICENSE").read_bytes())
            for unrelated in (".git", ".claude-plugin", ".codex-plugin", "mcp"):
                self.assertFalse((installed / unrelated).exists(), unrelated)

    def test_layer_lists_partition_the_default_list_without_changing_rows(self) -> None:
        def rows(*selector: str) -> list[str]:
            output = io.StringIO()
            with (
                patch.object(sys, "argv", [str(SCRIPT_PATH), "--list", *selector]),
                redirect_stdout(output),
            ):
                self.assertEqual(install_skills.main(), 0)
            return output.getvalue().splitlines()

        personal = rows("personal")
        upstream = rows("upstream")
        self.assertEqual((len(personal), len(upstream)), (7, 51))
        self.assertCountEqual(personal + upstream, rows())
        self.assertTrue(any(row.startswith("literature-review\t") for row in personal))
        self.assertTrue(any(row.startswith("humanizer\t") for row in upstream))

    def test_generated_catalog_matches_discovered_skills(self) -> None:
        root = SCRIPT_PATH.parents[1]
        skills, warnings = install_skills.discover_all(root)

        self.assertEqual(warnings, [])
        self.assertEqual(
            (root / "SKILLS.md").read_text(encoding="utf-8"),
            install_skills.render_skill_catalog(skills),
        )


class CatalogInvocationTest(unittest.TestCase):
    def test_layers_follow_source_kind_not_label_or_order(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "skill-sources.json").write_text(
                '{"sources": ['
                '{"id": "local", "kind": "git-submodule", "path": "vendor"},'
                '{"id": "mine", "kind": "local", "path": "skills"}]}',
                encoding="utf-8",
            )
            for path in ("vendor/skills/shared", "skills/shared", "skills/custom"):
                skill_dir = root / path
                skill_dir.mkdir(parents=True)
                (skill_dir / "SKILL.md").write_text("Example", encoding="utf-8")

            skills, warnings = install_skills.discover_all(root)
            self.assertEqual(len(warnings), 1)
            catalog = install_skills.render_skill_catalog(skills)
            personal, rest = catalog.split("## L2 上游扩展")
            upstream, runtime = rest.split("## L3 Pi 运行环境")
            self.assertIn("| `custom` |", personal)
            self.assertNotIn("| `shared` |", personal)
            self.assertIn("| `shared` |", upstream)
            self.assertNotIn("| `custom` |", upstream)
            self.assertIn("pi-packages.json", runtime)
            self.assertIn("**2**", catalog)

    def test_marks_only_frontmatter_opt_out_as_manual(self) -> None:
        cases = [
            ("disable-model-invocation: true\n", "", True),
            ("disable-model-invocation: true # explicit opt-out\n", "", True),
            ("disable-model-invocation: false\n", "", False),
            ("", "disable-model-invocation: true\n", False),
        ]
        for frontmatter, body, manual in cases:
            with self.subTest(frontmatter=frontmatter, body=body):
                with tempfile.TemporaryDirectory() as temp_dir:
                    skill_dir = Path(temp_dir) / "example"
                    skill_dir.mkdir()
                    (skill_dir / "SKILL.md").write_text(
                        "---\nname: example\ndescription: Example skill.\n"
                        + frontmatter + "---\n" + body,
                        encoding="utf-8",
                    )
                    skill = install_skills.Skill("example", skill_dir, "local", "personal")
                    catalog = install_skills.render_skill_catalog([skill])
                    invocation = (
                        "**仅手动调用**：`/skill:example`"
                        if manual else "自动或手动"
                    )
                    self.assertIn(
                        f"| `example` | {invocation} | Example skill. |",
                        catalog,
                    )


class DescriptionParsingTest(unittest.TestCase):
    def test_preserves_unquoted_description_ending_in_a_quote(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "quoted"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                '---\nname: quoted\ndescription: Example like "do this."\n---\n',
                encoding="utf-8",
            )
            skill = install_skills.Skill("quoted", skill_dir, "local", "personal")

            self.assertEqual(
                install_skills.read_description(skill),
                'Example like "do this."',
            )

    def test_folds_multiline_yaml_description(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "multiline"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                "---\n"
                "name: multiline\n"
                "description: >-\n"
                "  Designs research figures and audits their quality.\n"
                "  Use when a paper figure needs improvement.\n"
                "license: CC-BY-4.0\n"
                "---\n",
                encoding="utf-8",
            )
            skill = install_skills.Skill("multiline", skill_dir, "upstream", "upstream")

            self.assertEqual(
                install_skills.read_description(skill),
                "Designs research figures and audits their quality. "
                "Use when a paper figure needs improvement.",
            )


class MissingSourceSafetyTest(unittest.TestCase):
    def test_incomplete_sources_do_not_trigger_partial_install_or_pruning(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            local_skill = root / "skills/keep"
            local_skill.mkdir(parents=True)
            (local_skill / "SKILL.md").write_text(
                "---\nname: keep\ndescription: Keep this skill.\n---\n",
                encoding="utf-8",
            )
            (root / "skill-sources.json").write_text(
                """{
  "sources": [
    {"id": "local", "kind": "local", "path": "skills"},
    {
      "id": "missing",
      "kind": "git-submodule",
      "path": "external/missing",
      "skills_path": "skills"
    }
  ]
}
""",
                encoding="utf-8",
            )
            stale_source = root / "external/missing/skills/old"
            stale_source.parent.mkdir(parents=True)
            destination = Path(temp_dir) / "installed"
            destination.mkdir()
            stale = destination / "old"
            stale.symlink_to(stale_source, target_is_directory=True)

            with (
                patch.object(install_skills, "repo_root", return_value=root),
                patch.object(
                    install_skills.sys,
                    "argv",
                    [str(SCRIPT_PATH), "--dest", str(destination)],
                ),
                redirect_stderr(io.StringIO()),
            ):
                result = install_skills.main()

            self.assertEqual(result, 1)
            self.assertTrue(stale.is_symlink())

    def test_invalid_enabled_source_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "skill-sources.json").write_text(
                '{"sources": [{"id": "bad", "kind": "unknown", "path": "skills"}]}',
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "unknown kind"):
                install_skills.load_sources(root)


class PruneManagedLinksTest(unittest.TestCase):
    def test_removes_only_stale_links_managed_by_this_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            desired_source = root / "skills/keep"
            stale_source = root / "external/source/skills/remove"
            external_source = Path(temp_dir) / "other/keep-external"
            for source in (desired_source, stale_source, external_source):
                source.mkdir(parents=True)

            destination = Path(temp_dir) / "installed"
            destination.mkdir()
            (destination / "keep").symlink_to(desired_source, target_is_directory=True)
            (destination / "remove").symlink_to(stale_source, target_is_directory=True)
            (destination / "keep-external").symlink_to(
                external_source,
                target_is_directory=True,
            )
            unrelated_alias = destination / "manual-alias"
            unrelated_alias.symlink_to(desired_source, target_is_directory=True)
            prunable = {"remove": frozenset({stale_source.resolve()})}

            messages = install_skills.prune_stale_managed_links(
                destination,
                prunable,
                dry_run=False,
            )

            self.assertTrue((destination / "keep").is_symlink())
            self.assertFalse((destination / "remove").exists())
            self.assertFalse((destination / "remove").is_symlink())
            self.assertTrue((destination / "keep-external").is_symlink())
            self.assertTrue(unrelated_alias.is_symlink())
            self.assertEqual(messages, ["[PRUNE] remove"])

    def test_full_dry_run_prunes_a_fully_excluded_source(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            for name, parent in (("keep", "skills"), ("remove", "external/source/skills")):
                skill_dir = root / parent / name
                skill_dir.mkdir(parents=True)
                (skill_dir / "SKILL.md").write_text(
                    f"---\nname: {name}\ndescription: Test skill.\n---\n",
                    encoding="utf-8",
                )
            (root / "skill-sources.json").write_text(
                """{
  "sources": [
    {
      "id": "local",
      "kind": "local",
      "path": "skills"
    },
    {
      "id": "excluded",
      "kind": "git-submodule",
      "path": "external/source",
      "skills_path": "skills",
      "exclude": ["remove"]
    }
  ]
}
""",
                encoding="utf-8",
            )
            destination = Path(temp_dir) / "installed"
            destination.mkdir()
            stale = destination / "remove"
            stale.symlink_to(root / "external/source/skills/remove", target_is_directory=True)
            output = io.StringIO()

            with (
                patch.object(install_skills, "repo_root", return_value=root),
                patch.object(
                    install_skills.sys,
                    "argv",
                    [
                        str(SCRIPT_PATH),
                        "--dest",
                        str(destination),
                        "--dry-run",
                    ],
                ),
                redirect_stdout(output),
            ):
                result = install_skills.main()

            self.assertEqual(result, 0)
            self.assertTrue(stale.is_symlink())
            self.assertIn("[DRY] prune remove", output.getvalue())
            self.assertNotIn("[SKIP] remove", output.getvalue())

    def test_dry_run_does_not_remove_stale_link(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            source = root / "skills/remove"
            source.mkdir(parents=True)
            destination = Path(temp_dir) / "installed"
            destination.mkdir()
            stale = destination / "remove"
            stale.symlink_to(source, target_is_directory=True)

            messages = install_skills.prune_stale_managed_links(
                destination,
                {"remove": frozenset({source.resolve()})},
                dry_run=True,
            )

            self.assertTrue(stale.is_symlink())
            self.assertEqual(messages, ["[DRY] prune remove"])


class StandaloneCopyTest(unittest.TestCase):
    def make_skill(self, root: Path) -> install_skills.Skill:
        source = root / "repo/skills/example"
        source.mkdir(parents=True)
        (source / "SKILL.md").write_text("Example instructions", encoding="utf-8")
        support = root / "repo/support"
        support.mkdir()
        (support / "helper.txt").write_text("Helper contents", encoding="utf-8")
        (source / "references").symlink_to(support, target_is_directory=True)
        (source / "helper.txt").symlink_to(support / "helper.txt")
        return install_skills.Skill("example", source, "local", "personal")

    def test_cli_defaults_to_standalone_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = self.make_skill(root)
            repo = root / "repo"
            (repo / "skill-sources.json").write_text(
                '{"sources": [{"id": "local", "kind": "local", "path": "skills"}]}',
                encoding="utf-8",
            )
            dest = root / "installed"
            with (
                patch.object(install_skills, "repo_root", return_value=repo),
                patch.object(sys, "argv", [str(SCRIPT_PATH), "--dest", str(dest)]),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(install_skills.main(), 0)
            shutil.rmtree(repo)
            installed = dest / skill.name
            self.assertFalse(installed.is_symlink())
            self.assertFalse((installed / "references").is_symlink())
            self.assertFalse((installed / "helper.txt").is_symlink())
            self.assertEqual((installed / "SKILL.md").read_text(), "Example instructions")
            for helper in (installed / "helper.txt", installed / "references/helper.txt"):
                self.assertEqual(helper.read_text(), "Helper contents")

    def test_copy_converts_current_source_link_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = self.make_skill(root)
            dest = root / "installed"
            dest.mkdir()
            installed = dest / skill.name
            installed.symlink_to(skill.path, target_is_directory=True)
            message = install_skills.install_skill(skill, dest, "copy", False, True)
            self.assertIn("[DRY] replace", message)
            self.assertTrue(installed.is_symlink())
            install_skills.install_skill(skill, dest, "copy", False, False)
            self.assertFalse(installed.is_symlink())
            self.assertTrue((skill.path / "SKILL.md").is_file())
            shutil.rmtree(root / "repo")
            self.assertEqual((installed / "SKILL.md").read_text(), "Example instructions")

    def test_copy_preserves_existing_destinations_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = self.make_skill(root)
            dest = root / "installed"
            dest.mkdir()
            installed = dest / skill.name
            installed.mkdir()
            (installed / "custom.txt").write_text("Keep me", encoding="utf-8")
            self.assertIn("[SKIP]", install_skills.install_skill(skill, dest, "copy", False, False))
            self.assertEqual((installed / "custom.txt").read_text(), "Keep me")
            shutil.rmtree(installed)
            unrelated = root / "other"
            unrelated.mkdir()
            installed.symlink_to(unrelated, target_is_directory=True)
            self.assertIn("[SKIP]", install_skills.install_skill(skill, dest, "copy", False, False))
            self.assertTrue(installed.is_symlink())
            self.assertEqual(installed.resolve(), unrelated.resolve())

    def test_explicit_symlink_mode_still_links(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = self.make_skill(root)
            dest = root / "installed"
            install_skills.install_skill(skill, dest, "symlink", False, False)
            self.assertTrue((dest / skill.name).is_symlink())
            self.assertIn("already linked", install_skills.install_skill(skill, dest, "symlink", False, False))


class DetectTargetsTest(unittest.TestCase):
    def test_defaults_to_pi_when_no_agent_is_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            targets = [
                install_skills.Target("codex", root / "codex", root / "codex/skills", ""),
                install_skills.Target("pi", root / "pi", root / "pi/skills", ""),
                install_skills.Target("claude", root / "claude", root / "claude/skills", ""),
            ]
            for target in targets:
                target.home.mkdir()

            with patch.object(install_skills, "known_targets", return_value=targets):
                selected, unknown = install_skills.detect_targets(None)

        self.assertEqual([target.id for target in selected], ["pi"])
        self.assertEqual(unknown, [])


if __name__ == "__main__":
    unittest.main()
