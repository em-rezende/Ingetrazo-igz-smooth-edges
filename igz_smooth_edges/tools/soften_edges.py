# SPDX-License-Identifier: GPL-3.0-or-later
"""Smooth Edges — mutation logic with live preview and atomic undo."""

from __future__ import annotations

import math

from PySide6.QtWidgets import QMainWindow, QMessageBox

from _suavizar_core import tr
from _suavizar_core.geometry import (
    angulo_diedro, arestas_da_face, faces_da_aresta,
)

try:
    from core.mesh import EDGE_FLAG_DEFAULTS as _MESH_EDGE_FLAG_DEFAULTS
    from core.mesh import edge_flags as _mesh_edge_flags
    from core.mesh import stamp_edge_flags as _mesh_stamp_edge_flags
except Exception:
    _mesh_edge_flags = None
    _mesh_stamp_edge_flags = None
    _MESH_EDGE_FLAG_DEFAULTS = (False, None, None, False, None)


def _to_float_seguro(valor, padrao: float = 90.0) -> float:
    if callable(valor):
        try:
            valor = valor()
        except Exception:
            return float(padrao)
    if isinstance(valor, bool):
        return float(padrao)
    try:
        num = float(valor)
        if math.isnan(num) or math.isinf(num):
            return float(padrao)
        return num
    except Exception:
        return float(padrao)


def _resolver_viewport_e_cena(app):
    vp = getattr(app, "viewport", None)
    if vp is None:
        all_w = getattr(app, "topLevelWidgets", lambda: [])() or []
        mw = next((w for w in all_w if isinstance(w, QMainWindow)), None)
        if mw is not None:
            vp = getattr(mw, "viewport", None)

    sc = getattr(vp, "scene", None) if vp is not None else None
    if sc is None:
        sc = getattr(app, "scene", None)

    return vp, sc


def _get_selection_list(scene):
    sel = getattr(scene, "selection", None)
    if callable(sel):
        try:
            sel = sel()
        except Exception:
            sel = []
    return list(sel or [])


def _coletar_arestas_de_grupo(grupo, candidatas: list, visited_groups: set):
    if grupo is None:
        return
    gid = id(grupo)
    if gid in visited_groups:
        return
    visited_groups.add(gid)

    mesh = getattr(grupo, "mesh", None)
    if mesh is not None:
        edges = getattr(mesh, "edges", None)
        if callable(edges):
            try:
                edges = edges()
            except Exception:
                edges = []
        if edges:
            candidatas.extend(edges)
        else:
            faces = getattr(mesh, "faces", None)
            if callable(faces):
                try:
                    faces = faces()
                except Exception:
                    faces = []
            for face in (faces or []):
                candidatas.extend(arestas_da_face(face))

    children = getattr(grupo, "children", None)
    if callable(children):
        try:
            children = children()
        except Exception:
            children = []
    for child in (children or []):
        _coletar_arestas_de_grupo(child, candidatas, visited_groups)


def _coletar_arestas_internas(scene):
    """Collect interior edges from current selection:
    - direct edges/faces when selected;
    - group/component meshes (and nested children) when selected.
    """
    selection = _get_selection_list(scene)
    if not selection:
        return []

    candidatas = []
    visited_groups = set()

    for item in selection:
        if item is None:
            continue
        type_name = type(item).__name__.lower()
        if type_name == "edge":
            candidatas.append(item)
        elif type_name == "face":
            candidatas.extend(arestas_da_face(item))
        elif type_name == "group" or hasattr(item, "mesh") or hasattr(item, "children"):
            _coletar_arestas_de_grupo(item, candidatas, visited_groups)

    internas = []
    seen_edges = set()
    for edge in candidatas:
        if edge is None:
            continue
        key = id(edge)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        if len(faces_da_aresta(edge)) == 2:
            internas.append(edge)
    return internas


def _resolver_arestas(scene):
    return _coletar_arestas_internas(scene)


def _restaurar_selecao(scene, sel_snapshot):
    if not sel_snapshot or scene is None:
        return
    try:
        clear_fn = getattr(scene, "clear_selection", None)
        select_fn = getattr(scene, "select", None)
        if callable(select_fn):
            if callable(clear_fn):
                clear_fn()
            select_fn(sel_snapshot)
            return
        if hasattr(scene, "selection") and not callable(getattr(scene, "selection")):
            scene.selection = list(sel_snapshot)
    except Exception:
        pass


def _marcar_malha_suja(mesh):
    if mesh is None:
        return
    try:
        if hasattr(mesh, "_chunk_dirty"):
            mesh._chunk_dirty = True
    except Exception:
        pass
    try:
        if hasattr(mesh, "_mut_serial"):
            mesh._mut_serial = int(getattr(mesh, "_mut_serial", 0) or 0) + 1
    except Exception:
        pass
    for attr in ("_chunk_cache", "_chunks", "_vbo_cache", "_dirty"):
        val = getattr(mesh, attr, None)
        if isinstance(val, dict):
            try:
                val.clear()
            except Exception:
                pass


