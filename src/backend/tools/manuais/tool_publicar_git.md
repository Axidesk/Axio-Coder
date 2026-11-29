# tool_publicar_git

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Publica no repositorio o que esta no disco: poe em stage (tudo o que mudou, ou so os caminhos indicados), grava o commit, cria a etiqueta anotada quando pedida e empurra para o remoto, terminando com a sincronia entre o ramo local e o remoto. Leva a mensagem por ficheiro, por isso acentos e varias linhas passam intactos. RECUSA-SE a publicar quando entre os ficheiros aparece algum de credencial ou de estado local (.env, data/settings.json, data/cofre.json, data/vertex_credentials.json, entities.json, mempalace.yaml, .axio/) - e nesse caso nao toca em nada, nem no stage. RECUSA tambem quando um 'add -A' cego apanharia material de OUTRO projeto (um .sln/.vcxproj/.pro/.props/CMakeLists.txt dentro da pasta): este repositorio nao tem nenhum, logo pertence a um projeto que vive ali dentro (um projeto de exemplo, uma copia do Visual Studio) e entrava misturado no commit. Com 'ficheiros' indicado a mao, o commit leva EXATAMENTE esses caminhos - o que estivesse em stage de outra operacao e tirado antes, e a resposta di-lo - e so os segredos continuam a bloquear. Quando a pasta do projeto ainda nao tem repositorio, RECUSA - a nao ser que criar=True, e entao cria um repositorio git ALI, na pasta do projeto (nunca no repositorio de outro projeto); vale o mesmo para uma pasta HOSPEDE, que vive dentro do repositorio de outra coisa mas esta no gitignore dele (o 'docs/projetos/' do Axio existe para isso) - essa ganha o seu proprio. Sai com um .gitignore de partida; sem remoto o commit fica so no disco, e a resposta di-lo. ESCREVE no repositorio: ve o que vai entrar com 'tool_estado_git' antes.

## Parametros

- `mensagem` (STRING) - Mensagem do commit (a mesma serve de mensagem a etiqueta)
- `ficheiros` (STRING) - Caminhos a publicar, separados por espaco (ou por virgula/ponto-e-virgula quando o caminho tiver espacos) - padrao: tudo o que mudou
- `tag` (STRING) - Etiqueta anotada a criar neste commit (padrao: nenhuma)
- `empurrar` (BOOLEAN) - Empurrar o commit (e a etiqueta) para o remoto
- `caminho` (STRING) - Pasta dentro do repositorio (padrao: a pasta do projeto aberto)
- `criar` (BOOLEAN) - Criar um repositorio git NA PASTA DO PROJETO quando ela ainda nao tem nenhum (nunca no repositorio de outro projeto)

