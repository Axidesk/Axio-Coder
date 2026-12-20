Confere o XML de um monstro do Tibia74 contra o .mon da CipSoft, o items.xml e o motor, e diz o que esta errado antes de o servidor carregar. LOOT: id que nao existe no items.xml (o erro de colar um id do objects.srv em vez do nosso), chance fora de 0..100 e chances que nao fecham com o .mon. IDENTIDADE: corpse que nao existe, que nao e corpo de bicho nenhum ou que e o corpo de OUTRA criatura (o caso classico de usar o corpo do bicho-base), race contra o Blood do .mon, armor/defense/health/experience/manacost e Strategy. FLAGS: cada flag do .mon tem de aparecer no <flags> ou nas <immunities> certas, e uma imunidade que o .mon nao declara aparece como ERRO quando e a physical (monstro invulneravel) e como divergencia nas outras. INVOCACOES: numero e chance contra o Summon do .mon. VOZES: quantas faltam e se o #Y do .mon bate com o yell do XML. MOTOR: melee sem skill+attack nem min+max, cabecalho 'Tibia - graphical' em falta e voices fora do fim do ficheiro. Separa o que e ERRO do que e so divergencia do .mon (que o video pode desmentir). Aceita varios monstros de uma vez, um por linha.

=== RECEITA .mon -> XML (conferida no codigo do motor; manda sobre qualquer nota antiga) ===

ANTES DE MEXER NO MOTOR (regra dura, pedida a 2026-11-22)
A peca que falta quase nunca falta: costuma estar escrita e so nao estar LIGADA. Medido no debuff de
forca - o ConditionAttributes ja tinha percentagem por skill, aplicacao e reversao completas, e o
'strength' era um branch vazio (monsters.cpp:664). A primeira pesquisa disse "nao existe" porque
parou no nome do atributo do XML.
Obrigatorio, por esta ordem: (1) varrer o projeto TODO, ficheiro a ficheiro, desde a raiz, pelo
SIMBOLO e pelos nomes vizinhos - o mecanismo pode viver noutra classe (condition, combat, weapons,
player); (2) procurar branch vazio, TODO, 'else if' sem corpo, e campo que se escreve e nunca se le;
(3) seguir a cadeia inteira: quem ESCREVE -> quem LE -> quem DECIDE -> quem LIMPA; (4) so depois de
PROVAR que nao existe e que se cria, e pedindo autorizacao ao dono com o custo dito numa linha.
AUSENCIA NAO SE PROVA COM VARREDURA TRUNCADA: se a ferramenta disser que parou no teto ou cortou a
saida, repetir antes de concluir que algo nao existe.

O NUMERO DO EFEITO NO .mon E 1-BASED: efeito_do_XML = numero - 1.
Provado em 39 defesas, 39 acertos, zero desvios - todo 'Actor (13) -> Healing' e blueshimmer,
'Actor (14) -> Speed' e redshimmer, 'Actor (17)' e mortarea. E o 'Origin (r, efeito)' gasta o
PRIMEIRO numero como raio e o SEGUNDO como efeito: ler ao contrario muda a magia de sitio.

ONDE ESTAO AS GRAVACOES .rec - nunca dizer "nao ha gravacoes nesta maquina"
Vivem FORA do projeto, em D:\0. BACKUPS (TibiCAM\7.4), e o tool_ler_rec acha-as sozinho com
varrer=<monstro>. Procurar no perfil do utilizador NAO as encontra, porque estao noutra pasta:
uma busca vazia no perfil nao prova ausencia.

TABELA 1 - todos os campos
health=HitPoints 1:1 | experience=Experience 1:1, MAS o video manda quando existe (so vale a
gravacao onde o jogador mata SO aquele monstro: morte em area soma varios de uma vez e falseia o
salto de xp) | defenses armor=Armor 1:1 | defenses defense=Defend 1:1 | blockValue=def*skill/19 |
melee skill=FistFighting 1:1 | melee attack=Attack 1:1 | melee min/max=Damage(base,var) ->
base-var..base+var | melee poison=Poison 1:1 | cura min/max=Healing(base,var) -> base-var..base+var |
cura chance=Healing:N -> ceil(100/N) | speed=GoStrength -> 2*GS+80, CONFIRMADO no Tarsal (o marid
estava 170 no datapack e sao 234 pelas DUAS fontes) | speedchange=(a-b)*10, per-mil, nunca abaixo de
-1000 | speedchange_max=(a+b)*10 - O PAR VALE PARA TODOS: medido a 2026-11-22 nos 159 .mon, os 56
Speed tem b diferente de zero, logo o original SORTEIA a faixa a cada lancamento; sem speedchange_max
o motor faz speedChangeMax=speedChange (monsters.cpp:502) e a magia passa a dar sempre o mesmo - o
validador acusa (_variacao_do_speed) | strength=Strength(a, b, c, d): o b e o delta em PERCENTAGEM
(-50 = metade da forca) e o c e a VARIACAO, nao uma duracao - provado pelos vizinhos do mesmo .mon
(Speed(-90,20,50), Drunken(6,0,60)) onde a duracao e sempre o ULTIMO argumento e um valor unico.
skillchange = 100 + (b - c), skillchange_max = 100 + (b + c) e duration = d*1000. Ex.: dipthrah
Strength(3,-50,10,40) -> skillchange="-60" skillchange_max="-40" duration="40000". O par e OBRIGATORIO:
sem skillchange_max o motor aplica sempre o min. O d (1,2,3,5) NAO esta decifrado - 1 = so melee
(morguthis, fernfang, apocalypse), 2/3/5 = debuff, e nao se inventa significado |
duration=c*1000 (c em segundos) | outras magias=ceil(100/N)
- e o interval de cada uma sai da gravacao.

