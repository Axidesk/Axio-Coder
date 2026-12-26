---
name: baixar-assets-da-fab
description: Baixa e instala pacotes grátis de alta qualidade da Fab (Epic) para Unreal sem sair do Axio - launcher já logado, biblioteca no D:, MCP FabToolset, robocopy e regras de decisão. Usar antes de modelar em jogo/mundo aberto/cidade/cenário 3D.
---

# Baixar assets grátis da Fab (Epic)

## Regra de decisão (vale em qualquer projeto)
Jogo, cena 3D, mundo aberto, cidade, rua, personagem: **ANTES de modelar ou montar do zero, procurar um pack grátis de alta qualidade na Fab**. O caminho profissional é pack pronto + adaptação, não modelar tudo à mão.

## Ambiente desta máquina
- **Epic Games Launcher está logado** — dá para baixar sem pedir login ao utilizador.
- **Biblioteca do Fab: `D:\Programas\UE4\PROJETOS\FabLibrary`** (Fab → engrenagem → aba Baixar → "Local do download"). A chave "Local de instalação de jogos" NÃO decide onde o Fab baixa.
- Nunca no C:. Se aparecer em `C:\Users\...\AppData\Local\com.epicgames.eglv2\FabLibrary`, mudar a config e mover (e limpar o C:).

## Passo a passo
1. Procurar o pack: MCP oficial do Unreal (`FabToolset.FabToolset`: `search_fab_listings` / `get_fab_listing_details`) quando o editor está aberto, ou a página fab.com no Chrome (tool_operar_preview / Chrome for Testing).
2. No launcher (UI Automation: `tool_operar_janela`, ou `tool_computador`): aba Fab → busca → "Adicionar à biblioteca" → "Adicionar ao projeto…" → escolher o projeto (copia para `Content\<Pack>`). O botão de download da biblioteca também funciona.
3. Conferir requisitos antes (RAM/VRAM/CPU/GB): City Sample completo ~95–100 GB e pede 12 núcleos / 64 GB / 8 GB VRAM.
4. Se "Adicionar ao projeto" parar a meio: copiar com `robocopy /MT:16` da FabLibrary para o `Content` do projeto e conferir contagem/tamanho (o Axio já permite robocopy; `/MIR`/`/PURGE` são recusados).
5. Pôr a pasta do pack no `.gitignore` do projeto (packs têm GBs).

## Packs grátis que valem (UE)
- **Downtown West Modular Pack** (PurePolygons) — ~11,8 GB; 1252 ficheiros (341 malhas modulares, 549 texturas, 247 MIs, 18 decals, 11 Blueprints); mapa `Demo_Environment` (6028 atores) com luz/post-process prontos nos sub-levels; o melhor para rua urbana realista.
- **City Sample Buildings** (Epic) — módulos (paredes, cantos, entradas, andares) do City Sample.
- **City Sample Vehicles** / **City Sample Crowd** (Epic) — veículos; personagens (12 MetaHumans + 123 anims; NÃO é cidade).
- **City Sample** completo (Matrix) — cidade inteira, mas pesado demais para GPU de 6 GB.
- **Modular Building Set** (PurePolygons) — blocos de edifício.

## Armadilhas medidas
- O download do Fab cai em C: se a config "Local do download" estiver vazia — setar primeiro.
- "Adicionar ao projeto" às vezes para a meio sem erro — medir no disco e copiar com robocopy.
- `City Sample Crowd` não tem cidade nem animações de carro (locomoção + facial).
- O pack Downtown West tem 1 dependência em falta ao abrir o demo (`/Game/ProceduralNtr_vol2/.../wind_normal`) — usar `T_wind_normal` do próprio pack.
