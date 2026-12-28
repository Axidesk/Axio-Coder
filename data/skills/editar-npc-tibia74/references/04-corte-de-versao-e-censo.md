# Corte de versao, indice e censo cruzado

## O CORTE

- 7.4 — Christmas Update, 14/12/2004, mais o 7.35 que veio antes. Nada de 7.5 (9/8/2005) para cima.
- A 7.5 e a fronteira que mais engana: traz a pesca e a minhoca.
- TibiaWiki (tibia.fandom.com): serve SO para o campo `implemented` ("Added: 7.4"). A pagina descreve o NPC de HOJE — nao copiar venda/fala/localizacao. TibiaBR e wikis modernas: proibidas para isso.
- Regua: `npc_metadata.json` (Tales of Tibia, 1149 registros, campo `version`) em `gerados/tibia74/baixados/npcs/npc_metadata.json`. Pista forte, nunca lei.

### Fronteiras ja confirmadas

| item | adicionado em | decisao |
|---|---|---|
| Charles (NPC) | 7.5 | fora do servidor |
| Paulie (NPC) | 7.9 | fora do servidor |
| Minhoca / pesca (`worm`) | 7.5 | remover do servidor (venda e drop) |
| The Crone (NPC) | 7.4 | deve existir — nao temos arquivo |

## O CENSO CRUZADO (2026-10-20, seccoes 7.1-7.7 do caderno)

### 7.1 A CRIAR — na paleta, <= 7.4 e sem arquivo nosso (24)

| NPC | versao | cidade | subarea | coordenadas |
|---|---|---|---|---|
| A Ghostly Woman | 6.2 | Carlin | Ghostlands | 32834, 32291, 14 |
| A Lost Soul | 6.2 | Carlin | Ghostlands | 32211, 31925, 14 |
| A Tainted Soul | 6.2 | Carlin | Ghostlands | 32211, 31925, 14 |
| A Tortured Soul | 6.2 | Carlin | Ghostlands | 32211, 31925, 14 |
| An Apparition | 6.2 | Carlin | Ghostlands | 32201, 31785, 7 |
| Aneus | 6.2 | Carlin | Fields of Glory | 32426, 31666, 7 |
| Arkhothep | 7.3 | Ankrahmun | — | 33151, 32842, 4 |
| Baa'Leal | 7.4 | Ankrahmun | Mal'ouquah | 33048, 32619, 4 |
| Bruno | Pre-6.0 | Carlin | Fields of Glory | 32486, 31604, 7 |
| Budrik | 6.1 | Kazordoon | Dwarf Mines | 32524, 31906, 8 |
| Graubart | Pre-6.0 | Carlin | Fields of Glory | 32489, 31622, 7 |
| H.L. | 7.1 | Venore | Outlaw Camp | 32643, 32212, 7 |
| Hoggle | Pre-6.0 | Thais | — | 32537, 32143, 6 |
| Jimbin | 6.1 | Kazordoon | — | 32636, 31886, 9 |
| Loria | Pre-6.0 | Thais | — | 32385, 32131, 7 |
| Malor | 7.4 | Ankrahmun | Mal'ouquah | 33044, 32621, 1 |
| Rata'Mari | 7.4 | Ankrahmun | Mal'ouquah | 33036, 32624, 7 |
| Thanita | Pre-6.0 | Kazordoon | Femor Hills | 32535, 31773, 1 |
| The Crone | 7.4 | Ankrahmun | Pharaoh Tombs | 33229, 32522, 14 |
| Tokel | Pre-6.0 | Thais | Greenshore | 32256, 32056, 7 |
| Tulf | 6.1 | Kazordoon | — | 32586, 31928, 3 |
| Ulrik | Pre-6.0 | Thais | Greenshore | 32282, 32056, 7 |
| Vladruc | 7.1 | Venore | — | 32976, 32079, 5 |
| Zebron | 7.1 | Venore | — | 32931, 32071, 9 |

Coordenadas do indice comunitario: servem para achar o lugar no RME, nao substituem a conferencia no mapa.

