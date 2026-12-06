# Smooth Edges (`igz_smooth_edges`) — IngeTrazo Plugin

![Smooth Edges — Screenshot](screenshots/igz_smooth_edges.png)

- **Author:** Ezequiel M. Rezende
- **Date:** 2026-11-24
- **Version:** 1.0.3
- **License:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html) (same as IngeTrazo — see [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

## Overview

The **Smooth Edges (`igz_smooth_edges`)** plugin is a technical mesh-shading and edge-visibility tool built for **IngeTrazo**. It evaluates dihedral angles across interior mesh edges shared by two adjacent faces and updates edge smoothing and visibility flags interactively, supporting direct edge/face selections as well as recursive traversal over `Group` and component hierarchies.

The plugin features a compact dockable side panel with real-time debounced preview (`QTimer`), atomic undo/redo integration (`core.history.SoftenEdgesCommand` / `HideEdgesCommand` executed on `viewport.history`, with the live preview rolled back before Apply commits and when the panel closes), explicit reset behavior at `0°` (including coplanar edges), optional `hidden` flag toggling for softened edges, adaptive light/dark SVG icon loading, and multi-language localization (`en`, `pt-BR`, `es`, `de`, `fr`, `it`, and `zh`).

## Mathematical & Topological Principles

Edge evaluation is based on two-manifold interior edge topology and dihedral angle computation between adjacent face normals.

### 1. Interior Edge Filtering

Let $E$ be the set of candidate edges resolved from the current scene selection. An edge $e \in E$ is processed as an **interior edge** if and only if it is incident to exactly two adjacent faces:

$$\left\vert{} \mathcal{F}(e) \right\vert{} = 2, \quad \mathcal{F}(e) = \{f_1, f_2\}$$

Boundary edges ($\left\vert{}\mathcal{F}(e)\right\vert{} = 1$) and non-manifold edges ($\left\vert{}\mathcal{F}(e)\right\vert{} > 2$) are skipped so open mesh borders are not misclassified as interior smoothing transitions.

### 2. Dihedral Angle Between Adjacent Faces

For two adjacent faces $f_1$ and $f_2$ sharing edge $e$, let $\hat{\mathbf{n}}_1$ and $\hat{\mathbf{n}}_2$ denote their unit normal vectors. The dihedral angle $\alpha$ (in degrees, $\alpha \in [0^\circ, 180^\circ]$) is computed from the angular separation between face normals:

$$\alpha = \frac{180^\circ}{\pi} \cdot \arccos\!\left(\operatorname{clamp}\!\left(\hat{\mathbf{n}}_1 \cdot \hat{\mathbf{n}}_2,\, -1.0,\, 1.0\right)\right)$$

Floating-point values are sanitized (`NaN` and `$\pm\infty$` guarded) prior to threshold comparison.

### 3. Smoothing Decision & `0°` Revert Rule

Let $\alpha_{\text{lim}} \in [0^\circ, 180^\circ]$ be the **Smoothing Angle** threshold, and let $c \in \{\text{true}, \text{false}\}$ indicate **Soften coplanar**.

* **When $\alpha_{\text{lim}} \le 0.0$:** Smoothing is explicitly disabled and reverted (`should\_soften = false`), restoring previously softened angular and coplanar edges so returning the control to `0°` cleanly brings edges back.
* **When $\alpha_{\text{lim}} > 0.0$:** An interior edge is marked to be softened if it satisfies the angular limit (with a small numerical tolerance $\varepsilon = 10^{-9}$) or meets the coplanar rule ($\alpha < 1.0^\circ$):

$$\text{should\_soften} = \left(\alpha \le \alpha_{\text{lim}} + 10^{-9}\right) \lor \left(c \land \alpha < 1.0^\circ\right)$$

### 4. Edge Flag State (`soft` & `hidden`)

For each evaluated interior edge, two boolean states are determined:

$$\text{val}_{\text{soft}} = \text{should\_soften}$$

$$\text{val}_{\text{hidden}} = \text{should\_soften} \land \text{hide\_edges}$$

When available, `core.mesh.edge_flags` and `core.mesh.stamp_edge_flags` are used to update flag tuple indices `[0]` (`soft`) and `[3]` (`hidden`) cleanly while preserving other flags, with direct attribute assignment (`edge.soft` and `edge.hidden`) as a fallback.

### 5. Selection & Recursive Group Traversal

Selection resolution adapts to the active selection set in `scene.selection`:

1. **Direct `Edge` or `Face` selection:** Evaluates only the selected interior edges or the edges belonging to selected faces, without pulling unrelated geometry from the scene.
2. **`Group` / Component selection:** Recursively traverses `group.mesh` (inspecting `.edges` or `.faces`) and `.children` across nested groups/components using a visited-ID guard (`id(obj)`) to prevent cycles, allowing smoothing on groups without manually entering group edit mode.
3. **Cache & Viewport Invalidation:** Marks affected meshes dirty (`_chunk_dirty = True`, bumping `_mut_serial`/`_flags_gen` where present) and calls the scene/viewport refresh hooks available in the running version (`bump_view`, `bump_shown`, `invalidate_groups`, `invalidate_chunks`, `notify_scene_changed`, `mark_dirty`, `update`); `scene.selection` is left untouched.

## User Interface & Side Panel Controls

The **Smooth Edges** panel is registered via `app.add_panel()` and accessed through **Extensions → Smooth Edges → Show Panel** (without adding toolbar buttons). Control states persist automatically across sessions via `QSettings` under `plugins/suavizar_arestas/panel`.

### Section: Smoothing Angle

| Control Name | Type | Range / Options | Description |
| :--- | :--- | :--- | :--- |
| **Angle Slider** | `QSlider` | `0°` to `180°` (step `1°`, ticks every `30°`) | Adjusts the maximum dihedral angle threshold and triggers debounced live preview (`60 ms` single-shot `QTimer`). |
| **Angle SpinBox** | `QDoubleSpinBox` | `0°` to `180.0°` (step `1°`, `1` decimal) | Synchronized numeric input (`78 px` fixed width); commits through the undo history `120 ms` after the last edit. |

### Section: Options

| Control Name | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **Hide softened edges** | `QCheckBox` | Unchecked (`false`) | Sets `edge.hidden = True` on softened edges so they are hidden in normal rendering and shown mainly along camera silhouettes or hidden-geometry views. |
| **Soften coplanar** | `QCheckBox` | Unchecked (`false`) | Softens edges between nearly coplanar adjacent faces ($\alpha < 1^\circ$) when the smoothing angle limit is active (`> 0°`). |

### Section: Feedback & Menu Integration

* **Status Feedback (`QLabel`):** Displays live status and edge counts (`{n} edge(s) in preview.`, `{n} edge(s) softened.`, `Select edges, faces, or groups first.`, or error messages) with word wrapping.
* **Menu Entry (`Extensions → Smooth Edges → Show Panel`):** Locates or creates the localized `Extensions` menu in the main `QMenuBar` (recognizing aliases across languages such as `Extensions`, `Extensiones`, `Erweiterungen`, `Estensioni`, `Extensões`, `Plugins`, and `扩展`), attaches the `Smooth Edges` submenu, and provides a checkable `Show Panel` toggle synchronized with the dock widget's visibility and tab state.

## Localization (`i18n`)

American English (`en`) is the primary source language in code (`_SOURCE_LANG = "en"`), so `tr()` returns source strings directly when `en` / `en-US` is active and loads JSON catalogs from `i18n/` for other locales:

| Locale File | Language | Notes |
| :--- | :--- | :--- |
| `i18n/pt-BR.json` | Portuguese (Brazil) | UTF-8 JSON catalog (`_lang`: `"pt-BR"`) |
| `i18n/es.json` | Spanish | UTF-8 JSON catalog (`_lang`: `"es"`) |
| `i18n/de.json` | German | UTF-8 JSON catalog (`_lang`: `"de"`) |
| `i18n/fr.json` | French | UTF-8 JSON catalog (`_lang`: `"fr"`) |
| `i18n/it.json` | Italian | UTF-8 JSON catalog (`_lang`: `"it"`) |
| `i18n/zh.json` | Simplified Chinese | UTF-8 JSON catalog (`_lang`: `"zh"`) |

## Installation & Folder Structure

To install the plugin in IngeTrazo:

1. Copy the plugin folder into IngeTrazo's plugins directory (**Extensions ▸ Open plugins folder** opens it for you):
   * **Windows:** `%APPDATA%\ingetrazo\plugins\igz_smooth_edges`
   * **Linux:** `~/.local/share/ingetrazo/plugins/igz_smooth_edges` (honours `$XDG_DATA_HOME`)

2. Verify the folder layout, including `icons/smooth_edges.svg` (and optional `smooth_edges_light.svg` for dark palettes) and `i18n/*.json`:

```text
igz_smooth_edges/
├── __init__.py                # Entry point, Extensions menu lookup, dock management & theme watcher
├── core/
│   ├── __init__.py            # tr() localization loader & theme-aware SVG icon loader
│   ├── geometry.py            # Dihedral angle & face/edge topology helpers
│   └── panel.py               # SuavizarArestasPanel QWidget, debounced preview & QSettings state
├── tools/
│   ├── __init__.py            # Tool registry (ALL)
│   └── soften_edges.py        # Selection/group traversal, dihedral filtering, preview & undo runner
├── icons/
│   ├── smooth_edges.svg       # Panel tab, header & menu icon
│   └── smooth_edges_light.svg # Optional high-contrast variant for dark themes
└── i18n/
    ├── pt-BR.json
    ├── es.json
    ├── de.json
    ├── fr.json
    ├── it.json
    └── zh.json

```

3. Launch or reload plugins in IngeTrazo and open **Extensions → Smooth Edges → Show Panel**.

### Install from the release or the catalog

The same folder is published as a one-folder ZIP,
[`igz_smooth_edges.zip`](https://github.com/em-rezende/Ingetrazo-igz-smooth-edges/releases/latest/download/igz_smooth_edges.zip),
attached to every [release](https://github.com/em-rezende/Ingetrazo-igz-smooth-edges/releases).
Install it from there or from the community catalog
(**Extensions ▸ Manage extensions…**, <https://ingetrazo.com/extensiones>);
[`PUBLISHING.md`](PUBLISHING.md) documents how the package is built, hashed
and listed.

## Technical Architecture

* **UI & Widget Framework:** PySide6 (`QWidget`, `QDockWidget`, `QSlider`, `QDoubleSpinBox`, `QCheckBox`, `QMenu`, `QAction`, `QSettings`, `QTimer`).
* **Subpackage Isolation:** `__init__.py` dynamically loads subpackages under `_suavizar_core` and `_suavizar_tools` to avoid module name collisions across plugins.
* **Undo/Redo System:** The live preview (`preview=True`) writes the flags directly, but first records each edge's original `soft`/`hidden` in a per-scene snapshot; `restaurar_previa()` puts that snapshot back when the panel closes and before Apply commits. Apply then executes `core.history.SoftenEdgesCommand(edges, soft=…)` and `HideEdgesCommand(edges, hidden=…)` — wrapped in a `CompoundCommand` when both are needed — through `viewport.history`, so edges inside groups and components are recorded too and the whole change is a single undo step. Hosts older than 0.6.3 (no such commands) fall back to direct mutation.
* **Viewport & Mesh Integration:** Interacts with `core.mesh` (`edge_flags`, `stamp_edge_flags`, `EDGE_FLAG_DEFAULTS`, `_chunk_dirty`, `_mut_serial`) and `Group` / scene objects in the active viewport.

## License

GPL-3.0-or-later — the same license as IngeTrazo.

See [https://www.gnu.org/licenses/gpl-3.0.html](https://www.gnu.org/licenses/gpl-3.0.html).

Copyright (C) 2026 Ezequiel M. Rezende.

This program is free software: you can redistribute it and/or modify it
under the terms of the GNU General Public License, version 3 or later,
as published by the Free Software Foundation.

This program is distributed in the hope that it will be useful, but
**without any warranty**; without even the implied warranty of
**merchantability** or **fitness for a particular purpose**. See the
GNU General Public License for more details.

