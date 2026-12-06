# SPDX-License-Identifier: GPL-3.0-or-later
"""Suavizar Arestas — faces/arestas soltas e grupos/componentes."""

from __future__ import annotations

import math

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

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

try:
    from core.history import (
        CompoundCommand as _CompoundCommand,
        HideEdgesCommand as _HideEdgesCommand,
        SoftenEdgesCommand as _SoftenEdgesCommand,
    )
except Exception:
    _CompoundCommand = None
    _HideEdgesCommand = None
    _SoftenEdgesCommand = None


# { id(scene): { id(edge): {"edge": edge, "mesh": mesh, "containers": [...], "soft": bool, "hidden": bool} } }
_PREVIEW_SNAPSHOTS: dict[int, dict[int, dict]] = {}
_HISTORY_HOOKS_INSTALADOS: set[int] = set()


def _to_float_seguro(valor, padrao: float = 20.0) -> float:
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


def _resolver_janela_principal(app):
    win = getattr(app, "window", None)
    if isinstance(win, QMainWindow):
        return win
    qt_app = QApplication.instance()
    if qt_app is not None:
        for w in qt_app.topLevelWidgets():
            if isinstance(w, QMainWindow):
                return w
    return win


def _resolver_viewport_e_cena(app):
    mw = _resolver_janela_principal(app)
    vp = getattr(app, "viewport", None)
    if vp is None and mw is not None:
        vp = getattr(mw, "viewport", None)

    sc = getattr(vp, "scene", None) if vp is not None else None
    if sc is None:
        sc = getattr(app, "scene", None)

    return mw, vp, sc


def _get_selection_list(scene):
    sel = getattr(scene, "selection", None)
    if callable(sel):
        try:
            sel = sel()
        except Exception:
            sel = []
    return list(sel or [])


def _obter_malha_de_container(obj):
    if obj is None:
        return None
    for attr in ("mesh", "_mesh", "definition_mesh"):
        m = getattr(obj, attr, None)
        if callable(m):
            try:
                m = m()
            except Exception:
                m = None
        if m is not None:
            return m
    return None


def _iter_containers_recursivos(obj, visitados: set[int]):
    if obj is None:
        return
    oid = id(obj)
    if oid in visitados:
        return
    visitados.add(oid)

    yield obj

    defn = getattr(obj, "definition", None)
    if defn is not None:
        yield from _iter_containers_recursivos(defn, visitados)

    for attr in ("children", "entities", "items", "objects", "groups", "meshes"):
        sub = getattr(obj, attr, None)
        if callable(sub):
            try:
                sub = sub()
            except Exception:
                sub = None
        if isinstance(sub, (list, tuple, set)):
            for child in sub:
                yield from _iter_containers_recursivos(child, visitados)


def _coletar_arestas_de_grupo(grupo, entradas: list, visited_groups: set, containers_coletados: list):
    if grupo is None:
        return

    for container in _iter_containers_recursivos(grupo, visited_groups):
        containers_coletados.append(container)
        mesh = (
            container
            if type(container).__name__ == "Mesh"
            else _obter_malha_de_container(container)
        )
        if mesh is None:
            continue

        edges = getattr(mesh, "edges", None)
        if callable(edges):
            try:
                edges = edges()
            except Exception:
                edges = []
        if edges:
            for e in edges:
                entradas.append((e, mesh, list(containers_coletados)))
        else:
            faces = getattr(mesh, "faces", None)
            if callable(faces):
                try:
                    faces = faces()
                except Exception:
                    faces = []
            for face in (faces or []):
                for e in arestas_da_face(face):
                    entradas.append((e, mesh, list(containers_coletados)))


