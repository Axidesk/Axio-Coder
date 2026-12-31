# Dados do original 7.4

- REGRA ABSOLUTA: NADA se inventa.
- Item, id de item, frase de NPC, transcricao, fala de dialogo, texto de descricao, mensagem de erro — tudo tem de vir do ORIGINAL da versao (7.4, no Tibia74), de uma fonte real (o .npc/.lua/.xml original da CipSoft, os dados do RME da versao, o items.otb), e nunca da minha cabeca.
- Se o original nao tem, nao se poe; se o original e omisso e algo tem de existir para a coisa funcionar, isso e um DESVIO e tem de ser dito em voz alta no caderno e na resposta, com o motivo — nunca em silencio e nunca disfarcado de fidelidade.
- Corolario pratico: antes de criar id novo, procurar primeiro no items.xml/items.otb da versao se o item ja existe (foi o que faltou com as gemmed lamps 2344/2356, que ja existiam e eu dupliquei em 3259/3260).
- Antes de escrever uma frase de NPC, ler o .npc original.
- Nao existe "parece que faz sentido" — existe o que a versao tem.
- ATENCAO AO VALOR DE COMBATE (acrescentado): id, nome, sprite, peso e flags do items.xml DESCENDEM do cliente da CipSoft (via items.otb) e sao confiaveis; attack, defense, armor e hitChance NAO — o cliente 7.x nunca os mostrava ao olhar para o item, logo sao estimativa escrita a mao por comunidades de OTServ, passada de datapack em datapack.
- Para esses, a hierarquia inverte-se: medicao em jogo (wiki antiga que inverteu a formula a partir do dano observado, video do 7.4) vale MAIS que o items.xml/RME.
- Exemplo: o power bolt a 40 da wiki nasceu de teste de dano em 2007 (Talk:Power Bolt), o 50 do datapack nao tem origem documentada.
- Nunca chamar ao items.xml "base original da CipSoft".
- CRUZAR SEMPRE: nunca decidir por UMA fonte.
- Minimo tres: (1) o PROPRIO PROJETO — Tools/Map Editor/data/740/items.xml e items2.xml, o items.otb, o codigo do motor; (2) tibiawiki.com.br em index.php?title=Item&action=raw, procurando o campo `implemented` (a pagina renderizada NAO o mostra); (3) tibia.fandom.com; (4) video de TibiaCam 7.4.
- Quando duas do mesmo nivel divergem, a discrepancia e o sinal para ir buscar uma terceira de nivel diferente — nao para escolher a que agrada.
- E dizer sempre de onde veio o facto.
