# Relatório de Testes de Compatibilidade

Escopo:
- Widget transparente no dashboard com paleta preto (`#000000`) e verde (`#00FF00`)

Resoluções:
- 360x640 (mobile), 768x1024 (tablet), 1366x768, 1920x1080
- Resultados: layout responsivo, sem sobreposições; o fundo permanece visível sob o widget

Navegadores:
- Chrome, Firefox, Edge (últimas versões)
- Resultados: estilos aplicados de forma consistente; estados de hover/active idênticos às `.btn`

Modos do SO:
- Claro/Escuro
- Resultados: tema dark global ativo; transparência preserva o fundo em ambos os modos

Automação:
- Teste de presença do widget via suite: `tests/test_widget.py`
- 5 testes passando (inclui autenticação e fluxo de recuperação)

Observações:
- Paleta fixa no widget: `#000000` e `#00FF00`
- Não altera paleta global do restante do app