def _coletar_arestas_alvo(scene):
    selection = _get_selection_list(scene)
    if not selection:
        return [], False

    entradas = []
    visited_groups = set()
    tem_grupo = False

    for item in selection:
        if item is None:
            continue
        type_name = type(item).__name__.lower()
        if type_name == "edge":
            entradas.append((item, None, []))
        elif type_name == "face":
            for e in arestas_da_face(item):
                entradas.append((e, None, []))
        elif (
            type_name in ("group", "component", "componentinstance", "mesh")
            or hasattr(item, "mesh")
            or hasattr(item, "children")
            or hasattr(item, "definition")
        ):
            if type_name != "mesh":
                tem_grupo = True
            containers_item = []
            _coletar_arestas_de_grupo(item, entradas, visited_groups, containers_item)

    filtradas = []
    seen = set()
    for edge, mesh, containers in entradas:
        if edge is None:
            continue
        eid = id(edge)
        if eid in seen:
            continue
        seen.add(eid)
        if len(faces_da_aresta(edge)) == 2:
            filtradas.append((edge, mesh, containers))

    return filtradas, tem_grupo


def _agrupar_por_malha(entradas, scene):
    grupos = []
    mapa = {}
    sem_malha = []
    containers_por_bucket = {}

    for edge, mesh, containers in entradas:
        if mesh is None:
            sem_malha.append((edge, containers))
            continue
        mid = id(mesh)
        if mid not in mapa:
            bucket = {"mesh": mesh, "edges": [], "containers": []}
            mapa[mid] = bucket
            grupos.append(bucket)
            containers_por_bucket[mid] = set()
        mapa[mid]["edges"].append(edge)
        for c in (containers or []):
            if c is not None and id(c) not in containers_por_bucket[mid]:
                containers_por_bucket[mid].add(id(c))
                mapa[mid]["containers"].append(c)

    if sem_malha:
        loose = getattr(scene, "loose_mesh", None) if scene is not None else None
        loose_containers = []
        seen_c = set()
        for _, cs in sem_malha:
            for c in (cs or []):
                if c is not None and id(c) not in seen_c:
                    seen_c.add(id(c))
                    loose_containers.append(c)
        grupos.append({
            "mesh": loose,
            "edges": [e for e, _ in sem_malha],
            "containers": loose_containers,
        })

    return grupos


def _ler_flags_atuais_aresta(edge) -> tuple[bool, bool]:
    soft_val = bool(getattr(edge, "soft", False))
    hidden_val = bool(getattr(edge, "hidden", False))
    if _mesh_edge_flags is not None:
        try:
            current = _mesh_edge_flags(edge)
            if isinstance(current, (tuple, list)) and len(current) >= 4:
                soft_val = bool(current[0])
                hidden_val = bool(current[3])
        except Exception:
            pass
    return soft_val, hidden_val


def _gravar_flags_aresta(edge, val_soft: bool, val_hidden: bool):
    val_soft = bool(val_soft)
    val_hidden = bool(val_hidden)

    if _mesh_edge_flags is not None and _mesh_stamp_edge_flags is not None:
        try:
            current = _mesh_edge_flags(edge)
            flags = (
                list(current)
                if isinstance(current, (tuple, list)) and len(current) >= 4
                else list(_MESH_EDGE_FLAG_DEFAULTS)
            )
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


def _limpar_snapshots_outras_cenas(scene_ativa):
    ativo_id = id(scene_ativa) if scene_ativa is not None else None
    for sc_id in list(_PREVIEW_SNAPSHOTS.keys()):
        if sc_id != ativo_id:
            _PREVIEW_SNAPSHOTS.pop(sc_id, None)


def _registrar_snapshot_previa(scene, entradas):
    if scene is None:
        return
    _limpar_snapshots_outras_cenas(scene)
    snap = _PREVIEW_SNAPSHOTS.setdefault(id(scene), {})
    loose = getattr(scene, "loose_mesh", None)
    for edge, mesh, containers in entradas:
        eid = id(edge)
        if eid not in snap:
            soft_orig, hidden_orig = _ler_flags_atuais_aresta(edge)
            snap[eid] = {
                "edge": edge,
                "mesh": mesh if mesh is not None else loose,
                "containers": list(containers or []),
                "soft": soft_orig,
                "hidden": hidden_orig,
            }


