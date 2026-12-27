# Suavizar Arestas (`igz_smooth_edges`) — Plugin para IngeTrazo

- **Autor:** Ezequiel M. Rezende
- **Data:** 2026-11-24
- **Versão:** 1.0.4
- **Licença:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html) (a mesma do IngeTrazo — veja [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

---
## Captura de Tela
![Suavizar Arestas — Captura de Tela](screenshots/igz_smooth_edges.png)

## Visão Geral

O plugin **Suavizar Arestas (`igz_smooth_edges`)** é uma ferramenta técnica de sombreamento de malha e visibilidade de arestas desenvolvida para o IngeTrazo que **complementa o comando nativo «Suavizar arestas» do IngeTrazo** (presente desde a 0.6.4 em **Editar ▸ Suavizar arestas…** e no menu de contexto: **Suavizar** e **Suavizar arestas…**). Ele avalia os ângulos diedros entre faces adjacentes ao longo de arestas internas e atualiza interativamente as flags de suavização e ocultação, suportando tanto seleções diretas de arestas/faces quanto a travessia recursiva em hierarquias de `Group` e componentes.

O plugin oferece um painel lateral acoplável compacto com pré-visualização em tempo real com *debounce* (`QTimer`), uma barra de ferramentas dedicada **Suavizar Arestas** (`QToolBar`) e submenu em **Extensões** com as ações **Mostrar Painel** e **Suavizar Arestas**, integração atômica com o histórico de desfazer/refazer (`core.history.SoftenEdgesCommand` / `HideEdgesCommand` executados em `viewport.history`, com a prévia ao vivo revertida antes do Apply confirmar e ao fechar o painel), comportamento explícito de reversão em `0°` (incluindo arestas coplanares), alternância opcional da flag `hidden` para arestas suavizadas, carregamento de ícones SVG adaptáveis ao tema em tempo de execução e localização multilíngue (`en`, `pt-BR`, `es`, `de`, `fr`, `it` e `zh`).

## Importante — esta extensão complementa o comando nativo

Desde a versão **0.6.4** do IngeTrazo o programa já traz essa função: **Editar ▸ Suavizar arestas…** e, no menu do botão direito, **Suavizar** e **Suavizar arestas…**. O comando nativo suaviza as arestas selecionadas cujas faces se dobram até um ângulo, endurece as demais e pode suavizar também as coplanares, com **Ctrl+Z** num só passo, também dentro de grupos.

O Suavizar Arestas não supre uma falta do programa e não substitui esse comando: ele o **complementa** com um painel acoplável, botões rápidos na barra de ferramentas (**Mostrar Painel** e **Suavizar Arestas**) e pré-visualização ao vivo que acompanha o controle de ângulo enquanto ele se move, além das opções «Ocultar arestas suavizadas» e «Suavizar coplanares», ícones adaptáveis ao tema e sete idiomas. Se você só precisa do comando pontual, o nativo já basta.

## Notas da Versão

### 1.0.4

* Adicionada uma barra de ferramentas dedicada **Suavizar Arestas** (`QToolBar`), registrada via `app.add_toolbar` / `app.addToolBar` quando disponível ou `QMainWindow.addToolBar` em `TopToolBarArea` como *fallback*, com alternância de visibilidade no submenu do plugin.
* Adicionadas duas ações distintas tanto na barra de ferramentas quanto em **Extensões ▸ Suavizar Arestas**: **Mostrar Painel** (exibe, traz para frente ou oculta o painel acoplável) e **Suavizar Arestas** (aplica diretamente a suavização usando os parâmetros atuais do painel via `soften_edges.run(app, params, preview=False)`).
* Adicionado o ícone SVG separado e adaptável ao tema `icons/show_panel.svg` para **Mostrar Painel** junto ao `icons/smooth_edges.svg` para **Suavizar Arestas** (`currentColor` / `__ACCENT__`), ambos monitorados pelo `_ThemeWatch` para acompanhar mudanças na paleta do aplicativo em tempo de execução.
* Removido o gancho em `history.undo` / `history.redo` (`_registrar_ctx_historico`) que fazia todo **Ctrl+Z** / **Ctrl+Y** posterior do projeto passar por uma atualização completa da viewport; após Aplicar, o painel agora só chama `viewport.notify_scene_changed()`, mantendo o desfazer rápido em modelos grandes.
* A pré-visualização ao vivo continua salvando as flags originais das arestas e as devolvendo antes de o Apply confirmar e ao fechar o painel.
* Este README e a ficha do catálogo agora dizem que a extensão complementa o «Suavizar arestas» do IngeTrazo.

## Princípios Matemáticos e Topológicos

A avaliação das arestas baseia-se na topologia de arestas internas em malhas *2-manifold* e no cálculo do ângulo diedro entre as normais de faces adjacentes.

### 1. Filtragem de Arestas Internas

Seja $E$ o conjunto de arestas candidatas obtidas da seleção atual da cena. Uma aresta $e \in E$ é processada como uma **aresta interna** se, e somente se, for incidente a exatamente duas faces adjacentes:

$$\left\vert{} \mathcal{F}(e) \right\vert{} = 2, \quad \mathcal{F}(e) = \{f_1, f_2\}$$

Arestas de borda ($\left\vert{}\mathcal{F}(e)\right\vert{} = 1$) e arestas não-manifold ($\left\vert{}\mathcal{F}(e)\right\vert{} > 2$) são ignoradas para que contornos abertos da malha não sejam tratados incorretamente como transições internas de suavização.

### 2. Ângulo Diedro entre Faces Adjacentes

Para duas faces adjacentes $f_1$ e $f_2$ que compartilham a aresta $e$, sejam $\hat{\mathbf{n}}_1$ e $\hat{\mathbf{n}}_2$ seus vetores normais unitários. O ângulo diedro $\alpha$ (em graus, $\alpha \in [0^\circ, 180^\circ]$) é calculado a partir da separação angular entre as normais das faces:

$$\alpha = \frac{180^\circ}{\pi} \cdot \arccos\!\left(\operatorname{clamp}\!\left(\hat{\mathbf{n}}_1 \cdot \hat{\mathbf{n}}_2,\, -1.0,\, 1.0\right)\right)$$

Valores em ponto flutuante são sanitizados (protegidos contra `NaN` e $\pm\infty$) antes da comparação com o limiar.

### 3. Regra de Suavização e Reversão em `0°`

Seja $\alpha_{\text{lim}} \in [0^\circ, 180^\circ]$ o limite do **Ângulo de Suavização**, e seja $c \in \{\text{verdadeiro}, \text{falso}\}$ a opção **Suavizar coplanares**.

* **Quando $\alpha_{\text{lim}} \le 0.0$:** A suavização é explicitamente desativada e revertida (`deve_suavizar = False`), restaurando arestas angulares e coplanares suavizadas anteriormente para que retornar o controle a `0°` exiba novamente as arestas.
* **Quando $\alpha_{\text{lim}} > 0.0$:** Uma aresta interna é marcada para suavização se atender ao limite angular (com tolerância numérica $\varepsilon = 10^{-9}$) ou à regra de coplanaridade ($\alpha < 1.0^\circ$):

$$\text{deve\_suavizar} = \left(\alpha \le \alpha_{\text{lim}} + 10^{-9}\right) \lor \left(c \land \alpha < 1.0^\circ\right)$$

### 4. Estado das Flags da Aresta (`soft` e `hidden`)

Para cada aresta interna avaliada, dois estados booleanos são definidos:

$$\text{val}_{\text{soft}} = \text{deve\_suavizar}$$

$$\text{val}_{\text{hidden}} = \text{deve\_suavizar} \land \text{hide\_edges}$$

Quando disponíveis, `core.mesh.edge_flags` e `core.mesh.stamp_edge_flags` são utilizados para atualizar os índices `[0]` (`soft`) e `[3]` (`hidden`) da tupla de flags preservando os demais estados, com atribuição direta (`edge.soft` e `edge.hidden`) como alternativa (*fallback*).

### 5. Resolução de Seleção e Travessia Recursiva em Grupos

A coleta de arestas adapta-se aos objetos presentes em `scene.selection`:

1. **Seleção direta de `Edge` ou `Face`:** Avalia exclusivamente as arestas internas selecionadas ou as arestas pertencentes às faces selecionadas, sem incluir geometria não selecionada da cena.
2. **Seleção de `Group` / Componente:** Percorre recursivamente `group.mesh` (inspecionando `.edges` ou `.faces`) e `.children` ao longo de grupos/componentes aninhados usando um conjunto de controle (`id(obj)`) para evitar ciclos, permitindo aplicar a suavização diretamente ao grupo sem precisar entrar no modo de edição do grupo.
3. **Invalidação de Cache e Atualização da Viewport:** Marca as malhas afetadas como sujas (`_chunk_dirty = True`, incrementando `_mut_serial`/`_flags_gen` quando existirem) e notifica a viewport com `viewport.notify_scene_changed()` após o Apply (com *fallback* apenas se o método não existir); `scene.selection` não é alterada.

## Interface do Usuário, Barra de Ferramentas e Controles do Painel Lateral

O painel **Suavizar Arestas** é registrado via `app.add_panel()` e acessado pela barra de ferramentas **Suavizar Arestas** (`toolbar_suavizar_arestas`) ou em **Extensões → Suavizar Arestas**. O estado dos controles é persistido automaticamente entre sessões via `QSettings` em `plugins/suavizar_arestas/panel`.

### Ações da Barra de Ferramentas e do Submenu

| Nome da Ação | Ícone | Tipo | Descrição |
| :--- | :--- | :--- | :--- |
| **Mostrar Painel** | `icons/show_panel.svg` | `QAction` marcável | Exibe, traz para frente ou oculta o painel acoplável **Suavizar Arestas**, sincronizado com a visibilidade e a aba ativa do dock. |
| **Suavizar Arestas** | `icons/smooth_edges.svg` | `QAction` | Lê as configurações atuais do painel (`angulo`, `hide_edges`, `soften_coplanar`) — com *fallback* para os valores padrão se indisponível — e aplica a suavização imediatamente à seleção atual. |
| **Alternar Barra de Ferramentas** | *(sistema)* | `QAction` (`toggleViewAction`) | Incluída em **Extensões → Suavizar Arestas** para exibir ou ocultar a barra de ferramentas **Suavizar Arestas**. |

### Seção: Ângulo de Suavização

| Nome do Controle | Tipo | Intervalo / Opções | Descrição |
| :--- | :--- | :--- | :--- |
| **Controle Deslizante de Ângulo** | `QSlider` | `0°` a `180°` (passo `1°`, marcas a cada `30°`) | Ajusta o ângulo diedro máximo e dispara pré-visualização em tempo real com *debounce* (`QTimer` de `60 ms`). |
| **Caixa Numérica de Ângulo** | `QDoubleSpinBox` | `0°` a `180,0°` (passo `1°`, `1` decimal) | Entrada numérica sincronizada (largura fixa de `78 px`); confirma a alteração no histórico de desfazer `120 ms` após a última edição. |

### Seção: Opções

| Nome do Controle | Tipo | Padrão | Descrição |
| :--- | :--- | :--- | :--- |
| **Ocultar arestas suavizadas** | `QCheckBox` | Desmarcado (`false`) | Define `edge.hidden = True` nas arestas suavizadas, ocultando-as na renderização normal e exibindo-as apenas ao longo das silhuetas em relação à câmera ou no modo de geometria oculta. |
| **Suavizar coplanares** | `QCheckBox` | Desmarcado (`false`) | Suaviza arestas entre faces adjacentes quase coplanares ($\alpha < 1^\circ$) enquanto o limite de ângulo estiver ativo (`> 0°`). |

### Seção: Retorno de Status e Integração com Menu

* **Rótulo de Status (`QLabel`):** Exibe mensagens dinâmicas e contagem de arestas (`{n} aresta(s) na prévia.`, `{n} aresta(s) suavizada(s).`, `Selecione arestas, faces ou grupos primeiro.` ou mensagens de erro) com quebra automática de linha.
* **Entrada no Menu (`Extensões → Suavizar Arestas`):** Localiza ou cria o menu `Extensions` traduzido na `QMenuBar` principal (reconhecendo variações como `Extensions`, `Extensiones`, `Erweiterungen`, `Estensioni`, `Extensões`, `Plugins` e `扩展`), anexa o submenu `Suavizar Arestas` e disponibiliza **Mostrar Painel**, **Suavizar Arestas** e a alternância de visibilidade da barra de ferramentas.

## Internacionalização (`i18n`)

O inglês estadunidense (`en`) é o idioma-fonte principal no código (`_SOURCE_LANG = "en"`), fazendo com que `tr()` retorne diretamente as strings originais quando `en` / `en-US` está ativo e carregue os catálogos JSON de `i18n/` para os demais idiomas:

| Arquivo de Idioma | Idioma | Observações |
| :--- | :--- | :--- |
| `i18n/pt-BR.json` | Português (Brasil) | Catálogo JSON em UTF-8 (`_lang`: `"pt-BR"`) |
| `i18n/es.json` | Espanhol | Catálogo JSON em UTF-8 (`_lang`: `"es"`) |
| `i18n/de.json` | Alemão | Catálogo JSON em UTF-8 (`_lang`: `"de"`) |
| `i18n/fr.json` | Francês | Catálogo JSON em UTF-8 (`_lang`: `"fr"`) |
| `i18n/it.json` | Italiano | Catálogo JSON em UTF-8 (`_lang`: `"it"`) |
| `i18n/zh.json` | Chinês Simplificado | Catálogo JSON em UTF-8 (`_lang`: `"zh"`) |

## Instalação e Estrutura de Pastas

Para instalar o plugin no IngeTrazo:

1. Copie a pasta do plugin para o diretório de plugins do IngeTrazo (**Extensões ▸ Abrir pasta de plugins** abre esse diretório para você):
   * **Windows:** `%APPDATA%\ingetrazo\plugins\igz_smooth_edges`
   * **Linux:** `~/.local/share/ingetrazo/plugins/igz_smooth_edges` (respeita `$XDG_DATA_HOME`)

2. Verifique a estrutura de arquivos, incluindo `icons/show_panel.svg`, `icons/smooth_edges.svg` e `i18n/*.json`:

```text
igz_smooth_edges/
├── __init__.py                # Ponto de entrada, busca do menu Extensions, QToolBar, controle do dock e observador de tema
├── core/
│   ├── __init__.py            # Carregador de localização tr() e carregador de ícones SVG por tema
│   ├── geometry.py            # Cálculo de ângulo diedro e auxiliares topológicos de faces/arestas
│   └── panel.py               # Widget SuavizarArestasPanel, prévia com debounce e persistência QSettings
├── tools/
│   ├── __init__.py            # Registro de ferramentas (ALL)
│   └── soften_edges.py        # Travessia de seleção/grupos, filtro diedro, prévia e execução com undo
├── icons/
│   ├── show_panel.svg         # Ícone SVG adaptável ao tema para a ação "Mostrar Painel"
│   └── smooth_edges.svg       # Ícone SVG adaptável ao tema (ação "Suavizar Arestas", aba do painel e cabeçalho)
└── i18n/
    ├── pt-BR.json
    ├── es.json
    ├── de.json
    ├── fr.json
    ├── it.json
    └── zh.json
```

3. Inicie ou recarregue os plugins no IngeTrazo e utilize a barra de ferramentas **Suavizar Arestas** ou acesse **Extensões → Suavizar Arestas → Mostrar Painel**.

### Instalar pela release ou pelo catálogo

A mesma pasta é publicada como um ZIP de uma única pasta,
[`igz_smooth_edges.zip`](https://github.com/em-rezende/Ingetrazo-igz-smooth-edges/releases/latest/download/igz_smooth_edges.zip),
anexado a cada [release](https://github.com/em-rezende/Ingetrazo-igz-smooth-edges/releases).
Instale por ele ou pelo catálogo da comunidade
(**Extensões ▸ Gerenciar extensões…**, [https://ingetrazo.com/extensiones](https://ingetrazo.com/extensiones));
o [`PUBLISHING.md`](PUBLISHING.md) descreve como o pacote é gerado,
verificado e publicado.

## Arquitetura Técnica

* **Framework de Interface:** PySide6 (`QWidget`, `QDockWidget`, `QToolBar`, `QSlider`, `QDoubleSpinBox`, `QCheckBox`, `QMenu`, `QAction`, `QSettings`, `QTimer`).
* **Isolamento de Subpacotes:** `__init__.py` carrega dinamicamente os subpacotes sob `_suavizar_core` e `_suavizar_tools` para evitar colisões de nomes de módulos entre plugins.
* **Integração de Toolbar e Tema:** `_criar_ou_registrar_toolbar()` registra uma `QToolBar` móvel e flutuante (`toolbar_suavizar_arestas`) via `app.add_toolbar` / `app.addToolBar` ou `QMainWindow.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)`. Tanto `action_show_panel` quanto `action_smooth_edges` são monitoradas por `_ThemeWatch` para que mudanças de paleta/estilo atualizem automaticamente seus ícones SVG.
* **Sistema de Desfazer/Refazer:** A pré-visualização ao vivo (`preview=True`) grava as flags diretamente, mas antes registra o `soft`/`hidden` original de cada aresta em um *snapshot* por cena; `restaurar_previa()` devolve esse *snapshot* ao fechar o painel e antes de o Apply confirmar. O Apply então executa `core.history.SoftenEdgesCommand(edges, soft=…)` e `HideEdgesCommand(edges, hidden=…)` — dentro de um `CompoundCommand` quando os dois são necessários — por `viewport.history` e chama `viewport.notify_scene_changed()`, sem substituir `history.undo` nem `history.redo`. Em hosts anteriores a 0.6.3 (sem esses comandos) há *fallback* para mutação direta.
* **Integração com Viewport e Malhas:** Interage com `core.mesh` (`edge_flags`, `stamp_edge_flags`, `EDGE_FLAG_DEFAULTS`, `_chunk_dirty`, `_mut_serial`) e objetos `Group` / cena na viewport ativa.

## Licença

GPL-3.0-or-later — a mesma licença do IngeTrazo.

Veja [https://www.gnu.org/licenses/gpl-3.0.html](https://www.gnu.org/licenses/gpl-3.0.html).

Copyright (C) 2026 Ezequiel M. Rezende.

Este programa é um software livre: você pode redistribuí-lo e/ou modificá-lo
sob os termos da Licença Pública Geral GNU, versão 3 ou posterior,
conforme publicada pela Free Software Foundation.

Este programa é distribuído na esperança de que possa ser útil, mas
**SEM NENHUMA GARANTIA**; sem uma garantia implícita de **ADEQUAÇÃO A QUALQUER
MERCADO ou APLICAÇÃO EM PARTICULAR**. Veja a Licença Pública Geral GNU para
mais detalhes.
