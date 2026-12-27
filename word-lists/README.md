# Word lists

One word per line, upper case, A-Z only. These are the lists the game uses.

| File | Derived from | Licence of the list |
|---|---|---|
| `es.txt` | [RLA-ES](https://github.com/sbosio/rla-es), by Santiago Bosio and contributors | Mozilla Public License 1.1 |
| `pt.txt` | VERO (Brazilian Portuguese), by Raimundo Santos Moura and team | Mozilla Public License 1.1 |
| `it.txt` | [Morph-it! 0.4.8](https://docs.sslmit.unibo.it/doku.php?id=resources:morph-it), by Marco Baroni and Eros Zanchetta | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) and GNU LGPL 2.1 |
| `hints/*.txt` | [FrequencyWords](https://github.com/hermitdave/FrequencyWords), by Hermit Dave (OpenSubtitles 2018) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

The full MPL and LGPL texts are in `sources/es/MPL-1.1.txt` and `sources/it/lgpl.txt`. The original
dictionaries, unchanged, are in `sources/`, with their own readmes and licences.

## Changes

- **Spanish** (2026-11-16) and **Portuguese** (2026-12-19): the dictionary's rules expanded into full
  words; names, acronyms and words without a vowel left out; accents removed; upper case. Built by
  `tools/build_word_lists.py`.
- **Italian** (2026-11-16, last changed 2026-12-20): proper nouns left out; words from the game's own
  older list added; a few foreign words removed; accents removed; upper case.
- **Hints**: only the 20,000 most frequent words that are also in the game's lists, 2 to 8 letters;
  accents removed; upper case.

## Notice for `es.txt` and `pt.txt`

The contents of these files are subject to the Mozilla Public License Version 1.1 (the "License"); you
may not use these files except in compliance with the License. You may obtain a copy of the License at
https://www.mozilla.org/MPL/1.1/

Software distributed under the License is distributed on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND,
either express or implied. See the License for the specific language governing rights and limitations
under the License.

The Original Code of `es.txt` is RLA-ES; its Initial Developer is Santiago Bosio. The Original Code of
`pt.txt` is VERO; its Initial Developer is Raimundo Santos Moura. Contributor: Studio Hiccups.
