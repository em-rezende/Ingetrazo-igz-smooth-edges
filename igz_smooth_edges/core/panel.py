# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — side panel widget (QWidget)."""

from __future__ import annotations

from PySide6.QtCore import QSettings, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from _suavizar_core import load_icon, tr

_SETTINGS_PREFIX = "plugins/suavizar_arestas/panel"


def _carregar_restaurar_previa():
    for mod_name in ("_suavizar_tools.soften_edges", "tools.soften_edges", "soften_edges"):
        try:
            mod = __import__(mod_name, fromlist=["restaurar_previa"])
            fn = getattr(mod, "restaurar_previa", None)
            if callable(fn):
                return fn
        except Exception:
            pass
    return None


class SuavizarArestasPanel(QWidget):
    """Painel lateral sincronizado com o comando nativo Soften Edges."""

    executar_requisitado = Signal(dict)
    preview_requisitado = Signal(dict)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._window = parent
        self._settings = QSettings()
        self._restoring = False
        self._slider_dragging = False
        self._pending_commit = False
        self._fn_restaurar_previa = _carregar_restaurar_previa()

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(60)
        self._preview_timer.timeout.connect(self._flush_preview)

        self._commit_timer = QTimer(self)
        self._commit_timer.setSingleShot(True)
        self._commit_timer.setInterval(120)
        self._commit_timer.timeout.connect(self._flush_commit)

        self.setObjectName("SuavizarArestasPanel")
        self.setWindowTitle(tr("Smooth Edges"))
        self.setMinimumWidth(220)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

        self._build_ui()
        self._wire_signals()
        self._restore_state()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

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

        grp = QGroupBox(tr("Smoothing Angle"), self)
        grp_layout = QVBoxLayout(grp)
        grp_layout.setContentsMargins(6, 6, 6, 6)
        grp_layout.setSpacing(6)

        self.slider_angulo = QSlider(Qt.Horizontal, grp)
        self.slider_angulo.setRange(0, 180)
        self.slider_angulo.setValue(20)
        self.slider_angulo.setTickPosition(QSlider.TicksBelow)
        self.slider_angulo.setTickInterval(30)
        self.slider_angulo.setSingleStep(1)

        self.spin_angulo = QDoubleSpinBox(grp)
        self.spin_angulo.setRange(0.0, 180.0)
        self.spin_angulo.setDecimals(1)
        self.spin_angulo.setSingleStep(1.0)
        self.spin_angulo.setValue(20.0)
        self.spin_angulo.setSuffix("°")
        self.spin_angulo.setFixedWidth(78)

        row_ang = QHBoxLayout()
        row_ang.setSpacing(6)
        row_ang.addWidget(self.slider_angulo, 1)
        row_ang.addWidget(self.spin_angulo)
        grp_layout.addLayout(row_ang)

        root.addWidget(grp)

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

        self.lbl_feedback = QLabel(
            tr("Select faces, edges, or groups in the viewport."), self)
        self.lbl_feedback.setWordWrap(True)
        self.lbl_feedback.setStyleSheet(
            "color: #888; font-style: italic; padding: 2px;")
        root.addWidget(self.lbl_feedback)

        root.addStretch(1)

    def _wire_signals(self):
        self.slider_angulo.sliderPressed.connect(self._on_slider_pressed)
        self.slider_angulo.sliderReleased.connect(self._on_slider_released)
        self.slider_angulo.valueChanged.connect(self._on_slider_changed)
        self.spin_angulo.valueChanged.connect(self._on_spin_changed)

        self.chk_ocultar_arestas.toggled.connect(self._on_option_toggled)
        self.chk_coplanares.toggled.connect(self._on_option_toggled)

    def _on_slider_pressed(self):
        self._slider_dragging = True
        self._commit_timer.stop()

    def _on_slider_released(self):
        self._slider_dragging = False
        self._preview_timer.stop()
        self._flush_commit()

    def _on_slider_changed(self, val):
        target_val = float(val)
        if abs(self.spin_angulo.value() - target_val) > 1e-6:
            self.spin_angulo.blockSignals(True)
            self.spin_angulo.setValue(target_val)
            self.spin_angulo.blockSignals(False)

        if self._restoring:
            return

        self._pending_commit = True
        self._preview_timer.start()
        if not self._slider_dragging:
            self._commit_timer.start()

    def _on_spin_changed(self, val):
        slider_val = int(round(float(val)))
        if self.slider_angulo.value() != slider_val:
            self.slider_angulo.blockSignals(True)
            self.slider_angulo.setValue(slider_val)
            self.slider_angulo.blockSignals(False)

        if self._restoring:
            return

        self._pending_commit = True
        self._preview_timer.stop()
        self._commit_timer.start()

    def _on_option_toggled(self, *_):
        if self._restoring:
            return
        self._preview_timer.stop()
        self._commit_timer.stop()
        self._save_state()
        self._emit_execute()

    def _flush_preview(self):
        if self._restoring:
            return
        self.preview_requisitado.emit(self.parametros())

    def _flush_commit(self):
        if self._restoring or not self._pending_commit:
            return
        self._pending_commit = False
        self._save_state()
        self._emit_execute()

    def _emit_execute(self):
        self._preview_timer.stop()
        self._commit_timer.stop()
        self._pending_commit = False
        self.executar_requisitado.emit(self.parametros())

    def _descartar_previa_pendente(self):
        self._preview_timer.stop()
        self._commit_timer.stop()
        self._pending_commit = False
        self._slider_dragging = False
        if not callable(self._fn_restaurar_previa):
            self._fn_restaurar_previa = _carregar_restaurar_previa()
        if callable(self._fn_restaurar_previa):
            try:
                self._fn_restaurar_previa(self._app, atualizar_visual=True)
            except Exception:
                pass

    def closeEvent(self, event):
        self._descartar_previa_pendente()
        super().closeEvent(event)

    def hideEvent(self, event):
        self._descartar_previa_pendente()
        super().hideEvent(event)

    def parametros(self) -> dict:
        return {
            "angulo": float(self.spin_angulo.value()),
            "hide_edges": bool(self.chk_ocultar_arestas.isChecked()),
            "soften_coplanar": bool(self.chk_coplanares.isChecked()),
        }

    def set_feedback(self, text: str):
        cleaned = (text or "").strip()
        if cleaned:
            self.lbl_feedback.setText(cleaned)

    def _restore_state(self):
        self._restoring = True
        s = self._settings
        ang = s.value(f"{_SETTINGS_PREFIX}/angulo", 20.0, type=float)
        self.spin_angulo.setValue(ang)
        self.slider_angulo.setValue(int(round(ang)))
        self.chk_ocultar_arestas.setChecked(
            s.value(f"{_SETTINGS_PREFIX}/hide_edges", False, type=bool))
        self.chk_coplanares.setChecked(
            s.value(f"{_SETTINGS_PREFIX}/soften_coplanar", False, type=bool))
        self._pending_commit = False
        self._restoring = False

    def _save_state(self, *_):
        if self._restoring:
            return
        s = self._settings
        s.setValue(f"{_SETTINGS_PREFIX}/angulo", float(self.spin_angulo.value()))
        s.setValue(f"{_SETTINGS_PREFIX}/hide_edges",
                   bool(self.chk_ocultar_arestas.isChecked()))
        s.setValue(f"{_SETTINGS_PREFIX}/soften_coplanar",
                   bool(self.chk_coplanares.isChecked()))


def make_panel(app, window):
    """Return the content QWidget for the panel (for app.add_panel)."""
    panel = SuavizarArestasPanel(app, window)
    if app is not None:
        try:
            app._suavizar_panel = panel
        except Exception:
            pass
    return panel