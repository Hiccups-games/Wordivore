"""Builds Wordivore's Spanish and Portuguese word lists from their dictionaries.

  es: RLA-ES (es_ES.dic + es_ES.aff), used under MPL-1.1
  pt: VERO, Brazilian Portuguese (pt_BR.dic + pt_BR.aff), used under the MPL

The Hunspell rules are expanded into full words. Upper case, accents and
diacritics removed, only words of 2 to 30 letters A-Z kept. Entries written
with a capital letter (names, acronyms) and words without a vowel (unit symbols
and abbreviations) are left out.

Usage (Python 3, from the root of this repository):
  python tools/build_word_lists.py es word-lists/sources/es es.txt
  python tools/build_word_lists.py pt word-lists/sources/pt pt.txt
"""

from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

MIN_LENGTH = 2
MAX_LENGTH = 30  # the grid has 30 cells
VALID = re.compile(r"^[A-Z]{%d,%d}$" % (MIN_LENGTH, MAX_LENGTH))
# Spanish and Italian words always contain a vowel; entries without one are
# abbreviations or unit symbols (KM, KG, CM, SR, VS).
HAS_VOWEL = re.compile(r"[AEIOUY]")


def is_valid(word: str) -> bool:
    return VALID.match(word) is not None and HAS_VOWEL.search(word) is not None


# Letters NFD doesn't decompose, written out (STRASSE, COEUR).
EXPANDED_LETTERS = {"ß": "ss", "ẞ": "SS", "œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE"}


def normalise(word: str) -> str:
    """Uppercase without diacritics (ESPANA, NINO, CITTA, STRASSE, COEUR)."""
    for letter, replacement in EXPANDED_LETTERS.items():
        word = word.replace(letter, replacement)
    decomposed = unicodedata.normalize("NFD", word)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.upper()


# --- Hunspell expansion --------------------------------------------------------

@dataclass
class AffixRule:
    strip: str
    add: str
    condition: re.Pattern
    continuation: list[str]


@dataclass
class AffixClass:
    is_suffix: bool
    cross_product: bool
    rules: list[AffixRule] = field(default_factory=list)


def _condition(text: str, is_suffix: bool) -> re.Pattern:
    if text == ".":
        return re.compile("")
    return re.compile(text + "$" if is_suffix else "^" + text)


@dataclass
class Affixes:
    classes: dict[str, AffixClass]
    flag_mode: str  # "char" (one character per flag), "long" (two) or "num"
    encoding: str

    def split_flags(self, text: str) -> list[str]:
        if self.flag_mode == "long":
            return [text[i:i + 2] for i in range(0, len(text), 2)]
        if self.flag_mode == "num":
            return [f for f in text.split(",") if f]
        return list(text)


def read_affixes(path: Path) -> Affixes:
    """Reads SFX/PFX classes: strip/add/condition and continuation classes,
    with the file's SET encoding and FLAG type. Compounding and other options
    are ignored: only the plain forms of each stem are needed here."""
    raw = path.read_bytes()
    encoding = "utf-8"
    flag_mode = "char"
    for line in raw.decode("latin-1").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "SET":
            encoding = {"ISO8859-1": "latin-1", "ISO8859-15": "iso8859-15"}.get(parts[1], parts[1].lower())
        elif len(parts) >= 2 and parts[0] == "FLAG":
            flag_mode = {"long": "long", "num": "num"}.get(parts[1], "char")
    affixes = Affixes({}, flag_mode, encoding)
    classes = affixes.classes
    for line in raw.decode(encoding).splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0] not in ("SFX", "PFX"):
            continue
        kind, flag = parts[0], parts[1]
        if flag not in classes:
            # Header: SFX <flag> <Y|N> <count>
            classes[flag] = AffixClass(kind == "SFX", parts[2] == "Y")
            continue
        strip = "" if parts[2] == "0" else parts[2]
        add, _, continuation = parts[3].partition("/")
        add = "" if add == "0" else add
        condition = parts[4] if len(parts) > 4 else "."
        affix = classes[flag]
        try:
            pattern = _condition(condition, affix.is_suffix)
        except re.error:
            continue  # a condition Python can't read: skip that rule
        affix.rules.append(AffixRule(strip, add, pattern, affixes.split_flags(continuation)))
    return affixes


def _apply(word: str, affix: AffixClass, rule: AffixRule) -> str | None:
    if affix.is_suffix:
        if not rule.condition.search(word) or not word.endswith(rule.strip):
            return None
        return word[: len(word) - len(rule.strip)] + rule.add
    if not rule.condition.search(word) or not word.startswith(rule.strip):
        return None
    return rule.add + word[len(rule.strip):]


