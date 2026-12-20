# tool_ver_com_visao — critica de imagem por um modelo com visao nativa

Pede a um modelo Gemini que OLHE a imagem (ou a tela/janela capturada) e devolva uma critica em texto:
proporcao, objetos a flutuar, alinhamento, luz, material. E o "olho" que o OCR nao tem.

## Parametros

- `caminho` — imagem do projeto (ex: `gerados/coder/imagens/cena.png`). Vazio usa a tela ou a janela.
- `janela` — titulo, hwnd ou `pid:<n>` de uma janela do Windows; tira print dela e analisa. Ignorado quando ha `caminho`.
- `pergunta` — o que quer saber, em linguagem natural. Vazio usa a critica de cena padrao (diretor de arte).
- `modelo` — forca um modelo de visao (ex: `gemini-3.8-flash`). Vazio percorre a cadeia (3.8-flash -> 3.5-flash -> 3.5-flash-lite).

## Detalhes

- Limite de 18 MB por imagem.
- A resposta vem com `[modelo]` no inicio e a origem no fim.
- Em falha de provedor (UNAVAILABLE/overloaded) tenta o proximo modelo da cadeia.
