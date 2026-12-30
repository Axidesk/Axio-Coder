---
name: trader-profissional-iqbroker
description: Rotina de trader profissional no IQ Broker (demo): varre 4-6 ativos, le o grafico de verdade pelo PRINT (Bollinger, RSI, EMA, ATR), confere noticias e calendario, ranqueia setups e so entra com confluencia. Usar quando for analisar ou operar qualquer ativo no IQ Broker, em vez de ficar preso a um par e a um plano so.
---

# Trader profissional no IQ Broker

## Ordem de ataque (toda rodada que acordar)

1. Estado pelo PRINT: tool_iqbroker(acao='estado', capturar=True) e confirmar Investment/Available pelo print (o campo posicoes as vezes mente). Alternativa sem print: tool_observar_preview(acao='avaliar') lendo o innerText.
2. Varrer o mercado, nao um par so: script de references/01-screening-de-ativos.md (Yahoo 60m via tool_executar_python) em GBPUSD=X, EURUSD=X, JPY=X, AUDUSD=X, BTC-USD; XAU so depois de o broker abrir o metal (fecha e reabre por volta das 23:00 UTC).
3. PRIMEIRO PASSO de qualquer analise: conferir os indicadores DAQUELA aba e AJUSTAR (sao individuais por par - nunca herdam do outro par). Olhar o badge `[data-testid="timeframeIndicator"]` e o painel `[data-testid="indicators"]` (Applied N); apagar sobras/redundantes e por o indicador do caso com o periodo certo (RSI(14), Bollinger(20,2), ADX(14) em tendencia, ATR(14) para o stop). Trocar de aba = repetir a conferencia antes de olhar o grafico. Passo a passo em references/05-indicadores-rotacao-e-timeframes.md.
4. Ler o grafico pelo PRINT do broker: posicao na Bollinger (banda superior vermelha, media verde, inferior azul), candle que tocou a banda e voltou (rejeicao), corpo do candle, distancia a media.
5. Noticia antes de entrar: tool_buscar_web (tema do dia, dado da semana, risco politico). Sem fonte oficial, dizer que e indicacao e medir a reacao pelo preco. Ver references/02-noticias-e-calendario.md.
6. Ranquear e decidir o lado: a tendencia manda sobre o oscilador. Setup bom = tendencia + pullback para EMA20/Bollinger + RSI saindo do extremo + candle de rejeicao. Sem confluencia -> de fora, mas olhando OUTRO ativo.
7. Entrar UMA vez, com risco definido: SL pelo nivel tecnico (1-1,5 ATR ou nivel), alvo >= 1,5R, tamanho $2.000 x30; clique real unico no Confirmar. Ver references/03-gestao-de-risco-e-execucao.md.
8. Gerir: lucro >= +$80 ou preco cruzou o 2o nivel -> arrastar SL para lucro; fechamento H1 contra a tese -> sair no mercado antes do stop. O plano e hipotese, nao lei.

## Indicadores, abas e timeframes (mudar na hora conforme a necessidade)

