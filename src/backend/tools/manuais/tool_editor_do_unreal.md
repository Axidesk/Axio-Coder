# tool_editor_do_unreal

Controla o editor do Unreal que esta aberto, pelo MCP oficial da Epic, e usa um modelo de visao para julgar a cena.

## Acoes

- `estado` - diz se o Play (PIE) esta a correr, que nivel esta aberto e quantos atores estao no enquadramento. Serve para confirmar que o editor respondeu antes de agir.
- `play` - arranca o Play-in-Editor. O jogo corre dentro do editor, sem abrir a janela do jogo. Grava em `data/unreal.json` (campo `play_pid`) o pid do UnrealEditor.exe que levou o play e RECUSA um segundo play no mesmo editor.
- `parar` - termina o Play.
- `olhar` - captura a janela do editor e manda a imagem a um modelo com visao (Gemini), que devolve a critica em texto: escala, objetos a flutuar ou enterrados, encaixe entre personagem e objeto, luz, cena vazia. Acrescenta o estado do editor no fim.

## Um play por editor (senao o Unreal cai)

Dois `play` no MESMO processo do editor derrubam o Unreal com `EXCEPTION_ACCESS_VIOLATION` - e cada queda custa uma rodada inteira: reabrir, recompilar shaders, refazer o nivel.

O guard funciona assim:

1. `acao='play'` le os pids vivos de `UnrealEditor.exe` (psutil, por nome de processo).
2. Se o pid atual for IGUAL ao `play_pid` guardado em `data/unreal.json`, recusa com: `Ja foi dado play neste editor (pid X). Um segundo play derruba o Unreal. Use parar+reabrir (acao=abrir) ou Ctrl+Alt+F11.`
3. Se for outro pid (editor novo), deixa passar e grava o novo pid.
4. `acao='abrir'` limpa o `play_pid` (o editor que nasce e outro processo).

Consequencias praticas:

- Para voltar a dar play, `acao='parar'` NAO chega: o processo e o mesmo. Tem de se reabrir com `acao='abrir'` (ou `Ctrl+Alt+F11` para reiniciar o PIE por dentro do editor).
- `acao='estado'` continua a dizer `play a correr: sim/nao`, mas nao sabe se o editor ja levou play alguma vez - quem sabe isso e o `play_pid` do `data/unreal.json`.
- Se o editor nao aparecer na lista de processos (psutil indisponivel), o play passa sem marcar pid: nesse caso o guard nao protege, e a mensagem de sucesso di-lo (`nao achei o processo do editor para marcar o pid`).

## Porque existe

Um print analisado por OCR le texto (FPS, GPU) mas e cego a proporcao, encaixe e estetica - e o agente que nao tem visao nativa nao consegue julgar a cena por numeros. `olhar` e o olho emprestado: a imagem vai para um modelo multimodal e volta em palavras acionaveis.

## Armadilhas medidas (2026-12-08)

- O ficheiro gravado por `tool_capturar_print` vem REDUZIDO (uma janela de 2277x1616 grava 949x673). Recortar com coordenadas do espaco real corta uma zona preta - e o modelo responde "imagem completamente preta". Para recortar, medir primeiro o tamanho real com PIL.
- O MCP do Unreal responde `Unknown session id ... client should reinitialize` quando o editor foi reiniciado com o cliente antigo a falar. Basta chamar outra vez: a ligacao e refeita.
- Segundo `play` no mesmo processo do editor = `EXCEPTION_ACCESS_VIOLATION`. O MCP responde bem ao segundo pedido e o editor cai depois - por isso o guard olha para o PID do processo e nao para a resposta do MCP.
- `load_level` pede `level_path` (string, ex. `/Game/Untitled`), nao um refPath.
- `add_to_scene_from_asset` pede `asset_path`, `name` e `xform`, e aceita `snap_to_ground`.
- No sandbox do `execute_tool_script` o `import unreal` e PROIBIDO (so copy/json/datetime/re/time/math); tudo passa por `execute_tool('<nome completo>', json.dumps(...))`.
- Nao existe ferramenta para aplicar animacao a um SkeletalMeshActor, para definir propriedades (existe `ObjectTools.set_properties`), para correr comando de consola nem para salvar o nivel. `ObjectTools.set_properties` recebe `values` como STRING com JSON.
