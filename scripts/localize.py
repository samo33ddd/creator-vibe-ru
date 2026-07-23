#!/usr/bin/env python3
"""Translate canonical English Markdown files and verify localized copies."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_URL = "https://api.openai.com/v1/responses"
DEFAULT_CONFIG = "locales/config.json"
DEFAULT_STATE = "locales/.localization-state.json"
RETRYABLE_HTTP_CODES = {408, 409, 429, 500, 502, 503, 504}
PRESERVED_FENCE_LANGUAGES = {
    "bash",
    "console",
    "javascript",
    "json",
    "python",
    "sh",
    "shell",
    "text",
    "toml",
    "typescript",
    "xml",
    "yaml",
    "yml",
    "zsh",
}


class LocalizationError(RuntimeError):
    """Raised when localization cannot complete safely."""


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LocalizationError(f"Cannot read {path}: {exc}") from exc


def resolve_repo_path(repo_root: Path, relative: str) -> Path:
    root = repo_root.resolve()
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise LocalizationError(f"Path escapes the repository: {relative}") from exc
    return candidate


def load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(read_text(path))
    except json.JSONDecodeError as exc:
        raise LocalizationError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise LocalizationError(f"Expected a JSON object in {path}")
    return payload


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    value = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    write_text_atomic(path, value)


def write_text_atomic(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", text=True
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(value)
        os.replace(temporary_path, path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def normalize_markdown(value: str) -> str:
    return value.strip() + "\n"


def extract_frontmatter(value: str) -> list[tuple[str, str]] | None:
    lines = value.splitlines()
    if not lines or lines[0] != "---":
        return None
    try:
        closing_index = lines.index("---", 1)
    except ValueError as exc:
        raise LocalizationError("YAML frontmatter is not closed") from exc

    fields: list[tuple[str, str]] = []
    for line in lines[1:closing_index]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            raise LocalizationError(f"Unsupported frontmatter line: {line}")
        fields.append((match.group(1), match.group(2)))
    return fields


def extract_fences(value: str) -> list[tuple[str, str]]:
    pattern = re.compile(
        r"^```([^\n`]*)\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL
    )
    return [(match.group(1).strip(), match.group(2)) for match in pattern.finditer(value)]


def inline_code(value: str) -> Counter[str]:
    pattern = re.compile(
        r"^```([^\n`]*)\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL
    )

    def remove_executable_fence(match: re.Match[str]) -> str:
        language = match.group(1).strip().lower()
        return "" if language in PRESERVED_FENCE_LANGUAGES else match.group(0)

    without_fences = pattern.sub(remove_executable_fence, value)
    return Counter(re.findall(r"(?<!`)`([^`\n]+)`(?!`)", without_fences))


def urls(value: str) -> Counter[str]:
    return Counter(re.findall(r"https?://[^\s)>\"]+", value))


def link_destinations(value: str) -> Counter[str]:
    return Counter(re.findall(r"\[[^\]]*\]\(([^)]+)\)", value))


def heading_levels(value: str) -> list[int]:
    return [len(match.group(1)) for match in re.finditer(r"^(#{1,6})\s+", value, re.MULTILINE)]


def html_tags(value: str) -> Counter[tuple[str, str]]:
    return Counter(
        (match.group(1) or "", match.group(2).lower())
        for match in re.finditer(r"<(\/)?([A-Za-z][A-Za-z0-9-]*)\b[^>]*>", value)
    )


def html_hrefs(value: str) -> Counter[str]:
    return Counter(re.findall(r"\bhref=[\"']([^\"']+)[\"']", value))


def markdown_markers(value: str) -> list[str]:
    return [
        match.group(1)
        for match in re.finditer(r"^(\s*(?:[-+*]|\d+\.|>))\s+", value, re.MULTILINE)
    ]


def block_signature(value: str) -> list[str]:
    without_fence_bodies = re.sub(
        r"^```([^\n`]*)\n.*?^```[ \t]*$",
        lambda match: f"```{match.group(1).strip()}```",
        value,
        flags=re.MULTILINE | re.DOTALL,
    )
    signature: list[str] = []
    for block in re.split(r"\n\s*\n", without_fence_bodies.strip()):
        stripped = block.lstrip()
        if stripped.startswith("---\n"):
            signature.append("frontmatter")
        elif stripped.startswith("```"):
            signature.append("fence")
        elif re.match(r"#{1,6}\s+", stripped):
            signature.append("heading")
        elif re.match(r"(?:[-+*]|\d+\.)\s+", stripped):
            signature.append("list")
        elif stripped.startswith("> "):
            signature.append("quote")
        elif stripped.startswith("<"):
            signature.append("html")
        else:
            signature.append("paragraph")
    return signature


def validate_translation(
    source: str,
    translated: str,
    kind: str,
    *,
    target_path: str | None = None,
    expected_active_language: str | None = None,
) -> None:
    if not translated.strip():
        raise LocalizationError("Translation is empty")
    if source == translated:
        raise LocalizationError("Translation is identical to the English source")

    source_frontmatter = extract_frontmatter(source)
    target_frontmatter = extract_frontmatter(translated)
    if kind == "skill" and target_frontmatter is None:
        raise LocalizationError("Localized SKILL.md must keep YAML frontmatter")
    if (source_frontmatter is None) != (target_frontmatter is None):
        raise LocalizationError("Frontmatter presence changed during translation")
    if source_frontmatter is not None and target_frontmatter is not None:
        source_keys = [key for key, _ in source_frontmatter]
        target_keys = [key for key, _ in target_frontmatter]
        if source_keys != target_keys:
            raise LocalizationError("Frontmatter keys or their order changed")
        source_name = dict(source_frontmatter).get("name")
        target_name = dict(target_frontmatter).get("name")
        if source_name != target_name:
            raise LocalizationError("The skill name must remain unchanged")
        target_description = dict(target_frontmatter).get("description", "").strip(" \"'")
        if kind == "skill" and not target_description:
            raise LocalizationError("The localized skill description cannot be empty")

    if inline_code(source) != inline_code(translated):
        raise LocalizationError("Inline code literals changed during translation")
    if urls(source) != urls(translated):
        raise LocalizationError("URLs changed during translation")
    if link_destinations(source) != link_destinations(translated):
        raise LocalizationError("Markdown link destinations changed during translation")
    if heading_levels(source) != heading_levels(translated):
        raise LocalizationError("Markdown heading structure changed during translation")
    if html_tags(source) != html_tags(translated):
        raise LocalizationError("HTML tag balance changed during translation")
    if markdown_markers(source) != markdown_markers(translated):
        raise LocalizationError("Markdown list or blockquote markers changed during translation")
    if block_signature(source) != block_signature(translated):
        raise LocalizationError("Markdown block structure changed during translation")

    if expected_active_language is not None:
        if target_path is None:
            raise LocalizationError("A target path is required for a language selector")
        if f"<strong>{expected_active_language}</strong>" not in translated:
            raise LocalizationError("The localized language is not marked as active")
        if '<a href="README.md">English</a>' not in translated:
            raise LocalizationError("The localized language selector must link to English")
        expected_hrefs = html_hrefs(source)
        expected_hrefs[target_path] -= 1
        if expected_hrefs[target_path] <= 0:
            del expected_hrefs[target_path]
        expected_hrefs["README.md"] += 1
        if html_hrefs(translated) != expected_hrefs:
            raise LocalizationError("HTML link destinations changed unexpectedly")

    source_fences = extract_fences(source)
    target_fences = extract_fences(translated)
    if [language for language, _ in source_fences] != [
        language for language, _ in target_fences
    ]:
        raise LocalizationError("Fenced code block languages or order changed")
    for (language, source_body), (_, target_body) in zip(source_fences, target_fences):
        if language.lower() in PRESERVED_FENCE_LANGUAGES and source_body != target_body:
            raise LocalizationError(f"The {language or 'plain'} code block changed")


def parse_response(payload: dict[str, Any]) -> str:
    for output in payload.get("output", []):
        if output.get("type") != "message":
            continue
        for item in output.get("content", []):
            if item.get("type") == "refusal":
                raise LocalizationError(f"Model refused translation: {item.get('refusal', '')}")
            if item.get("type") != "output_text":
                continue
            try:
                structured = json.loads(item["text"])
                translation = structured["translation"]
            except (KeyError, TypeError, json.JSONDecodeError) as exc:
                raise LocalizationError("OpenAI response did not contain valid translation JSON") from exc
            if not isinstance(translation, str):
                raise LocalizationError("OpenAI response translation must be a string")
            return translation
    raise LocalizationError("OpenAI response did not contain output text")


def api_error_message(body: str) -> str:
    try:
        payload = json.loads(body)
        message = payload.get("error", {}).get("message")
        if isinstance(message, str):
            return message
    except json.JSONDecodeError:
        pass
    return body.strip()[:500] or "empty response"


def translate_with_openai(
    *,
    source: str,
    source_path: str,
    target_path: str,
    language: str,
    native_name: str,
    model: str,
    api_key: str,
) -> str:
    selector_rule = ""
    if source_path == "README.md":
        selector_rule = (
            f" The language selector is the one exception: mark {native_name} as the "
            "current language using `<strong>`, link English to `README.md`, and keep "
            "the other locale links intact."
        )
    instructions = f"""You are the localization editor for creator-vibe, a Codex skill.