O INTERVALO NAO EXISTE NO .mon, E NAO HA CICLO UNIVERSAL. O motor corre a 1000ms (creature.h:
EVENT_CREATURE_THINK_INTERVAL) e o interval do XML e o periodo daquela magia em ms: 1000 sai a cada
segundo, 2000 a cada 2s. NAO existe a regra "todas as magias a 2s": medido no geomancers.rec, a pedra
do dwarf geomancer sai a 1s e o XML dele esta com interval="1000", que e o certo - trocar para 2000
partia o que estava bom. O motor tem DOIS contadores independentes (monster.cpp: attackTicks e
defenseTicks), logo o ataque e a cura/speed nao se bloqueiam, e por isso o bicho parece "combar", com
dois numeros em segundos seguidos. O periodo tira-se da gravacao (missil pela posicao de ORIGEM, cura
pelo id de criatura da vida, e o ritmo modal que o tool_ler_rec com dano= devolve); sem video, o que o
.mon permite conferir e so a REPARTICAO entre as magias (a magia com : 2 sai o dobro da que tem : 4).

A DEFESA DO MONSTRO (monster.cpp:513)
  if(mType->defense <= 0) return 0;
  skill = meleeSkill do <attack name="melee">; if(skill <= 0) skill = 42;
  return mType->defense * skill / 19;
  Armadilhas: monstro SEM melee usa skill=42 (def 60 bloqueia 132, nao zero); defense<=0 devolve 0 e
  o ramo do escudo nem corre.

IMUNIDADE E POR ELEMENTO - NAO EXISTE "DONO DO CAMPO"
  O motor nao poupa quem lancou: combat.cpp onStepInField (dano de entrada) e
  ConditionDamage::doDamage (periodico) passam os DOIS por combatBlockHit, que consulta
  isImmune(combatType). Manda a imunidade ao ELEMENTO, nunca a propriedade do campo - o
  CONDITIONPARAM_OWNER que o campo recebe serve so para atribuir o dano, nao para isentar.
  Nas 159 criaturas (medido a 2026-11-21), TODO aquele que lanca um efeito de elemento centrado em
  si e imune a esse elemento: ancient scarab/scarab/slime/giant spider no veneno, demon/dragon
  lord/fire elemental/mahrdis/orshabaal/warlock no fogo, minotaur mage na energia.
  A UNICA excecao e a WITCH: lanca firefield e nao e imune a fogo (o .mon dela so tem NoPoison e
  NoEnergy, e o XML esta igual) - se ela pisar no proprio campo, queima. Nao ha gravacao disto.
  No .mon a imunidade vem das flags NoPoison / NoBurning / NoEnergy / NoLifeDrain (FLAGS_DO_MON).
  Criatura imune continua a RECEBER a condicao e a mostrar o efeito (addCondition nao consulta
  imunidade; o bloqueado e o dano) - e o que se ve no video, o bicho com o brilho do veneno por
  cima sem perder vida. Efeito com target="1" cai na VITIMA, logo nao depende da imunidade de quem
  lanca; so target="0" com radius cai em cima do proprio, e e isso que o validador acusa.

O MELEE DO MONSTRO (weapons.cpp getMaxMeleeDamage)
  ceil(skill*attack*0.05 + attack*0.5); o dano sai de 0 ate esse valor.
  O motor so ignora min/max quando a entrada traz skill+attack JUNTOS (monsters.cpp:415); sem os
  dois le min/max direto - por isso min="-0" max="-800" funciona e NAO se mexe.

