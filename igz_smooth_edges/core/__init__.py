# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — pure helpers (i18n, icons)."""

import json
import os

from PySide6.QtCore import QByteArray, QRect, Qt
from PySide6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_ICONS_DIR = os.path.join(_PLUGIN_ROOT, "icons")
_I18N_DIR = os.path.join(_PLUGIN_ROOT, "i18n")

_SOURCE_LANG = "en"
_catalog: dict = {}
_catalog_cache: dict = {}
_active_lang = None

_svg_cache: dict[str, str] = {}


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


def _theme_ink(window=None) -> QColor:
    try:
        from views.theme import icon_ink
        c = icon_ink()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    try:
        if window is not None:
            c = window.palette().color(QPalette.ColorRole.WindowText)
            if isinstance(c, QColor) and c.isValid():
                return c
    except Exception:
        pass
    try:
        app = QApplication.instance()
        if app is not None:
            return app.palette().color(QPalette.ColorRole.WindowText)
    except Exception:
        pass
    return QColor(40, 44, 52)


def _theme_accent() -> QColor:
    try:
        from views.theme import accent_color
        c = accent_color()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    return QColor(232, 116, 42)


def _read_svg(path: str) -> str:
    if path in _svg_cache:
        return _svg_cache[path]
    try:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
    except Exception:
        text = ""
    _svg_cache[path] = text
    return text


def _tinted_svg_bytes(path: str, window=None, color_override: QColor | None = None) -> bytes:
    text = _read_svg(path)
    if not text:
        return b""
    ink = color_override.name() if color_override is not None else _theme_ink(window).name()
    accent = _theme_accent().name()
    return (
        text
        .replace("currentColor", ink)
        .replace("__ACCENT__", accent)
        .replace("var(--accent)", accent)
        .replace("var(--icon-accent)", accent)
    ).encode("utf-8")


def _renderer_for(path: str, window=None, color_override: QColor | None = None) -> QSvgRenderer:
    data = _tinted_svg_bytes(path, window=window, color_override=color_override)
    return QSvgRenderer(QByteArray(data)) if data else QSvgRenderer()


class _SvgThemeEngine(QIconEngine):
    def __init__(self, svg_path: str, window=None, color_override: QColor | None = None) -> None:
        super().__init__()
        self._path = svg_path
        self._window = window
        self._color_override = color_override

    def clone(self):
        return _SvgThemeEngine(self._path, self._window, self._color_override)

    def key(self):
        if self._color_override is not None:
            return f"igz_smooth_edges:{self._path}:override:{self._color_override.name()}"
        return (
            f"igz_smooth_edges:{self._path}:"
            f"{_theme_ink(self._window).name()}:{_theme_accent().name()}"
        )

    def paint(self, painter, rect, mode, state):
        renderer = _renderer_for(self._path, window=self._window, color_override=self._color_override)
        if not renderer.isValid():
            return
        painter.save()
        if mode == QIcon.Disabled:
            painter.setOpacity(painter.opacity() * 0.35)
        painter.setRenderHint(QPainter.Antialiasing, True)
        renderer.render(painter, rect)
        painter.restore()

    def pixmap(self, size, mode, state):
        pm = QPixmap(size)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        self.paint(painter, QRect(0, 0, size.width(), size.height()), mode, state)
        painter.end()
        return pm


def load_icon(base_name: str, window=None, color_override: QColor | None = None) -> QIcon:
    if not base_name or not os.path.isdir(_ICONS_DIR):
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]
    path = os.path.join(_ICONS_DIR, base_name + ".svg")
    if not os.path.isfile(path):
        return QIcon()
    renderer = _renderer_for(path, window=window, color_override=color_override)
    if not renderer.isValid():
        return QIcon()
    return QIcon(_SvgThemeEngine(path, window=window, color_override=color_override))