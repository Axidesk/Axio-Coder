---
name: isolar-estado-entre-abas
description: Impede que eventos, status e cartoes de uma aba/area apareçam noutra - as cinco camadas de fuga medidas numa app real com varias areas abertas ao mesmo tempo, e a cura de cada uma. Usar quando uma app com abas/workspaces mostra estado de um projeto no outro.
---

# Isolar estado entre abas / areas

Aplicacao com varias areas abertas ao mesmo tempo (workspaces, abas de projeto, multi-conta): tudo o que e escrito no ecra pertence a uma area, e **quem escreve tem de perguntar de quem e**. Os cinco furos abaixo aparecem sempre pela mesma ordem, e cada um sozinho explica so parte do sintoma - e por isso que a correcao "obvia" nunca resolve de vez.

## 1. Evento sem dono e entregue a todos

O filtro do fluxo de eventos (SSE/websocket) recebe eventos com um campo de area. Os que chegam **sem** esse campo sao, na maioria, de threads de fundo (vigias, processos, leitores em segundo plano) que nunca souberam a que area pertencem.

Cura em duas partes:
- no servidor, guarda a **area do turno em curso** e usa-a como ultimo recurso antes de desistir; e da `area` a toda a thread que emite;
- no cliente, **evento sem area e descartado**, exceto os tipos que sao do PROGRAMA e nao de um projeto (ficheiros alterados, despertador, envio, depurador).

Nunca `dono = dados.area || PRINCIPAL`. A area principal e uma area valida: esse fallback entrega ao projeto do dono da app tudo o que vem sem dono.

## 2. O tipo de evento e que decide, e a lista envelhece

`status` e do tipo que parece global (e uma linha de texto da barra) mas e do turno. Esteve errado e pintava o status de um projeto no outro. Regra ao acrescentar um tipo novo:

1. pinta no chat? -> por area, sempre;
2. e do programa (ficheiros, depurador, envio)? -> global;
3. quem o emite corre em thread de fundo? -> ligar a area a thread;
4. a funcao que pinta mexe no DOM? -> confirmar o dono antes de tocar.

## 3. Quem escreve no DOM tem de confirmar o dono

O DOM e um so e mostra a area ativa. Filtrar o evento nao chega: a funcao que insere o cartao/elemento tem de comparar o dono do turno com a area ativa. Se nao bate, o objeto e criado (a logica continua, os dados nao se perdem) mas **nao entra no DOM** - vai para a foto daquela area. Ao voltar, reencaixar.

```js
function turnoNaAreaVisivel() {
    const dono = estado.areaDoTurno || '';
    const ativa = areaAtiva();
    return !dono || !ativa || dono === ativa;
}
```

## 4. A janela da transicao (a que custa mais a achar)

Ao trocar de area, o codigo faz `ativa = nova` na PRIMEIRA linha, mas o estado do turno so e trocado dezenas de linhas depois (ao restaurar a cena). Entre os dois, o filtro ja deixa passar os eventos da area nova - e os handlers escrevem no estado que ainda e da area ANTIGA.

Cura: uma flag `aplicandoCena` ligada antes de mudar a area e desligada num `finally`, com o filtro a enfileirar quando ela esta ligada, e o despacho da fila a respeita-la tambem.

```js
function aplicarArea(chave) {
    aplicandoCena = true;
    ativa = chave;
    try {
        desenhar();
        restaurarCena(chave);
    } finally {
        aplicandoCena = false;
        instalarFiltro();          // idempotente: nunca deixa de estar instalado
    }
    despacharPendentes(chave);
}
```

O `finally` nao e enfeite: sem ele, uma excecao ao restaurar a cena deixa a flag ligada e **nenhum evento volta a passar** - o chat congela, que e pior do que o bug original.

## 5. As variaveis partilhadas do modulo

O turno costuma viver em variaveis de modulo (lista de ferramentas, lista de pensamentos, o cartao atual). Elas representam sempre a area ativa, e por isso tem de existir:

- `estadoDoTurno()` - tira a foto de TODAS elas, incluindo as que apontam para objetos do DOM;
- `aplicarEstadoDoTurno(foto)` - repoe, incluindo as globais espelhadas (`window.currentGroupBalloon`, `window.currentActiveLogGroup`), senao a coluna lateral mostra o cartao de outra area depois de uma troca;
- a foto e tirada ao trocar de area e reposta ao voltar.

## 6. Nao apagar o estado do turno numa reconexao

