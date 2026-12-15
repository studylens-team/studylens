"""Every reply the tutor speaks exists in English and French, with the same placeholders, so switching
the language in the settings can never raise a KeyError or leave a "{mistake}" unfilled."""

import re

from backend.harness import wording

_PLACEHOLDER = re.compile(r"\{(\w+)")


def _pairs(en, fr, path=""):
    if isinstance(en, dict):
        assert set(en) == set(fr), f"{path}: keys differ: {sorted(set(en) ^ set(fr))}"
        for key in en:
            yield from _pairs(en[key], fr[key], f"{path}.{key}")
    elif isinstance(en, (list, tuple)):
        assert len(en) == len(fr), f"{path}: {len(en)} English variants, {len(fr)} French"
        for i, (a, b) in enumerate(zip(en, fr)):
            yield from _pairs(a, b, f"{path}[{i}]")
    else:
        yield path, en, fr


def test_both_languages_have_the_same_texts_and_placeholders():
    pairs = list(_pairs(wording.TEXTS["en"], wording.TEXTS["fr"]))
    assert pairs
    for path, en, fr in pairs:
        assert isinstance(en, str) and isinstance(fr, str), path
        assert set(_PLACEHOLDER.findall(en)) == set(_PLACEHOLDER.findall(fr)), path
        assert en.strip() and fr.strip(), f"{path} is empty"


def test_every_text_formats_in_both_languages():
    for lang in ("en", "fr"):
        token = wording.LANG.set(lang)
        try:
            for key, value in wording.TEXTS[lang].items():
                if isinstance(value, str):
                    names = set(_PLACEHOLDER.findall(value))
                    out = wording.t(key, **{n: "X" for n in names})
                    assert "{" not in out, (lang, key, out)
        finally:
            wording.LANG.reset(token)
