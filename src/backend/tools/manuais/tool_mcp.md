# tool_mcp

Usa um MCP instalado sem encher o prompt com as ferramentas dele: uma ferramenta minha serve todos os servidores.

## Parametros

- `servidor` (obrigatorio): nome do registry (`com.blenderbridge/blender-bridge`) ou parte do titulo (`blender`). Com mais de um candidato recusa - ver `tool_listar_mcps` e usar o nome completo.
- `ferramenta`: nome EXATO da ferramenta do servidor. Vazio lista as ferramentas com a descricao.
- `argumentos`: JSON com o que o esquema da ferramenta pede.

## O que foi medido

- Cada chamada ARRANCA o servidor, faz o handshake e mata-o no fim (`initialize` -> `tools/list` -> `tools/call`). Nao fica em memoria entre chamadas: a primeira e lenta (o npx/uvx pode baixar o pacote), as seguintes sao rapidas.
- O resultado vem em `content[]`. `isError: true` e o servidor a recusar o pedido, nao a ligacao a cair.
- Servidor que exige um diretorio (o filesystem oficial) falha com `No allowed directories available`. O caminho vai na janela MCP -> Configurar -> Argumentos, UM POR LINHA (o caminho do projeto tem espacos: separar por espaco quebra-o em varios argumentos).
- Servidor `streamable-http` que pede OAuth responde 401: a credencial entra pelo cofre, nao escrita na conversa.
- Prova real (2026-11-29): `io.github.modelcontextprotocol/server-filesystem` arrancou, listou 16 ferramentas e `list_directory` devolveu a pasta do projeto.
