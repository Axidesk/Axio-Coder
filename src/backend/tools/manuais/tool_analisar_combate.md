# tool_analisar_combate

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Le um log de combate e mede-o, sem contar nada a mao. Aceita os TRES formatos: o log do proprio servidor ('HH:MM:SS.mmm dano/defesa/cura ...'), a transcricao do TibiaCam ('10:45.26 / 91% / melee / causado 83 a banshee') e a GRAVACAO .rec direto (nome ou caminho) - da gravacao saem tambem o puff e o spark de cada criatura, lidos dos efeitos 3 (poff) e 4 (blockhit), o que antes so a transcricao dava. Devolve o que decide o balanceamento: duracao, tentativas por minuto, quanto ACERTA, quanto e ANULADO pelo escudo (puff) e pela armadura (spark), o golpe medio/mediano/maximo, a cauda (<50, >=100, >=130, >=150), as curas por minuto com o valor medio, e o LIQUIDO em HP/s - dano por segundo menos cura por segundo, que e o numero que explica por que um combate dura o que dura (dois numeros grandes que se anulam: quando o liquido fica perto de zero, o bicho so morre por azar) e avisa quando as CONTAS nao fecham (dano menos cura devia dar a vida da ficha): e o sinal de uma gravacao que esconde curas, sem o qual a comparacao acusa o servidor de um defeito que e da leitura. Com 'comparar_com' poe os dois lado a lado na mesma tabela, ja alinhados - e o caminho para julgar um teste contra a gravacao de referencia sem escrever um leitor de log em cada rodada. O alvo e detetado sozinho (a criatura que mais defende), mas pode ser dado em 'alvo'.

## Parametros

- `caminhos` (STRING) (obrigatorio) - Um ou mais ficheiros a medir, um por linha (log do servidor, transcricao do TibiaCam ou gravacao .rec). Vários são somados como se fossem um combate só.
- `alvo` (STRING) - Nome da criatura que leva os golpes (ex: 'banshee'). Vazio deteta sozinho pela que mais defende.
- `comparar_com` (STRING) - Um segundo ficheiro (ou vários, um por linha) para a tabela lado a lado. E o caminho para comparar o teste de agora com a gravacao de referencia.
- `direcao` (STRING) - Sentido a medir, quando o alvo aparece nos dois: 'levar' (o alvo leva os golpes - eu a bater no monstro) ou 'atacar' (o alvo e quem bate - o monstro a bater em mim). Vazio decide pelo lado com mais eventos, o que ja trocou comparacoes: diga sempre o sentido.

