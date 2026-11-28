"""Educational and scientific diagram translation service."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import requests
from deep_translator import GoogleTranslator, MyMemoryTranslator

from config import Config


class TranslationError(RuntimeError):
    """Raised when translation fails."""


class TranslationService:
    """Translates OCR labels while preserving scientific terminology."""

    MYMEMORY_NAMES = {
        "en": "english",
        "te": "telugu",
        "hi": "hindi",
        "ta": "tamil",
        "kn": "kannada",
        "ml": "malayalam",
        "bn": "bengali",
        "mr": "marathi",
        "gu": "gujarati",
        "ur": "urdu",
        "pa": "punjabi",
        "or": "odia",
        "as": "assamese",
        "ne": "nepali",
        "fr": "french",
        "de": "german",
        "es": "spanish",
        "it": "italian",
        "ja": "japanese",
        "ko": "korean",
        "zh": "chinese simplified",
        "ar": "arabic",
        "ru": "russian",
        "pt": "portuguese",
        "nl": "dutch",
        "tr": "turkish",
        "vi": "vietnamese",
        "id": "indonesian",
        "th": "thai",
        "pl": "polish",
        "sv": "swedish",
        "fi": "finnish",
        "da": "danish",
        "el": "greek",
        "he": "hebrew",
        "fa": "persian",
        "sw": "swahili",
        "si": "sinhala",
    }

    def translate_labels(
        self,
        labels: list[str],
        source_lang: str,
        target_lang: str,
    ) -> dict[str, Any]:
        if source_lang not in Config.LANGUAGES:
            raise TranslationError(f"Unsupported source language: {source_lang}")

        if target_lang not in Config.LANGUAGES or target_lang == "auto":
            raise TranslationError(f"Unsupported target language: {target_lang}")

        if source_lang != "auto" and source_lang == target_lang:
            raise TranslationError("Source and target languages cannot be the same.")

        if not labels:
            return {"translations": [], "provider": "none", "warning": None}

        source_meta = Config.LANGUAGES[source_lang]
        target_meta = Config.LANGUAGES[target_lang]
        provider = getattr(Config, "TRANSLATION_PROVIDER", "auto").lower()
        warning = None

        if provider in ("auto", "gemini") and getattr(Config, "GEMINI_API_KEY", ""):
            try:
                result = self._translate_with_gemini(
                    labels, source_meta["name"], target_meta["name"]
                )
                return {
                    "translations": result,
                    "provider": f"gemini ({Config.GEMINI_MODEL})",
                    "warning": None,
                }
            except Exception as exc:
                if provider == "gemini":
                    raise TranslationError(f"Gemini translation failed: {exc}") from exc
                warning = f"Gemini unavailable: {exc}"

        result, used_provider = self._translate_resilient(
            labels,
            source_meta["translator"],
            target_meta["translator"],
            source_meta["name"],
            target_meta["name"],
        )

        return {
            "translations": result,
            "provider": used_provider,
            "warning": warning,
        }

    @staticmethod
    def _is_non_translatable(text: str) -> bool:
        text = text.strip()
        if not text:
            return True
        return bool(
            re.fullmatch(r"[\d\s.,:%+\-*/=()\[\]°µμ]+", text)
        )

    def _translate_with_gemini(
        self,
        labels: list[str],
        source_name: str,
        target_name: str,
    ) -> list[str]:
        model = getattr(Config, "GEMINI_MODEL", "gemini-3.8-flash").strip()
        api_key = getattr(Config, "GEMINI_API_KEY", "").strip()
        if not api_key:
            raise TranslationError("GEMINI_API_KEY is empty.")
        if not model:
            raise TranslationError("GEMINI_MODEL is empty.")

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )

        numbered = [{"index": i, "text": label} for i, label in enumerate(labels)]
        prompt = (
            f"Translate these educational diagram labels from {source_name} "
            f"to {target_name}. Preserve scientific terminology, proper nouns, "
            "and chemical formulas. Keep translations concise and suitable "
            "for textbook diagrams. Return only a JSON array of objects with "
            "'index' and 'translation' fields.\n"
            f"{json.dumps(numbered, ensure_ascii=False)}"
        )

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1},
        }

        last_error: Exception | None = None

        # Retry transient network/time-out/server errors; do not retry API 4xx errors.
        for attempt in range(3):
            try:
                response = requests.post(
                    url,
                    params={"key": api_key},
                    json=payload,
                    timeout=(15, 90),
                )

                if response.status_code >= 500 and attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue

                response.raise_for_status()
                data = response.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    raise TranslationError(
                        f"Gemini returned no candidate: {data.get('promptFeedback', {})}"
                    )

                parts = candidates[0].get("content", {}).get("parts", [])
                raw = next(
                    (part.get("text", "") for part in parts if part.get("text")),
                    "",
                )
                if not raw:
                    raise TranslationError("Gemini returned an empty response.")

                parsed = self._extract_json(raw)
                if not isinstance(parsed, list):
                    raise TranslationError("Invalid Gemini response format.")

                translated_by_index: dict[int, str] = {}
                for item in parsed:
                    if not isinstance(item, dict):
                        continue
                    try:
                        index = int(item["index"])
                        translated_by_index[index] = str(item["translation"]).strip()
                    except (KeyError, TypeError, ValueError):
                        continue

                if len(translated_by_index) != len(labels):
                    raise TranslationError(
                        "Gemini returned an incomplete translation."
                    )

                result = []
                for index in range(len(labels)):
                    value = translated_by_index.get(index, "")
                    if not value:
                        raise TranslationError(
                            f"Gemini returned an empty translation for label {index}."
                        )
                    result.append(value)
                return result

            except (requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                break
            except requests.exceptions.HTTPError as exc:
                # A 4xx response usually means a key, model, quota, or request issue.
                status = exc.response.status_code if exc.response is not None else None
                if status is not None and status >= 500 and attempt < 2:
                    last_error = exc
                    time.sleep(2 ** (attempt + 1))
                    continue
                detail = ""
                if exc.response is not None:
                    detail = exc.response.text[:500]
                raise TranslationError(
                    f"Gemini HTTP {status}: {detail or str(exc)}"
                ) from exc
            except requests.exceptions.RequestException as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                break

        raise TranslationError(
            f"Gemini request failed after 3 attempts: {last_error}"
        ) from last_error

    @staticmethod
    def _extract_json(text: str) -> Any:
        cleaned = re.sub(
            r"```(?:json)?|```",
            "",
            text.strip(),
            flags=re.IGNORECASE,
        )
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass

        raise TranslationError("Could not parse Gemini JSON response.")

    def _translate_resilient(
        self,
        labels: list[str],
        src_code: str,
        tgt_code: str,
        source_name: str,
        target_name: str,
    ) -> tuple[list[str], str]:
        cache: dict[str, str] = {}
        unique_labels: list[str] = []

        for label in labels:
            cleaned = label.strip()
            if self._is_non_translatable(cleaned):
                cache[cleaned] = cleaned
            elif cleaned not in cache and cleaned not in unique_labels:
                unique_labels.append(cleaned)

        if not unique_labels:
            return [cache.get(label.strip(), label.strip()) for label in labels], "none"

        errors = []

        try:
            translated = self._google_with_retry(unique_labels, src_code, tgt_code)
            cache.update(zip(unique_labels, translated))
            return [
                cache.get(label.strip(), label.strip()) for label in labels
            ], "google-translator"
        except Exception as exc:
            errors.append(f"Google: {exc}")

        try:
            translated = self._mymemory_batch(
                unique_labels, src_code, tgt_code, source_name, target_name
            )
            cache.update(zip(unique_labels, translated))
            return [
                cache.get(label.strip(), label.strip()) for label in labels
            ], "mymemory-translator"
        except Exception as exc:
            errors.append(f"MyMemory: {exc}")

        raise TranslationError(
            "All translation providers failed: " + " | ".join(errors)
        )

    @staticmethod
    def _google_with_retry(
        labels: list[str],
        src_code: str,
        tgt_code: str,
    ) -> list[str]:
        last_error: Exception | None = None

        for attempt in range(3):
            try:
                translator = GoogleTranslator(source=src_code, target=tgt_code)
                results = translator.translate_batch(labels)

                if (
                    not results
                    or len(results) != len(labels)
                    or any(not str(item or "").strip() for item in results)
                ):
                    raise TranslationError(
                        "Google returned incomplete translations."
                    )

                return [str(item).strip() for item in results]

            except Exception as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))

        raise TranslationError(str(last_error))

    def _mymemory_batch(
        self,
        labels: list[str],
        src_code: str,
        tgt_code: str,
        source_name: str,
        target_name: str,
    ) -> list[str]:
        source = self.MYMEMORY_NAMES.get(src_code.lower(), source_name.lower())
        target = self.MYMEMORY_NAMES.get(tgt_code.lower(), target_name.lower())

        translator = MyMemoryTranslator(source=source, target=target)
        results = translator.translate_batch(labels)

        if not results or len(results) != len(labels):
            raise TranslationError("MyMemory returned incomplete translations.")

        cleaned = [str(item or "").strip() for item in results]
        if any(not item for item in cleaned):
            raise TranslationError("MyMemory returned an empty translation.")

        return cleaned
