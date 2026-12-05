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