`startSSE()` (ou equivalente) chamava o reset incondicionalmente. Numa reconexao a meio de um turno isso limpa as listas do turno em curso e o cartao fica sem as ferramentas do inicio. Passar a `if (!gerando) reset()`.

## Como provar (sem abrir a app)

Extrair `filtrarSSE` e `despacharPendentes` do disco e correr em node com um objeto `mundo` que imita a app:

```
evento de outra area              -> 0 entregues, 1 em fila
evento da area ativa, fora da troca -> 1 entregue
evento da area ativa, DURANTE a troca -> 0 entregues, 1 em fila
global sem area, durante a troca  -> 1 entregue
despacho durante a troca          -> fila preservada
despacho fora da troca            -> entregue, fila vazia
```

E a prova de fogo: marcar a cada evento entregue **qual area as variaveis representavam naquele instante**. Se todos casarem com o dono, ha zero contaminacao. Cuidado ao montar o teste: no node o `window` tem de ser UM objeto partilhado por todas as instancias (no browser e um so); recria-lo por instancia faz o teste passar ou falhar por engano.

## 6. O CARTAO QUE NUNCA NASCE (e leva o log da sessao consigo) - medido 2026-12-05

Sintoma: a rodada corre, as ferramentas aparecem no painel lateral, mas **nao entra cartao novo no
log da sessao** - e o historico diz "Nenhuma rodada de edicao neste dia". O ficheiro
`sessionlog_<ts>.json` fica com 124 bytes (`summary:""`, `logs:[]`, `snapshot:{}`).

Cadeia completa (as quatro pecas ligam-se):

1. ao restaurar uma area, `aplicarEstadoDoTurno` fazia `currentGroupBalloon = e.balao || null` - e
   `e.balao` podia ser um objeto **sem id, sem timeSpan, sem domElement**. Qualquer objeto e
   *truthy*, logo o cartao nunca era criado (o codigo testava `if (!currentGroupBalloon)`).
2. sem cartao, `state.currentTurnLogs` fica vazio; `saveCurrentTurnSession` sai cedo
   (`if (!currentTurnLogs.length) return {}`) e **nada vai para o disco**.
3. no `done`, `currentGroupBalloon.timeSpan.textContent` **rebenta** num objeto sem timeSpan - e a
   excecao mata o resto do handler (guardar conversa incluido).
4. o painel de historico le os ficheiros, encontra-os vazios e escreve "nenhuma rodada".

Cura aplicada: `_balaoValido()` (exige `id`, `timeSpan` e `titleSpan`), validacao no
`aplicarEstadoDoTurno`, `resetEstadoDoTurno()` no inicio de cada turno, e guarda no `done`.

Regra que fica: **estado guardado em foto nao e confiavel por ser truthy.** Ao restaurar, validar a
FORMA do objeto (as propriedades que o codigo vai usar), nunca so a existencia.

## 7. A JANELA QUE SO MOSTRA O FUNDO - a mensagem 'abrir' que nunca chega

O painel do raciocinio entra em `body.rc-saindo` (opacity 0) no arranque e so sai quando recebe
`raciocinio:abrir` por IPC. Se essa mensagem se perder (view a carregar, preload falho, reload), a
janela fica PARA SEMPRE invisivel - e o que se ve e so o `setBackgroundColor` da WebContentsView.

Cura: a pagina tem de se curar sozinha. (a) o vigia de 1s que remove a classe e registado ANTES de
qualquer chamada a API de IPC; (b) todas as ligacoes passam por um `_tentar` que apanha excecoes,
para uma falha numa delas nao impedir as seguintes; (c) o `sair()` arma o mesmo vigia - se o
'abrir' seguinte nao chegar, ela volta a aparecer em vez de ficar preta.

Provado no pior caso possivel: pagina carregada SEM preload nenhum (`window.raciocinio` undefined,
logo 'abrir' nunca chega) -> opacidade 1, barra 38px, sinal verde vivo.

## 7b. RODADA QUE CORRE NUMA AREA QUE NAO ESTA A VISTA: QUEM GRAVA O REGISTO

MEDIDO a 2026-12-06. Sintoma: o agente acordou no workspace VENDAS enquanto o
utilizador trabalhava no coder. Trabalhou (12 chamadas, landing publicada), a
conversa ficou em `.axio/chats`, a nota de memoria ficou no lugar - e o
historico dizia "Nenhuma rodada de edicao neste dia", com o log em **124 bytes**.

