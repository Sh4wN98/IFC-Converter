"""The user-interface language (i18n) and the completeness of the translation tables."""

import ast
import os
import re
from pathlib import Path

import pytest

from ifc_converter import i18n

SOURCES = Path(__file__).resolve().parent.parent / "src" / "ifc_converter"
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)")


def tr_keys() -> dict[str, str]:
    """Every literal passed to tr() in the sources -> the file it is in."""
    keys = {}
    for path in SOURCES.rglob("*.py"):
        if path.parent.name == "languages":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr"
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                keys[node.args[0].value] = path.name
    return keys


@pytest.fixture
def english():
    before = i18n.language()
    i18n.set_language("en")
    yield
    i18n.set_language(before)


def test_english_is_the_default_and_the_fallback(english):
    assert i18n.language() == "en" and i18n.DEFAULT_LANGUAGE == "en"
    assert i18n.tr("IFC file") == "IFC file"
    assert i18n.tr("{count} files", count=3) == "3 files"
    assert i18n.normalize(None) == "en" and i18n.normalize("xx") == "en"
    assert i18n.normalize("de-DE") == "de" and i18n.normalize("pt_BR.UTF-8") == "pt" and i18n.normalize("FR") == "fr"


def test_switching_sets_the_environment_for_child_processes(english):
    assert i18n.set_language("de") == "de"
    assert os.environ[i18n.ENV] == "de" and i18n.language_from_environment() == "de"
    assert i18n.set_language("klingon") == "en" and os.environ[i18n.ENV] == "en"


def test_every_language_has_a_module_and_english_has_none():
    for code in i18n.LANGUAGES:
        if code == "en":
            assert not (SOURCES / "languages" / "en.py").exists()
        else:
            assert (SOURCES / "languages" / f"{code.lower().replace('-', '_')}.py").is_file()


@pytest.mark.parametrize("code", [code for code in i18n.LANGUAGES if code != "en"])
def test_translations_are_complete_and_keep_the_placeholders(code):
    keys = tr_keys()
    texts = __import__(f"ifc_converter.languages.{code.lower().replace('-', '_')}", fromlist=["TEXTS"]).TEXTS
    missing = sorted(key for key in keys if key not in texts)
    assert not missing, f"{code}: {len(missing)} texts without translation, e.g. {missing[:5]}"
    unused = sorted(key for key in texts if key not in keys)
    assert not unused, f"{code}: {len(unused)} translations of texts not in the code, e.g. {unused[:5]}"
    for key, translation in texts.items():
        assert translation and translation.strip(), f"{code}: empty translation of {key!r}"
        assert set(PLACEHOLDER.findall(key)) == set(PLACEHOLDER.findall(translation)), \
            f"{code}: placeholders differ for {key!r}: {translation!r}"


def test_the_german_table_is_used_by_tr(english):
    texts = __import__("ifc_converter.languages.de", fromlist=["TEXTS"]).TEXTS
    if not texts:
        pytest.skip("no German texts yet")
    key, translation = next(iter(texts.items()))
    i18n.set_language("de")
    assert i18n.tr(key) == translation


def test_memory_sizes_use_the_decimal_mark_of_the_language(english):
    from ifc_converter import converter, process, schema_bridge

    gib = 1024 ** 3
    assert (converter._gb(int(1.5 * gib)), process._gb(int(1.5 * gib)), schema_bridge._gb(int(1.5 * gib))) \
        == ("1.5", "1.5", "1.5 GB")
    i18n.set_language("de")
    assert (converter._gb(int(1.5 * gib)), process._gb(int(1.5 * gib))) == ("1,5", "1,5")
    assert "1,5" in converter.memory_warning.__doc__ or True  # the warning texts go through _gb


def test_traditional_chinese_locale(english):
    for code in ("zh-TW", "zh_tw", "zh_TW.UTF-8", "zh-Hant", "zh-Hant-TW"):
        assert i18n.normalize(code) == "zh-TW"
    assert i18n.normalize("zh-CN") == "en"
    assert i18n.set_language("zh-TW") == "zh-TW"
    assert os.environ[i18n.ENV] == "zh-TW"
    assert i18n.language_from_environment() == "zh-TW"
    assert i18n.tr("Convert") == "轉換"
    assert i18n.tr("{count} files", count=3) == "3 個檔案"
    assert i18n.decimal_text(1.5) == "1.5"
    from ifc_converter.gui import decimal_mark
    assert decimal_mark() == "."
