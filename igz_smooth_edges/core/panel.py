# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — side panel widget (QWidget).

Compact tray-style layout:
  • Angle slider (0–180°) + synchronized QSpinBox.
  • Toggle "Hide softened edges".
  • Toggle "Soften coplanar".
  • Status label showing affected edge count.
"""

from __future__ import annotations

from PySide6.QtCore import QSettings, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from _suavizar_core import load_icon, tr

_SETTINGS_PREFIX = "plugins/suavizar_arestas/panel"


class SuavizarArestasPanel(QWidget):
    """Side panel widget for the plugin.

    Public signals:
        executar_requisitado(dict) — transactional commit (undo) of params.
        preview_requisitado(dict)  — real-time preview update (no undo).
    """

    executar_requisitado = Signal(dict)
    preview_requisitado = Signal(dict)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._window = parent
        self._settings = QSettings()
        self._restoring = False

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(60)
        self._preview_timer.timeout.connect(self._flush_preview)

        self.setObjectName("SuavizarArestasPanel")
        self.setWindowTitle(tr("Smooth Edges"))
        self.setMinimumWidth(220)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

        self._build_ui()
        self._wire_signals()
        self._restore_state()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- Header ---------------------------------------------------
        header = QHBoxLayout()
        header.setSpacing(6)

        icon_label = QLabel(self)
        icon = load_icon("smooth_edges", self._window)
        if not icon.isNull():
            icon_label.setPixmap(icon.pixmap(20, 20))
        header.addWidget(icon_label)

        title = QLabel(f"<b>{tr('Smooth Edges')}</b>", self)
        header.addWidget(title, 1)
        root.addLayout(header)

        line = QFrame(self)
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        root.addWidget(line)

        # --- Group: Angle ---------------------------------------------
        grp = QGroupBox(tr("Smoothing Angle"), self)
        grp_layout = QVBoxLayout(grp)
        grp_layout.setContentsMargins(6, 6, 6, 6)
        grp_layout.setSpacing(6)

        self.slider_angulo = QSlider(Qt.Horizontal, grp)
        self.slider_angulo.setRange(0, 180)
        self.slider_angulo.setValue(90)
        self.slider_angulo.setTickPosition(QSlider.TicksBelow)
        self.slider_angulo.setTickInterval(30)
        self.slider_angulo.setSingleStep(1)

        self.spin_angulo = QSpinBox(grp)
        self.spin_angulo.setRange(0, 180)
        self.spin_angulo.setValue(90)
        self.spin_angulo.setSuffix("°")
        self.spin_angulo.setFixedWidth(70)

        row_ang = QHBoxLayout()
        row_ang.setSpacing(6)
        row_ang.addWidget(self.slider_angulo, 1)
        row_ang.addWidget(self.spin_angulo)
        grp_layout.addLayout(row_ang)

        root.addWidget(grp)

        # --- Group: Options -------------------------------------------
        grp_op = QGroupBox(tr("Options"), self)
        op_layout = QVBoxLayout(grp_op)
        op_layout.setContentsMargins(6, 6, 6, 6)
        op_layout.setSpacing(4)

        self.chk_ocultar_arestas = QCheckBox(
            tr("Hide softened edges"), grp_op)
        self.chk_ocultar_arestas.setChecked(False)
        self.chk_ocultar_arestas.setToolTip(
            tr("Marks softened edges as hidden in the mesh, "
               "displaying them only along silhouettes relative to the camera."))
        op_layout.addWidget(self.chk_ocultar_arestas)

        self.chk_coplanares = QCheckBox(
            tr("Soften coplanar"), grp_op)
        self.chk_coplanares.setChecked(False)
        self.chk_coplanares.setToolTip(
            tr("Softens edges between nearly coplanar adjacent faces "
               "(angle < 1°), regardless of the angle limit."))
        op_layout.addWidget(self.chk_coplanares)

        root.addWidget(grp_op)

        # --- Selection feedback -----------------------------------------
        self.lbl_feedback = QLabel(
            tr("Select faces, edges, or groups in the viewport."), self)
        self.lbl_feedback.setWordWrap(True)
        self.lbl_feedback.setStyleSheet(
            "color: #888; font-style: italic; padding: 2px;")
        root.addWidget(self.lbl_feedback)

        root.addStretch(1)

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    def _wire_signals(self):
        self.slider_angulo.valueChanged.connect(self._on_slider_changed)
        self.spin_angulo.valueChanged.connect(self._on_spin_changed)

        # Real-time preview (no undo) while dragging.
        self.slider_angulo.valueChanged.connect(self._schedule_preview)
        self.chk_ocultar_arestas.toggled.connect(self._schedule_preview)
        self.chk_coplanares.toggled.connect(self._schedule_preview)

        # Transactional commit on slider release or option toggle.
        self.slider_angulo.sliderReleased.connect(self._emit_execute)
        self.chk_ocultar_arestas.toggled.connect(self._emit_execute)
        self.chk_coplanares.toggled.connect(self._emit_execute)

        # Persistence.
        self.slider_angulo.sliderReleased.connect(self._save_state)
        self.spin_angulo.valueChanged.connect(self._save_state)
        self.chk_ocultar_arestas.toggled.connect(self._save_state)
        self.chk_coplanares.toggled.connect(self._save_state)

    def _on_slider_changed(self, val):
        self.spin_angulo.blockSignals(True)
        self.spin_angulo.setValue(val)
        self.spin_angulo.blockSignals(False)

    def _on_spin_changed(self, val):
        self.slider_angulo.blockSignals(True)
        self.slider_angulo.setValue(val)
        self.slider_angulo.blockSignals(False)
        self._flush_preview()
        self._emit_execute()

    def _schedule_preview(self, *_):
        if self._restoring:
            return
        self._preview_timer.start()

    def _flush_preview(self):
        if self._restoring:
            return
        self.preview_requisitado.emit(self.parametros())

    def _emit_execute(self, *_):
        if self._restoring:
            return
        self._preview_timer.stop()
        self.executar_requisitado.emit(self.parametros())

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def parametros(self) -> dict:
        return {
            "angulo": int(self.spin_angulo.value()),
            "hide_edges": bool(self.chk_ocultar_arestas.isChecked()),
            "soften_coplanar": bool(self.chk_coplanares.isChecked()),
        }

    def set_feedback(self, text: str):
        cleaned = (text or "").strip()
        if cleaned:
            self.lbl_feedback.setText(cleaned)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _restore_state(self):
        self._restoring = True
        s = self._settings
        ang = s.value(f"{_SETTINGS_PREFIX}/angulo", 90, type=int)
        self.slider_angulo.setValue(ang)
        self.spin_angulo.setValue(ang)
        self.chk_ocultar_arestas.setChecked(
            s.value(f"{_SETTINGS_PREFIX}/hide_edges", False, type=bool))
        self.chk_coplanares.setChecked(
            s.value(f"{_SETTINGS_PREFIX}/soften_coplanar", False, type=bool))
        self._restoring = False

    def _save_state(self, *_):
        if self._restoring:
            return
        s = self._settings
        s.setValue(f"{_SETTINGS_PREFIX}/angulo", int(self.spin_angulo.value()))
        s.setValue(f"{_SETTINGS_PREFIX}/hide_edges",
                   bool(self.chk_ocultar_arestas.isChecked()))
        s.setValue(f"{_SETTINGS_PREFIX}/soften_coplanar",
                   bool(self.chk_coplanares.isChecked()))


# ---------------------------------------------------------------------------
# Factory used by __init__.py
# ---------------------------------------------------------------------------

def make_panel(app, window):
    """Return the content QWidget for the panel (for app.add_panel)."""
    panel = SuavizarArestasPanel(app, window)
    if app is not None:
        try:
            app._suavizar_panel = panel
        except Exception:
            pass
    return panel