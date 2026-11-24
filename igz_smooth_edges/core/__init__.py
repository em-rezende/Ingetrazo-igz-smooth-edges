# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — pure helpers (i18n, icons)."""

import json
import os

from PySide6.QtGui import QIcon, QPalette

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_ICONS_DIR = os.path.join(_PLUGIN_ROOT, "icons")
_I18N_DIR = os.path.join(_PLUGIN_ROOT, "i18n")

_SOURCE_LANG = "en"
_catalog: dict = {}
_catalog_cache: dict = {}
_active_lang = None


def _normalize_lang(lang: str | None) -> str:
    if not lang:
        return _SOURCE_LANG
    cleaned = str(lang).strip().replace("_", "-")
    lower = cleaned.lower()
    if lower in ("en", "en-us", "enus"):
        return "en"
    if lower in ("pt-br", "pt_br", "ptbr"):
        return "pt-BR"
    return cleaned


def _plugin_lang() -> str:
    try:
        from core.i18n import current_language
        return _normalize_lang(current_language())
    except Exception:
        return _SOURCE_LANG


def _load_catalog(lang: str) -> dict:
    if lang in _catalog_cache:
        return _catalog_cache[lang]
    catalog: dict = {}
    candidates = [lang]
    if "-" in lang:
        candidates.append(lang.split("-", 1)[0])
    for cand in candidates:
        path = os.path.join(_I18N_DIR, cand + ".json")
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                catalog = {
                    str(k): str(v)
                    for k, v in data.items()
                    if not str(k).startswith("_")
                }
                break
            except Exception:
                catalog = {}
    _catalog_cache[lang] = catalog
    return catalog


def tr(text: str, **kwargs) -> str:
    global _catalog, _active_lang
    lang = _plugin_lang()
    if lang != _active_lang:
        _active_lang = lang
        _catalog = {} if lang == _SOURCE_LANG else _load_catalog(lang)
    out = _catalog.get(text)
    if out is None:
        if lang == _SOURCE_LANG:
            out = text
        else:
            try:
                from core.i18n import tr as app_tr
                translated = app_tr(text)
                out = translated if translated else text
            except Exception:
                out = text
    if kwargs:
        try:
            out = out.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            try:
                out = text.format(**kwargs)
            except Exception:
                pass
    return out


def load_icon(base_name: str, window) -> QIcon:
    if not base_name or not os.path.isdir(_ICONS_DIR):
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]
    is_dark = True
    try:
        if window is not None:
            bg = window.palette().color(QPalette.Window)
            is_dark = bg.lightness() < 128
    except Exception:
        pass
    candidates = (
        [base_name + "_light.svg", base_name + ".svg"] if is_dark
        else [base_name + ".svg", base_name + "_light.svg"]
    )
    for name in candidates:
        path = os.path.join(_ICONS_DIR, name)
        if os.path.isfile(path):
            return QIcon(path)
    return QIcon()