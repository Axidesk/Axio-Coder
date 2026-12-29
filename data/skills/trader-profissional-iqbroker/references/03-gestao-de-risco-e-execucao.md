# 03 - Gestao de risco e execucao

## Tamanho e risco

- Padrao da missao: investimento $2.000, alavancagem x30 (Volume $60.000). Em GBP/USD 1 pip ~ $4,70 a $4,80 nesse tamanho; em USD/JPY 1 pip (0,01) ~ $3,70.
- Risco por trade: SL a ~$110-$160 (1,1% a 1,6% da banca de ~$10.000). Nunca deixar o SL alem de ~1,5% da banca.
- Alvo minimo 1,5R (ex: SL 1,28239 (-$120) -> TP <= 1.2730 (+$320), ~2,6R como em 14:20 UTC de 23/12).

## Onde por o SL/TP (nivel, nao numero)

- VENDEDOR: SL acima do level que invalida a tese (topo da H1 anterior + folga; resistencia H4 ex. 1.2816 -> SL 1.2824/1.2825). TP no suporte anterior (ex. 1.2730 / 1.2717) ou 1,5-3R.
- COMPRADOR: SL abaixo do fundo anterior; TP na resistencia anterior.
- O broker arredonda o TP: pedido 1.27000 virou 1.27030. Conferir no descritivo do grafico depois de aplicar.

## Passo a passo da entrada (medido)

1. Preencher o ticket pela ferramenta (tool_iqbroker acao='comprar'/'vender' com confirmar=False) ou pelos campos Invest ($2000) e Leverage (x30).
2. Clicar UMA vez no Confirmar com clique real (tool_operar_preview acao='clicar' no seletor [data-testid="confirmButton"]). NAO clicar de novo se nada parecer mudar: o duplo clique abre DUAS posicoes (custou -$22,52 e -$13,60).
3. Conferir o print: uma so posicao, preco de entrada, Investment $2.000, Available certo.
4. Ajustar SL/TP no popover de editar: clicar no lapis ([data-testid="edit"]), LIGAR o switch, escolher Perda/Lucro, digitar o preco/% no campo valueInput-input, clicar Apply; o broker recusa SL a menos de ~2 pips do preco atual.

## Gestao durante o trade

- Gatilho de trava: lucro >= +$80 (cerca de 17-20 pips a favor) OU preco cruzou o 2o nivel -> arrastar o SL para lucro pelo popover (trocar Perda->Lucro no signSwitch, digitar o preco no valueInput-input, Apply). Em 23/12: travou-se +$110 (1.27748), depois +$160 (1.27642), e o trade fechou em +$158,58.
- Gatilho de saida por tese: fechamento de vela H1 contra a entrada (ex: vender em range e H1 fecha acima do limiar 1.2746/1.2800) -> fechar no mercado, antes do stop. Em 23/12 custou -$7,06 e poupou -$110.
- Sem gatilho: nao mexer. Olhar o print e responder "nada a mexer".

## Fechar no mercado

- tool_iqbroker(acao='fechar', confirmar=True); se responder que o dialogo nao apareceu, clicar em [data-testid="confirmButton"] por tool_operar_preview. Confirmar no print que Investment voltou a $0 e o resultado entrou em Fechadas.

## Registro obrigatorio (fim de rodada)

- Nota de memoria: conta, posicao (ou fora), preco, resultado realizado, plano A/B com niveis, calendario, armadilhas novas.
- Despertador: 1h se perto de zona (<=25 pips), 2-3h se longe, ou antes de evento agendado. Acordar na hora em que o preco pode mudar (fecho de H1, dado).