Causa: o filtro de SSE guarda os eventos da outra area em `pendentes[area]` e
so os despacha quando o utilizador abre aquela area. O `done` tambem fica na
fila, e e o handler do `done` que chama `saveCurrentTurnSession`. Sem troca de
area, ninguem grava nada.

Cura (as duas metades, nao uma):

1. **O motor grava o que ele proprio sabe** no fim do turno:
   `services/session.registar_rodada_de_fundo(grupo)` escreve o grupo no log da
   sessao da area (usa o `estado` do workspace, que a thread do turno ja tem
   ligado) com `turnId` = id do turno. Recusa-se a gravar se aquele `turnId` ja
   existe - a versao do frontend e mais rica.
2. **A fusao passa a casar por `turnId`, nao so por `id`**
   (`fundir_grupos_de_log`). Quando o utilizador abre a area, o frontend grava o
   mesmo turno com um `id` diferente; sem esta chave o historico mostrava a
   rodada DUAS vezes. Com ela, a versao do frontend substitui a do motor.

Provado: 1a gravacao grava; 2a do mesmo turno devolve False e o ficheiro
continua com 1 grupo; a gravacao do frontend (id diferente, mesmo turnId)
substitui e o titulo passa a ser o dele.

**Regra**: um turno pode correr em qualquer area; o registo NAO pode depender de
o utilizador estar a olhar. Quem sabe o que aconteceu tem de o escrever sozinho.

## 8. A GUARDA DE AREA TEM DE FALHAR ABERTA (medido 2026-12-06)

Uma guarda que impede escrita entre areas e uma condicao de seguranca - e uma condicao de
seguranca que rebenta e pior do que a fuga que ela evita, porque o sintoma passa a ser
*silencio*: o cartao some e ninguem sabe por que.

O caso real: `_turnoNaAreaVisivel()` lia `chatState.areaDoTurnoDoEstado`, e `chatState` **nao
existia naquele modulo** (o alias so existe em `workspaces.js`, onde o `state` e importado
com esse nome). Consequencia em cadeia:

1. `ReferenceError: chatState is not defined` em cada cartao novo;
2. a excecao caia **entre criar o cartao e inseri-lo** no DOM;
3. nenhum cartao aparecia enquanto o turno corria, `state.currentTurnLogs` ficava vazio e
   `saveCurrentTurnSession` saia cedo - o log da sessao gravava **124 bytes**;
4. `await tratar(data)` propagava a excecao e matava o resto do handler do SSE do turno.

Tres curas, todas necessarias:
- **referencia certa**: usar o `state` importado no proprio modulo, nunca um alias que existe
  noutro ficheiro (o ESLint apanha isto, o olho nao);
- **guarda defensiva**: `try { naVista = _turnoNaAreaVisivel(); } catch { naVista = true; }` -
  rebentar = mostrar. A pior consequencia passa a ser um cartao a mais (que se ve) em vez de
  um turno cego (que nao se ve);
- **insercao primeiro**: o cartao entra no DOM **antes** de qualquer codigo que possa lancar.
  Listas, area e spinner vem depois; nada disso pode impedir o que ja aconteceu.

E no pipeline: cada handler do SSE dentro de `try/catch` com `console.error`, para um handler
partido nao calar todos os seguintes nem saltar o autosave do turno.

## 9. COMO ESTE ERRO SE APANHA EM 5 SEGUNDOS

`tool_auditar_codigo(pasta, "javascript")` corre ESLint com `no-undef: error`. Um nome
inexistente num modulo ES e **exactamente** esta classe de bug, e sai com ficheiro e linha.
Correr **depois** de editar um modulo JS e antes de dizer que esta pronto. Nao foi corrido
quando o `chatState` entrou, e o erro viajou duas rodadas ate aparecer como "os cartoes nao
aparecem".

Prova de que a ferramenta funciona em pasta e nao so em ficheiro: um `_prova_dir/prova.js`
com `return tambemNaoExiste * 2` devolve
`2:12 error 'tambemNaoExiste' is not defined no-undef`.

## 9b. "A RODADA NAO FAZ NADA" - ONDE ELA ESTA PRESA, SEM ADIVINHAR (medido 2026-12-06)

Uma rodada que arranca e nao emite um unico evento parece morta. Duas medicoes resolvem, na ordem:

