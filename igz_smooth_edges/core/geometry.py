# SPDX-License-Identifier: GPL-3.0-or-later
"""Suavizar Arestas — utilitários geométricos (ângulos diedros e topologia)."""

from __future__ import annotations

import math


def _valor_coord(obj, attr: str):
    val = getattr(obj, attr, None)
    if callable(val):
        try:
            val = val()
        except Exception:
            return None
    return val


def _extract_point(item) -> tuple[float, float, float] | None:
    if item is None:
        return None

    # Se for um Vertex, extrai a posição primeiro.
    pos = getattr(item, "position", None)
    if pos is not None and pos is not item:
        pt = _extract_point(pos)
        if pt is not None:
            return pt

    # Objetos tipo QVector3D ou pontos com x, y, z (propriedade ou método).
    x = _valor_coord(item, "x")
    y = _valor_coord(item, "y")
    z = _valor_coord(item, "z")
    if x is not None and y is not None and z is not None:
        try:
            return (float(x), float(y), float(z))
        except Exception:
            return None

    # Sequência / tupla / lista de 3 elementos.
    if isinstance(item, (tuple, list)) and len(item) >= 3:
        try:
            return (float(item[0]), float(item[1]), float(item[2]))
        except Exception:
            return None

    return None


def _vec_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vec_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _vec_dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vec_norm(v):
    length = math.sqrt(_vec_dot(v, v))
    if length <= 1e-12:
        return None
    return (v[0] / length, v[1] / length, v[2] / length)


def _face_normal(face):
    if face is None:
        return None

    # Tenta usar Face.normal() nativa se existir.
    fn_normal = getattr(face, "normal", None)
    if callable(fn_normal):
        try:
            n = _extract_point(fn_normal())
            norm = _vec_norm(n) if n is not None else None
            if norm is not None:
                return norm
        except Exception:
            pass

    # Fallback via Newell sobre os vértices da face.
    verts = getattr(face, "loop", None)
    if verts is None:
        verts = getattr(face, "vertices", None)
        if callable(verts):
            try:
                verts = verts()
            except Exception:
                verts = []

    pts = [_extract_point(v) for v in (verts or [])]
    pts = [p for p in pts if p is not None]
    if len(pts) < 3:
        return None

    nx = ny = nz = 0.0
    count = len(pts)
    for i in range(count):
        curr = pts[i]
        nxt = pts[(i + 1) % count]
        nx += (curr[1] - nxt[1]) * (curr[2] + nxt[2])
        ny += (curr[2] - nxt[2]) * (curr[0] + nxt[0])
        nz += (curr[0] - nxt[0]) * (curr[1] + nxt[1])

    return _vec_norm((nx, ny, nz))


def angulo_diedro(face_a, face_b) -> float:
    """Devolve o ângulo diedro em graus (0..180) entre duas faces adjacentes."""
    n1 = _face_normal(face_a)
    n2 = _face_normal(face_b)
    if n1 is None or n2 is None:
        return 0.0

    cos_theta = max(-1.0, min(1.0, _vec_dot(n1, n2)))
    return math.degrees(math.acos(cos_theta))


def faces_da_aresta(edge):
    if edge is None:
        return []
    fs = getattr(edge, "faces", None)
    if callable(fs):
        try:
            fs = fs()
        except Exception:
            fs = []
    return list(fs or [])


def arestas_da_face(face):
    if face is None:
        return []
    es = getattr(face, "edges", None)
    if callable(es):
        try:
            es = es()
        except Exception:
            es = []
    if es is not None:
        return list(es)

    # Fallback derivando arestas consecutivas do loop.
    loop = getattr(face, "loop", None) or []
    result = []
    seen = set()
    n = len(loop)
    for i in range(n):
        v0 = loop[i]
        v1 = loop[(i + 1) % n]
        for e in getattr(v0, "edges", None) or []:
            other = getattr(e, "other", None)
            if callable(other):
                try:
                    if other(v0) is v1 and id(e) not in seen:
                        seen.add(id(e))
                        result.append(e)
                except Exception:
                    pass
    return result