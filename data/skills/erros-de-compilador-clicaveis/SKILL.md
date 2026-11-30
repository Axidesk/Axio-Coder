---
name: erros-de-compilador-clicaveis
description: Liga os erros do compilador ao ficheiro e a linha no editor, e conduz o cdb. Usar quando o build falhar e for preciso saltar para a linha do erro.
author: Axio Coder
---
ESTADO A 2026-10-06 (4a versao: o depurador passou a ter DOIS motores - C++ pelo cdb e Python pelo pdb - e o Python esta provado de ponta a ponta). O log completo vive em LOG_PROJETOS.md; isto e o que se tem de lembrar sem ir la.

## 1. Diagnosticos do compilador (fecha a Fase 1)
- `src/backend/builds/diagnosticos.py`: `analisar(texto, raiz)` -> lista de {ficheiro, caminho, linha, coluna, gravidade, codigo, mensagem, bruto}; `resumo(texto, raiz)` -> bloco "DIAGNOSTICOS (N erro(s)...)" para o texto da ferramenta. Ligado em `src/backend/tools/builds.py:_configurar` e `:_construir`, que poem o resumo A FRENTE da saida crua.
- FORMATOS MEDIDOS nesta maquina: `cl` normal `C:\...\erro.cpp(2): error C2065: msg` (SEM coluna; so com `/diagnostics:column` aparece `(2,5)`); `falta.cpp(1): fatal error C1083` e `c1xx: fatal error C1083` sem localizacao nenhuma; GCC/Clang `src/main.cpp:12:34: error: msg`; CMake `CMake Error at CMakeLists.txt:3 (message):` com a mensagem na linha SEGUINTE, tudo em stderr; MSBuild `app.vcxproj(15,7): error MSB1009`.
- A palavra-chave fica em INGLES mesmo com a mensagem traduzida. A ancora do parser e o CODIGO, nunca a palavra.

## 2. O clique no card
- `src/frontend/js/editor/diagnosticos.js`: marca `ficheiro:linha` na saida de QUALQUER processo. O clique chama `window.WorkspaceView.openFileAtLine`.
- O parser ANTIGO era inutil nesta maquina: exigia segmentos de caminho sem espacos, e a pasta base do utilizador e `D:\Dropbox\2 - Startup\CODER` - com ESPACOS. Nenhum erro era clicavel, em projeto nenhum. O desenho que o substituiu procura a ANCORA de posicao e RECOLHE o caminho para tras caractere a caractere ate um delimitador forte; o espaco e parte legitima do caminho.
- Ancoras: `caminho(L,C)`, `caminho(L)`, `caminho:L:C`, `caminho:L`, `[caminho @ L]` (a stack do cdb) e `File "caminho", line L` (Python). So o que EXISTE fica clicavel (resolucao contra o cwd do card + existsSync, com cache).
- LIMITE ACEITE: o `CMake Error at CMakeLists.txt:3 (project):` recolhe o prefixo e nao resolve.

## 3. O depurador: DOIS motores, escolhidos pela linguagem do primeiro ponto
- `src/backend/builds/depurar.py: motor(breakpoints)` -> "python" se o primeiro ponto for `.py`, "cpp" se for C/C++ (e "cpp" por omissao). `pontos_de_outra_linguagem()` nomeia os que ficaram de fora, para o retorno o DIZER em vez de falhar em silencio.
- Acao `depurar` em `tool_gerir_projeto`, com `breakpoints` (abre a sessao) e `comandos` (conduz). Sem `breakpoints`, os `comandos` vao para a sessao ja aberta e a resposta volta no proprio retorno da ferramenta. `_depurar` (tools/builds.py) despacha para `_depurar_python` ou para o caminho C++.