1. **`py-spy dump --pid <pid do app.py>`** - le a pilha do processo a correr, sem o parar e sem
   instrumentar codigo. Foi o que provou a causa em 30 segundos:
   ```
   Thread "despertador-rodada"
       _chamar_com_retry_interno (backend/ai/base.py:361)
       chamar_api_com_retry     (backend/ai/base.py:175)
       loop_raciocinio_ia       (backend/ai/loop.py:545)
   ```
   Ou seja: nao estava morta, estava `a espera do modelo`. Instalar com
   `.venv\Scripts\python -m pip install py-spy` (roda como utilizador normal).
   No Windows existem DOIS `app.py` (o reloader do Flask e o filho que serve) - o `dump` no pai
   devolve `Failed to find python version from target process`; o que interessa e o filho.

2. **`creditos.json` do data dir** diz se o turno gastou tokens. `atualizado` parado na hora do
   turno anterior = o pedido ao modelo NUNCA passou.

## 9c. 429 NAO E "LENTO", E 7 MINUTOS DE SILENCIO (a conta exata)

`_chamar_com_retry_interno` espera `30 * (tentativa + 1)` segundos nos erros 429 e tenta 5 vezes:
30+60+90+120+150 = **450 s = 7,5 min**. Medido: rodada arrancou 20:46:00, terminou 20:53:54 (7min54s),
zero eventos, zero credito, zero registo. A cota diaria do Gemini estava esgotada e a area usava Gemini
enquanto o turno do coder usava DeepSeek - por isso um funcionava e o outro nao.

O que isso obriga no codigo (aplicado a 2026-12-06 em `routes/chat.py:_correr_loop` e `ai/base.py`):
(a) emitir `status` no arranque do turno; (b) emitir `status` a cada espera do retry (a barra mostra a
contagem); (c) numa excecao do turno, gravar o registo com a mensagem de falha - turno que falha
tambem tem de aparecer no log da sessao; sem isso o historico fica vazio e parece que nada aconteceu.

## 10. A MARCA DE OCUPACAO QUE FICA LIGADA PARA SEMPRE (medido 2026-12-06)

Sintoma na interface: uma area aparece "ocupada" indefinidamente e nenhuma rodada
nova arranca ali. O turno morreu (chamada de API que nunca respondeu) e o `finally`
que limpa a marca nunca correu. Pior: o `cancel` responde `cancelled` e a marca
continua la, porque o loop esta bloqueado e nao le o pedido.

Duas causas, as duas no MESMO conceito - a marca vive num estado que e POR AREA,
mas foi escrita na area da thread errada:

1. `_correr_loop` chama `desligar_workspace()` no `finally` e so DEPOIS limpa o
   `turno_ocupado` - nesse instante o `estado` ja resolve para o principal, logo
   limpa a area errada e a certa fica presa. Cura: limpar ANTES de desligar, com
   um `try` interno:
   ```python
   finally:
       try:
           estado["turno_ocupado"] = False
       finally:
           desligar_workspace()
   ```
2. Quem arranca a rodada a partir de OUTRA thread (o despertador) le e escreve
   `estado` sem se prender a area - cai no principal. Cura: `ligar_area_da_thread(area)`
   antes de ler/marcar.

Alem das duas, uma rede de seguranca contra o encravamento: cada `emit_event`
actualiza `turno_sinal`; o `retrato()` da area devolve `ocupado = False` quando o
ultimo sinal tem mais de `TURNO_PARADO_SEGUNDOS`. Prova dos cinco casos:
recem-iniciado -> True; parado 40 min -> False; parado 25 min -> True;
antigo mas com sinal agora -> True; limpo -> False.

Regra geral que fica: **uma marca de estado por area tem de ser escrita com a
thread ja ligada a essa area, e tem de ter uma data de validade.** Sem validade,
qualquer queda transforma a marca num cadeado permanente.

## 12. O CARTAO FICA COM 1 FERRAMENTA DE 7 - O ARRAY PARTILHADO POR REFERENCIA (medido 2026-12-06)

Sintoma exato: a rodada de outra area corre inteira, o cartao aparece certo a
nivel de tempo e de resposta, mas o contador diz **"1 ferramenta"** quando a
rodada usou sete. O raciocinio e o historico tem as sete; so o cartao nao.