### 7.2 Na paleta e sem versao no indice (3)
Basilisk (e MONSTRO, nao NPC — import errado); The Gatekeeper (sem registro — pesquisar); The Queen of the Banshee (variante sem "s"; a oficial e The Queen of the Banshees, 7.2 — NAO criar).

### 7.3 Na paleta e fora do corte — 22
Com arquivo nosso (19): Asima (7.6), Ceiron (7.8), Charles (7.5), Clark (7.5), Clyde (7.5), Ferks (7.5), Finarfin (8.5), Gail (7.5), Helor (7.5), Myra (7.5), Percybald (8.2), Perod (7.5), Rashid (8.1), Ray (7.5), Sigurd (7.6), Tandros (7.5), Uso (7.5), Ustan (7.5), Zaidal (7.5).
Sem arquivo nosso (3): Angus, Brengus, Brewster — 7.5, Port Hope.

### 7.4 Arquivos nossos que o indice diz > 7.4 — 21
Charles (7.5), Clark (7.5), Clyde (7.5), Ferks (7.5), Gail (7.5), Helor (7.5), Myra (7.5), Perod (7.5), Ray (7.5), Tandros (7.5), Uso (7.5), Ustan (7.5), Zaidal (7.5), Asima (7.6), Sigurd (7.6), Ceiron (7.8), Paulie (7.9), Rashid (8.1), Percybald (8.2), Cerdras (8.5), Finarfin (8.5).

### 7.5 Nome interno != nome do arquivo — 9
chester.xml = Chester Kahs; donald.xml = Donald McRonald; harkath.xml = Harkath Bloodblade; king.xml = The King; mirabell.xml = mirrabell; Oldman.xml = Old Man; Oracle.xml = The Oracle; The Cobra.xml = Cobra; The Queen of the Banshees.xml = The Queen of the Banshee.
Quem manda no carregamento e o NOME DO ARQUIVO; o `name=` e so a etiqueta.

### 7.6 Arquivos nossos fora da paleta — 15
Cerdras, Ispiro, Oracle, Paulie, Penny, Queing, Test NPC, The Cobra, chester, donald, frenzy, harkath, king, mike, snabb.

### 7.7 Temos arquivo, mas sem entrada no spawn — 38
Carlson, Ceiron, Cerdras, Charles, Clark, Clyde, Ferks, Finarfin, Florentine, Gail, Helor, Hyacinth, Ispiro, Maryza, Myra, Oldman, Oracle, Paulie, Penny, Percybald, Perod, Queing, Rashid, Ray, Sigurd, Tandros, Test NPC, The Cobra, Uso, Ustan, Zaidal, chester, donald, frenzy, harkath, king, mike, snabb.

## ETAPAS PROPOSTAS (seccao 5 do caderno)

NUNCA em lote: cada par XML/Lua e conferido a um a um (ha pares que de proposito nao batem — quests e Lua partilhado).

- Etapa 0 — conferencia no map editor (utilizador).
- Etapa 1 — corte de versao: 21 pos-7.4 (confirmar antes de apagar).
- Etapa 2 — nomes (um a um): caixa dos 7; `name=` de dentro (mirrabell, Queen of the Banshee(s)); 4 duplicados; king.xml (so com confirmacao).
- Etapa 3 — `script=` (204 XML com caixa errada; 3 apontando para Lua inexistente).
- Etapa 4 — Luas orfaos (13).
- Etapa 5 — NPCs a criar/cobrir (The Crone e os 24 de 7.1).
- Etapa 6 — XML que o mapa nao coloca (The Cobra entra; 16 de 7.5+ saem).
- Etapa 7 — Norma e Penny para o sistema padrao.
- Etapa 8 — transcricoes (52 sem fala; os do Default.lua) — um a um, sempre com fonte antiga.
- Etapa 9 — revisao das lojas (item a item, preco a preco, 7.4) — fase longa.
- Etapa 10 — Minhoca: tirar venda dos 13 XML + 2 Lua e limpar o drop dos lobos.

## O COBRA — resolvido (seccao 8)

The Cobra e 7.4 e JA EXISTE (`Server/data/npc/The Cobra.xml`): `<look typeex="1468"/>` (cobra statue). Nao e estatua a colocar; e um NPC que PARECE estatua. Nao colocado pelo mapa (esta em 7.7).
