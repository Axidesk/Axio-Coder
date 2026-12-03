# tool_gerenciar_orcamento

O dinheiro do trabalho autonomo. Vive em `data/orcamento.json` (local da maquina, fora do git).

## Porque existe

Um agente com um cartao no cofre e sem limite nao tem autonomia: tem permissao. O teto e o
stop loss que o dono define sem vigiar cada compra - e o registo e o que ele le dias depois,
quando quer saber onde o dinheiro foi.

## As quatro acoes

| acao | o que faz |
|---|---|
| `ver` | teto, gasto, resta e os ultimos 25 lancamentos |
| `definir` + `valor` | fixa o teto. Baixar o teto abaixo do ja gasto e permitido - e a forma de travar tudo |
| `gastar` + `valor` + `motivo` | regista (e autoriza) uma despesa. A categoria e rotulo livre |
| `listar` | so o extrato, lancamento a lancamento |

## Regras duras

1. **Sem teto definido, nenhum gasto passa.** Nao ha "modo livre". E o estado inicial de
   qualquer instalacao nova, de proposito.
2. **Todo gasto leva motivo.** Sem motivo nao ha lancamento - o extrato serve para auditar.
3. **O que passa do que resta e RECUSADO**, com o valor que falta dito na resposta. Nao ha
   arredondamento nem tolerancia: 0,01 acima fica de fora.
4. O valor aceita virgula (`12,50`) e ponto (`12.50`) - o cofre e o utilizador escrevem das
   duas formas.

## O limite honesto desta ferramenta

Ela controla o que passa por ELA. Um pagamento feito a mao no browser do banco nao e visto
aqui. Portanto:

- a disciplina certa e **registar ANTES de pagar**, sempre, e o registo e a prova;
- a auditoria final e o extrato do banco, que o dono compara com `acao='listar'`;
- se um dia houver API bancaria (Open Banking), e aqui que a leitura real entra - a estrutura
  do ficheiro ja esta pronta para receber os lancamentos vindos de fora.

## Quando correr

Antes de qualquer despesa real: um anuncio (Meta, Google, TikTok), creditos de uma API,
um dominio, uma assinatura, um teste pago de um servico. Depois de gastar, o dono ve o
acumulado sem perguntar nada - `acao='ver'`.

## Onde fica o dinheiro

O cartao e a conta de recebimento vivem no **cofre** (`tool_gerenciar_cofre`), nas categorias
`pagamento` e `bancaria`. Esta ferramenta nao guarda credencial nenhuma: so o teto e o
extrato. Sao coisas separadas de proposito - o cofre tem o que abre a torneira, esta tem
o quanto se deixa correr.