Causa: o cartao nasce com `tools: currentSessionTools` - a **referencia** para o
array do modulo, nunca uma copia. E o fim de QUALQUER turno (de outra area
incluida) faz `currentSessionTools = []`, que **re-aponta a variavel para um
array novo**; o cartao continua a apontar para o antigo. Todos os empurroes
seguintes vao para o array novo, que o cartao nao ve. O cartao congela no que
tinha no instante em que o outro turno acabou.

Prova em JS, com o mesmo codigo antes e depois:

```
ANTES  -> ferramentas no cartao: 1   (a rodada empurrou 4)
DEPOIS -> ferramentas no cartao: 4
```

Cura (duas metades, nenhuma serve sozinha):
1. O cartao passa a ter **array proprio**: `tools: currentSessionTools.slice()`,
   `thoughts: currentSessionThoughts.slice()`. E cada empurrao vai para os dois
   lados (`_acrescentarAoTurno`), so quando os arrays sao objetos diferentes.
2. O empurrao so acontece se o `turn_id` do evento for o do cartao - senao as
   ferramentas de um turno a decorrer noutra area caem no cartao errado.

Regra geral que fica: **estado acumulado de um cartao nunca e uma referencia para
uma variavel de modulo reatribuivel.** `slice()` na criacao + empurrar nos dois
lados; e o `turn_id` como chave de posse, nunca a area ativa.

## 13. A VISTA NATIVA (preview) usada por uma area aparece na outra (medido 2026-12-06)

O preview e uma WebContentsView do processo principal: uma so, partilhada por todas
as areas, e o frontend e que decide mostra-la (`preview:visivel`). Quando a IA de
OUTRA area chama `tool_operar_preview`, o aviso `preview:uso` chegava igual a todas
as janelas - o frontend da area a vista trocava `setView('preview')` e o preview do
projeto vizinho aparecia por cima do trabalho do utilizador. O mesmo `aoUsar` chamava
`mostrarRaciocinioView()` sem perguntar de quem era: a janela flutuante abria (vazia,
porque o raciocinio ja era filtrado por area) em cima da area errada.

A cura tem de atravessar a ponte inteira, e o dado que faltava e um so: **a area do pedido**.

1. Backend (`services/ponte_preview.py:pedir`): `params.setdefault("area", chave_ligada())`.
   `chave_ligada()` e nao `chave_do_workspace()` - a segunda cai no principal e mente.
2. Ponte (`preview-cdp.js`): `aoUsar(acao, age, String(params.area || ''))`.
3. `main.js`: `daAreaAtiva(area)` compara com a area do raciocinio (que o frontend
   atualiza em `raciocinio:area`). O `preview:uso` leva a area, `mostrarRaciocinioView()`
   so corre se for da area, e `carregarNoPreview(alvo, mostrarVista)` aceita carregar
   **sem** tornar a vista visivel (`carregar: (...) => carregarNoPreview(params.alvo, daArea)`).
4. Frontend (`editor/preview.js`): `marcarUsoDoPreview` guarda o uso de outra area em
   `usoPendente` e nao toca no ecra; `aplicarUsoPendente()` (chamado em `workspace:mudou`)
   abre a vista quando o utilizador ENTRA naquela area.

Medido com as funcoes do disco:
```
uso do vendas com o coder a vista -> vista: editor | pendente: vendas | 0 avisos
ao entrar no vendas               -> vista: preview
uso da propria area               -> vista: preview
uso sem area (legado)             -> vista: preview
```
A regra geral: **o evento de uma vista partilhada leva sempre a area que a pediu, e quem
a pinta pergunta de quem e.** Sem isso, cada nova ferramenta que mexe no que e comum
volta a abrir o mesmo buraco.

## 14. RECARREGAR/REINICIAR NAO PODE TROCAR DE AREA

`lerGuardado()` terminava com `ativa = PRINCIPAL;` incondicional, logo qualquer recarga
(Ctrl+Shift+B, reiniciar backend, F5) devolvia o utilizador a area principal. Passou a
`if (!areas.some(a => a.chave === ativa)) ativa = PRINCIPAL;` - cai no principal so
quando a area guardada ja nao existe. Medido:
```
coder estava ativo -> ativa: coder
area guardada morta -> ativa: principal
sem guardado nenhum -> ativa: principal
```

## 15. O RACIOCINIO DE UMA AREA QUE NAO ESTA A VISTA (medido 2026-12-06)

Dois defeitos encadeados, os dois na mesma regra: o buffer do raciocinio e POR AREA e o
dono dele e o `main.js` (processo principal), nunca o frontend.

