"""Domain glossary: entity lookup and placeholder protection for translation."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "glossary.json"


@dataclass(frozen=True)
class Term:
    type: str
    forms: dict[str, str]  # lang -> surface form
    aliases: tuple[tuple[str, str], ...] = ()  # (lang, inflected/variant surface) used for matching only


class Glossary:
    def __init__(self, terms: list[Term]):
        self.terms = terms

    @classmethod
    def load(cls, path: Path | str = DEFAULT_PATH) -> Glossary:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([
            Term(t["type"], {k: v for k, v in t.items() if k in ("en", "hi", "mr")},
                 tuple((lg, a) for lg, al in t.get("aliases", {}).items() for a in al))
            for t in raw["terms"]
        ])

    def find(self, text: str) -> list[tuple[Term, str, str]]:
        """Return (term, matched_lang, matched_surface) for glossary terms present in text (longest first)."""
        low = text.lower()
        hits: list[tuple[Term, str, str]] = []
        for t in self.terms:
            for lang, surf in [*t.forms.items(), *t.aliases]:
                if self._present(surf, low):
                    hits.append((t, lang, surf))
        hits.sort(key=lambda h: -len(h[2]))
        return hits

    @staticmethod
    def _present(surface: str, low_text: str) -> bool:
        """Latin terms need word boundaries ('rice' must not match inside 'price'); Indic terms match as
        substrings so that inflected forms (e.g. Marathi case endings) still resolve."""
        surf = surface.lower()
        if surf.isascii():
            return re.search(rf"(?<![a-z0-9]){re.escape(surf)}(?![a-z0-9])", low_text) is not None
        return surf in low_text

    def protect(self, text: str, src: str, tgt: str) -> tuple[str, dict[str, str]]:
        """Replace glossary terms with placeholders; map placeholder -> target-language form."""
        mapping: dict[str, str] = {}
        out = text
        for i, t in enumerate(self.terms):
            surf = t.forms.get(src)
            tgt_form = t.forms.get(tgt)
            if not surf or not tgt_form:
                continue
            pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(surf)}(?![A-Za-z0-9])" if surf.isascii() else re.escape(surf), re.IGNORECASE)
            if pat.search(out):
                ph = f"XTERM{i}X"
                out = pat.sub(ph, out)
                mapping[ph] = tgt_form
        return out, mapping

    @staticmethod
    def restore(text: str, mapping: dict[str, str]) -> str:
        for ph, form in mapping.items():
            text = text.replace(ph, form)
        return text
