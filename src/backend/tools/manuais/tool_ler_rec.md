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

=== O QUE CADA PARAMETRO MEDE, POR QUE, E O QUE JA FOI MEDIDO ===
(A descricao curta de cada um diz o efeito e o formato; a prova e as armadilhas ficam aqui.)

'raca' - Mede a RACE (o sangue) de um monstro na gravacao, atribuindo cada numero de dano e cada
efeito a criatura que estava naquele tile. E a PROVA contra o campo Blood do .mon, que e quem manda
quando nao ha gravacao. Como a ligacao e feita: o CreatureMoved vem com CreatureId=0 e NAO serve;
quem traz id E posicao e o TileObjectAdded (Object.CreatureId + TilePosition), que sai so com
terreno=true - por isso este pedido liga o terreno sozinho. O motor escolhe a cor do numero pela race
(game.cpp:4251): TEXTCOLOR_RED=180 blood, TEXTCOLOR_LIGHTGREY=129 undead, TEXTCOLOR_LIGHTGREEN=30
venom, TEXTCOLOR_ORANGE=198 fire, TEXTCOLOR_LIGHTBLUE=35 energy, 215 experiencia. O EFEITO confirma e
desempata: 9 hit_area = undead, 16 poison = venom, 0 draw_blood = blood OU fire (ai decide a cor, 180
vs 198). Licao medida: o beholder deu 9 numeros vermelhos em 11 e o vampire 4 efeitos 9 em 4 - o
primeiro provou blood contra o VENOM do datapack, o segundo provou undead. Amostra pequena engana:
rode em 2-3 gravacoes antes de mudar o XML, e lembre que numero laranja ou verde no tile do monstro
pode ser dano elemental de outra fonte, nao a race dele.

'dano' - Mede o dano que o JOGADOR LEVA, separado por AUTOR e por TIPO (a cor do numero), com os
valores e o ritmo de cada um. E o caminho para saber o que um monstro faz de verdade sem escrever um
leitor de log: com 'green djinn' responde de uma vez quais magias ele tem, de quanto e de quanto em
quanto tempo. O autor '(sem autor)' e o dano de CONDICAO (energia, veneno, fogo), que o cliente NAO
atribui a ninguem - e onde a maioria dos enganos nasce. O numero e casado com a mensagem por VALOR
EXATO e menos de 300ms: sem isso, dois numeros no mesmo instante (fogo + dreno) trocam-se e o tipo
sai errado. As cores sao as do motor (game.cpp): 30 veneno, 35 energia, 198 fogo, 180 sangue/dreno,
129 undead. Use 2-3 gravacoes antes de concluir: amostra pequena engana.

'velocidade' - Mede a velocidade REAL das criaturas pela serie de CreatureSpeedUpdated da gravacao -
e o unico jeito de ver o speedchange a acontecer. Devolve, por criatura, a velocidade sem efeito (a
mais frequente), o minimo e o maximo e a variacao em percentagem e por-mil. MEDIDO a 2026-11-22 e
provado contra o .mon: a velocidade sem efeito e exatamente 2*GoStrength+80 (dragon 170, ghoul 144,
cyclops 190, minotaur 168, gargoyle 200, bonebeast 218, rotworm 116) e a criatura que usa haste sobe
em faixa - giant spider 240 -> 336..352, behemoth 340 -> 444..470, scarab 160 -> 192..200. O valor
da base NAO muda com o piso do mapa: o piso entra no passo, nao na velocidade. So aparece a criatura
que o servidor mandou atualizar; sem leitura nao se conclui nada.

'projeteis' - Responde 'de onde sai cada projetil' e 'de quem e': agrupa cada MissileFired pela
posicao de ORIGEM, diz qual criatura ocupava aquele tile naquele instante, e mede o intervalo entre
tiros consecutivos da MESMA origem (minimo, maximo e os mais comuns). E o caminho para medir o ritmo
de uma torre ou de um mago sem que o fogo de outro bicho no mesmo tile contamine a conta - um numero
de dano no alvo nao diz quem atirou, a origem diz. Origem sem criatura aparece como '(origem sem
dono)' e e contada em separado: e campo ou armadilha, e nao se mistura com o que tem dono.

'area' - Agrupa os numeros de dano pelo INSTANTE e responde 'esta magia sorteia o dano uma vez por
conjuracao ou uma por alvo?': mostra cada instante com 2+ criaturas feridas ao mesmo tempo, os
valores e se sao TODOS IGUAIS. Valor igual em todas as criaturas = sorteio unico por conjuracao (e o
que o original faz: a magia do minotaur mage deu 62 em 5 criaturas, a do demon 78 em 5); valores
espalhados = sorteio por alvo. Ignora instantes com mais de uma cor, porque duas magias diferentes
caindo no mesmo segundo nao se comparam.

'texto' - E o caminho para achar uma mensagem do cliente dentro de uma gravacao longa - 'You are
poisoned', 'due to an attack by a scorpion', 'You lose' - em vez de despejar milhares de linhas e
cortar no 'limite'. Combina com 'grupo' (ex: grupo='chat' para avisos E falas, 'dano' para os
numeros) e com 'inicio'/'fim'. Para saber se o jogador curou a meio, procure 'exana pox|exura' com
grupo='chat'.

'loot' - Separa as DUAS tabelas porque o saco so aparece numa parte dos corpos - a taxa que o
servidor aplica e a do saco multiplicada por essa fracao. Um numero escolhe o id do corpo; 'todos'
soma tudo.

'varrer' - Le cada ficheiro uma vez e guarda o resumo em cache (data/indice_recs.json), por isso a
primeira chamada demora e as seguintes sao instantaneas. Aceita o nome ('demon') ou o id do corpo. E
o caminho para escolher QUAL gravacao abrir antes de analisar um monstro.