SUMMON (dentro do bloco Spells: "Origin (0, 13) -> Summon (id, max) : N")
  chance = 100/N (igual as outras magias, com interval="2000") | maxSummons = max.
  O `max` de cada <summon> e INERTE no motor (monsters.cpp le so speed/interval, chance e name):
  quem manda e o maxSummons do <summons>.
  O `id` e o RaceNumber do .mon, NUNCA o nome - converter pelo RaceNumber de cada .mon
  (ex: 35=demon, 49=fire elemental, 72=stalker, 101=bonebeast, 20=slime2, 19=slime).
  O NOME TEM DE EXISTIR no monsters.xml: summon com nome inexistente CARREGA e nunca invoca nada,
  em silencio. Casos medidos: 'bonebeast' -> 'bone beast'; 'stalkers' -> 'stalker'.
  CHANCE ACIMA DE 100 E BUG: o motor faz chance=100 quando passa de 100 (monsters.cpp), logo
  chance="3000" significa SEMPRE invocar. Os valores 1000/3000 sao uma coluna por-mil mal copiada.

LOSETARGET -> targetchange chance, 1:1 (PROVADO e ja aplicado em 80 XML)
  chance = LoseTarget. O Tarsal documenta "chance creature will retarget" e os 11 monstros
  DistanceFighting do projeto tem 50; os 25 que ja tinham chance="0" no XML sao exactamente os que
  tem LoseTarget=0. O chance="8" fixo era enchimento do datapack.
  O INTERVALO nao se converte: o campo nao existe no .mon. Fica como esta.
  Diferenca de comportamento que continua: o original escolhe o alvo mais PROXIMO ao retargetar e o
  nosso motor usa searchTarget(TARGETSEARCH_RANDOM) (monster.cpp:866).

STRATEGY - quatro numeros no .mon, tres no XML, e nao falta nada
  Strategy = (a, b, c, d) e A SOMA E SEMPRE 100 (medido nos 154 .mon).
  attack=a (alvo mais PROXIMO) | defense=b (menos vida) | hurt=c (quem mais dano lhe fez) |
  d = a fatia "sem preferencia", que NAO se escreve no XML: o motor cai nela sozinho quando o
  sorteio passa de a+b+c (monster.cpp:417-433, strategy 3 = escolha aleatoria entre os candidatos).
  Medido a 2026-11-18: 105 de 105 monstros batem. Nao e campo a corrigir em massa.

TABELA 2 - LOOT: onde vai e em que ordem
chance: .mon por mil -> chance = por_mil*100 (motor MAX_LOOTCHANCE=100000); 800=80%.
countmax 1:1 (o motor sorteia 1..countmax). chancemax e INERTE.
chance1 e SINONIMO de chance: o motor le os dois (monsters.cpp:1312, readXMLInteger(node,"chance")
|| readXMLInteger(node,"chance1")). Vem dos datapacks antigos, funciona igual e nao precisa de ser
renomeado - nao e defeito nem codigo morto.
gold: entradas separadas, cada uma com o seu sorteio - nunca um countmax grande.
BAG: Weapon, Shield, Bow, Throw, Wand, Torch, aneis COM CARGA.
CORPO: Armor, Food, gold, joias/colares, pedras, runas, osso/chifre/ervas.
Food e gold podem cair no corpo E na bag; o .mon tem UMA entrada e as duas do XML sao aproximacao
nossa - confirmar monstro a monstro.
saco vazio nao cai (o motor apaga container sem itens): a linha da bag vai a chance="100000".
ORDEM (a do FICHEIRO - a ferramenta acusa quando falha): a bag e a PRIMEIRA linha do <loot> e, por
baixo dela, o corpo vem em ordem ALFABETICA CRESCENTE; DENTRO da bag a ordem e ALFABETICA
DECRESCENTE. Container que esteja dentro da bag conta como um item da bag, pelo seu proprio nome,
e o que ele traz dentro segue a mesma regra decrescente. Ordena-se pelo NOME do items.xml COM
espacos: "gold ring" vem antes de "golden legs". No ecra sai ao contrario (corpo decrescente, bag
crescente) - nunca inverter o ficheiro por causa disso.

O ID DO ITEM - a cadeia que NUNCA se atalha
  1. o .mon guarda o TypeID do objects.srv, que vive em
     gerados/tibia74/baixados/monstros/cipsoft/objects.srv e e TEXTO PURO - abre com '# ObjectTypes File for Server'
     e le-se como um .txt, sem ferramenta especial.
  2. Esse TypeID NAO e o id do nosso servidor. objects.srv 3447 = 'an arrow', mas no nosso items.xml
     3447 nao existe e arrow e 2544. Caminho obrigatorio: TypeID -> Name no objects.srv -> nome sem
     artigo -> id do NOSSO items.xml (o nosso poe o article ENTRE o id e o name).
  3. O nome pode diferir de um lado para o outro e ser o MESMO item (broadsword / broad sword,
     magic lightwand / magic light wand, o 'a spellbook' do .mon) - casar por nome normalizado,
     nunca por numero.
  4. Item que o .mon cita e o nosso items.xml nao tem = item que nao existe nesta versao (o
     'wand of cosmic energy' do elf arcanist, que o .mon traz por ser 7.5): fica FORA do XML e
     diz-se isso na resposta, com o nome.
  5. ANTES de dizer que uma linha do XML 'esta a mais', listar o Inventory INTEIRO pelo objects.srv.
     O que parece invencao pode ser fiel: a 'morning star' a 10% do elder beholder, que a wiki manda
     apagar e o .mon prova que cai. E antes de acrescentar um item que o .mon tem, confirmar que o
     NOME existe no nosso items.xml - se nao existe, nao entra.

