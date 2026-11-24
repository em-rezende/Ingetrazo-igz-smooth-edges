# Submission staging — `igz_smooth_edges` for the IngeTrazo catalog

This folder holds the **prepared but not yet published** catalog submission.
Nothing here is pushed automatically. The final pull request to
[`ingelibre/ingetrazo-extensions`](https://github.com/ingelibre/ingetrazo-extensions)
is opened **only after the author confirms**.

## What is ready

| File | Purpose |
|---|---|
| `extensions/igz_smooth_edges.toml` | The catalog entry (`extensions/igz_smooth_edges.toml`). |
| `screenshots/igz-smooth-edges.png` | The picture for `screenshots/igz-smooth-edges.png` (1200×750, 217 KB). |
| `../dist/igz_smooth_edges.zip` | The installable package (single folder `igz_smooth_edges/` + `__init__.py`), built by `../build_dist.py`. |
| `../dist/igz_smooth_edges.zip.sha256` | Checksum of the ZIP (`sha256sum` format). |

- **Version:** `1.0.2` (read from `VERSION` in `igz_smooth_edges/__init__.py`).
- **SHA-256 of the ZIP:**
  `ec200a25319c7123ae20bbd6702e1e22539960fa528473338108787e569e05c0`
- **Source:** <https://github.com/em-rezende/Ingetrazo-igz-smooth-edges>
  (branch `main`, tag `v1.0.2`).
- **`ingetrazo = "0.6.3"`** — the 0.6.3 series (latest release 0.6.3.2). The
  catalog regex accepts at most three numeric parts, so the fourth is omitted.

## Steps to run AFTER confirmation

1. **Create the release** so the `download` URL exists (uploads the exact ZIP
   whose hash is in the TOML):

   ```powershell
   gh release create v1.0.2 dist\igz_smooth_edges.zip dist\igz_smooth_edges.zip.sha256 `
       --repo em-rezende/Ingetrazo-igz-smooth-edges `
       --title "igz_smooth_edges 1.0.2" --notes "Smooth Edges for IngeTrazo (v1.0.2)"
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
