# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — IngeTrazo plugin entry point.

  * Side panel via app.add_panel() (QWidget).
  * Toolbar with "Show Panel" and "Smooth Edges" actions.
  * Submenu under "Extensions" with "Show Panel" and "Smooth Edges".
"""

from __future__ import annotations

import importlib.util
import os
import sys
import types

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMainWindow, QMenu, QTabBar, QToolBar

_HERE = os.path.dirname(os.path.abspath(__file__))

KEY = "suavizar_arestas"
TITLE = "Smooth Edges"
VERSION = "1.0.4"

_EXTENSIONS_MENU_ALIASES = {
    "extensions",
    "extension",
    "extensiones",
    "erweiterungen",
    "estensioni",
    "extensões",
    "extensoes",
    "plugins",
    "plugin",
    "扩展",
    "拓展",
    "插件",
}


def _load_package(pkg_name, folder):
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]

    stub = types.ModuleType(pkg_name)
    stub.__path__ = [os.path.join(_HERE, folder)]
    sys.modules[pkg_name] = stub

    init_path = os.path.join(_HERE, folder, "__init__.py")
    if os.path.isfile(init_path):
        spec = importlib.util.spec_from_file_location(pkg_name, init_path)
        pkg = importlib.util.module_from_spec(spec)
        pkg.__path__ = stub.__path__
        sys.modules[pkg_name] = pkg
        spec.loader.exec_module(pkg)
        return pkg

    return stub


_load_package("_suavizar_core", "core")
_load_package("_suavizar_tools", "tools")

from _suavizar_core import load_icon, tr          # noqa: E402
from _suavizar_core.panel import make_panel       # noqa: E402
from _suavizar_tools import ALL as TOOLS          # noqa: E402


def _resolver_run_suavizar():
    for key in ("suavizar", "soften_edges"):
        tool_mod = TOOLS.get(key)
        if tool_mod is not None and hasattr(tool_mod, "run"):
            return tool_mod.run

    for mod_name in (
        "_suavizar_tools.soften_edges",
        "tools.soften_edges",
        "_suavizar_tools.suavizar",
        "tools.suavizar",
    ):
        mod = sys.modules.get(mod_name)
        if mod is not None and hasattr(mod, "run"):
            return mod.run

    soften_path = os.path.join(_HERE, "tools", "soften_edges.py")
    if os.path.isfile(soften_path):
        spec = importlib.util.spec_from_file_location("_suavizar_tools.soften_edges", soften_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_suavizar_tools.soften_edges"] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "run"):
            return mod.run

    return None


def _make_theme_watch_class():
    from PySide6.QtCore import QObject

    class _ThemeWatch(QObject):
        def __init__(self, actions, refresh):
            super().__init__()
            self._actions = actions
            self._refresh = refresh

        def eventFilter(self, obj, event):  # noqa: N802
            if event.type() in (
                QEvent.PaletteChange,
                QEvent.ApplicationPaletteChange,
                QEvent.StyleChange,
            ):
                try:
                    self._refresh(self._actions)
                except Exception:
                    pass
            return False

    return _ThemeWatch


def _refresh_icons(window, actions):
    for action, icon_name in actions:
        try:
            action.setIcon(load_icon(icon_name, window))
        except Exception:
            pass


def _normalize_menu_label(label: str | None) -> str:
    return (label or "").replace("&", "").strip().lower()


def _find_or_create_extensions_menu(window):
    menu_bar = getattr(window, "menuBar", None)
    if not callable(menu_bar):
        return None
    bar = menu_bar()
    if bar is None:
        return None

    known_labels = set(_EXTENSIONS_MENU_ALIASES)
    translated_ext = _normalize_menu_label(tr("Extensions"))
    if translated_ext:
        known_labels.add(translated_ext)

    for act in bar.actions():
        m = act.menu()
        if m is not None:
            candidates = {
                _normalize_menu_label(act.text()),
                _normalize_menu_label(m.title()),
                _normalize_menu_label(m.objectName()),
            }
            if any(c in known_labels for c in candidates if c):
                return m

    ext_menu = QMenu(tr("Extensions"), bar)
    bar.addMenu(ext_menu)
    return ext_menu


def _criar_submenu_plugin(app, window, submenu_title: str):
    ext_menu = _find_or_create_extensions_menu(window)
    if ext_menu is not None:
        target = _normalize_menu_label(submenu_title)
        raw_target = _normalize_menu_label(TITLE)
        for act in ext_menu.actions():
            m = act.menu()
            if m is not None:
                labels = {
                    _normalize_menu_label(act.text()),
                    _normalize_menu_label(m.title()),
                }
                if target in labels or raw_target in labels:
                    return m
        sub = QMenu(submenu_title, ext_menu)
        ext_menu.addMenu(sub)
        return sub

    add_menu = getattr(app, "add_menu", None)
    if callable(add_menu):
        try:
            return add_menu(submenu_title)
        except Exception:
            return None
    return None


_PANEL_DOCK = None
_TOOLBAR = None


def _criar_ou_registrar_toolbar(app, window, title: str):
    object_name = f"toolbar_{KEY}"

    for attr in ("add_toolbar", "addToolBar"):
        fn = getattr(app, attr, None)
        if callable(fn):
            try:
                tb = fn(title, name=KEY)
                if isinstance(tb, QToolBar):
                    tb.setObjectName(object_name)
                    tb.setVisible(True)
                    return tb
            except TypeError:
                try:
                    tb = fn(title)
                    if isinstance(tb, QToolBar):
                        tb.setObjectName(object_name)
                        tb.setVisible(True)
                        return tb
                except Exception:
                    pass
            except Exception:
                pass

    if isinstance(window, QMainWindow):
        existing = window.findChild(QToolBar, object_name)
        if existing is not None:
            existing.setWindowTitle(title)
            existing.setVisible(True)
            return existing

        tb = QToolBar(title, window)
        tb.setObjectName(object_name)
        tb.setMovable(True)
        tb.setFloatable(True)
        if hasattr(window, "iconSize") and window.iconSize().isValid():
            tb.setIconSize(window.iconSize())
        window.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)
        tb.setVisible(True)
        return tb

    return None


def _bring_dock_to_front(window, dock):
    if dock is None:
        return
    try:
        siblings = dock.tabifiedDockWidgets()
    except Exception:
        siblings = []
    try:
        for sib in siblings:
            sib.lower()
    except Exception:
        pass
    try:
        dock.setVisible(True)
    except Exception:
        pass
    try:
        dock.raise_()
    except Exception:
        pass

    if siblings and window is not None:
        try:
            title = dock.windowTitle()
            for tb in window.findChildren(QTabBar):
                for i in range(tb.count()):
                    if tb.tabText(i) == title:
                        tb.setCurrentIndex(i)
                        return
        except Exception:
            pass


def _dock_is_front(window, dock):
    if dock is None:
        return False
    try:
        if not dock.isVisible():
            return False
    except Exception:
        return False
    try:
        siblings = dock.tabifiedDockWidgets()
    except Exception:
        siblings = []
    if not siblings:
        return True
    if window is not None:
        try:
            title = dock.windowTitle()
            for tb in window.findChildren(QTabBar):
                for i in range(tb.count()):
                    if tb.tabText(i) == title:
                        return tb.currentIndex() == i
        except Exception:
            pass
    return False


def _obter_parametros_painel(app) -> dict:
    panel = getattr(app, "_suavizar_panel", None)
    if panel is not None and hasattr(panel, "parametros"):
        try:
            params = panel.parametros()
            if isinstance(params, dict):
                return dict(params)
        except Exception:
            pass
    return {
        "angulo": 20.0,
        "hide_edges": False,
        "soften_coplanar": False,
    }


def setup(app) -> None:
    global _PANEL_DOCK, _TOOLBAR

    window = getattr(app, "window", None)
    plugin_submenu = _criar_submenu_plugin(app, window, tr(TITLE))

    panel = None
    dock = None
    suavizar_run = _resolver_run_suavizar()

    try:
        panel = make_panel(app, window)
        setattr(app, "_suavizar_panel", panel)
        print(f"[{KEY}] panel widget created: {type(panel).__name__}")

        if callable(suavizar_run):
            panel.executar_requisitado.connect(
                lambda params, fn=suavizar_run: fn(app, params, preview=False))
            panel.preview_requisitado.connect(
                lambda params, fn=suavizar_run: fn(app, params, preview=True))

        add_panel = getattr(app, "add_panel", None)
        if callable(add_panel):
            dock = add_panel(tr(TITLE), panel, name=KEY, stretch=1)
            _PANEL_DOCK = dock
            print(f"[{KEY}] panel registered: {type(dock).__name__}")

            try:
                set_icon = getattr(app, "_set_panel_icon", None)
                icon = load_icon("smooth_edges", window)
                if callable(set_icon) and not icon.isNull():
                    set_icon(dock, icon)
                elif hasattr(dock, "setWindowIcon") and not icon.isNull():
                    dock.setWindowIcon(icon)
            except Exception as exc:
                print(f"[{KEY}] failed to apply panel tab icon: {exc}")
        else:
            print(f"[{KEY}] app.add_panel unavailable.")
    except Exception as exc:
        print(f"[{KEY}] could not create panel: {exc}")
        import traceback
        traceback.print_exc()

    panel_icon_name = "show_panel"
    smooth_icon_name = "smooth_edges"
    actions_for_theme = []

    icon_show_panel = load_icon(panel_icon_name, window)
    action_show_panel = QAction(icon_show_panel, tr("Show Panel"), window)
    action_show_panel.setToolTip(
        tr("Show or hide the Smooth Edges panel."))
    action_show_panel.setCheckable(True)
    try:
        action_show_panel.setChecked(
            _PANEL_DOCK.isVisible() if _PANEL_DOCK is not None else True)
    except Exception:
        action_show_panel.setChecked(True)

    def _toggle_or_show_panel(_checked=False):
        try:
            d = _PANEL_DOCK
            if d is None:
                return
            if _dock_is_front(window, d):
                d.hide()
                return
            _bring_dock_to_front(window, d)
            try:
                w = d.widget()
                if w is not None:
                    w.setFocus()
            except Exception:
                pass
            try:
                if window is not None:
                    window.raise_()
                    window.activateWindow()
            except Exception:
                pass
        except Exception as exc:
            print(f"[{KEY}] _toggle_or_show_panel failed: {exc}")

    action_show_panel.triggered.connect(_toggle_or_show_panel)

    if _PANEL_DOCK is not None:
        try:
            _PANEL_DOCK.visibilityChanged.connect(
                action_show_panel.setChecked)
        except Exception:
            pass

    icon_smooth_edges = load_icon(smooth_icon_name, window)
    action_smooth_edges = QAction(icon_smooth_edges, tr("Smooth Edges"), window)
    action_smooth_edges.setToolTip(
        tr("Apply smoothing using the panel settings."))
    action_smooth_edges.setEnabled(callable(suavizar_run))

    def _apply_smooth_edges(_checked=False):
        if not callable(suavizar_run):
            print(f"[{KEY}] soften_edges.run unavailable.")
            return
        try:
            params = _obter_parametros_painel(app)
            suavizar_run(app, params, preview=False)
        except Exception as exc:
            print(f"[{KEY}] _apply_smooth_edges failed: {exc}")
            import traceback
            traceback.print_exc()

    action_smooth_edges.triggered.connect(_apply_smooth_edges)

    toolbar = _criar_ou_registrar_toolbar(app, window, tr(TITLE))
    if toolbar is not None:
        _TOOLBAR = toolbar
        setattr(app, "_suavizar_toolbar", toolbar)
        toolbar.addAction(action_show_panel)
        toolbar.addAction(action_smooth_edges)
        if hasattr(toolbar, "toggleViewAction"):
            toggle_tb_action = toolbar.toggleViewAction()
            toggle_tb_action.setText(tr("Smooth Edges"))
            if plugin_submenu is not None:
                plugin_submenu.addSeparator()
                plugin_submenu.addAction(toggle_tb_action)
        print(f"[{KEY}] toolbar registered: {toolbar.objectName()}")
    else:
        print(f"[{KEY}] could not create toolbar (window/app unsupported).")

    if plugin_submenu is not None:
        plugin_submenu.addAction(action_show_panel)
        plugin_submenu.addAction(action_smooth_edges)

    actions_for_theme.append((action_show_panel, panel_icon_name))
    actions_for_theme.append((action_smooth_edges, smooth_icon_name))

    if window is not None:
        try:
            Watch = _make_theme_watch_class()
            watch = Watch(actions_for_theme,
                          lambda acts: _refresh_icons(window, acts))
            window.installEventFilter(watch)
            setattr(window, "_suavizar_watch", watch)
        except Exception:
            pass