def expand(stem: str, flags: list[str], classes: dict[str, AffixClass]) -> set[str]:
    """All forms of a stem (Hunspell semantics, as used by es_ES): the stem,
    each suffix, a second suffix from a suffix's continuation classes, each
    prefix, and prefix + suffix when both allow cross products."""
    forms = {stem}
    suffixed: list[tuple[str, bool]] = []  # (form, cross product allowed)
    for flag in flags:
        affix = classes.get(flag)
        if affix is None or not affix.is_suffix:
            continue
        for rule in affix.rules:
            once = _apply(stem, affix, rule)
            if once is None:
                continue
            forms.add(once)
            suffixed.append((once, affix.cross_product))
            for second_flag in rule.continuation:
                second = classes.get(second_flag)
                if second is None or not second.is_suffix:
                    continue
                for second_rule in second.rules:
                    twice = _apply(once, second, second_rule)
                    if twice is not None:
                        forms.add(twice)
    for flag in flags:
        affix = classes.get(flag)
        if affix is None or affix.is_suffix:
            continue
        for rule in affix.rules:
            prefixed = _apply(stem, affix, rule)
            if prefixed is not None:
                forms.add(prefixed)
            if not affix.cross_product:
                continue
            for form, cross in suffixed:
                if cross:
                    both = _apply(form, affix, rule)
                    if both is not None:
                        forms.add(both)
    return forms


def read_dictionary(path: Path, affixes: Affixes) -> list[tuple[str, list[str]]]:
    """(stem, flags) of each .dic entry; the first line (count) and any
    morphological fields after the entry are skipped."""
    entries: list[tuple[str, list[str]]] = []
    for line in path.read_bytes().decode(affixes.encoding).splitlines()[1:]:
        fields = line.split()
        if not fields:
            continue
        stem, _, flags = fields[0].partition("/")
        entries.append((stem, affixes.split_flags(flags)))
    return entries


def _forbidden_flag(aff: Path) -> str | None:
    """The FORBIDDENWORD flag of an affix file: entries carrying it are
    misspellings the dictionary rejects on purpose (pt_BR: AGUE, KG)."""
    for line in aff.read_bytes().decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "FORBIDDENWORD":
            return parts[1]
    return None


def build_hunspell(dic: Path, aff: Path) -> tuple[set[str], dict[str, int]]:
    """All forms of a Hunspell dictionary's lowercase stems (es_ES, pt_BR)."""
    affixes = read_affixes(aff)
    classes = affixes.classes
    forbidden = _forbidden_flag(aff)
    words: set[str] = set()
    stats = {"stems": 0, "capitalised stems skipped": 0, "forbidden stems skipped": 0,
             "forms": 0, "forms rejected (not A-Z, no vowel)": 0}
    lines = dic.read_text(encoding="utf-8-sig").splitlines()[1:]
    for line in lines:
        fields = line.split()  # morphological fields follow a tab
        if not fields:
            continue
        stem, _, flag_text = fields[0].partition("/")
        flags = affixes.split_flags(flag_text)
        stats["stems"] += 1
        if stem[:1].isupper():
            stats["capitalised stems skipped"] += 1  # names, places, acronyms
            continue
        if forbidden is not None and forbidden in flags:
            stats["forbidden stems skipped"] += 1
            continue
        for form in expand(stem, flags, classes):
            stats["forms"] += 1
            word = normalise(form)
            if is_valid(word):
                words.add(word)
            else:
                stats["forms rejected (not A-Z, no vowel)"] += 1
    return words, stats


def build_spanish(source: Path) -> tuple[set[str], dict[str, int]]:
    return build_hunspell(source / "es_ES.dic", source / "es_ES.aff")


def build_portuguese(source: Path) -> tuple[set[str], dict[str, int]]:
    """pt_BR (VERO, LibreOffice), used under MPL (dual LGPL-3 / MPL)."""
    return build_hunspell(source / "pt_BR.dic", source / "pt_BR.aff")


def main() -> None:
    builders = {"es": build_spanish, "pt": build_portuguese}
    if len(sys.argv) != 4 or sys.argv[1] not in builders:
        sys.exit(__doc__)
    words, stats = builders[sys.argv[1]](Path(sys.argv[2]))
    Path(sys.argv[3]).write_text("\n".join(sorted(words)) + "\n", encoding="ascii", newline="\n")
    for key, value in stats.items():
        print(f"{key}: {value}")
    print(f"words written: {len(words)} -> {sys.argv[3]}")


if __name__ == "__main__":
    main()
