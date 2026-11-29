# tool_instalar_mcp

Instala um MCP do registry oficial (`registry.modelcontextprotocol.io`) em `data/mcp.json`.

## Parametros

- `nome`: nome exato do registry ou um termo. Termo ambiguo instala o primeiro que casar - por isso, quando o assunto importa, `tool_buscar_mcp` primeiro e copiar o `nome` inteiro (`namespace/nome`).
- `testar` (padrao true): arranca o servidor, faz o handshake e lista as ferramentas. E a prova de que a instalacao presta.

## Como ler o resultado

- `Ligacao testada: N ferramentas - ...` -> serve, usar com `tool_mcp`.
- `Instalado, mas a ligacao falhou` -> quase sempre uma de tres: falta variavel obrigatoria, falta um argumento (diretorio do projeto/editavel) ou o servidor remoto exige OAuth. Abrir a janela MCP -> Configurar e preencher antes de dizer que esta pronto.
- `formato mcpb nao suportado daqui` -> bundle do Claude Desktop (o SketchUp do registry esta todo assim). Nao instala por aqui.
- `nao declara pacote nem url` -> entrada so de metadados.

## Medido

- O registry devolve VARIAS versoes do mesmo servidor; a leitura filtra por `isLatest`, por isso o nome aparece uma vez so.
- A paginacao conta versoes, nao servidores: a busca acumula paginas ate encher o limite, senao uma pagina de 30 dava 8 nomes.
- `npx` (npm) cobre a maioria; `uvx` (pypi) foi instalado no venv do Axio a 2026-11-29; `docker` (oci) nao existe nesta maquina.
- Cadeado FECHADO recusa instalar e remover. Dizer ao utilizador e seguir com o que ja esta instalado.
