# tool_editor_do_unreal

Controla o editor do Unreal que esta aberto, pelo MCP oficial da Epic, e usa um modelo de visao para julgar a cena.

## Acoes

- `estado` - diz se o Play (PIE) esta a correr, que nivel esta aberto e quantos atores estao no enquadramento. Serve para confirmar que o editor respondeu antes de agir.
- `play` - arranca o Play-in-Editor. O jogo corre dentro do editor, sem abrir a janela do jogo.
- `parar` - termina o Play.
- `olhar` - captura a janela do editor e manda a imagem a um modelo com visao (Gemini), que devolve a critica em texto: escala, objetos a flutuar ou enterrados, encaixe entre personagem e objeto, luz, cena vazia. Acrescenta o estado do editor no fim.

## Porque existe

Um print analisado por OCR le texto (FPS, GPU) mas e cego a proporcao, encaixe e estetica - e o agente que nao tem visao nativa nao consegue julgar a cena por numeros. `olhar` e o olho emprestado: a imagem vai para um modelo multimodal e volta em palavras acionaveis.

## Armadilhas medidas (2026-12-08)

- O ficheiro gravado por `tool_capturar_print` vem REDUZIDO (uma janela de 2277x1616 grava 949x673). Recortar com coordenadas do espaco real corta uma zona preta - e o modelo responde "imagem completamente preta". Para recortar, medir primeiro o tamanho real com PIL.
- O MCP do Unreal responde `Unknown session id ... client should reinitialize` quando o editor foi reiniciado com o cliente antigo a falar. Basta chamar outra vez: a ligacao e refeita.
- `load_level` pede `level_path` (string, ex. `/Game/Untitled`), nao um refPath.
- `add_to_scene_from_asset` pede `asset_path`, `name` e `xform`, e aceita `snap_to_ground`.
- No sandbox do `execute_tool_script` o `import unreal` e PROIBIDO (so copy/json/datetime/re/time/math); tudo passa por `execute_tool('<nome completo>', json.dumps(...))`.
- Nao existe ferramenta para aplicar animacao a um SkeletalMeshActor, para definir propriedades (existe `ObjectTools.set_properties`), para correr comando de consola nem para salvar o nivel. `ObjectTools.set_properties` recebe `values` como STRING com JSON.
