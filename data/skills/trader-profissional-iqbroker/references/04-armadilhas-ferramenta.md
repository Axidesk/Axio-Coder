# 04 - Armadilhas medidas do IQ Broker no Axio

Lista viva: cada rodada que aparecer uma nova, acrescentar.

1. tool_iqbroker(acao='estado') as vezes diz "posicoes: nenhuma" com posicao aberta -> confirmar pelo print ou por document.body.innerText ("Investment $2.000" = posicao aberta).
2. Clique por JS (element.click()) no Confirmar processa a ordem mas NAO fecha o dialogo; um clique real em seguida abre uma SEGUNDA posicao (medido: -$22,52 em 12:15 e -$13,60 em 14:20 de 23/12). Usar so clique real, UMA vez.
3. O overlay #splashSlot cobre a pagina quando a vista esta escondida e engole o clique real -> remover por JS ou usar o seletor direto.
4. Popover de editar (SL/TP): o campo e o valueInput-input (e nao o checkbox); precisa ligar o switch antes; o broker exige ~2 pips de distancia do preco atual.
5. tool_iqbroker(acao='ajustar') falha com "sem input de takeProfit" -> fazer o popover a mao (lapis, switch, valueInput-input, Apply).
6. tool_iqbroker(acao='fechar') as vezes nao acha o dialogo -> clicar [data-testid="confirmButton"] pelo tool_operar_preview.
7. tool_iqbroker(acao='vela')/velas devolve "sem candleSize-3600" e nao entrega OHLC -> ler candles por Yahoo 60m via Python (references/01).
8. Em feriado/véspera o Yahoo devolve velas com None -> usar o preco do print do broker.
9. Print/capturar=True e tool_observar_preview(acao='print') falham com "a pagina nao devolveu imagem" quando a aba esta escondida -> trazer a aba ou ler o innerText por avaliar.
10. tool_iqbroker(acao='ativo', nome='GOLD') pegou Goldman Sachs (GS, fecha 16h). Gold = nome 'XAU'. Quando o modal Busca fica aberto (ex: BTC/USD nao resolveu), teclar Escape.
11. Yahoo daily Close para FX e velho -> usar 60m e agregar.
12. tool_iqbroker(acao='estado') depois de ativo novo pode mostrar o ativo anterior (ou "sem resultado: 1") -> conferir pelo print.
13. Na abertura, o spread de USD/JPY estava 0,063 (6,3 pips) em vez de ~0,02 -> spread tambem e custo e deve entrar na decisao; evitar entrar com spread alargado.
14. O broker arredonda o TP: 1.27000 digitado virou 1.27030 no grafico.