AS 4 REGRAS DE OURO
1. Uma entrada do .mon = um sorteio = um destino. Varias entradas do mesmo item podem cair nos dois
   lados do MESMO corpo - e normal (ouro do demon).
2. A bag do monstro e a que esta DENTRO do corpo; a mochila do jogador aberta logo depois NAO e bag
   do monstro - descartar.
3. Ouro nunca se calibra pelo video (o jogador saqueia) - serve para saber ONDE a pilha cai.
4. Posicao nao se calibra por "quantas vezes apareceu num sitio": soma corpo+saco e compara com o
   numero de entradas do .mon.

PADRAO DO FICHEIRO
'# Tibia - graphical Multi-User-Dungeon' no inicio -> informacoes do monstro -> flags -> ataque ->
defesa -> imunidade -> loot -> vozes POR ULTIMO, com uma linha em branco entre cada bloco.
Modelo: amazon.xml. Conferir tambem o nameDescription (o Article do .mon manda: 'an elf', nao 'a elf').

ORDEM DE VALIDACAO
1 tool_validar_monstro (ids, chances, melee, cabecalho, ordem, separacao, nameDescription)
2 tool_ler_rec(varrer=X, loot=X) - todas as gravacoes, com o sitio de cada item
3 tool_ler_rec(gravacao=Y, loot=X) - corpo a corpo numa gravacao
4 .mon -> video/.rec -> datapack 7.4 -> wiki ou notas do Tarsal
  (https://tibiantis-notes.github.io/Creature) -> tibia-rust (so estrutura e ticks, nunca
  comportamento)

CRUZAR SEMPRE, NUNCA UMA FONTE SO
Nem o .mon (e de 7.5), nem o video (amostra pequena), nem a wiki (erra data e chance) sao a verdade
sozinhos: cruzar os quatro e dizer de onde veio cada facto. Analisar bloco a bloco: monster, health,
look, targetchange, strategy, flags, attacks, defenses, immunities, summon, voices, loot.

AS FONTES E O GRAU DE CONFIANCA (medido a 2026-11-21, lote marid->minotaur)
1. A GRAVACAO e a mais verdadeira do COMPORTAMENTO - mas a amostra pode ser pequena e a LEITURA DOS
   SACOS E INCOMPLETA. Medido: marid com 1 saco lido em 9 corpos. Logo item de saco NUNCA se apaga
   por nao aparecer no video; o video confirma a POSICAO, e so quando o saco foi mesmo aberto.
   Item de CORPO que some em centenas de corpos e prova; item de SACO que some nao e.
2. O .mon e do CipSoft mas de OUTUBRO/2005 (7.5): traz item que o 7.4 nao tinha (tempest rod, wand
   of cosmic energy) e pode ter cura/dano que mudou. E a melhor fonte de identidade, chance e dano
   BASE - nao do comportamento.
3. O DATAPACK (o que esta em Server/data/monster) NAO e fonte: e o que se corrige. Chance, posicao,
   interval e dano escritos la a mao sao suspeitos ate outra fonte os confirmar. Medido neste lote:
   bronze amulet do minotaur a 2.5% no datapack contra 0.1% no .mon e ZERO em 334 corpos.
4. A WEB desempata, e a wiki moderna descreve 8.x+. O que serve do 7.4:
   https://tibiantis-notes.github.io/Creature (Tarsal) - tabela MEDIDA
   Name|HP|Exp|Armor|Max Hit|Max Block|Arm+Block|Speed. Confirmou o speed 234 do marid (datapack
   dizia 170) e o max hit 112 (skill 55/attack 35). A wiki (tibia-wiki 8.60, tibiamobile) da o dano
   FINAL, ja com a defesa do alvo - 0-80 no archer contra os 45-85 de dano BASE do .mon: nao e
   discordancia, sao coisas diferentes.
5. ORDEM: .rec (posicao e comportamento) > .mon (identidade, chance, dano base) > Tarsal 7.4 >
   wiki antiga > datapack. Duas fontes do mesmo nivel discordando = buscar uma TERCEIRA de nivel
   diferente, nunca escolher a que agrada. Sem a terceira, NAO SE MEXE e diz-se que ficou em duvida.