# tool_pesquisar_no_projeto

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Busca ocorrências de string no código (compara com normalização Unicode NFC — acentos compostos e decompostos casam automaticamente). PROIBIDO pesquisar termos de leigo passados pelo humano (Ex: porta, alisar, camera, parede etc). Se o usuário citar, primeiro mapeie o código ou leia as assinaturas para descobrir o nome correto e evitar perder tempo. Passa o parametro revisao (ex: HEAD) para procurar na versao do git em vez do disco. Ignora por predefinicao node_modules, .venv, .git e pastas afins: ligue incluir_ignoradas para procurar tambem la dentro (tipagens e codigo das dependencias instaladas). Aceita VARIOS termos de uma vez, um por linha no campo termo: o projeto e varrido UMA so vez e a resposta sai agrupada por termo - use-o para investigar varios nomes correlacionados sem repetir a varredura. Com excluir (uma pasta por linha, ex: libs) a varredura ignora essas pastas PELO NOME em qualquer nivel - e o caminho para arvores de terceiros (boost, vendor) que fazem os 10s esgotarem antes de a busca chegar ao codigo do projeto.

## Parametros

- `termo` (STRING) (obrigatorio) - Um termo, ou varios separados por quebra de linha (ex: 'nome1\nnome2'). Com varios, o projeto e varrido uma so vez e cada termo sai com o seu bloco.
- `revisao` (STRING)
- `incluir_ignoradas` (BOOLEAN) - Procura tambem dentro das pastas ignoradas por predefinicao: as de build (node_modules, .venv, .git, build, dist, target) E as de terceiros (libs, vendor, third_party, boost, qt, sdk, deps). Serve para ler tipagens e codigo das dependencias instaladas. Custa tempo - so numa arvore de biblioteca sao centenas de MB de texto; a busca avisa sempre quais as pastas que saltou.
- `excluir` (STRING) - Uma pasta por linha (ex: 'libs') para a varredura ignorar PELO NOME, em qualquer nivel da arvore. Serve para arvores de terceiros (boost, vendor, libs externas) que fazem a busca esgotar os 10s antes de chegar ao codigo do projeto.
- `pasta` (STRING) - Limita a busca a uma pasta (ex: node_modules/dxf-viewer) OU a um ficheiro do projeto (procura so dentro dele). E o caminho para procurar dentro de uma dependencia SEM percorrer as outras todas: sem isto, incluir_ignoradas varre o node_modules inteiro e o limite de 10s devolve resultados parciais (os ficheiros ordenados depois do corte nunca sao vistos). Aceita ainda CAMINHO ABSOLUTO desta maquina (ex: 'D:/Programas/xampp/phpmyadmin/libraries/classes') ou com variaveis (%ProgramFiles%) - procura codigo de um programa instalado FORA do projeto (so leitura).
- `segundos` (INTEGER) - Teto de tempo da varredura, em segundos (padrao 10, maximo 120). Aumente quando a arvore for grande - pasta de terceiros com milhares de arquivos, ou XMLs de varios MB - e a busca cortar a meio sem chegar ao fim.

## Procurar FORA do projeto (programa instalado)

Para ler o codigo de um programa instalado (phpMyAdmin no XAMPP, o fonte de uma lib, o template de uma ferramenta) basta passar em `pasta` o **caminho absoluto** dessa pasta (ou um caminho com `%VAR%`, ex: `%ProgramFiles%/Algum Programa`): a busca le texto la dentro como no projeto, com os mesmos filtros. Ex.: `pasta='D:/Programas/xampp/phpmyadmin/libraries/classes'`. Os resultados saem relativos a essa pasta. Pastas de terceiros (vendor, libs, node_modules...) continuam saltadas por predefinicao - use `incluir_ignoradas=true` para as varrer tambem. E so leitura: nada e escrito fora do projeto.

## Armadilha: `|` nao e OU (medido 29/12 23h35)

O `termo` e texto LITERAL (substring), nao regex: `USO DO COMPUTADOR|=== CRIAR JOGO` procura a string com o `|` dentro e devolve zero - parece que o nome nao existe. Para varios termos use **um por linha** (quebra de linha real), que o projeto e varrido uma vez so e cada termo sai no seu bloco.

