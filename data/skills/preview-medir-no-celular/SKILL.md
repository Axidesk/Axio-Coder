---
name: preview-medir-no-celular
description: Mede uma pagina na largura de um celular e tira o print que prova o que rebentou. Usar quando for validar o layout no telemovel.
author: Axio Coder
---
MEDIDO E PROVADO A 2026-10-17 (2a leva do caderno MELHORIAS-AXIO.md, 33 itens do preview; revista no mesmo dia ao fechar o caderno, com a emulacao de largura corrigida contra o zoom da interface). Isto substitui o contorno do iframe de 390 px: ja nao se injecta nada na pagina do utilizador.

## 1. MEDIR NA LARGURA DE UM CELULAR (o atrito que mais voltou: 28/29/31/37/41)
`tool_observar_preview` e `tool_operar_preview` aceitam `largura` e `altura` (opcional `mobile`).
No `src/preview-cdp.js`: `viewportPedido` -> `aplicarViewport(depurador, params, fator)` (`Emulation.setDeviceMetricsOverride` {width, height, deviceScaleFactor, mobile, screenWidth, screenHeight, **dontSetVisibleSize: true**}) -> `ligarViewport`/`desligarViewport` em volta da acao, no `executar`, e `limparViewport` (`Emulation.clearDeviceMetricsOverride`) num `finally`.
- `dontSetVisibleSize: true` e o que impede a emulacao de mexer no tamanho real da vista.
- `mobile: false` (padrao) forca a disposicao EXACTAMENTE na largura pedida - e isso que faz a media query disparar. `mobile: true` emula telemovel a serio: respeita o `<meta viewport>`, logo uma pagina SEM meta fica com 980 px de layout e a media query NAO dispara (comportamento real de telefone, armadilha se o objetivo era provar o CSS).
- `ACOES_QUE_MEDEM_A_PAGINA` lista as acoes que recebem a emulacao; na JANELA do Axio ela nao se aplica (mede-se a largura real).
- Nota: `document.documentElement.clientWidth` fica ~15 px abaixo do `window.innerWidth` (barra de rolagem).

### 1-bis. O ZOOM DA INTERFACE ENCOLHIA A MEDICAO (defeito medido e corrigido a 2026-10-17)
O `Emulation.setDeviceMetricsOverride` devolve a largura em pixeis de DISPOSITIVO, e o Chromium divide-a pelo zoom da pagina. A interface do Axio anda com `zoomDaInterface` (`src/main.js:109`, `view.webContents.setZoomFactor`) aplicado TAMBEM a view do preview. Com o zoom a 0.9 - que e o que esta gravado neste PC - pedir 390 dava **433 px de layout** (390/0.9) e o rotulo dizia na mesma "MEDIDO A 390x844 px": a ferramenta mentia e uma media query a 400 px nao disparava.
- MEDIDO no preview real: `largura=390` -> `innerWidth` 433, `dpr` 0.9; `largura=351` -> `innerWidth` **390**. Altura 844 -> 937.
- CURA: `zoomDaView(view)` le `webContents.getZoomFactor()` (API confirmada em `node_modules/electron/electron.d.ts`) e `aplicarViewport` multiplica largura e altura por ele antes de mandar ao CDP. Depois `medidaDisposta(depurador)` le `innerWidth/innerHeight` DE VOLTA da pagina, e e esse valor que vai no `viewport.largura` - o rotulo passa a ser o que a pagina mediu, nao o que eu pedi. `viewport.pedida` viaja ao lado e `_texto_do_viewport` avisa quando os dois diferem (pagina sem `<meta viewport>` com `mobile=true`).
- PROVADO em teste sobre o codigo lido do disco: zoom 0.9 + pedido 390 -> CDP manda 351; zoom 1 -> manda 390; `medidaDisposta` le "390x937" e devolve `null` quando a pagina nao responde (cai no valor pedido).

## 2. PRINT (8/12/20/25/40/42 - o que voltava preto)
`acaoPrint` agora: com `seletor`, `enquadrarAlvo` (`SNIPPET_ENQUADRA`) faz `scrollIntoView({block:'center'})`, espera ~140 ms e mede outra vez; se cabe na vista, `clip` em coordenadas da VISTA com `captureBeyondViewport: false`; se nao cabe, `clip` em coordenadas do DOCUMENTO (rect + scrollX/Y) com `captureBeyondViewport: true`; sem alvo nenhum, a PAGINA INTEIRA. O resultado diz `referencia` ('vista'/'pagina') e uma `nota`, e o Python explica em que referencial a regiao foi contada.
- PROVA: numa pagina de 3018 px de altura com ecra de 844, o print da pagina inteira saiu 375x3018 e o print da regiao a y=1200 (FORA do ecra) saiu 390x300 desenhado - era o caso que voltava preto.
- O `clip` com `captureBeyondViewport: true` conta a partir do DOCUMENTO, nao da vista.

