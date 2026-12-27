# Submission staging — `igz_smooth_edges` for the IngeTrazo catalog

> **Status (2026-12-26): submission withdrawn.** After the review of
> [PR #478](https://github.com/ingelibre/ingetrazo-extensions/pull/478) we asked
> to withdraw this entry: since **IngeTrazo 0.6.4** the native **Suavizar
> arestas** / **Soften Edges** command already does this, and the extension only
> *complements* it. Nothing here is listed in the catalog; the folder is kept for
> reference and the v1.0.4 package stays available from the repository releases.
>
> **Status (26/12/2026): submissão retirada.** Após a revisão do
> [PR #478](https://github.com/ingelibre/ingetrazo-extensions/pull/478), pedimos a
> retirada desta ficha: desde a **0.6.4** o IngeTrazo já traz o comando nativo
> **Suavizar arestas** / **Soften Edges**, e a extensão apenas o *complementa*.
> Nada aqui está listado no catálogo; a pasta fica como referência e o pacote
> v1.0.4 continua disponível nas *releases* do repositório.

This folder holds the **prepared but not yet published** catalog submission.
Nothing here is pushed automatically. The final pull request to
[`ingelibre/ingetrazo-extensions`](https://github.com/ingelibre/ingetrazo-extensions)
is opened **only after the author confirms**.

## What is ready

| File | Purpose |
|---|---|
| `extensions/igz_smooth_edges.toml` | The catalog entry (`extensions/igz_smooth_edges.toml`). |
| `screenshots/igz-smooth-edges.png` | The picture for `screenshots/igz-smooth-edges.png` (1200×750, 194 KB, with the 1.0.4 toolbar). |
| `../dist/igz_smooth_edges.zip` | The installable package (single folder `igz_smooth_edges/` + `__init__.py`), built by `../build_dist.py`. |
| `../dist/igz_smooth_edges.zip.sha256` | Checksum of the ZIP (`sha256sum` format). |

- **Version:** `1.0.4` (read from `VERSION` in `igz_smooth_edges/__init__.py`).
- **SHA-256 of the ZIP:**
  `36ad1d219953cb517de45f7212e612b2110ab44e292a5e25266eb77f29f12055`
- **Source:** <https://github.com/em-rezende/Ingetrazo-igz-smooth-edges>
  (branch `main`, tag `v1.0.4`).
- **`ingetrazo = "0.6.4"`** — the 0.6.4 series, the one that introduced the
  native **Suavizar arestas** / **Soften Edges** command that this extension
  complements (as asked in the review of PR #478).

## Steps to run AFTER confirmation

1. **Create the release** so the `download` URL exists (uploads the exact ZIP
   whose hash is in the TOML):

   ```powershell
   gh release create v1.0.4 dist\igz_smooth_edges.zip dist\igz_smooth_edges.zip.sha256 `
       --repo em-rezende/Ingetrazo-igz-smooth-edges `
       --title "igz_smooth_edges 1.0.4" --notes "Smooth Edges for IngeTrazo (v1.0.4): complements the built-in Soften Edges; removes the history.undo/redo hook"
   ```

2. **Add the entry** to the catalog repo and open the PR:

   ```powershell
   gh repo fork ingelibre/ingetrazo-extensions --clone
   cd ingetrazo-extensions
   Copy-Item ..\Ingetrazo-igz-smooth-edges\ingetrazo-extensions-submission\extensions\igz_smooth_edges.toml extensions\igz_smooth_edges.toml
   Copy-Item ..\Ingetrazo-igz-smooth-edges\ingetrazo-extensions-submission\screenshots\igz-smooth-edges.png screenshots\igz-smooth-edges.png
   python tools\catalog.py check igz_smooth_edges
   git checkout -b add-igz-smooth-edges
   git add extensions/igz_smooth_edges.toml screenshots/igz-smooth-edges.png
   git commit -m "Add igz_smooth_edges (Smooth Edges)"
   git push -u origin add-igz-smooth-edges
   gh pr create --repo ingelibre/ingetrazo-extensions --fill
   ```

## Notes for the reviewer

- **It complements, it does not replace:** the entry (`name`, `summary` and
  `description`, in Spanish, English and Portuguese) says the extension
  complements IngeTrazo's native **Suavizar arestas** / **Soften Edges**
  command, available since 0.6.4 under *Edit ▸ Soften Edges…* and in the
  right-click menu, so nobody thinks the program lacks it.
- **1.0.4 history fix:** `_registrar_ctx_historico` is gone; the extension no
  longer replaces `history.undo` / `history.redo`. After Apply it only calls
  `viewport.notify_scene_changed()` (with the old refresh helpers kept only as
  a fallback for hosts without that method), so Ctrl+Z / Ctrl+Y stay fast on
  large models.
- `__init__.py` defines `setup(app)` at top level; it registers the dockable
  panel with `app.add_panel()` and the menu entry under *Extensions*.
- The extension is self-contained: PySide6 only, plus IngeTrazo's own
  `core.mesh` / `core.history` imported defensively. No network, no
  subprocesses, no file deletion.
- GPL-3.0-or-later, like IngeTrazo (`LICENSE` in the repository root).

## Adjust before publishing, if needed

- `ingetrazo` in the TOML — set it to the IngeTrazo version you actually
  tested with.
- If the ZIP changes, recompute `sha256` (`python build_dist.py` **and**
  re-upload the release asset) and update the TOML.