def restaurar_previa(app, atualizar_visual: bool = True) -> bool:
    mw, vp, scene = _resolver_viewport_e_cena(app)
    if scene is None:
        return False

    _limpar_snapshots_outras_cenas(scene)
    snap = _PREVIEW_SNAPSHOTS.pop(id(scene), None)
    if not snap:
        return False

    buckets_vistas = {}
    for entry in snap.values():
        edge = entry["edge"]
        mesh = entry["mesh"]
        _gravar_flags_aresta(edge, entry["soft"], entry["hidden"])
        key = id(mesh) if mesh is not None else id(edge)
        if key not in buckets_vistas:
            buckets_vistas[key] = {
                "mesh": mesh,
                "edges": [],
                "containers": list(entry.get("containers") or []),
            }

    if atualizar_visual:
        _forcar_atualizacao_visual(mw, vp, scene, list(buckets_vistas.values()))

    return True


def _marcar_objeto_sujo(obj) -> bool:
    if obj is None:
        return False
    marcou = False
    for attr in ("_chunk_dirty", "_attrs_dirty", "_dirty", "_lines_dirty", "_edges_dirty"):
        if hasattr(obj, attr) and isinstance(getattr(obj, attr), bool):
            try:
                setattr(obj, attr, True)
                marcou = True
            except Exception:
                pass
    for serial_attr in ("_flags_gen", "_mut_serial", "_version", "_gen"):
        if hasattr(obj, serial_attr):
            try:
                setattr(obj, serial_attr, int(getattr(obj, serial_attr, 0) or 0) + 1)
                marcou = True
            except Exception:
                pass
    return marcou


