# tool_instalar_mcp

Instala um MCP do registry oficial (`registry.modelcontextprotocol.io`) no `mcp.json` do projeto aberto (`data/mcp.json` no proprio Axio; `.axio/mcp.json` noutro projeto).

## Parametros

- `nome`: nome exato do registry ou um termo. Termo ambiguo instala o primeiro que casar - por isso, quando o assunto importa, `tool_buscar_mcp` primeiro e copiar o `nome` inteiro (`namespace/nome`). Tambem aceita o que nao esta no catalogo: um `nome` que comece por `url:` (servidor remoto por endereco) ou `comando:` (servidor local por linha de comando), tal como a caixa de busca da janela os cria quando se cola um link ou um comando.
- `testar` (padrao true): arranca o servidor, faz o handshake e lista as ferramentas. E a prova de que a instalacao presta.

## POR PROJETO, MAS SEM PASTA FIXA

O `mcp.json` e do projeto aberto (`data/mcp.json` no proprio Axio; `.axio/mcp.json` em cada outro projeto): cada projeto tem os seus servidores e os de um nao aparecem no outro. Dentro do mesmo projeto, o argumento continua a ser o risco: um servidor instalado com `D:\...\coder` escrito a mao aponta para aquela pasta em todos os projetos, para sempre.

A cura e o marcador `{projeto}` no campo `argumentos` (Configurar, na janela). Ele e trocado, no instante de arrancar o servidor, pela pasta do projeto ABERTA:

- `["{projeto}"]` num servidor de ficheiros -> em cada projeto ele abre a pasta certa, sem reinstalar nada.
- Sem pasta aberta, arrancar um MCP que usa `{projeto}` da erro nomeado ("nao ha pasta de projeto aberta") - nunca passa o marcador em bruto para o servidor.
- Sem o marcador, o argumento e entregue tal como esta (caminho literal continua a funcionar).
- Reinstalar o mesmo MCP nao apaga os `argumentos` guardados: o marcador sobrevive a atualizacao de versao.

## Como ler o resultado

- `Ligacao testada: N ferramentas - ...` -> serve, usar com `tool_mcp`.
- `Instalado, mas a ligacao falhou` -> quase sempre uma de tres: falta variavel obrigatoria, falta um argumento (diretorio do projeto/editavel) ou o servidor remoto exige OAuth. Abrir a janela MCP -> Configurar e preencher antes de dizer que esta pronto.
- `formato mcpb nao suportado daqui` -> bundle do Claude Desktop (o SketchUp do registry esta todo assim). Nao instala por aqui.
- `nao declara pacote nem url` -> entrada so de metadados.
- `HTTP 401` -> servidor remoto que exige login. Nao e defeito da instalacao: o token entra pelo botao Entrar da janela (fluxo OAuth completo) ou pelo campo Token em Configurar. Sem isso a ferramenta nao abre.
- MCP remoto fora do catalogo entra por `tool_instalar_mcp` com o nome `url:<host><caminho>` criado antes por `tool_buscar_mcp` do endereco colado.

## Medido

- O registry devolve VARIAS versoes do mesmo servidor; a leitura filtra por `isLatest`, por isso o nome aparece uma vez so.
- A paginacao conta versoes, nao servidores: a busca acumula paginas ate encher o limite, senao uma pagina de 30 dava 8 nomes.
- `npx` (npm) cobre a maioria; `uvx` (pypi) foi instalado no venv do Axio a 2026-11-29; `docker` (oci) nao existe nesta maquina.
- Provado a 2026-11-29: o servidor de ficheiros com `argumentos: ["{projeto}"]` arrancou, listou 16 ferramentas e `list_directory` leu a pasta real do projeto aberto.
- Instalar MCP so para "ter mais ferramentas" e poluicao: cada servidor e codigo de terceiros a correr na maquina, com as credenciais dele. Instala-se quando falta CAPACIDADE, nao por variedade.
- Cadeado FECHADO recusa instalar e remover. Dizer ao utilizador e seguir com o que ja esta instalado.