### 3a. C++ (cdb)
- `cdb.exe` em `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\` - o motor de consola da Microsoft, ja na maquina.
- **NAO USAR `-c`**: os comandos do `-c` nao produzem uma linha de saida e a sessao morre (exit 42). **A porta que abre e o STDIN.** **`-lines` e a flag que faltava** (sem ela a paragem mostra so assembly); com `-lines` + `l+t` + `l+s` o prompt mostra a linha de origem. Nada de `-g`. `-y`/`-srcpath` so com pastas locais.
- Comandos: `l+s`, `k`, `dv /t /v`, `?? expr`, `p` (passo), `t` (entrar), `gu`, `g`, `bp ficheiro:linha`, `q`. **Aqui o `p` ANDA uma linha.**

### 3b. Python (pdb) - provado de ponta a ponta a 2026-10-06
- O `pdb` vem DENTRO do Python: zero instalar, zero protocolo, mesmo stdin, mesmo card. O `debugpy` faria o mesmo por um caminho muito mais caro (servidor DAP + cliente DAP no frontend) e fica para quando o ecra o justificar.
- `python_do_projeto(raiz)` pega o venv da pasta do projeto (`.venv`, `venv`, `env`) e so cai no `sys.executable` (o venv do Axio) quando ele nao existe. `comando_python()` monta `<python> -u -m pdb "<script>"` (o `-u` e preciso: sem tty a saida fica em bloco). `pontos_python(texto, raiz)` resolve cada ficheiro dentro da pasta (caminho dado, caminho dentro do projeto, ou pelo nome - e nesse caso o menos fundo ganha).
- **ARMADILHA GRAVE, medida: nome curto contra nome longo.** O pdb guarda o ponto sob o caminho que lhe damos e compara-o com o que a execucao reporta. Um caminho vindo do `tempfile`/`TMP` sai na forma 8.3 (`C:\Users\RODRIG~1\...`) e o que a execucao reporta e a forma longa: **nao casam como texto**, e o ponto NUNCA dispara - o `Breakpoint 1 at ...` aparece, o `c` passa ao lado e o sintoma e so o silencio. `os.path.realpath()` normaliza as duas. (Sem esta cura, e o tipo de defeito que passaria por "nao funciona e nao se sabe por que".)
- **E por isso que no ficheiro que vai correr o ponto vai pelo NUMERO da linha (`b 62`)**: o pdb resolve-o contra o ficheiro aberto e nao ha caminho nenhum a divergir. So os pontos de outros ficheiros levam caminho - e ai real, completo, que funciona com espacos.
- Comandos: `c`, `n` (proxima linha), `s` (entrar), `r`, `p expr` (**IMPRIMIR**, nao andar), `pp`, `w` (pilha), `l`, `b ficheiro:linha`, `cl`, `q`.
- **O `p` significa coisas DIFERENTES nos dois motores** - e o que faria escrever o comando errado no card errado. A lista do card e por linguagem (`LINHA_DO_CARD` / `LINHA_DO_CARD_PY`) e a descricao do parametro `comandos` diz as duas.
- Depois de o programa morrer, o pdb **reinicia-o no `c`** ("Running 'cont' or 'step' will restart the program"): a saida do ciclo e o `q`.
- LIMITE: corre o primeiro ponto; dois ficheiros de linguagens diferentes abrem UMA sessao, e os outros pontos sao nomeados no retorno. Quem quiser as duas separa os pontos (eu controlo o parametro `breakpoints`, logo posso passar so os de uma linguagem).

## 4. PROVA NO DRAFTCAD (2026-10-06) e as armadilhas que ela deixou
Cobaia: `DRAFTCAD/build/axio-debug/Debug/DraftCAD.exe`. `Breakpoint 0 hit` em `main.cpp @ 14` e, depois de `g`, `Breakpoint 1 hit` em `main.cpp @ 19`; `k` com ficheiro e linha em cada quadro; `dv` com `argc = 0n1`, `argv`, `jsonPath`, `format`, `engine`, `app`; `?? argc` -> `int 0n1`; `x DraftCAD!main` achou o simbolo.
- ARMADILHA DE PROVA: lancar o `cdb` pela rota `/api/terminal/exec` NAO passa o PATH do kit e o `DraftCAD.exe` sai logo sem carregar as DLLs do Qt. A ferramenta passa `caminhos_extra`.
- INDICIO AINDA NAO INVESTIGADO: ao continuar, a sessao apanha `Access violation - code c0000005` a ler `ds:feeefeee`feef0116` - o `0xFEEEFEEE` e a marca de heap LIBERTADA do CRT debug da MSVC, ou seja um aparente use-after-free dentro do DRAFTCAD (quadros do Qt6Guid). E first chance e pode ser tratado.

## 5. Fase 6b - o que ja existe (e o que falta)
- **FEITO E PROVADO A CORRER NA JANELA (2026-10-06):** `src/frontend/js/editor/pontos_paragem.js` (`instalarPontosDeParagem`, ligado em `monaco.js:ensureEditor`). Clicar na margem marca/desmarca; a bolinha e o `::after` de `.ponto-paragem` em `css/editor.css` (9x9px, `--vermelho`), na faixa `linesDecorations` de 16px que ja existia - ZERO pixels novos. Guardado em `localStorage` POR PROJETO (chave `axio-pontos-paragem`, indexada pelo `state.rootPath`); `pontosDeParagem()` devolve a lista no formato `ficheiro:linha` (ex: `main.cpp:12;app.py:62`).
- A INJECAO NAO E MAGICA: `alternar()`/`pontosDeParagem()` tem de ser chamados por quem conduz a sessao. A ponte entre o frontend e a ferramenta NAO EXISTE - quem le os pontos e o agente, pela janela (`tool_observar_preview`), e passa-os a `tool_gerir_projeto(acao='depurar')`. E a decisao que falta: dar-lhe um endpoint.
- **FEITO A 2026-10-06 (os controlos): `depurar.controles(motor)`** devolve 7 botoes ja com o comando certo da linguagem (continuar, passo, entrar, sair, pilha, variaveis, terminar). Viajam pelo `iniciar_processo(..., controles=...)` -> registo -> `/api/processos` e `process_started` -> `terminal_cards.js:_barraDeControles`/`_aplicarControles`, que pinta `.term-card-controles` dentro do card e so quando ele esta selecionado (CSS). Clicar num botao chama `_responderStdin` com o comando do motor. O FRONTEND NAO SABE comandos: e o backend que os manda, logo acrescentar um motor nao toca no JS.
- FALTA na 6b: a linha onde parou acesa no editor, e a pilha com as variaveis na coluna 3.

## 6. O que falta no plano geral
Fases 4 (flags de qualquer `.sln` por `msbuild -getItem` - peca do leitor de MSBuild, nao do Tibia), 5 (clangd, opcional), 6b (o resto), criar projeto do zero, pasta solta `.cpp/.h` sem ficheiro de projeto, e `.pro` (qmake). AREA DE ATENCAO NOVA: o `app.py` do proprio Axio e depuravel, mas parar em `app.py:62` e seguir com `c` arranca uma SEGUNDA instancia, com o `iniciar_vigia_do_envio` a correr por cima - ver com `p`/`n`/`q`, nunca com `c`. Os modulos de Qt em falta ficam presos ao instalador - decisao do utilizador nao mexer.
