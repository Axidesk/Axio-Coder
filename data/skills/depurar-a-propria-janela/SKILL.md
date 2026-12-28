---
name: depurar-a-propria-janela
description: Depura a propria janela do Axio pela ponte (segundo alvo) e mede os quadros dela. Usar quando a queixa e a interface lenta, os efeitos a 20fps ou 'a tela travou'.
author: Axio Coder
---
MEDIDO E IMPLEMENTADO A 2026-10-06. Nasceu do "vc deve ser capaz de depurar absolutamente qualquer coisa - o preview, a interface do axio, o proprio pc": as duas primeiras ja existiam, a terceira nao. Esta nota diz como ficou e o que ainda depende de reiniciar.

## O QUE MUDOU
A ponte que o processo principal abre (`src/preview-cdp.js`, `iniciarPonte`) servia UM alvo fixo (`obterPreview`). Passou a resolver o alvo por pedido: `dados.tela === 'janela'` -> `obterJanela()` (novo, ligado em `src/main.js` a `mainWindow`), qualquer outra coisa -> o preview de sempre. Como TODAS as acoes ja trabalham so com `view.webContents`, e uma `BrowserWindow` tambem tem `webContents`, o mapa, a consola, a rede, o elemento, o avaliar, o estilo, o canvas, o print, o clicar, o escrever, o teclar e o arrastar passaram a funcionar na janela do Axio SEM uma linha de acao nova.
- `carregar` e `mostrar` sao do preview e sao RECUSADAS na janela (guard `SO_PREVIEW`), com mensagem propria - nao se abrem enderecos na propria interface.
- So os parametros `tela` novos: `tool_observar_preview(..., tela="preview")` e `tool_operar_preview(..., tela="preview")` em src/backend/tools/preview.py (defs na linha 848 e 1044). `ponte_preview.pedir(acao, tela="", **params)` poe o campo `tela` no corpo; o Electron le-o em `executar`.
- No Python, o alvo amarra-se com `_Ponte(tela)` (src/backend/tools/preview.py:86) - um objeto minusculo com `.pedir`. Dentro de cada funcao que fala com a ponte escreve-se `ponte_preview = _Ponte(tela)`, que SOMBREIA o nome do modulo: as 23 chamadas `ponte_preview.pedir(...)` do ficheiro passaram a levar o alvo sem serem tocadas. E o truque que evitou uma refatoracao de 23 pontos.
- Ajudantes que tambem levaram `tela`: `_renovar_pagina_local`, `_aviso_de_vista_escondida` (agora diz "a janela do Axio" ou "a vista do preview"), `_print_do_preview` (o rotulo diz qual) e `_correr_roteiro` (passa a tela a cada passo).

## A MEDICAO DE QUADROS (acao='quadros')
Acao nova em `tool_observar_preview`: `acaoQuadros` (src/preview-cdp.js) corre no alvo escolhido uma IIFE que se pendura em `requestAnimationFrame` durante `durante` ms (300 a 10000, padrao 2000) e devolve **quadros, ms, fps, medio, mediano, p95, pior e longos** (quadros acima de 32 ms, ou seja abaixo de 30 fps). `_texto_dos_quadros` formata-o. O primeiro delta e descartado (mede de t0 ao 1.o quadro). Se nao vier um unico quadro, a resposta diz que a linha principal esta bloqueada por codigo sincrono OU que a janela esta minimizada - sem os dois nomes a mensagem mentiria.
PROVA num Chromium a serio (preview com `src/frontend/raciocinio.html`): 149 quadros em 1504 ms, 99,1 fps, mediano 10 ms, p95 10,3 ms, pior 10,5 ms, 0 longos.