## 3. NAO ENTREGAR UMA CAPTURA UNIFORME COMO PROVA
`src/backend/services/imagem.py: uniformidade_da_imagem(bruto, lado=128)` - grelha lida por VIZINHO MAIS PROXIMO (`tobytes`, sem `getdata`, que esta deprecated no Pillow), cor dominante = mediana por canal, e `fatia` = pixeis a menos de 12 de cada canal da dominante. `uniforme` quando a fatia >= 0.985.
- Medido (o que fixa o limiar): liso preto/branco 1.0000; pagina clara com titulo 0.9991; janela escura REAL do projeto 0.9377; formulario claro 0.9692; ecra com texto farto 0.9769.
- Uma media por BILINEAR esbatia o texto e um ecra escuro real saia "liso" - por isso NEAREST.
- `_print_do_preview` avisa com a percentagem e manda confirmar com `estado`, trazer a vista a frente (`mostrar`) ou usar `tool_capturar_print`.

## 4. `avaliar` HONESTO (23/32/34/43)
`espera` (ms, ate 10000) e `tempo` (segundos, ate 45; `enviarComando` aceita o tempo). O aviso de timeout deixou de culpar o IFC. `retratoDaPagina(depurador, seletor, tempoMs)` le readyState/URL/folhas/regras/alvo com 2,5 s de paciencia e junta `pedidos_abertos` (tamanho do Map `pedidos`, que passou a ser limpo em `Network.loadingFinished`) e `desde_navegacao_ms` (marca `ultimaNavegacao` nos `did-navigate`). `avisoDoRetrato` cobre: folhas>0 com regras==0; readyState != complete; resultado VAZIO com pedidos em curso; erro a menos de 1,5 s de uma navegacao. Um erro que pareca "navigated or closed" sai como "o codigo correu e a pagina NAVEGOU", com o endereco novo.

## 5. UM GESTO = UM EVENTO (11/30/35/44)
`acaoClicar`: a repeticao automatica saiu; faz uma segunda LEITURA (900 ms) e, se continuar igual, so repete com `params.repetir === true`. A assinatura (`SNIPPET_ASSINATURA`) ganhou `aria-expanded`, `hidden`, display/visibility, altura da pagina e o retrato dos IRMAOS - foi o que fez um acordeao que so troca classes dentro de `content-visibility:hidden` deixar de passar por "nada mudou". O texto em `_texto_do_efeito` diz que o alvo foi olhado e que o clique NAO foi repetido.

## 6. RECARREGAR SEM MEDIR CODIGO VELHO (21)
`acaoRecarregar`: `Network.setCacheDisabled(true)` -> `Page.reload {ignoreCache:true}` -> espera o readyState -> `modulosDaPagina` (resource timing: `transferSize==0 && decodedBodySize>0` = veio da cache) -> volta a ligar a cache. O Python diz quantos ficheiros vieram da cache, pelo nome.

## 7. ACOES PARTILHADAS E FORMATO DOS PASSOS (6/9/13/24/38/39/45)
- `ACOES_DE_OBSERVACAO` ganhou 'carregar' e 'mostrar'; a observacao delega em `tool_operar_preview`.
- `_passos_do_roteiro` aceita JSON OU um gesto por LINHA (`_passos_das_linhas`): 'clicar #btn-x', 'escrever #campo | oi', 'teclar Enter', 'esperar 500', 'recarregar'. `esperar` e acao valida tambem no JSON e `_correr_roteiro` dorme e reporta.
- `carregar` com um caminho que comeca por '/' resolve contra `_origem_do_servidor()` e a resposta diz a URL FINAL (depois de a pagina parar de carregar), avisando quando difere do que foi pedido.

## 8. `tool_medir_pintura` (18/19/27)
- `ficheiro` passa por `resolver_caminho_arquivo` (raiz do PROJETO) e o erro diz o caminho absoluto tentado; o parametro `html` deixou de ser o unico caminho.
- `_caminho_da_folha(href, pasta)` resolve hrefs de ROTA ('/css/dock.css') por hipoteses de layout: pasta do ficheiro, raiz do projeto, e as mesmas sem o primeiro segmento (o alias /recursos, /static, /assets).
- As folhas que NAO existem saem no relatorio com os caminhos tentados (`_html_do_ficheiro` devolve `faltas`) - era a causa de uma medicao "irrepreensivel" com conclusao inventada.
- PROVA: `src/frontend/index.html` carregava 0 folhas, agora 10 de 12.

## 9. VARIOS ALVOS NUMA SO CHAMADA (`seletores`)
`tool_observar_preview(acao='estilo'|'elemento', seletores=...)` - um seletor por linha, um bloco por alvo na MESMA chamada (`_seletores_em_lote` + `_em_lote`). Nasceu do caderno de melhorias adiadas do AXIO ADVERTISING, onde `tool_observar_preview` foi chamada 8 a 28 vezes numa unica rodada a medir peca a peca. Um seletor que falha sai com o erro dele e NAO derruba os outros.

## ARMADILHA: editar `src/preview-cdp.js` nao muda nada ate reabrir o Axio
O `preview-cdp.js` corre no processo PRINCIPAL do Electron: o Ctrl+Shift+B (que respawna o Python) nao o recarrega - so fechar e reabrir o programa. A parte Python (as ferramentas) entra no reinicio normal do backend.

## O CADERNO ESTA FECHADO
`MELHORIAS-AXIO.md` (51 itens, 2026-10-15 a 2026-10-20) foi aplicado inteiro e apagado a 2026-10-17, depois de uma varredura item a item contra o codigo. O historico do ficheiro fica no git. O que ainda aparece em `.axio/melhorias_pendentes.json` sao contagens de atrito de OUTROS projetos (AXIO ADVERTISING), nao defeitos por corrigir.
