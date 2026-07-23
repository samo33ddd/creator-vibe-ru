from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("localize", ROOT / "scripts/localize.py")
assert SPEC and SPEC.loader
localize = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(localize)


class ValidationTests(unittest.TestCase):
    def test_accepts_structurally_safe_skill_translation(self) -> None:
        source = """---
name: creator-vibe
description: "Use for creative work."
---

# Creator Vibe

Keep `creator-vibe` alive. See [docs](https://example.com/docs).
"""
        translated = """---
name: creator-vibe
description: "Используй для творческой работы."
---

# Вайб создателя

Сохраняй `creator-vibe` живым. См. [документацию](https://example.com/docs).
"""
        localize.validate_translation(source, translated, "skill")

    def test_rejects_changed_literal(self) -> None:
        source = "# Title\n\nUse `creator-vibe`.\n"
        translated = "# Заголовок\n\nИспользуй `creator-vibes`.\n"
        with self.assertRaisesRegex(localize.LocalizationError, "Inline code"):
            localize.validate_translation(source, translated, "markdown")

    def test_rejects_changed_executable_block(self) -> None:
        source = "# Install\n\n```bash\necho hello\n```\n"
        translated = "# Установка\n\n```bash\necho привет\n```\n"
        with self.assertRaisesRegex(localize.LocalizationError, "bash code block"):
            localize.validate_translation(source, translated, "markdown")

    def test_rejects_missing_paragraph(self) -> None:
        source = "# Title\n\nFirst paragraph.\n\nSecond paragraph.\n"
        translated = "# Заголовок\n\nОдин абзац.\n"
        with self.assertRaisesRegex(localize.LocalizationError, "block structure"):
            localize.validate_translation(source, translated, "markdown")

    def test_checks_literals_inside_markdown_fences(self) -> None:
        source = "# Title\n\n```markdown\nUse `creator-vibe`.\n```\n"
        translated = "# Заголовок\n\n```markdown\nИспользуй `creator-vibes`.\n```\n"
        with self.assertRaisesRegex(localize.LocalizationError, "Inline code"):
            localize.validate_translation(source, translated, "markdown")

    def test_rejects_wrong_active_language(self) -> None:
        source = """# Skill

<p><strong>English</strong> · <a href="README.ru.md">Русский</a></p>
"""
        translated = """# Навык

<p><strong>English</strong> · <a href="README.ru.md">Русский</a></p>
"""
        with self.assertRaisesRegex(localize.LocalizationError, "not marked as active"):
            localize.validate_translation(
                source,
                translated,
                "markdown",
                target_path="README.ru.md",
                expected_active_language="Русский",
            )


class ResponseTests(unittest.TestCase):
    def test_parses_structured_output(self) -> None:
        payload = {
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps({"translation": "Привет"}),
                        }
                    ],
                }
            ]
        }
        self.assertEqual(localize.parse_response(payload), "Привет")

    def test_surfaces_refusal(self) -> None:
        payload = {
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "refusal", "refusal": "No"}],
                }
            ]
        }
        with self.assertRaisesRegex(localize.LocalizationError, "refused"):
            localize.parse_response(payload)

    def test_builds_responses_api_request(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self) -> bytes:
                return json.dumps(
                    {
                        "output": [
                            {
                                "type": "message",
                                "content": [
                                    {
                                        "type": "output_text",
                                        "text": json.dumps({"translation": "# Привет"}),
                                    }
                                ],
                            }
                        ]
                    }
                ).encode()

        with mock.patch.object(localize, "urlopen", return_value=FakeResponse()) as call:
            result = localize.translate_with_openai(
                source="# Hello",
                source_path="README.md",
                target_path="README.ru.md",
                language="Russian",
                native_name="Русский",
                model="test-model",
                api_key="test-key",
            )

        self.assertEqual(result, "# Привет")
        request = call.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, localize.API_URL)
        self.assertEqual(payload["model"], "test-model")
        self.assertFalse(payload["store"])
        self.assertEqual(payload["text"]["format"]["type"], "json_schema")
        self.assertIn("Русский", payload["instructions"])


class PathSafetyTests(unittest.TestCase):
    def test_rejects_path_outside_repository(self) -> None:
        with self.assertRaisesRegex(localize.LocalizationError, "escapes"):
            localize.resolve_repo_path(ROOT, "../outside.md")


class RepositoryLocalizationTests(unittest.TestCase):
    def test_config_targets_are_unique_and_present(self) -> None:
        config = json.loads((ROOT / "locales/config.json").read_text(encoding="utf-8"))
        targets: set[str] = set()
        for file_config, _, target in localize.iter_jobs(config, set(), set()):
            self.assertTrue((ROOT / file_config["source"]).is_file())
            self.assertTrue((ROOT / target).is_file())
            self.assertNotIn(target, targets)
            targets.add(target)

    def test_shipped_translations_match_state_and_structure(self) -> None:
        config = json.loads((ROOT / "locales/config.json").read_text(encoding="utf-8"))
        state = json.loads(
            (ROOT / "locales/.localization-state.json").read_text(encoding="utf-8")
        )
        prompt_version = config["prompt_version"]
        for file_config, locale, target in localize.iter_jobs(config, set(), set()):
            source = (ROOT / file_config["source"]).read_text(encoding="utf-8")
            translated = (ROOT / target).read_text(encoding="utf-8")
            localize.validate_translation(
                source,
                translated,
                file_config["kind"],
                target_path=target,
                expected_active_language=(
                    locale["native_name"]
                    if file_config["source"] == "README.md"
                    else None
                ),
            )
            entry = localize.state_entry(state, file_config["source"], locale["code"])
            self.assertTrue(
                localize.is_current(
                    entry=entry,
                    source=source,
                    target=translated,
                    prompt_version=prompt_version,
                ),
                target,
            )


if __name__ == "__main__":
    unittest.main()