## DUAS ARMADILHAS QUE O DESENHO TEVE DE RESOLVER
1. **Os buffers de consola e rede sao globais e misturavam paginas.** Com um terceiro alvo ligado (e ja havia dois, node e web), ler a consola passaria a devolver entradas de outra vista sem avisar. Agora cada entrada leva `dono` (o id do webContents, posto em `registarEntrada`/`registarRede` a partir de `donoDoRegisto`, que o listener do depurador fixa antes de tratar o evento) e `lerBuffer` filtra pelo id de quem pede. De brinde, a consola do preview deixou de ser a fusao das duas vistas.
2. **`view.getVisible()` nao existe numa BrowserWindow** (alias `isVisible()` + `isMinimized()`). Sem isso, `acaoEstado` devolvia `visivel: null` e o `_aviso_de_vista_escondida` acusava "vista escondida" sempre que se olhasse para a janela. Ha agora `visibilidadeDe(view)` (src/preview-cdp.js) que serve as duas familias.

## DEVTOOLS DA JANELA - CONFIRMADO NA DOC OFICIAL (nao de memoria)
https://www.electronjs.org/docs/latest/api/debugger - no evento `detach`: "This happens either when webContents is closed **or DevTools is invoked for the attached webContents**". Ou seja: ligar o depurador a janela NAO tira o DevTools ao utilizador - abri-lo desliga-nos sozinhos (e o `detach` ja era tratado, com entrada de aviso na consola). Como `executar` volta a chamar `prepararDepurador` em cada pedido a janela, o canal reata-se sozinho na chamada seguinte.
`prepararDepurador(view, leve)` ganhou o modo LEVE (so `Runtime.enable` + `Log.enable`), usado na janela: `Network.enable` e `DOM.enable` na interface do Axio eram exatamente o genero de custo que se quer evitar em quem se queixa de lentidao. Excecao: `acao='ficheiro'` na janela prepara completo (`acao !== 'ficheiro'`), porque `DOM.setFileInputFiles` precisa do DOM e o `Page.setInterceptFileChooserDialog` e o que torna o gesto possivel.

## O QUE FALTA PARA ISTO ESTAR VIVO
`src/main.js` e `src/preview-cdp.js` vivem no processo PRINCIPAL do Electron, que so os carrega no arranque: **Ctrl+R nao chega, Ctrl+Shift+B nao chega - e preciso fechar e reabrir o Axio**. Ate la o registo em memoria mostra as ferramentas antigas (10 parametros, sem `tela`, sem `quadros`) - foi o que `tool_verificar_ferramentas` confirmou.

## PROVAS FEITAS (com o codigo do disco, antes do reinicio)
- `executar` extraido do disco e corrido com o modulo simulado: `tela` ausente -> preview e aviso de uso; `tela='janela'` -> janela, identidade renomeada para "janela do Axio", depurador preparado em modo leve e SEM o aviso de uso do preview; `carregar` na janela -> recusado sem tocar em nada; alvo ausente -> "A janela do Axio nao esta a responder" vs "Nao ha pagina no preview".
- Lado Python: alvo amarrado em `_Ponte`, nas duas ferramentas, nos quatro ajudantes e no `roteiro`, e o corpo enviado a ponte e `{"acao":..,"tela":"janela","params":{...}}`.
- `_texto_dos_quadros` nos dois casos (limpo e com 26 quadros maus de 40).
- Rotas: 31 OK, 0 problemas (o backend do disco arranca).

## O QUE NAO ESTA PROVADO
A medicao da janela REAL - so depois do reinicio. E a acao `print` na janela: `Page.captureScreenshot` num webContents que ja tem o DevTools aberto pelo utilizador pode nao ser o caminho (nesse caso o depurador esta desligado e a mensagem di-lo).

## QUANDO OS QUADROS ESTAO BONS E A INTERFACE CONTINUA LENTA: E O SERVIDOR (medido 2026-12-08)
Sintoma do utilizador: "com multiagentes a correr a interface fica com delay - os diretorios nao navegam, as configuracoes nao atualizam".