def _coletar_malhas_alvo(arestas, scene):
    malhas = []
    seen = set()

    def _add(m):
        if m is not None and id(m) not in seen:
            seen.add(id(m))
            malhas.append(m)

    for edge in arestas:
        for attr in ("mesh", "_mesh", "owner"):
            _add(getattr(edge, attr, None))
        for face in faces_da_aresta(edge):
            for attr in ("mesh", "_mesh", "owner"):
                _add(getattr(face, attr, None))

    for item in _get_selection_list(scene):
        _add(getattr(item, "mesh", None))
        for child in (getattr(item, "children", None) or []):
            _add(getattr(child, "mesh", None))

    if not malhas and scene is not None:
        _add(getattr(scene, "mesh", None))

    return malhas


def _aplicar_em_aresta(edge, deve_suavizar: bool, hide_edges: bool):
    val_soft = bool(deve_suavizar)
    val_hidden = bool(deve_suavizar and hide_edges)

    if _mesh_edge_flags is not None and _mesh_stamp_edge_flags is not None:
        try:
            current = _mesh_edge_flags(edge)
            if isinstance(current, (tuple, list)) and len(current) >= 4:
                flags = list(current)
            else:
                flags = list(_MESH_EDGE_FLAG_DEFAULTS)
            flags[0] = val_soft
            flags[3] = val_hidden
            _mesh_stamp_edge_flags(edge, tuple(flags))
        except Exception:
            pass

    if hasattr(edge, "soft"):
        try:
            edge.soft = val_soft
        except Exception:
            pass

    if hasattr(edge, "hidden"):
        try:
            edge.hidden = val_hidden
        except Exception:
            pass


def _aplicar(arestas, params, scene_=None) -> int:
    """Softens edges up to angle limit (0° reverts/does not soften) and reverts others."""
    ang_limite = _to_float_seguro((params or {}).get("angulo", 90), 90.0)
    soften_coplanar = bool((params or {}).get("soften_coplanar", False))
    hide_edges = bool((params or {}).get("hide_edges", False))

    afetadas = 0
    for edge in arestas:
        faces = faces_da_aresta(edge)
        if len(faces) != 2:
            continue

        ang = _to_float_seguro(angulo_diedro(faces[0], faces[1]), 0.0)

        if ang_limite <= 0.0:
            deve_suavizar = False
        else:
            deve_suavizar = bool(ang <= ang_limite + 1e-9)
            if soften_coplanar and ang < 1.0:
                deve_suavizar = True

        try:
            _aplicar_em_aresta(edge, deve_suavizar, hide_edges)
        except Exception:
            continue

        if deve_suavizar:
            afetadas += 1

    return afetadas


def _forcar_atualizacao_visual(vp, scene, arestas):
    for mesh in _coletar_malhas_alvo(arestas, scene):
        _marcar_malha_suja(mesh)

    if scene is not None:
        for fn_name in ("bump_view", "bump_shown", "bump_sections"):
            fn = getattr(scene, fn_name, None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass

    if vp is not None:
        for attr in ("_group_chunks", "_placement_chunks", "_chunks_cache", "_soft_edges_cache"):
            cache = getattr(vp, attr, None)
            if isinstance(cache, dict):
                try:
                    cache.clear()
                except Exception:
                    pass
        for fn_name in ("notify_scene_changed", "invalidate_chunks", "mark_dirty", "update"):
            fn = getattr(vp, fn_name, None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass


def run(app, params, preview: bool = False):
    vp, scene = _resolver_viewport_e_cena(app)
    if scene is None:
        return

    effective_params = dict(params or {})
    panel = getattr(app, "_suavizar_panel", None)
    if not effective_params and panel is not None and hasattr(panel, "parametros"):
        try:
            effective_params = panel.parametros()
        except Exception:
            effective_params = {}

    sel_raw = _get_selection_list(scene)
    arestas = _resolver_arestas(scene)
    if not arestas:
        _feedback(app, tr("No interior edges selected."))
        return

    processed = [0]

    def mutate(scene_):
        processed[0] = _aplicar(arestas, effective_params, scene_)
        return processed[0]

    try:
        history = getattr(vp, "history", None) if vp is not None else None
        if not preview and history is not None:
            from core.history import SnapshotImport
            history.execute(SnapshotImport(mutate))
        else:
            mutate(scene)

        _forcar_atualizacao_visual(vp, scene, arestas)
        _restaurar_selecao(scene, sel_raw)

        msg_key = (
            tr("{n} edge(s) in preview.")
            if preview
            else tr("{n} edge(s) softened.")
        )
        _feedback(app, msg_key.format(n=processed[0]))
    except Exception as exc:
        if preview:
            _feedback(app, tr("Preview error: {e}").format(e=exc))
            return
        parent_win = getattr(app, "window", None)
        if parent_win is None:
            all_w = getattr(app, "topLevelWidgets", lambda: [])() or []
            parent_win = next((w for w in all_w if isinstance(w, QMainWindow)), None)
        QMessageBox.critical(
            parent_win, tr("Smooth Edges"),
            tr("Error softening edges: {e}").format(e=exc))


def _feedback(app, texto: str):
    panel = getattr(app, "_suavizar_panel", None)
    if panel is not None and hasattr(panel, "set_feedback"):
        try:
            panel.set_feedback(texto)
        except Exception:
            pass