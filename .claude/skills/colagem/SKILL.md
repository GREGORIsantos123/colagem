---
name: colagem
description: Cria vídeos no estilo COLAGEM DE PAPEL (editorial tipo Vox) — fundo kraft, recortes P&B em retícula com borda de papel rasgado, vermelho gráfico (raios, círculos, tiras), fita, jornal, filme, títulos serifados (branco + itálico vermelho), legenda mono com palavra-chave vermelha e animação stop-motion a 12fps. Use quando pedirem "vídeo colagem", "estilo colagem", "estilo Vox", "recorte de papel" ou passarem um tema para virar vídeo nesse estilo. 16:9 YouTube por padrão, sem narração (texto na tela + legenda).
---

# Colagem — vídeo editorial de papel recortado

Motor próprio em `engine/colagem.py` (Python + PIL + numpy + ffmpeg). Tudo é desenhado proceduralmente: não precisa de banco de imagens.

## Fluxo
1. **Roteiro**: divida o tema em cenas de 3–5 s. Cada cena tem:
   - `kicker`: sobretítulo curto em mono, em caixa alta;
   - `line1`: frase em serifa branca;
   - `line2`: punchline em itálico vermelho;
   - `caption`: legenda do rodapé;
   - `keywords`: palavras que ficam em vermelho.
   Mostre o roteiro ao usuário antes de renderizar se ele não deu o texto.
1a. **IMAGENS — fonte principal: Google Imagens, em PORTUGUÊS/BRASIL primeiro.**
   O tema é brasileiro, então as imagens também são: embalagens que existem no Brasil (Elma Chips etc.), festas brasileiras, gôndolas de mercado BR e matérias de jornal BR (liberado).
   Só busque em inglês quando não houver resultado em português. Nunca use gente ou lugar de outro país quando o tema é Brasil.
   Passo a passo:
   1. Abra `google.com` no Chrome (Claude in Chrome).
   2. Rode JS na aba: `fetch('/search?q=<termo>&udm=2&hl=pt-BR')` e extraia as URLs originais com a regex `\["(https?://[^"]+?)",(\d+),(\d+)\]`.
      - Descarte as do domínio gstatic.
      - Corte a query string das URLs (o retorno da ferramenta bloqueia query strings).
      - Guarde o resultado em `window.__o` e leia em fatias para não truncar.
   3. Salve as linhas "chave url" num `urls.txt` e rode
      `python -I <engine>/baixar_urls.py projetos/<slug>/fotos_br urls.txt --cut <prefixos de objetos>`.
      Embalagens e pessoas recebem o recorte de fundo. Fotos de cena e matérias ficam inteiras em `raw/` e viram "foto impressa" rasgada com `photo(raw_path, w=...)`.
   4. Monte uma prancha de contato, olhe e escolha.
   - **Produto herói** = o mais icônico do tema (ex.: Ruffles ou Cheetos), sempre colorido.
1b. **Fotos livres (alternativa)** (preferível aos desenhos): busque e recorte com
   `python -I <engine>/fotos.py projetos/<slug>/fotos "chave=termo em inglês" ... --n 3`.
   O script baixa fotos de licença livre do Wikimedia Commons, remove o fundo com rembg e grava os créditos em `creditos.txt`. Depois:
   - monte uma prancha com `fotos/cut/*.png`, olhe e escolha os melhores recortes;
   - use `photo(path, h=..., crop=(x0,y0,x1,y1))` no roteiro. Ele aplica retícula P&B, borda rasgada e sombra.
   - Se a peça vier com fundo sujo, aumente `alpha_cut` (até ~150). Se o objeto estiver junto de outros, use `crop`.
   Termos genéricos funcionam melhor ("potato chips isolated", "red apple isolated"). Alguns downloads falham por limite de acesso: rode de novo.
1c. **Produtos reais** (embalagens das marcas do tema): baixe e recorte com
   `python -I <engine>/produtos.py projetos/<slug>/fotos "chave=marca" ... --n 4`. Ele usa o Open Food Facts, que às vezes bloqueia por limite de acesso: espere alguns minutos e tente de novo.
   Use `photo(..., color=True)` nos produtos. Assim as marcas ficam COLORIDAS e o resto da colagem fica P&B.
   - **Tremedeira:** o padrão é `wobble=0`. Coloque `wobble=.3–.35` só nos objetos principais (produto herói, coroa, foto central).
2. **Projeto**: crie `projetos/<slug>/video.py` copiando `projetos/era-do-salgadinho/video.py` como modelo.
3. **Composição**: monte cada cena com `Scene(...)` + `scene.add(Layer(...))`. O texto fica à esquerda e a colagem à direita (x ~ 850–1880). Siga esta ordem de camadas:
   1. fundo: jornal, raios, círculo vermelho, tira rasgada;
   2. objeto herói;
   3. fita;
   4. detalhes: chips, setas;
   5. impacto: `slap` com `shake` em selos, carimbos e X.
4. **Prévia**: `python video.py frames` gera JPGs em `saida/`. Olhe os frames e corrija o layout.
5. **Render**: `python video.py` gera um MP4 1920x1080 30 fps com SFX sintetizados (papel, carimbo, transição, digitação e uma batida grave de fundo). Leva cerca de 3 min por 20 s.

## Biblioteca de peças (engine)
- **Papel e gráfico:**
  - `kraft_background`, `newspaper(headline)`, `ingredients_scrap`, `film_strip(frames=[imgs])`, `tape`;
  - `red_circle`, `sunburst(color)`, `torn_strip(color)`, `red_arrow`, `red_x`, `stamp(text)`;
  - `polaroid(img, caption)`, `price_tag(text)`, `warning_label("SÓDIO")`, `bunting`.
- **Objetos em retícula:** `chips_bag`, `chip`, `crown`, `balloon(red=)`, `bowl_with_chips`, `apple`, `almond`, `chickpea`, `carrot`, `protein_bar`, `shelf`.
- **Novos objetos:** desenhe uma máscara (L) + luminância (numpy) → `shaded(mask, lum)`. Depois passe por `finish(base, spot)`, que aplica retícula, a tinta vermelha do `spot`, a borda rasgada e a sombra.
- **Animação** (`Layer`):
  - `enter` = `drop` | `pop` | `slap` | `slide_l` | `slide_r` | `rise` | `up`;
  - `path=lambda tl: {dx, dy, rot, scale}` para movimentos próprios (girar, cair, empurrar);
  - `wobble` é o "tremido" do stop-motion; `shake` faz a câmera tremer no impacto.
- **Automáticos:** transição com folha vermelha rasgada entre cenas, push-in de câmera, grão, vinheta, flicker e fade final.

## Regras de estilo
- A paleta é só kraft, tinta preta, papel creme e vermelho `#D42626`. Os objetos ficam sempre em P&B com retícula. O vermelho só aparece em elementos gráficos e detalhes.
- Use no máximo uma palavra-chave vermelha por legenda e um impacto (`slap`) forte por cena.
- Marcas reais não entram: invente nomes (ex.: "KROK!").
- Nada de narração: o texto conta a história.