A ordem que resolveu, em 4 passos e sem adivinhar:
1. `py-spy dump --pid <pid do python>` (o pacote `py-spy` le a pilha de um processo vivo sem o parar). Foi ele que mostrou 16 threads `process_request_thread` todas dentro de `builds/arvore.py` em `getmtime`.
2. Medir o processo pelo topo: CPU total (`Get-Process python | % CPU`) a **350%** diz "e CPU, nao e espera". Locks nao saturam CPU - **nao culpar um lock sem esta prova**. O `memoria_lock` (state.py) fica segundos/minutos em `mine_convos`, mas so trava indexacao e busca semantica; `/api/instrucao` e o explorador nao passam por ele.
3. Cronometrar o endpoint suspeito com o servidor vivo: `GET /api/explorer?path=` deu **5551 ms** e `/api/workspaces` **322 ms** (devia ser <10 ms) - a saturacao transborda para os vizinhos.
4. A/B na funcao culpada, no mesmo processo, sem reiniciar: esvaziar o filtro de pastas e medir outra vez.

**A causa**: `_pastas_ate` (builds/arvore.py) descia `PROFUNDIDADE_DA_MARCA=3` niveis por TUDO, incluindo `node_modules` - 568 pastas, **473 delas dentro de node_modules** - e a seguir `_marca` fazia `os.stat` a cada uma. No Windows, com antivirus, cada stat custa ~1 ms: 748 ms por chamada **em cache frio**, multiplicado por pedidos concorrentes = os 5,5 s.

**A cura (1 linha de filtro)**: saltar `PASTAS_IGNORADAS` de `src/backend/tools/projeto_comum.py` dentro do walk. Medido no mesmo instante: `_marca` 748 ms -> **78 ms**, `_pastas_ate` 568 -> 90 pastas, 0 dentro de node_modules, e a reconstrucao completa da raiz (entradas_raiz + ficheiros_agrupados) em **150 ms**.

**Regra derivada**: qualquer varredura recursiva que corra no caminho de um pedido HTTP tem de usar a lista canonica `PASTAS_IGNORADAS` (tools/projeto_comum.py). Uma copia local da lista diverge em silencio; importar a canonica e o que mantem explorador, busca e indice a concordar.

## "SO FICOU O CHROMIUM A VISTA E O RESTO SUMIU" — O RENDERER MORTO (medido 2026-12-10)

Sintoma exato do utilizador, depois de horas com a maquina ligada: a interface do Axio desapareceu, ficou **apenas a pagina do preview** a ocupar a area, e o CMD encheu-se de centenas de linhas
`Error sending from webFrameMain: Render frame was disposed before WebFrameMain could be accessed` a apontar `avisarPreview (src/main.js:520)`.

**Porque fica so o preview**: o preview e uma `WebContentsView` NATIVA, desenhada por cima da `BrowserWindow`. Quando o renderer da janela principal morre, a janela fica com o `backgroundColor: '#1e1e1e'` e a view nativa continua a desenhar por cima dela. Nao e "o preview roubou o ecra" - e a janela que ficou vazia por baixo.

**Duas falhas independentes, as duas no processo principal:**

1. **`send` para um alvo morto.** `avisarPreview` verificava `mainWindow.isDestroyed()` mas nunca `webContents.isDestroyed()` nem apanhava a corrida do reload (entre o frame antigo ser descartado e o novo existir). Durante um restart do backend a pagina recarrega, o preview continua a disparar `did-start-loading`/`did-stop-loading`/`aoUsar`, e cada um atirava um erro. A cura e UMA funcao, `enviarParaJanela(canal, ...args)` em src/main.js, que verifica janela E webContents e envolve o `send` num try/catch. Os 7 pontos que faziam `mainWindow.webContents.send(...)` a mao passaram a usa-la.
   PROVA (harness Node, funcoes lidas do disco): janela nula / destruida / webContents destruido / frame disposed -> nao propaga nada; caso normal -> envia o canal e os argumentos certos e devolve true. A versao antiga, no mesmo cenario, atirava.

2. **Ninguem reerguia a janela.** Nao existia `render-process-gone` nem `unresponsive` em lado nenhum do projeto - o renderer morria e ficava morto ate o utilizador reiniciar o Axio. Agora ha os dois: `render-process-gone` recarrega com `reloadIgnoringCache` depois de 400ms, com um contador `quedasDoDesenho` que para ao fim de 3 quedas num minuto (senao um crash em ciclo vira reload infinito); `unresponsive` recarrega na hora.

