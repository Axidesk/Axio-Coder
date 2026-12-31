---
name: operar-unreal-pelo-mcp
description: Opera o Unreal Editor (UE 5.8) de dentro: MCP oficial, console Python, animação/poses/retarget, câmera, carro, build e Live Coding, com os nomes reais das ferramentas e as armadilhas medidas. Usar sempre que for mexer no projeto Unreal (ator, animação, personagem, build, PIE, retarget).
---

# Operar o Unreal Editor (projeto Teste, UE 5.8)

## Ordem de ataque (sempre)

1. **Editor aberto / MCP** (`tool_mcp` servidor "Unreal Editor (MCP oficial da Epic)") — o 401 é falso negativo: o servidor só sobe depois do editor abrir.
2. **Console Python do editor** (`SlateInspectorToolset.Type(ref="tb3", ...)` com `py <script>`): é o caminho real para criar assets, ler ossos, mudar settings, salvar. Scripts reutilizáveis em `gerados/unreal/scripts/` (`axio_ue.py`: achar janela, capturar, ler/mudar ajustes, folha de contato).
3. **Web na doc oficial** quando houver dúvida de API/nome.
4. **C++ + build** só quando as três anteriores não cobrirem.

## Regras de ouro (as que doem se esquecer)

- **Live Coding NUNCA grava o .dll.** Antes de fechar o editor: build completo (editor FECHADO, `cl`+`link` pelos `.rsp` — ~20 s). O `Build.bat` com `-NoUBA` no 5.8 ignora a flag (`ExecutorFactory.cs:48`).
- **UBA pendura** (cl.exe idle a 0–2%): matar a árvore, limpar o cache, e usar o **build manual** (`Saved/build_ambos.bat`: compilar `SkaterPawn.cpp` + `Module.Teste.gen.cpp` + link com os `.rsp`). Se mudou header com UPROPERTY, **recompilar também `Module.Teste.gen.cpp`** — senão o editor cai no arranque.
- **Salvar asset pelo console Python só com o PIE parado** (com o PIE a correr o save não grava: mtime igual).
- **`SetAnimation` para o clipe.** Trocar de clipe exige `SetAnimation` + `SetPlayRate` (a animação só toca com Play); `SetPlayRate` sozinho deixa no quadro 0 (o "anda flutuando").
- **Ajustes lidos: 0** = `skate_ajustes.txt` foi lido a meio de uma escrita: reescrever e repetir (o pawn lê no BeginPlay).
- **Static de throttle sobrevive ao PIE** — usar relógio de tempo, não contador para limitar logs; log por quadro já custou 2,5 fps.
- **Dois editores abertos** = DDC travado e MCP na porta errada: só um editor.
- **Escala dos clipes do Blender**: o esqueleto do jogo usa Hips scale 100 e filhos em metros; o FBX do Blender chega com Hips 1 e filhos em cm → corpo vira "folha"/transparente. Corrigir nas tracks de animação (Hips→100, ossos→×0,01) ou na importação.
- **Clique por JS em botão de confirmar**: esperar o botão e o diálogo fechar; `operar_preview` real quando o diálogo estiver aberto.
- **Papel do pose**: valores > ~90° num osso colapsam a pose; eixo de cada osso medido nos ficheiros de referência.
- **Sem pendências no modo persistente**: entrega final ou nada (não dizer "fica para a próxima").
- **Medir com números, não com print**: `tool_telemetria_unreal(log=...)` lê um log JSON/CSV por quadro (deslize do pé, coluna em S, jerk angular, roll da câmera, folga, penetração) e devolve só as janelas de anomalia; `comparar_com` dá o A/B. Ponte no Unreal: `gerados/unreal/scripts/telemetria_pie.py` (copiar para `Saved\\` e rodar: `py "D:/Programas/UE4/PROJETOS/Teste/Saved/telemetria_pie.py"`). O ref do console (`tb3`) nem sempre resolve — se falhar 1 vez, deixar o comando para o utilizador colar.
- **Notas do plano vão num `<plano>_NOTAS.md`** — o `tool_iniciar_plano`/`tool_atualizar_plano` REESCREVE o plano `.md` a partir do JSON e apaga tudo o que lhe foi anexado (aconteceu com `movimentos_realistas.md` §8/§9).
- **PIE do UE 5.8**: corre numa JANELA separada ("Teste Preview") e o log vivo é `Saved/Logs/Teste_2.log` (não `Teste.log`). Para teclas: `SetForegroundWindow` falha — clicar no meio do cliente dá foco; `keybd_event` com **scan code** (`MapVirtualKey(vk,0)`), senão o W não chega.

## Quando ler cada referência (progressive disclosure)

| situação | ficheiro |
|---|---|
| compilar, Live Coding, UBA, build manual, editor travado, DDC, .dll, header | `references/01-compilar-e-live-coding.md` |
| pose do skatista, eixos dos ossos, IK, PoseAsset, AnimBlueprint, blend, AnimDynamics, twist, mouse, relax, velocidade | `references/02-pose-e-animacao-skate.md` |
| clipes do Blender, retarget GASP 5.8, walk mocap, escala dos clipes | `references/03-clipes-blender-retarget.md` |
| câmera cinematográfica, carro, colisão, desmonte/montagem | `references/04-camera-carro-desmonte.md` |
| MCP: nomes das ferramentas, criar ator/cor/câmera, log, custo, subagentes | `references/05-mcp-e-ferramentas.md` |
| material PBR por script (asfalto, faixas no material, import de texturas, decals) | `references/06-materiais-e-texturas.md` |
| Downtown West (luz/céu/pós-processo MEDIDOS, receita, Fab e packs grátis) | `references/07-estudo-downtown-west.md` |

Os ficheiros são a memória medida completa (números, causas, receitas). Ler só o que a tarefa pede — e o bloco da secção certa antes de agir.

## Caminhos fixos

- Projeto: `D:\Programas\UE4\PROJETOS\Teste` (fonte em `Source\Teste\`; `SkaterPawn.cpp` é o cérebro).
- Ajustes ao vivo: `Saved\skate_ajustes.txt` (chave=valor, lido no BeginPlay e recarregado; esquema em `Saved/` e nos planos).
- Planos: `D:\Dropbox\2 - Startup\CODER\coder\gerados\unreal\planos\` (`skate_movimento.md`, `skate_cinema.md`, `skate_animacoes.md`, `movimentos_realistas.md`).
- Régua de qualidade: `gerados\unreal\videos\` (skate.mp4, rua movimentos entrando carro.mp4, loja movimentos.mp4).
- Imagens de prova: `gerados\unreal\imagens\`.
- GASP 5.8: `D:\Programas\UE4\PROJETOS\GASP` (copiado para `Teste\Content\Characters\UEFN_Mannequin`).
- Commit só de sucesso no Teste; registro em skill/plano/memória.

## Mais uma referencia (movida das preferencias, 31/12/2026)

| assunto | ler |
|---|---|
| regras duras do Unreal: pesquisa antes do codigo, MCP primeiro, Live Coding vs build, nao fechar sem .dll, janela intacta, valor acima de 90 graus, gravar descoberta na skill | `references/08-regras-de-trabalho.md` |
