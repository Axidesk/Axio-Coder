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

## Fab no painel do Epic Games Launcher (medido 2026-12-27)
**CAMINHO PRINCIPAL para baixar um modelo/pack da Fab: o painel (janela) do Epic Games Launcher, que fica aberto no Windows e já tem a conta logada.** Não precisa de browser nem de login (a conta está no launcher, não no Chrome; a página fab.com no browser serve só para ver/conferir renders). Usar sempre que ele estiver aberto; se estiver fechado, abrir com `tool_operar_janela(acao='abrir', alvo='Epic Games Launcher')` (ou pelo menu Iniciar).
Roteiro: (1) `tool_operar_janela(acao='janelas')` e achar a janela `Epic Games Launcher`; (2) se estiver minimizada, restaurar/maximizar (senão o mapa vem com caixas 0x0); (3) `tool_operar_janela(acao='mapa', janela='Epic Games Launcher')` e clicar no campo de busca da Fab (elemento com `Search`/`Pesquisar`), escrever o termo; (4) clicar no `Button` do produto certo (o `Hyperlink` ao lado é o autor) e no botão de adicionar à biblioteca ("Add to library"/"Adicionar à biblioteca"); (5) abrir a Biblioteca no launcher e clicar em Download/Instalar no pack (se pedir "Adicionar ao projeto", escolher o projeto ou a biblioteca); (6) os ficheiros caem em `D:\\Programas\\UE4\\PROJETOS\\FabLibrary`; (7) medir no disco e copiar com `robocopy /MT:16` para `Content\\<Pack>` do projeto (ver "Passo a passo" acima).
O launcher do Epic corre a **Fab Desktop App** dentro da própria janela: `tool_operar_janela(acao='janelas')` mostra `Epic Games Launcher` (ex.: hwnd 919834, pid do EpicGamesLauncher.exe) e uma Pane chamada `com.epicgames.eglv2-siw` (o webview da loja).
- A árvore UIA da janela tem centenas de elementos (754 numa busca de carros): botões dos produtos (`Button '4-Door: Rigged, Game-Ready Sedan with Full I'`), o autor em `Hyperlink`, e os menus da janela (`MenuItem 'Sistema'`, `Button 'Restaurar'/'Maximizar'/'Fechar'`).
- **Armadilha medida**: com a janela minimizada todos os elementos vêm com caixa `(0,0 0x0)` e as coordenadas de clique não servem. Restaurar/maximizar primeiro (`tool_operar_janela(acao='clicar', alvo='Restaurar'/'Maximizar')`) e voltar a medir o mapa.
- Para procurar um modelo: já lá dentro, o campo de busca da Fab é um elemento da árvore (procurar por `Search`/`Pesquisar` no mapa). Os resultados são `Button` com o título do produto + `Hyperlink` com o nome do autor.
- O download pela Fab cai em `D:\Programas\UE4\PROJETOS\FabLibrary` (ver acima). A página fab.com no preview/Chrome só serve para comparar/ver renders - a conta Epic não está logada no browser, está no launcher.

## Sketchfab (modelos de marca com textura, CC-BY/CC-BY-NC)
Caminho para achar um carro de marca **real e texturizado** (o `ferrari.glb` antigo não tinha UMA textura) - medido a 2026-12-27 ao trocar o carro do projeto Teste:
1. Buscar é pela API pública, sem chave: `https://api.sketchfab.com/v3/search?type=models&q=<termo>&downloadable=true&sort_by=-likeCount&count=24` (devolve uid, nome, likes, faceCount, user, license).
2. **Olhar o render ANTES de baixar** (pedido explícito do utilizador): o thumbnail grande está em `r['thumbnails']['images']` (ordenar por width, pegar o último) em `media.sketchfab.com/models/<uid>/thumbnails/...jpeg` → `tool_baixar_arquivo` para `gerados/unreal/imagens/carro_cand/` e `tool_ver_imagem`. Comparar 6-12 candidatos.
3. A licença decide: CC Attribution (BY) serve; CC BY-NC não serve para uso comercial.
4. **Conta**: o botão Download exige login. O cofre guarda `sketchfab` (email do cofre + senha padrão; criada em 2026-12-27 em `sketchfab.com/signup` - o formulário de email faz LOGIN **e** SIGNUP; depois vem o onboarding: "Purchase or download 3D models for my project" → nome/perfil "Game Developer" → CONTINUE → feed). A sessão vive no preview do Axio (aba `web`).
5. Abrir a página do modelo no preview (`tool_operar_preview acao='carregar'`), clicar no botão `Download 3D Model`, e na modal escolher a opção - a 1ª `DOWNLOAD` é o `Original format` (.glb/.zip); há também glTF convertido e GLB 2k/1k.
6. **Armadilha do ficheiro**: o download da Sketchfab cai em `C:\Users\<user>\Downloads\<uuid>.tmp` e o Chromium do Axio NÃO o renomeia para .zip. O `.tmp` já está COMPLETO (o fim de zip `PK\x05\x06` está lá) - copiar com o seu nome (`shutil.copy` para `gerados/unreal/modelos/<carro>/`) e extrair. Pode vir um zip dentro de outro (`source/*.zip` com o .glb lá dentro).
7. Conferir o modelo: `tool_medir_malha` (vertices/faces/caixa) e `tool_ver_imagem vista='3q;frente' cima='y'` (desenho da geometria - **sem textura**, serve para a forma; o aspeto PBR vê-se no thumbnail do passo 2).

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

## Projeto de jogo/cena 3D: procurar pack antes de modelar (movido das preferencias, 31/12/2026)

- Jogo/cena 3D/mundo aberto/cidade: ANTES de modelar ou montar do zero, procurar SEMPRE na Fab (fab.com) um pacote gratuito de alta qualidade pronto (ex.: Downtown West Modular Pack, City Sample Buildings, Modular Building Set, City Sample Vehicles/Crowd, packs PurePolygons).
- O Epic Games Launcher ja esta logado nesta maquina - eu baixo sozinho por UI Automation (tool_operar_janela/tool_computador) ou pelo MCP oficial (FabToolset: search_fab_listings/install_fab_listing).
- A biblioteca do Fab vive no D: (D:\Programas\UE4\PROJETOS\FabLibrary; configurar em Fab > engrenagem > Baixar) - nunca no C:.
- "Adicionar ao projeto" as vezes para a meio: copiar com robocopy /MT:16 e pôr no .gitignore.
- Antes de baixar, medir requisitos (o City Sample completo exige 12 nucleos/64GB/8GB VRAM e nao roda nesta maquina de 6GB).