**Como diagnosticar a familia**: se o relato for "sumiu a interface / so vejo a pagina X", olhar primeiro para `tool_observar_preview(tela='janela')`. Se responder, a janela esta viva e o problema e de layout; se disser "A janela do Axio nao esta a responder", foi o renderer. O log do CMD confirma: rajada de `Render frame was disposed` = janela a recarregar ou morta.

**Nao e causa**: o `Filtered search failed ('RustBindingsAPI' object has no attribute 'bindings')` que aparece no mesmo log vem do **mempalace** (nao ha essa string no projeto) e JA tem fallback - a busca devolve resultados sem filtro. E ruido tolerado, nao o que apagou o ecra.

## O #input-text PERDE O FOCO SOZINHO — E UMA WebContentsView COM O TECLADO (medido 2026-12-28)

Sintoma: a pessoa escreve e, sem clicar em nada, as teclas deixam de chegar. Clicar no campo resolve por uns tempos.

**Diagnostico por numeros (o que separa as duas causas):**
1. `tool_observar_preview(tela='janela', acao='avaliar')` -> `document.activeElement.id` ainda e `input-text` mas `document.hasFocus() === false`. Se `activeElement` tivesse mudado, era um `.focus()` do proprio JS (ex.: `bloquearChat` antigo).
2. `ctypes.windll.user32.GetForegroundWindow()` no Python -> a janela em primeiro plano E o 'Axio Coder' (`IsWindowVisible` true). Ou seja: o foco do Windows esta na janela certa; quem tem o teclado e uma **WebContentsView filha** (raciocinio, ou vista do preview escondida/destruida).
3. Prova direta: `window.require('electron').ipcRenderer.send('preview:visivel', false)` a partir da janela -> `definirVisibilidadeDoPreview(false)` -> `reaplicarVisibilidadeDoPreview()` -> `devolverFocoParaJanela()` -> `wc.focus()` -> `document.hasFocus()` volta a **true** no mesmo instante.

**Causas reais (todas no main.js):** (a) `aplicarVisibilidadeDaView(view, false)` escondia a vista sem devolver o foco (inclui a captura de uma vista escondida: `revelarParaCaptura` -> `esconderDepoisDaCaptura`); (b) `descartarPreviewView` fechava a vista focada e o Chromium nao reentrega o foco a pagina; (c) `reaverFocoDaPagina` antigo so actuava quando o wc focado era o do raciocinio — se fosse uma vista de preview escondida, desistia.

**Cura (main.js):** `reaverFocoDaPagina(prazos)` agora refoca a pagina sempre que o wc focado NAO e uma vista visivel (`webContentsDeVistaVisivel`); chamado ao esconder (`aplicarVisibilidadeDaView(..., false)`), ao descartar vistas, no `focus` de uma vista invisivel (`wc.on('focus')`), e no `blur` da propria pagina quando houve tecla nos ultimos 1,5 s (`ultimoTecladoDaPagina` em `before-input-event`). Uma vista VISIVEL focada (clique real na pagina) e sempre respeitada.

## O ESTADO DO PREVIEW SO VEM DA VISTA ATIVA (a aba que "volta" para o URL anterior)

Sintoma: abre-se uma aba com `tiktok.com`, ela carrega e passado uns segundos o URL salta de volta para a pagina que estava noutra aba (`wangp_progresso.html`, que tem `<meta http-equiv="refresh" content="5">`).

**Causa:** cada area tem DUAS vistas (`node` para loopback/ficheiro, `web` para a internet). A vista inactiva continua a viver e a recarregar, e `enviarEstadoDoPreview` mandava `preview:estado` das DUAS; o renderer aplicava o URL ao `abaAtiva()`. Com o `meta refresh` de 5 s, a vista node reescrevia o URL da aba web a cada 5 s.

**Cura:** `vistaAtivaDaArea(view)` -> `viewDoTipo(ativaDaArea(area), area) === view`; `enviarEstadoDoPreview`, o `did-start-loading` e o `did-fail-load` ganharam esse filtro. `estadoDoPreview` passou a levar `vista: view.__axioAlvo` (diagnostico). Prova em Node com as funcoes lidas do disco (6 casos de filtro + 5 de foco).
