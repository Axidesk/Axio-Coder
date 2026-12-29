# IDs, keys, baús e recompensas (medido nos exemplos do datapack)

## O modelo de baú de recompensa (Folda é exemplo, não molde)

`Server/data/actions/scripts/Folda/4501.lua`:

```lua
-- Done {x = 32172, y = 31602, z = 10} - falta descobrir porta 

function onUse(cid, item, frompos, item2, topos)
if item.uid == 10133 then
  queststatus = getPlayerStorageValue(cid,10133)
  if queststatus == -1 then
   doPlayerSendTextMessage(cid,22,"You have found a copper key.")
   item_uid = doPlayerAddItem(cid,2089,1)
   doSetItemActionId(item_uid,4501)
   setPlayerStorageValue(cid,10133,1)
  else
   doPlayerSendTextMessage(cid,22,"The chest is empty.")
  end
else
  return 0
end
return 1
end
```

Pontos fixos do desenho:
- O `item.uid` é o unique id do baú no mapa; o STORAGE É O PRÓPRIO unique id (sem storage dedicado).
- `queststatus == -1` → primeira vez; o resto → `"The chest is empty."`.
- Key = item 2089 (copper key) + `doSetItemActionId(item_uid, <id da key>)`; é esse action id que a PORTA exige no mapa.
- O arquivo da key leva o id da key como nome (`4501.lua`, `4503.lua`).
- `return 1` / `return 0` como no exemplo (onUse).

## Bag de recompensa

`Folda/bag.lua` (uniqueid 10135 → bag) — a bag é o único arquivo com nome `bag` em vez de id:
- cria a bag e enche com `doAddContainerItem(bag, <itemid>, <qtd>)`;
- a key vai DENTRO como `doAddContainerItem(bag, 2089, 1)` + `doSetItemActionId` (quando a chave é da quest);
- mesma regra de storage = uniqueid do baú e das duas mensagens.

Antes de escrever uma recompensa nova, OLHAR exemplos já existentes no datapack (bag com vários itens, baú só com itens, baú com key) e seguir a mesma FORMA.

## Action id e unique id — o que é o quê

- O unique id e o action id vivem no ITEM do MAPA (world.otbm); o XML só diz "qual script serve o id N".
- `<action uniqueid="10133" script="Folda/4501.lua"/>` — banco/baú com unique id no mapa.
- `<action actionid="10002" script="Edron/Demon Helmet Quest/dh_switch.lua"/>` — alavanca/porta com action id.
- `<action itemid="2375" script="Ankrahmun/The Djinn War/djinn lamp.lua"/>` — a lâmpada é usada em mais de um lugar e o script decide pela posição (aqui o item PODE ser um itemid).
- `<movement ...>` no movements.xml tem a mesma lógica com `uniqueid=`, `actionid=` ou `itemid=`.

## Porta de quest

- A porta recebe um ACTION ID no mapa; o script genérico `closingdoor.lua` (movement StepOut por itemid das portas) fecha sozinho; a chave da porta é o action id do item na mão (`doSetItemActionId`).
- Exemplo do padrão: `Carlin/The Queen of the Banshees Quest/entrance_lever.lua` (actionid 9007) + linha no movements por actionid 9008..9017.
- Para conferir o action id de uma porta pelo mapa: `tool_medir_mapa_otbm acao='portas' regiao='x1,y1,x2,y2,z'`.

## Medir o mapa

`tool_medir_mapa_otbm` (`Server/data/world/world.otbm`):
- `acao='ponto'` com `pontos` (x,y,z por linha) — mostra chão, itens do tile, unique id e destino do teleporte. Medido: 32172,31602,10 → `item 1740 | unique id 10133`; 33276,32553,14 → `item 1387 | teleporte para 33271, 32553, 14`.
- `acao='portas'` com `regiao` — lista os itens de porta com o action id.
- `acao='regiao'` (em `ponto`) — grade da vizinhança, um sinal por tile.
- O mapa é 7.4 salvo por OTAcademy Map Editor 4.1.2 ("World of Tibia 7.4"); formato OTBM antigo (offsets das tiles escapados com 0xFD; itens com subtipo de 1 byte no estilo OTBM v1).
