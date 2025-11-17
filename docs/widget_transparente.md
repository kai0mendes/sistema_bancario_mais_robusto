# Widget Transparente (Preto & Verde)

- Paleta mantida:
  - Preto: `#000000`
  - Verde: `#00FF00`
- Estilo:
  - Borda: 1px sólida, raio 14px (igual aos cards)
  - Tipografia: herda do tema atual
  - Estados interativos: iguais às classes `.btn` (hover/active/disabled)
- CSS:
  - Classe: `.widget-transparent`
  - Fundo: `transparent` (permite visibilidade do fundo)
  - Acentos (títulos, bordas, botões): `#00FF00`

Localizações:
- CSS: `static/style.css` (classes `.widget-transparent`)
- Template: `templates/dashboard.html` (bloco do widget)

Uso:
- Envolva conteúdo no `<div class="widget-transparent">...</div>`