def _forcar_atualizacao_visual(mw, vp, scene, buckets):
    vistos: set[int] = set()

    def _marcar_unico(alvo):
        if alvo is None or id(alvo) in vistos:
            return
        vistos.add(id(alvo))
        _marcar_objeto_sujo(alvo)

    for bucket in (buckets or []):
        _marcar_unico(bucket.get("mesh"))
        for c in (bucket.get("containers") or []):
            _marcar_unico(c)
            defn = getattr(c, "definition", None)
            if defn is not None:
                _marcar_unico(defn)
            m_c = _obter_malha_de_container(c)
            if m_c is not None:
                _marcar_unico(m_c)

    if scene is not None:
        sc_cls = type(scene)
        for ver_attr in ("view_version", "shown_version", "content_version", "version"):
            try:
                if isinstance(getattr(sc_cls, ver_attr, None), property):
                    continue
                val = getattr(scene, ver_attr, None)
                if isinstance(val, int):
                    setattr(scene, ver_attr, val + 1)
            except Exception:
                pass
        for fn_name in ("bump_view", "bump_shown", "invalidate_groups", "invalidate_chunks", "mark_dirty"):
            fn = getattr(scene, fn_name, None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass

    if vp is not None:
        for attr in ("_sil_refresh_booked", "_groups_dirty", "_edges_dirty"):
            if hasattr(vp, attr) and isinstance(getattr(vp, attr), bool):
                try:
                    setattr(vp, attr, False if attr == "_sil_refresh_booked" else True)
                except Exception:
                    pass

        for fn_name in (
            "invalidate_groups",
            "invalidate_chunks",
            "rebuild_groups",
            "_update_inst_matrices",
            "notify_scene_changed",
        ):
            fn = getattr(vp, fn_name, None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass

        sig = getattr(vp, "sceneVersionChanged", None)
        if sig is not None and hasattr(sig, "emit"):
            try:
                ver = int(getattr(scene, "view_version", 1) or 1) if scene is not None else 1
                sig.emit(ver)
            except Exception:
                pass

        upd = getattr(vp, "update", None)
        if callable(upd):
            try:
                upd()
            except Exception:
                pass

        app_qt = QApplication.instance()
        if app_qt is not None:
            try:
                app_qt.processEvents()
            except Exception:
                pass

        if callable(upd):
            try:
                QTimer.singleShot(0, upd)
            except Exception:
                pass

    if mw is not None:
        fn = getattr(mw, "_on_soften_scene_changed", None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass


def _registrar_ctx_historico(mw, vp, scene, buckets):
    if vp is None:
        return
    history = getattr(vp, "history", None)
    if history is None:
        return

    cena_anterior = getattr(history, "_suavizar_cena_ref", None)
    if scene is not None and cena_anterior is not None and cena_anterior is not scene:
        setattr(history, "_suavizar_undo_pilha", [])
        setattr(history, "_suavizar_redo_pilha", [])
    if scene is not None:
        setattr(history, "_suavizar_cena_ref", scene)

    ctx = (mw, vp, scene, list(buckets or []))
    undo_pilha = getattr(history, "_suavizar_undo_pilha", None)
    if not isinstance(undo_pilha, list):
        undo_pilha = []
        setattr(history, "_suavizar_undo_pilha", undo_pilha)

    redo_pilha = getattr(history, "_suavizar_redo_pilha", None)
    if not isinstance(redo_pilha, list):
        redo_pilha = []
        setattr(history, "_suavizar_redo_pilha", redo_pilha)

    undo_pilha.append(ctx)
    redo_pilha.clear()

    hid = id(history)
    if hid in _HISTORY_HOOKS_INSTALADOS:
        return

    def _refresh_ctx(c):
        if c:
            c_mw, c_vp, c_scene, c_buckets = c
            _forcar_atualizacao_visual(c_mw, c_vp, c_scene, c_buckets)

    def _refresh_todos():
        vistos = []
        for pilha in (undo_pilha, redo_pilha):
            for item in pilha:
                if item not in vistos:
                    vistos.append(item)
        for item in vistos:
            _refresh_ctx(item)

    orig_undo = getattr(history, "undo", None)
    if callable(orig_undo):
        def _undo_com_refresh(*args, _orig=orig_undo, _hist=history, **kwargs):
            res = _orig(*args, **kwargs)
            u_pilha = getattr(_hist, "_suavizar_undo_pilha", None)
            r_pilha = getattr(_hist, "_suavizar_redo_pilha", None)
            if isinstance(u_pilha, list) and u_pilha:
                ctx_atual = u_pilha.pop()
                if isinstance(r_pilha, list):
                    r_pilha.append(ctx_atual)
                _refresh_ctx(ctx_atual)
            else:
                _refresh_todos()
            return res

        try:
            setattr(history, "undo", _undo_com_refresh)
        except Exception:
            pass

    orig_redo = getattr(history, "redo", None)
    if callable(orig_redo):
        def _redo_com_refresh(*args, _orig=orig_redo, _hist=history, **kwargs):
            res = _orig(*args, **kwargs)
            u_pilha = getattr(_hist, "_suavizar_undo_pilha", None)
            r_pilha = getattr(_hist, "_suavizar_redo_pilha", None)
            if isinstance(r_pilha, list) and r_pilha:
                ctx_atual = r_pilha.pop()
                if isinstance(u_pilha, list):
                    u_pilha.append(ctx_atual)
                _refresh_ctx(ctx_atual)
            else:
                _refresh_todos()
            return res

        try:
            setattr(history, "redo", _redo_com_refresh)
        except Exception:
            pass

    _HISTORY_HOOKS_INSTALADOS.add(hid)


def _avaliar_arestas(arestas, ang_limite: float, soften_coplanar: bool, hide_edges: bool):
    soft_true = []
    soft_false = []
    hidden_true = []
    hidden_false = []
    afetadas = 0

    for edge in arestas:
        faces = faces_da_aresta(edge)
        if len(faces) != 2:
            continue

        ang = _to_float_seguro(angulo_diedro(faces[0], faces[1]), 0.0)
        deve_suavizar = (
            False
            if ang_limite <= 0.0
            else bool(ang <= ang_limite + 1e-9) or (soften_coplanar and ang < 1.0)
        )
        deve_ocultar = bool(deve_suavizar and hide_edges)

        if deve_suavizar:
            soft_true.append(edge)
            afetadas += 1
        else:
            soft_false.append(edge)

        if deve_ocultar:
            hidden_true.append(edge)
        else:
            hidden_false.append(edge)

    return soft_true, soft_false, hidden_true, hidden_false, afetadas


def _aplicar_direto_sem_historico(arestas, ang_limite: float, soften_coplanar: bool, hide_edges: bool) -> int:
    soft_true, soft_false, hidden_true, _hidden_false, afetadas = _avaliar_arestas(
        arestas, ang_limite, soften_coplanar, hide_edges
    )
    hidden_true_set = {id(e) for e in hidden_true}
    for e in soft_true:
        _gravar_flags_aresta(e, True, id(e) in hidden_true_set)
    for e in soft_false:
        _gravar_flags_aresta(e, False, False)
    return afetadas


def _construir_comandos_history(todas_arestas, ang_limite: float, soften_coplanar: bool, hide_edges: bool):
    if not callable(_SoftenEdgesCommand) or not callable(_HideEdgesCommand):
        return None

    soft_true, soft_false, hidden_true, hidden_false, _ = _avaliar_arestas(
        todas_arestas, ang_limite, soften_coplanar, hide_edges
    )

    cmds = []
    if soft_true:
        cmds.append(_SoftenEdgesCommand(soft_true, soft=True))
    if soft_false:
        cmds.append(_SoftenEdgesCommand(soft_false, soft=False))
    if hidden_true:
        cmds.append(_HideEdgesCommand(hidden_true, hidden=True))
    if hidden_false:
        cmds.append(_HideEdgesCommand(hidden_false, hidden=False))

    if not cmds:
        return None
    if len(cmds) == 1:
        return cmds[0]
    if callable(_CompoundCommand):
        try:
            return _CompoundCommand(cmds)
        except TypeError:
            return _CompoundCommand("Smooth Edges", cmds)
    return None


def run(app, params, preview: bool = False):
    mw, vp, scene = _resolver_viewport_e_cena(app)
    if scene is None:
        return

    effective_params = dict(params or {})
    panel = getattr(app, "_suavizar_panel", None)
    if not effective_params and panel is not None and hasattr(panel, "parametros"):
        try:
            effective_params = panel.parametros()
        except Exception:
            effective_params = {}

    entradas, _tem_grupo = _coletar_arestas_alvo(scene)
    if not entradas:
        _feedback(app, tr("Select edges, faces, or groups first."))
        return

    ang_limite = _to_float_seguro(effective_params.get("angulo", 20.0), 20.0)
    soften_coplanar = bool(effective_params.get("soften_coplanar", False))
    hide_edges = bool(effective_params.get("hide_edges", False))

    try:
        buckets = _agrupar_por_malha(entradas, scene)
        todas_arestas = [e for e, _, _ in entradas]

        if preview:
            _registrar_snapshot_previa(scene, entradas)
            afetadas = _aplicar_direto_sem_historico(
                todas_arestas, ang_limite, soften_coplanar, hide_edges
            )
            _forcar_atualizacao_visual(mw, vp, scene, buckets)
            _feedback(app, tr("{n} edge(s) in preview.").format(n=afetadas))
            return

        restaurar_previa(app, atualizar_visual=False)

        history = getattr(vp, "history", None) if vp is not None else None
        exec_fn = getattr(history, "execute", None) if history is not None else None
        cmd = _construir_comandos_history(todas_arestas, ang_limite, soften_coplanar, hide_edges)

        if cmd is not None and callable(exec_fn):
            exec_fn(cmd)
        else:
            _aplicar_direto_sem_historico(todas_arestas, ang_limite, soften_coplanar, hide_edges)

        _registrar_ctx_historico(mw, vp, scene, buckets)

        _, _, _, _, afetadas = _avaliar_arestas(
            todas_arestas, ang_limite, soften_coplanar, hide_edges
        )
        _forcar_atualizacao_visual(mw, vp, scene, buckets)
        _feedback(app, tr("{n} edge(s) softened.").format(n=afetadas))
    except Exception as exc:
        if preview:
            _feedback(app, tr("Preview error: {e}").format(e=exc))
            return
        QMessageBox.critical(
            mw, tr("Smooth Edges"),
            tr("Error softening edges: {e}").format(e=exc))


def _feedback(app, texto: str):
    panel = getattr(app, "_suavizar_panel", None)
    if panel is not None and hasattr(panel, "set_feedback"):
        try:
            panel.set_feedback(texto)
        except Exception:
            pass
