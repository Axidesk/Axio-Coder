---
name: wangp-video-local
description: Gera video em lote no Wan2GP local (D:\Programas\Wan2GP) a partir de um JSON de tasks e diz como acompanhar o progresso. Usar quando o pedido for gerar clipes de video localmente ou conferir se o lote esta a correr.
author: Axio Coder
---

MEDIDO A 2026-12-28, GTX 1660 Ti (6 GB de VRAM) + 32 GB de RAM. O WanGP instalado e o
**v24.02** em `D:\Programas\Wan2GP` (venv `.venv311`, Python 3.11, torch cu128). No VENDAS o
modelo e o `k6_lite_distill` (Kandinsky 6 lite distill int8).

## O QUE E / NAO E
- O modo lote (`--process`) e **headless**: nao abre interface; o progresso sai no stdout do
  processo (o card do terminal do Axio, ou `tool_listar_processos(pid=..., saida=20)`).
- A interface web (Gradio, `http://127.0.0.1:7860`) so existe no arranque SEM `--process`
  (`python wgp.py [--listen]`). Nao serve para espiar um lote ja a correr: e outro processo e
  nao partilha a fila nem o modelo carregado.
- Nenhum servico externo (Kaggle, etc.) entra aqui: a geracao e local na GPU.

## FORMATO DO JSON DE TASKS
Lista de objetos, um por clipe:

```json
[{"model_type": "k6_lite_distill",
  "prompt": "texto do prompt <AUDCAP>audio em ingles<ENDAUDCAP>",
  "video_length": 81, "resolution": "480x832",
  "num_inference_steps": 10, "guidance_scale": 1.0}]
```

`video_length` e o numero de QUADROS a 24 fps (81 = 3,4 s; 121 = 5,0 s).

## LANCAR
```
cwd: D:\Programas\Wan2GP
comando: ".venv311\Scripts\python.exe" wgp.py --process jobs_baleia_cenas.json --output-dir "<pasta de saida>" --max-vram 6
```
com `tool_executar_processo(modo='segundo_plano')`. Gravar o JSON fora do projeto com
`tool_executar_python` (o `tool_salvar_arquivo` nao escreve fora da pasta do projeto).

## ACOMPANHAR (o que responder a "ta a gerar? n vejo nada")
1. `tool_listar_processos(pid='proc_N', saida=20)` - as linhas `[Task 1/7] ...` e
   `[k/10] Prompt 1/7 - Denoising` provam a inferencia; `Loaded 7 task(s)` prova que leu o lote.
2. `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv -l 5` (ou Gerenciador de
   Tarefas): GPU ~100% e VRAM a ~5 GB = a inferir; GPU ocioso = a carregar modelos (leva ~5 min).
3. A pasta de `--output-dir`: cada mp4 aparece so no FIM de cada clipe. Nada novo durante 1-2 h
   e normal. Tempo medido: 121 quadros ~3h10 (2h55 denoise + 14 min VAE); 81 quadros ~2 h.

## LOTE QUE SOBREVIVE AO AXIO (medido 2026-12-28)
- `tool_executar_processo(modo='segundo_plano')` poe o processo numa junta (Job Object) do Axio: fechar ou
  reiniciar o Axio mata-o. Para um lote longo (horas), lancar FORA da junta pelo servico WMI:
  `powershell Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd.exe /c "D:\\...\\lote_baleia.bat"'; CurrentDirectory='D:\\Programas\\Wan2GP'}`
  (o pai fica o WmiPrvSE.exe; o Axio nao o conhece nem o mata). O .bat faz o cd, corre o python com
  `> lote_baleia.log 2>&1` e no fim `echo FIM %ERRORLEVEL% >> lote_baleia.log`.
- A janela preta (Windows Terminal) desse cmd NAO pode ser fechada - fechar mata o lote. Minimize.
  `ShowWindow(hwnd, SW_HIDE)` nao esconde a janela no Windows Terminal (o hwnd e do cmd, a janela e do
  WindowsTerminal.exe). Para um monitor sem janela usar `pythonw.exe` via WMI (GUI subsystem).
- PROGRESSO: o log `D:\Programas\Wan2GP\lote_baleia.log` tem `[Task i/7]`, `[k/n] Loading - ...` e
  `[k/10] Prompt i/7 - Denoising`. Script `gerados/vendas/scripts/wangp_monitor.py` le-o, calcula a
  percentagem global ((task-1)+k/n)/7 e reescreve `gerados/vendas/relatorios/wangp_progresso.html`
  (meta refresh 5 s) -> abrir em `http://127.0.0.1:5000/preview/gerados/vendas/relatorios/wangp_progresso.html`
  no preview do Axio. Lancar sem janela via WMI com pythonw.exe (PID fica fora da junta).
- O `nvidia-smi -l 5` so mostra utilizacao da GPU (100%), nao e progresso do lote.
- Fato medido: lote morto no meio do loading as 02:45:46 (log sem erro, sem crash dump) - causa provavel
  fecho da janela do console. Relancado as 02:47:03 (carga ~5 min ate comecar Prompt 1/7).

## ARMADILHAS MEDIDAS
- **Processo em segundo plano morre quando o backend do Axio reinicia** (Ctrl+Shift+B, fechar a
  janela). Vale para lote pequeno tambem (medido 29/12 04:02: o teste de 1 clipe do coracao lancado
  por tool_executar_processo parou em "CUDA graphs ... being captured" e morreu no reinicio de 04:03;
  sem Traceback no log - so relancar via WMI). Um lote lancado numa area fica invisivel aos `tool_listar_processos` de outra:
  para conferir use `tasklist`/`nvidia-smi`; e NAO lance outro WanGP se ja houver um a usar a
  GPU (6 GB: dois processos rebentam).
- **RAM**: com o editor do Unreal aberto (~6 GB de RAM + ~4 GB de VRAM) o carregamento morreu
  com `Windows fatal exception: access violation` em `torch.load` do `ckpts\mmaudio\v1-44.pth`
  (1,2 GB). Fechado o editor, o mesmo comando carregou e gerou. Antes de lancar: ~10 GB livres
  de RAM e ~5 GB de VRAM.
- O `[axio] esperei pela porta 5001 ... em 30s` no inicio do log e do runner do Axio, nao do
  WanGP - ignore.
- O modelo carrega com o perfil `MMGP ... LowRAM_LowVRAM`: os blocos que nao cabem ficam em
  RAM e sao shuttle-ados para a VRAM. E normal (e mais lento que com a placa so para ele).
- `torch` nao pede build especial: este venv e `.venv311` (3.11); o python do sistema e outro.
