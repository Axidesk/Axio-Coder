# tool_gerir_projeto

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Percebe, configura, compila e corre um projeto que NAO e o Axio (Qt/C++, CMake, Visual Studio). Use quando a pasta aberta - ou a indicada em 'pasta' - tiver CMakeLists.txt/.sln/.pro e a tarefa for construir, gerar o executavel ou correr o programa. Quem escolhe o kit, o gerador e os modulos e esta ferramenta: nunca peca ao utilizador para decidir compilador, versao de Qt ou caminhos. Fluxo: acao='detetar' (o que e o projeto e o que exige), 'kits' (o que esta instalado e o que foi escolhido), 'preparar' (escolhe o kit, escreve o preset e configura), 'construir' (compila), 'correr' (abre o que ficou compilado), 'depurar' (abre o programa num card sob o depurador da linguagem que os pontos marcados pedem - C++ pelo cdb do Windows SDK, Python pelo pdb, que ja vem dentro do Python; sem nenhum ponto marcado corre o programa em modo de depuracao, para onde ele rebentar) e 'instalar' (traz do instalador da Qt os modulos que o projeto pede e o kit nao tem - sem uma unica janela). 'avisos' compila os ficheiros do projeto com os avisos LIGADOS e conta-os por codigo e por sitio, dizendo o que os '#pragma warning(disable)' e o '/wd' estao a esconder - sem tocar no projeto e sem depender de ele compilar ate ao fim (com 'ficheiros' mede so os nomeados, que num projeto grande e a diferenca entre segundos e minutos). 'construir' e 'correr' fazem o preparo sozinhos. build corre como card do terminal (saida a vivo, com botao de parar). Nao serve para ler nem editar codigo (para isso ha as ferramentas de arquivo) nem para construir o proprio Axio.

## Parametros

- `acao` (STRING) - detetar | kits | preparar | construir | avisos | correr | depurar | instalar Valores: `detetar`, `kits`, `preparar`, `construir`, `avisos`, `correr`, `depurar`, `instalar`.
- `pasta` (STRING) - Pasta do projeto. Vazio usa a pasta de projeto aberta.
- `configuracao` (STRING) - debug (por omissao), release ou asan. O 'asan' e o build de Debug com o AddressSanitizer, que apanha erros de memoria que NAO rebentam (use-after-free, out-of-bounds, uso depois do fim do bloco) e escreve o relatorio com o ficheiro e a linha. Cada configuracao tem a sua pasta de build. Valores: `debug`, `release`, `asan`.
- `alvo` (STRING) - Alvo (target) especifico a compilar. Vazio compila o projeto todo.
- `ficheiros` (STRING) - No 'avisos': os ficheiros a medir, por nome, separados por ';' (ex: container.cpp;depot.cpp). Vazio mede o projeto inteiro.
- `breakpoints` (STRING) - Pontos de paragem para 'depurar', no formato ficheiro:linha (um por linha ou separados por ';'). Aceita modulo!ficheiro:linha quando o nome se repete. A linguagem do primeiro ponto escolhe o depurador: ficheiro .py corre sob o pdb, C/C++ sob o cdb.
- `comandos` (STRING) - Comandos para conduzir a sessao de 'depurar' (um por linha ou separados por ';'). Em C++: k, dv /t /v, ?? variavel, l+s, p, t, g, bp ficheiro:linha, q. Em Python: c, n, s, p variavel, w, l, b ficheiro:linha, q - e aqui o 'p' IMPRIME uma variavel (quem anda uma linha e o 'n'). Comandos sem breakpoints vao para a sessao que ja esta aberta e a resposta volta aqui.