1. **O frontend filtrava antes do dono.** `preview_raciocinio.js` fazia
   `if (area !== window.__axioAreaAtiva()) return;` antes de mandar o evento ao `main.js`.
   Enquanto o VENDAS trabalhava com o coder a vista, nenhum evento chegava ao `main.js`:
   o buffer daquela area ficava parado no turno ANTERIOR. Prova em disco:
   `data/raciocinio/wsmx6xtiij.json` com `guardado_em` das 21:32:49 quando o turno correu
   as 21:34:25. Cura: o filtro sai daqui; quem separa e o `main.js`, que ja compara com
   `raciocinioArea`.

2. **O `fim` apagava o buffer antes de gravar.** `_guardarEventoDeOutraArea` fazia
   `guardado.buffer = []` tanto no `inicio` como no `fim`; a seguir
   `_gravarRaciocinioEmDisco` desistia (`if (!buffer.length) return`) e o raciocinio
   daquela area era perdido. Cura: no `inicio` grava o turno anterior e so depois limpa;
   no `fim` apenas desliga `emTurno` e deixa o buffer intacto para ser gravado.

**E o turno tem de ser por area:** `turnoAtual` era UMA variavel. Com duas areas a
intercalar, cada evento da segunda mandava `inicio` outra vez e limpava o buffer da
primeira. Passou a `Map<area, turn_id>`.

Prova (JS, codigo do disco, duas areas a intercalar): 6/6 - evento da area nao ativa
passa, um `inicio` por area, `fim` na area certa, turno novo reabre, sem area nao vai a
lado nenhum. Prova do buffer (funcoes extraidas do `main.js`): 10/10 - 3 eventos
sobrevivem ao `fim` e chegam ao disco com a area certa.

## 16. NUNCA ADIVINHAR A AREA DE UM EVENTO (medido 2026-12-06)

`emit_event` tinha uma escada: `_ws_local.workspace` -> `area_do_turno()`. A segunda era
um **global unico** (`_area_do_turno`), escrito por `ligar_workspace` a cada turno. Uma
thread sem area (pool paralelo, leitor de saida, varredura vetorial) herdava a area do
ULTIMO turno que arrancou - em qualquer area - e o evento ia pintar o chat de outra.

Cura: `emit_event` usa so a area da thread (`chave_ligada()`, que devolve `""` quando nao
ha). Evento sem area nao e pintado em lado nenhum - e o comportamento seguro: melhor nao
pintar do que pintar o chat errado. `_area_do_turno` e `area_do_turno()` foram removidos
(zero consumidores); uma thread de fundo que precise de area usa
`ligar_area_da_thread(chave)` ao nascer.

Regra que fica: **a area de um evento e sempre a da thread que o emite. Se a thread nao
tem area, o evento nao tem dono - e evento sem dono nao se adivinha.**

## EVENTO GLOBAL: O NOME DO TIPO TEM DE SER EXATO E UNICO (medido 2026-12-26 20:10)

Um evento sem workspace (workspace="") so passa no `filtrarSSE` se o `data.type` estiver em
`TIPOS_GLOBAIS` (src/frontend/js/editor/workspaces.js:15). O `onmessage` ainda faz uma
segunda checagem (`window.__axioTipoGlobal(data.type)`).

MEDIDO: `TIPOS_GLOBAIS` tinha `'despertar'`, o backend emitia `'despertador'` e o HANDLERS
tinha a chave `despertador`. Resultado: o evento SSE do despertador (emitido da thread
vigia, workspace="") era DESCARTADO em silencio - a pill ficava a contar e nunca recebia o
"disparado". Custo de 1 linha de fix; prejuizo: uma madrugada de alarmes sem aviso.

COMO CONFERIR (30 s, tool_executar_python): cruzar os `emit_event("<tipo>"` do src/backend
com as chaves do `HANDLERS` (messages.js) e com `TIPOS_GLOBAIS` (workspaces.js). Foi assim
que apareceu esta e a lista ainda mostra `'envio'` sem emissor.

E para emitir um evento GLOBAL de dentro de uma thread que TEM area (ex: o fim de uma
rodada numa area que nao e a que esta a frente): `emit_event("reinicio_da_interface",
motivo=..., workspace="", turn_id=None)` - `emit_event` passou a respeitar `workspace=` e
`turn_id=` explicitos (state.py). Sem `turn_id=None` o onmessage descarta-o por `foraDoTurno`
quando o ecra esta noutro turno.