Goal: translate the complete English file into natural {language} while preserving the creator's emotional charge, human warmth, precision, and trigger behavior. Prefer idiomatic language over literal word-for-word translation.

Invariants:
- Return the complete translated file, with no omissions, summaries, notes, or added sections.
- Preserve Markdown and HTML structure, heading levels, links, URLs, attribution, and list structure.{selector_rule}
- Preserve literal identifiers, product and API names, paths, commands, YAML keys, the frontmatter `name`, and inline-code spans exactly.
- Preserve executable code blocks exactly. Translate natural-language prose inside `markdown` fenced blocks while keeping their Markdown structure and literals intact.
- Translate the frontmatter `description` naturally and keep its trigger and skip conditions equivalent.
- Do not make the writing more promotional, generic, or formal than the English source.

The source path is {source_path}; the target path is {target_path}. Return JSON matching the supplied schema."""
    request_payload = {
        "model": model,
        "instructions": instructions,
        "input": source,
        "store": False,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "localized_markdown",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {"translation": {"type": "string"}},
                    "required": ["translation"],
                    "additionalProperties": False,
                },
            }
        },
    }
    encoded = json.dumps(request_payload).encode("utf-8")
    request = Request(
        API_URL,
        data=encoded,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "creator-vibe-localizer/1.0",
        },
    )

    for attempt in range(3):
        try:
            with urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return parse_response(payload)
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in RETRYABLE_HTTP_CODES and attempt < 2:
                time.sleep(2**attempt)
                continue
            raise LocalizationError(
                f"OpenAI API returned HTTP {exc.code}: {api_error_message(body)}"
            ) from exc
        except URLError as exc:
            if attempt < 2:
                time.sleep(2**attempt)
                continue
            raise LocalizationError(f"OpenAI API request failed: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise LocalizationError("OpenAI API returned invalid JSON") from exc
    raise LocalizationError("OpenAI API request failed after retries")


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "translations": {}}
    state = load_json(path)
    state.setdefault("schema_version", 1)
    state.setdefault("translations", {})
    if state["schema_version"] != 1 or not isinstance(state["translations"], dict):
        raise LocalizationError(f"Unsupported localization state in {path}")
    return state


def state_entry(
    state: dict[str, Any], source_path: str, locale: str
) -> dict[str, Any] | None:
    entry = state.get("translations", {}).get(source_path, {}).get(locale)
    return entry if isinstance(entry, dict) else None


def is_current(
    *,
    entry: dict[str, Any] | None,
    source: str,
    target: str | None,
    prompt_version: str,
) -> bool:
    if entry is None or target is None:
        return False
    return (
        entry.get("source_sha256") == sha256_text(source)
        and entry.get("target_sha256") == sha256_text(target)
        and entry.get("prompt_version") == prompt_version
    )


def iter_jobs(
    config: dict[str, Any], selected_locales: set[str], selected_files: set[str]
) -> Iterable[tuple[dict[str, str], dict[str, str], str]]:
    locales = config.get("locales")
    files = config.get("files")
    if not isinstance(locales, list) or not locales:
        raise LocalizationError("Config must define at least one locale")
    if not isinstance(files, list) or not files:
        raise LocalizationError("Config must define at least one source file")

    known_locales = {item.get("code") for item in locales if isinstance(item, dict)}
    unknown_locales = selected_locales - known_locales
    if unknown_locales:
        raise LocalizationError(f"Unknown locale(s): {', '.join(sorted(unknown_locales))}")

    known_files = {item.get("source") for item in files if isinstance(item, dict)}
    unknown_files = selected_files - known_files
    if unknown_files:
        raise LocalizationError(f"Unknown source file(s): {', '.join(sorted(unknown_files))}")

    for file_config in files:
        if not isinstance(file_config, dict):
            raise LocalizationError("Each file config must be an object")
        source_path = file_config.get("source")
        target_pattern = file_config.get("target")
        kind = file_config.get("kind")
        if not all(isinstance(value, str) for value in (source_path, target_pattern, kind)):
            raise LocalizationError("File config requires source, target, and kind strings")
        if kind not in {"markdown", "skill"}:
            raise LocalizationError(f"Unsupported localization kind: {kind}")
        if selected_files and source_path not in selected_files:
            continue
        for locale in locales:
            if not isinstance(locale, dict):
                raise LocalizationError("Each locale config must be an object")
            code = locale.get("code")
            language = locale.get("language")
            native_name = locale.get("native_name")
            if not all(isinstance(value, str) for value in (code, language, native_name)):
                raise LocalizationError(
                    "Locale config requires code, language, and native_name strings"
                )
            if selected_locales and code not in selected_locales:
                continue
            yield file_config, locale, target_pattern.format(locale=code)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without API calls")
    parser.add_argument("--force", action="store_true", help="regenerate selected targets")
    parser.add_argument("--locale", action="append", default=[], help="locale code to process")
    parser.add_argument("--file", action="append", default=[], help="source file to process")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="config path from repo root")
    parser.add_argument("--state", default=DEFAULT_STATE, help="state path from repo root")
    parser.add_argument("--model", help="OpenAI model override")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    config_path = resolve_repo_path(repo_root, args.config)
    state_path = resolve_repo_path(repo_root, args.state)
    config = load_json(config_path)
    state = load_state(state_path)

    if config.get("schema_version") != 1:
        raise LocalizationError("Unsupported localization config schema_version")
    prompt_version = config.get("prompt_version")
    if not isinstance(prompt_version, str) or not prompt_version:
        raise LocalizationError("Config requires a non-empty prompt_version")
    model = args.model or os.environ.get("LOCALIZATION_MODEL") or config.get("default_model")
    if not isinstance(model, str) or not model:
        raise LocalizationError("Set default_model, LOCALIZATION_MODEL, or --model")

    jobs = list(iter_jobs(config, set(args.locale), set(args.file)))
    stale: list[tuple[dict[str, str], dict[str, str], str, str, str | None]] = []
    for file_config, locale, target_relative in jobs:
        source_relative = file_config["source"]
        source_path = resolve_repo_path(repo_root, source_relative)
        target_path = resolve_repo_path(repo_root, target_relative)
        if source_path == target_path:
            raise LocalizationError(f"Target would overwrite its source: {target_relative}")
        source = read_text(source_path)
        target = read_text(target_path) if target_path.exists() else None
        entry = state_entry(state, source_relative, locale["code"])
        if args.force or not is_current(
            entry=entry,
            source=source,
            target=target,
            prompt_version=prompt_version,
        ):
            stale.append((file_config, locale, target_relative, source, target))
            continue
        validate_translation(
            source,
            target,
            file_config["kind"],
            target_path=target_relative,
            expected_active_language=(
                locale["native_name"] if file_config["source"] == "README.md" else None
            ),
        )

    if args.check:
        if stale:
            for file_config, locale, target_relative, _, _ in stale:
                print(
                    f"STALE {target_relative} from {file_config['source']} ({locale['code']})",
                    file=sys.stderr,
                )
            return 1
        print(f"PASS: {len(jobs)} localized files are current and structurally valid")
        return 0

    if not stale:
        print(f"Already current: {len(jobs)} localized files")
        return 0

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise LocalizationError(
            "OPENAI_API_KEY is required to regenerate stale translations; use --check for verification"
        )

    for file_config, locale, target_relative, source, _ in stale:
        print(f"Translating {file_config['source']} -> {target_relative} with {model}")
        translated = normalize_markdown(
            translate_with_openai(
                source=source,
                source_path=file_config["source"],
                target_path=target_relative,
                language=locale["language"],
                native_name=locale["native_name"],
                model=model,
                api_key=api_key,
            )
        )
        validate_translation(
            source,
            translated,
            file_config["kind"],
            target_path=target_relative,
            expected_active_language=(
                locale["native_name"] if file_config["source"] == "README.md" else None
            ),
        )
        target_path = resolve_repo_path(repo_root, target_relative)
        write_text_atomic(target_path, translated)

        translations = state.setdefault("translations", {})
        source_entries = translations.setdefault(file_config["source"], {})
        source_entries[locale["code"]] = {
            "model": model,
            "prompt_version": prompt_version,
            "source_sha256": sha256_text(source),
            "target_sha256": sha256_text(translated),
        }
        write_json_atomic(state_path, state)

    print(f"Updated {len(stale)} localized file(s)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except LocalizationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
