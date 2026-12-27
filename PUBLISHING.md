# Publishing this extension to the IngeTrazo catalog

*[Português abaixo](#português).*

This extension is listed in the community catalog at
<https://ingetrazo.com/extensiones>, whose entries live in
<https://github.com/ingelibre/ingetrazo-extensions> (`extensions/<id>.toml`).

The catalog **holds no code**: each entry names the author's file by URL **and**
its SHA-256, so what a maintainer reviewed is exactly what users download.

## 1. The installable package

IngeTrazo installs one of:

- a single `.py` file, or
- a **`.zip` holding exactly one folder with an `__init__.py`** inside (a Python
  package).

This extension is multi-file, so it ships as a **package ZIP**. The folder is
`igz_smooth_edges/`:

```text
igz_smooth_edges/
├── __init__.py                # defines setup(app) — the entry point IngeTrazo loads
├── core/                      # tr(), theme-aware SVG loader, geometry, panel
├── tools/                     # selection traversal, dihedral filter, preview snapshot & history commands
├── i18n/                      # pt-BR, es, de, fr, it, zh (JSON; English is the source)
└── icons/                     # smooth_edges.svg, show_panel.svg (tinted at runtime for light/dark palettes)
```

`__init__.py` **defines** a top-level `setup(app)` because both IngeTrazo and
the catalog checker look for a `setup` function or a `Tool` subclass **in the
package's `__init__.py`**.

## 2. Build the ZIP and compute the hash

```powershell
python build_dist.py
```

[`build_dist.py`](build_dist.py) walks `igz_smooth_edges/`, skips
`__pycache__`/`.pyc`, sorts the members and stamps a fixed date on every entry,
so the same sources always produce the same bytes. It reads `VERSION` from
`igz_smooth_edges/__init__.py` (currently **1.0.4**) and writes two files in
`dist/` (both git-ignored, both uploaded to the release):

- `igz_smooth_edges.zip` — the installable package;
- `igz_smooth_edges.zip.sha256` — `sha256sum` format (`<hash>  <file>`), the
  same value that goes into the catalog TOML.

On Windows you may verify with:

```powershell
certutil -hashfile dist\igz_smooth_edges.zip SHA256
Get-Content dist\igz_smooth_edges.zip.sha256
```

## 3. Publish and tag

1. Push the source to
   <https://github.com/em-rezende/Ingetrazo-igz-smooth-edges>.
2. Create a release with a **tag** (`v1.0.4`), attaching
   `dist/igz_smooth_edges.zip` and `dist/igz_smooth_edges.zip.sha256`.
3. Point `download` at that exact asset, e.g.
   `https://github.com/em-rezende/Ingetrazo-igz-smooth-edges/releases/download/v1.0.4/igz_smooth_edges.zip`.
   Never point `download` at `main`/`master` — the catalog rejects branch URLs.

## 4. Open the pull request

Copy the prepared entry to
`ingetrazo-extensions/extensions/igz_smooth_edges.toml`, add the screenshot to
`ingetrazo-extensions/screenshots/igz-smooth-edges.png`, and open a pull
request. A robot checks the entry within a minute (complete fields, free
licence, matching SHA-256, and a `setup(app)`/`Tool`); it reads the code and
never runs it.

The entry prepared in this repository is
[`ingetrazo-extensions-submission/extensions/igz_smooth_edges.toml`](ingetrazo-extensions-submission/extensions/igz_smooth_edges.toml).

Validate it against the catalog's own checker before sending the PR:

```powershell
gh repo fork ingelibre/ingetrazo-extensions --clone
cd ingetrazo-extensions
Copy-Item ..\Ingetrazo-igz-smooth-edges\ingetrazo-extensions-submission\extensions\igz_smooth_edges.toml extensions\igz_smooth_edges.toml
Copy-Item ..\Ingetrazo-igz-smooth-edges\ingetrazo-extensions-submission\screenshots\igz-smooth-edges.png screenshots\igz-smooth-edges.png
python tools\catalog.py check igz_smooth_edges
```

> The only imports outside the standard library are `PySide6` (the same Qt
> binding IngeTrazo ships) and IngeTrazo's own `core.mesh` / `core.history`,
> imported defensively. No network, no subprocesses, no file deletion: the
> checker should report an empty list.

---

# Publicação no catálogo do IngeTrazo

Esta extensão é listada no catálogo comunitário em
<https://ingetrazo.com/extensiones>, cujas fichas ficam em
<https://github.com/ingelibre/ingetrazo-extensions> (`extensions/<id>.toml`).
O catálogo **não guarda código**: cada ficha informa a URL do arquivo do autor
**e** seu SHA-256, então o que o mantenedor revisou é exatamente o que os
usuários baixam.

## 1. O pacote instalável

O IngeTrazo instala um `.py` único **ou** um `.zip` contendo **exatamente uma
pasta com `__init__.py`** (um pacote Python). Como esta extensão tem vários
arquivos, ela é distribuída como **ZIP de pacote**: `igz_smooth_edges/`.

O `__init__.py` **define** um `setup(app)` de topo, pois tanto o IngeTrazo
quanto o robô do catálogo procuram uma função `setup` ou uma subclasse de `Tool`
**no `__init__.py` do pacote**.

## 2. Gerar o ZIP e calcular o hash

```powershell
python build_dist.py
```

O script percorre `igz_smooth_edges/`, ignora `__pycache__`/`.pyc`, ordena os
arquivos e grava uma data fixa em cada entrada, então as mesmas fontes sempre
geram os mesmos bytes. Ele lê `VERSION` em `igz_smooth_edges/__init__.py`
(hoje **1.0.4**) e cria em `dist/` (pasta ignorada pelo Git, enviada como
assets da *release*):

- `igz_smooth_edges.zip` — o pacote instalável;
- `igz_smooth_edges.zip.sha256` — formato `sha256sum` (`<hash>  <arquivo>`), o
  mesmo valor que vai na ficha do catálogo.

## 3. Publicar e etiquetar

1. Envie o código para
   <https://github.com/em-rezende/Ingetrazo-igz-smooth-edges>.
2. Crie uma *release* com uma **tag** (`v1.0.4`) e anexe
   `dist/igz_smooth_edges.zip` e `dist/igz_smooth_edges.zip.sha256`.
3. Aponte `download` para esse asset exato. **Nunca** aponte `download` para
   `main`/`master` — o catálogo rejeita URLs de branch.

## 4. Abrir o pull request

Copie a ficha preparada para
`ingetrazo-extensions/extensions/igz_smooth_edges.toml`, adicione o screenshot
em `ingetrazo-extensions/screenshots/igz-smooth-edges.png` e abra o pull
request. Um robô verifica a ficha em ~1 minuto (campos completos, licença livre,
SHA-256 correspondente e `setup(app)`/`Tool`); ele lê o código e nunca o executa.

Use `python tools\catalog.py check igz_smooth_edges` no clone do catálogo para
validar a ficha antes de enviar o PR.

## Licença

GPL-3.0-or-later — a mesma do IngeTrazo.

