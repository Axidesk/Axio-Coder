# tool_conferir_imagens_do_projeto

Varre o HTML e o CSS do projeto, extrai as imagens referenciadas e diz quais
NUNCA foram olhadas por voce. E a versao para sites do guard que ja existia na
publicacao de artigos.

## Por que isto existe

MEDIDO a 2026-12-01: o guard `conferir_imagens` so era chamado por
`tools/publicacao.py`. Nenhum site, landing ou layout o usava - ou seja, uma
imagem podia entrar num site sem nunca ter sido vista. Era o buraco.

O guard nao pergunta se a imagem e boa (isso e juizo, e e seu). Pergunta se ela
**foi vista**, o que e um facto: o sha256 dos bytes esta em
`.axio/imagens_vistas.json`, gravado por `tool_ver_imagem` e por
`tool_gerar_imagem`.

## O que conta como referencia

- `<img src>` e `srcset`
- `url(...)` de CSS (fundo de seccao, cartao, botao)
- `.html`, `.htm`, `.css`, `.vue`, `.svelte`, `.jsx`, `.tsx`

Ficam de fora `data:` (base64 embutido), `mailto:`, `#` e tudo o que nao tenha
extensao de imagem.

## Como se le o resultado

- `nunca foi olhada por mim` -> abra com `tool_ver_imagem` e decida: serve? Se nao,
  troque ou gere outra com `tool_gerar_imagem`.
- `nao carrega` -> caminho errado ou ficheiro que nao existe. Este e o defeito que
  rebenta a pagina em producao e nao aparece no editor.
- `maior do que o limite de leitura` -> imagem acima de 8 MB: comprima.

## Quando correr

Antes de dizer que um layout esta pronto - e antes de publicar. Uma pagina com
uma imagem quebrada entrega o mesmo que uma pagina com texto errado.

## O limite

O guard usa o sha256 dos bytes. Se a imagem for reprocessada (redimensionada,
recomprimida) depois de ter sido vista, a marca deixa de bater e ela volta a
aparecer como "nunca olhada". Isso e intencional: e outra imagem, e tem de ser
vista outra vez.
