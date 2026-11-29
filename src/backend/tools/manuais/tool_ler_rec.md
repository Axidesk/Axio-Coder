Le uma gravacao do Tibia (.rec do TibiaCAM, 7.3 ou 7.4) e devolve o que aconteceu la dentro, em texto: o resumo por tipo de evento, os nomes das criaturas, o jogador, e - com 'inicio'/'fim' ou 'grupo' - a lista de eventos do momento que interessa. E o caminho para responder 'o que aconteceu no 3:10 daquela gravacao' sem abrir o Painel de Controlo: dano (valor, cor e tile), efeito grafico (id e tile), vida, fala, loot e magia, todos com hora ao milesimo. Com grupo='chat' vem a conversa inteira pela ordem do tempo: os avisos do cliente (dano, 'You are poisoned', mana, 'Target lost') E as falas do jogador, juntos - e assim que se sabe se ele CUROU (exana pox, exura) antes de concluir que um efeito terminou. Ler so os numeros sem as falas ja levou a atribuir ao algoritmo um fim de veneno que era uma cura. O motor e o miner.exe do TibiaCAM que o painel ja usa, mas chamado pelo caminho certo: a gravacao e copiada para uma pasta temporaria sem acentos, porque textos como '2. Utilitarios' no caminho fazem o miner responder 'IO failure'. Nao serve para concluir o tipo de dano sozinha - ela mostra a cor do numero e o id do efeito no mesmo tile, que e o que permite julgar isso.

=== COMO LER A GRAVACAO (a receita .mon -> XML completa esta na descricao de tool_validar_monstro) ===
Nem o .mon, nem o video, nem a wiki sao a verdade sozinhos: cruzar sempre e dizer de onde veio cada facto.

LUGAR DO LOOT: ler o loot em DUAS tabelas - NO CORPO e DENTRO DO SACO - e somar corpo+saco antes de
comparar com o numero de entradas do .mon. A mochila do JOGADOR aberta logo depois do corpo NAO e a
bag do monstro (descartar). Bag vazia nao cai, logo a linha da bag no XML vai a chance="100000".
Ouro nunca se calibra pelo video (o jogador saqueia): serve para saber ONDE a pilha cai.

ITEM INVENTADO: item que aparece no XML e nao sai em centenas de corpos deixa de ser duvida de
amostra e passa a ser prova (legion helmet a 10% em 162 corpos = 1 em dez milhoes). E o caminho para
limpar o datapack 7.4, que tem loot a mais.

XP: so vale a gravacao em que o jogador mata SO aquele monstro - morte em area soma varios de uma vez
e falseia o salto. Quando o .mon e o video brigam, o video manda.

INTERVALO: nao existe no .mon. Mede-se por bicho: missil pela posicao de ORIGEM (o bicho parado mantem
o tile) e cura pelo id de criatura que a vida acompanha. Um ciclo de 2s nunca produz dois eventos a 1s
do mesmo bicho - se aparecerem, o ciclo e 1s. O motor tem contadores separados para ataque e defesa,
por isso o mesmo monstro pode atirar a 1s e curar a 2s.

NOME DO MONSTRO: usar o nome exato. Nomes que sao prefixo de outros (elf/elf scout/elf arcanist,
dragon/dragon lord, demon/demon skeleton) somam dois bichos numa tabela so quando casam por pedaco.

VERSAO DA GRAVACAO: as pastas TibiCAM/7.3 tem numeracao de ITEM diferente da 7.4. Ler uma 7.3 com a
tabela do 7.4 inventa item (saiu 'cot', 'counter', 'pool', 'teddy bear' em corpos de goblin). As 7.3
ficam fora de qualquer soma; numa gravacao 7.3 isolada o loot nem e lido.

ONDE ESTA CADA COISA: corpo = ContainerOpened com nome 'dead/slain/remains'. Saco do monstro = o
primeiro SACO DE LOOT (1987/1993) aberto depois do corpo, antes do proximo corpo, usado UMA vez.
Mochila do jogador e container de cenario (armario, cama, bau do depot, caixa) NUNCA sao saco - o
relatorio diz quantos foram ignorados. Item que o items.otb marca como FIXO e lixo de leitura e cai
fora com o nome dito.