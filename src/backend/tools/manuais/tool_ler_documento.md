# tool_ler_documento

File Parsing da API DeepSeek (Files API), medido a 2026-12-20 contra a API ao vivo.

## Para que serve

Pedir ao `deepseek-flash` para LER um documento e responder sobre ele:
PDF, DOC/DOCX, PPT/PPTX e imagens; por `user_data` tambem xlsx/xls, txt, md, csv, json,
codigo-fonte e epub/mobi.

NAO e o caminho para extrair o TEXTO cru de um PDF ou imagem: para isso use
`tool_ler_texto_imagem`, que devolve o texto com as caixas (e tem o OCR da API em
`motor='deepseek'`). Aqui o modelo le o documento e responde; em `modo='layout'` ele ve
tambem os graficos e diagramas.

## Parametros

- `acao`: `perguntar` (padrao) | `listar` | `apagar`
- `caminho_relativo`: o documento a subir (quando pergunta sem `file_id`)
- `pergunta`: o que quer saber; vazio = "transcreva todo o texto, sem resumir"
- `modo`: `texto` (text_recognition) | `layout` (rich_layout_recognition: texto + figuras)
- `file_id`: reusa um documento ja enviado (vale 1h) - nao sobe de novo

## Limites (documentacao oficial)

- tamanho: 100 MiB (PDF/Word/PowerPoint/imagem); 32 MiB para texto/planilha/ebook
- paginas: 1.000
- upload <= 120 s, parsing <= 120 s; o upload so volta depois de o parse acabar
- cada pedido de chat aceita no maximo 20 documentos e 8 MiB de texto
- cobranca: por pagina no upload; o chat cobra os tokens de entrada do documento
- nesta ferramenta o ficheiro expira em 1 hora (expires_after) e depois some sozinho

## Armadilhas medidas

- o campo `purpose` tem de vir ANTES do `file` no multipart (a lista e montada nessa ordem)
- PDF/Word/PPT com `purpose=user_data` -> 400; xlsx/txt/csv vao por `user_data`
  (a ferramenta escolhe pela extensao do ficheiro)
- documentos enviados por `text_recognition`/`rich_layout_recognition` nao podem ser usados
  como imagem; e o `file_id` so serve com o `deepseek-flash`
- a API nao deixa baixar o texto extraido: o documento so e visivel atraves do modelo
