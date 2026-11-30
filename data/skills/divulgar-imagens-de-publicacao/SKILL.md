---
name: divulgar-imagens-de-publicacao
description: "Prepara e confere as imagens de uma publicacao antes de publicar: recorte, o espelho do dev.to e o olhar antes de mandar. Usar quando a publicacao levar capturas."
author: Axio Coder
---
MEDIDO E CORRIGIDO A 2026-09-27. Nasceu da queixa do utilizador: "sai publicando qualquer coisa sem antes olhar se a imagem e boa pra postar".

## O QUE ACONTECEU (e o que eu nao vi durante uma rodada inteira)

O artigo do dev.to (id 4696597, `dev.to/axidesk/im-an-architect-i-built-an-ai-agent-that-draws-and-outputs-ifc-models-1j08`) ficou PUBLICADO com as TRES imagens quebradas. A pagina mostrava, em cada uma, o placebo do dev.to - a caixinha com "DEV - image no longer exists". O `body_markdown` sempre teve os enderecos certos (raw do GitHub) e o raw respondia 200 tanto a pedido direto como pelo proxy do dev.to (`media2.dev.to/dynamic/image/...`): o que estava partido era o ESPELHO que o dev.to guarda em `dev-to-uploads.s3.../uploads/articles/<id>`. Republicar o corpo (PUT com o mesmo markdown, so com os enderecos trocados) refez o espelho e as tres passaram a servir. LICAO: **publicar nao e confirmar** - quem confirma e ler a pagina publicada e comparar cada imagem.

## COMO SE PROVA (receita)
- O placebo tem tamanho fixo e sha256 estavel: 7062 bytes. Comparar o sha256 de cada `<img>` renderizado com ele distingue "ok" de "quebrada" sem olhar para a imagem.
- Leitura do artigo: `GET /api/articles/me/all?per_page=N` (traz `body_markdown` e `cover_image`) ou `GET /api/articles/<username>/<slug>`. **`GET /api/articles/<id numerico>` da 404** (medido), apesar de ser o que a documentacao anuncia.
- Escrita: `PUT /api/articles/<id>` com `{"article":{"body_markdown":...,"published":true}}`. **NUNCA mandar `published: false`** num artigo publicado - despromove-o a rascunho.
- ARMADILHA: mandar `tags` no PUT (lista de 4: ai, opensource, python, showdev) e recusado com "Tag list exceed the maximum of 4 tags". Omitir o campo PRESERVA as tags; a capa (`cover_image`) tambem fica, se `main_image` nao for enviado.
- **NAO existe endpoint de upload de imagem**: `POST /api/images/upload` da 404. As imagens tem de vir de um endereco publico.

## O OLHO ANTES DE PUBLICAR (regra pedida pelo utilizador)
1. Abrir cada imagem candidata e OLHAR (nao basta saber o nome): o que mostra, se se le a ~800 px de largura (a largura util no dev.to), e se casa com a LEGENDA que o texto lhe deu.
2. A imagem que ele reprovou foi a `visualizador-ifc.jpg`: meio quadro VAZIO a esquerda e so o modelo (uma arvore) a flutuar, sem contexto - "uma imagem tosca qualquer so mostrando a arvore". O certo era recortar ao visualizador (feito: `docs/interface/modelo-ifc.jpg`, 1020x1013) ou usar o desenho no Paint com a conversa ao lado (`docs/interface/paint-foguete.jpg`, 1920x790), que e o que a legenda do artigo prometia ("The agent drawing in MS Paint, with its reasoning next to it") e nao cumpria.
3. Ninguem da API gera imagem: o DeepSeek tem `deepseek-v4-flash`, `deepseek-v4-pro` e `deepseek-v4-flash-vision-exp` - e o "vision" e ENTRADA de imagem, nao geracao (api-docs.deepseek.com/guides/vision e /quick_start/pricing, lidos a 2026-09-27). Criativo que nao existe tem de ser FOTOGRAFADO do programa ou recortado de uma captura.

## AS IMAGENS DA MARCA
Vivem fora do repositorio, em `INSTITUCIONAL/REFATORADO/logos/`: `axidesk.jpg` (marca AXIDESK, 1408x768), `300x300 logo.png` (icone) e `cartaz.png` (cartaz, 3,2 MB - e da MARCA Axidesk, nao do Axio Coder: fala de limpeza de desktop, cloud e IA, coisas que este produto nao faz). O `axidesk.jpg` traz uma marca de agua do gerador no canto inferior direito - o recorte em `docs/interface/axidesk-logo.jpg` (1408x640, 94 KB) ja a deixa fora e serve de cabecalho.

## ESTADO
As 3 imagens do artigo (paint-foguete, modelo-ifc, historico?v=2) estao no ar e conferidas: nenhuma devolve o placebo. A capa continua a ser a marca AXIDESK (nao foi tocada).