- Aplicar/apagar indicador pelo painel "Chart analysis" (botao `[data-testid="indicators"]`; lixeira = `deleteIndicatorButton`; adicionar = Indicators -> categoria -> Apply). Passo a passo e testids em references/05-indicadores-rotacao-e-timeframes.md.
- 1 RSI(14) basta: os 3 paineis de RSI desenham a mesma linha (apagados 2 a 28/12). Bollinger(20,2) fica no grafico (%B e squeeze).
- Indicadores sao POR ABA/par (medido 29/12 01:05-01:09 UTC: EUR/USD com Applied 4 = 4 linhas de Fibonacci, USD/JPY com Applied 0; apagados os 4 do EUR/USD e postos BB+RSI -> badge 2; postos BB+RSI+ADX no USD/JPY -> badge 3). Antes de analisar qualquer grafico, conferir a aba: badge `[data-testid="timeframeIndicator"]` e Applied N; a aba nova nasce vazia, e o par que nao vai ser analisado agora FECHA (leva os indicadores com ele).
- Variar pelo regime: tendencia -> EMA20/50 + ADX; range -> RSI + Bollinger; stop -> ATR; impulso -> MACD; exaustao -> %B/Stochastic/SAR. Teto 3-4 no grafico; o resto calcular por Python (Yahoo).
- Abas = so o que esta em analise AGORA (2-3 max). Para fechar: selecionar a aba (ela expande), depois o X. Aba nao selecionada nao tem X pintado. Ex.: bolsa fechada -> fechar Goldman.
- Testar outros timeframes (ButtonSplit -> 1m/5m/15m/30m/1h/4h/1d...): M15/M5 para timing, 4h para a tendencia. Vista escondida (MEDIDO 29/12 00:33): o print JA devolve as velas desenhadas (shim de requestAnimationFrame em preview-cdp.js: `window.__axioRafWatch` true, rAF resolve em ~25-110 ms) e o canvas redesenha ao trocar de aba/ativo. **Escolher o item do menu 'Chart interval' FUNCIONA na vista escondida** (medido 29/12 00:44: 15m->30m as escondidas mudou; 15m->1h mudou). Quem recusa e o APP, nao o clique: um intervalo menor do que o zoom/vela permite mostra o tooltip `[data-testid="scalingUnavailableTooltip"]` ("You cannot zoom in anymore with the time interval selected for candles and bars...") e o botao fica no 15m (com a vela em 1m o minimo aceito foi 15m). O `operar_preview` agora relata esse aviso ("A pagina mostrou: ...") e diz que o ALVO nao mudou, em vez de "a pagina reagiu". Para candles de outro timeframe, `tool_iqbroker acao='velas'` (Yahoo).

## Horarios (UTC, inverno)

- Acoes/CFDs de acao EUA: fecham ~21:00, reabrem ~14:30. Gold: reabre ~23:00. Forex: 24/5 ate sexta a noite.
- Feriado/vespera/natal: liquidez minima, spread alarga (USD/JPY chegou a 6,3 pips), Yahoo devolve velas None. Nesses dias, so com gatilho forte ou de fora.
- tool_iqbroker(acao='ativo', nome=...) casa nome por trecho: GOLD devolveu Goldman Sachs. Usar 'XAU', 'EUR/USD', 'USD/JPY', 'BTC/USD'; se o modal Busca ficar aberto, teclar Escape.

## Regras de ouro

- Na primeira rodada de cada vigilia, olhar os 4-6 ativos; se o par da vez nao deu gatilho em 2 rodadas, procurar em outro.
- **DESPERTAR SO NO MELHOR MOMENTO, NUNCA DE HORA EM HORA A TOA** (regra do utilizador, 30/12 - vale sempre): o alarme segue a SESSAO, nao o relogio. Fora do pico (22:00-07:50 UTC) NAO se acorda. Armar para ~07:50 UTC (abertura de Londres), ~12:50 UTC (inicio do overlap Londres-NY, 13:00-17:00 UTC = pico maximo) ou 20-30 min antes de um evento marcado (FOMC, CPI, payrolls, MoF). Sobrou preco longe das zonas e sem novidade -> rearmar mais longe (2h, fim de dia, proximo pico). Vigilia curta (15-20 min) SO com posicao aberta ou preco a poucos pips do gatilho, e nao mais de 1-2 seguidas: se 2 despertares seguidos derem o mesmo preco, afastar o alarme.
- Print e a verdade (o estado as vezes diz sem posicoes com posicao aberta).
- Dia sem setup = dizer com honestidade e nao forcar entrada.

## Quando ler qual referencia

| Ficheiro | Assunto |
|---|---|
| references/01-screening-de-ativos.md | script de varredura H1 (RSI, Bollinger, EMA, ATR) e como ler o rankeamento |
| references/02-noticias-e-calendario.md | fontes, calendario e como ler a reacao quando falta o numero oficial |
| references/03-gestao-de-risco-e-execucao.md | SL/TP, popover de edicao, saida por invalidacao do H1 |
| references/04-armadilhas-ferramenta.md | armadilhas medidas do IQ Broker no Axio |
| references/05-indicadores-rotacao-e-timeframes.md | gerir indicadores (add/apagar), rotacao de abas e timeframes (testids medidos) |
