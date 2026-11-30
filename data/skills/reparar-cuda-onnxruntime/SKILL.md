---
name: reparar-cuda-onnxruntime
description: Diagnostica e repara a aceleracao CUDA quando o onnxruntime-gpu parte as DLLs do CUDA. Usar quando a inferencia cair para a CPU ou o import do onnxruntime falhar.
author: Axio Coder
---
MEDIDO E CORRIGIDO A 2026-11-28 (duas vezes no mesmo dia); reescrito a 2026-11-28 depois de o CUDA cair outra vez com o aviso `cublasLt64_13.dll missing`.

## O TETO: `onnxruntime-gpu==1.26.0` NESTA MAQUINA - NAO SUBIR
O driver da maquina e o 576.02 e suporta **CUDA 12.9 no maximo** (lido do nvidia-smi em services/hardware.py, campo `cuda_max`).
A documentacao oficial do ONNX Runtime (onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider) diz: "Starting with version 1.27, GPU packages published to PyPI are built with CUDA 13.0 by default" - as versoes CUDA 12 dessas versoes vivem noutro indice (aiinfra), nao no PyPI.
Logo: **1.26.0 e a ultima versao do PyPI compilada com CUDA 12.8**, e a unica que carrega aqui. Da 1.27 em diante o `onnxruntime_providers_cuda.dll` pede `cublas64_13.dll`/`cublasLt64_13.dll`, que nao existem (temos `nvidia-cublas-cu12` 12.9.2.10 com as `_12`).
Instalar as `nvidia-*-cu13` nao resolve: CUDA 13 exige driver r580+.

## O SINTOMA (nao e erro de import - e silencio)
Nada rebenta. No stderr aparece so:
`Error loading onnxruntime_providers_cuda.dll which depends on cublasLt64_13.dll which is missing (Error 126)` seguido de `Failed to create CUDAExecutionProvider`.
E a IA cai para a CPU. A lista `get_available_providers()` continua a MENTIR (mostra CUDA) - a prova tem de ser uma inferencia real (services/aceleracao.provar).
Medicao de prova depois da cura: `providers ATIVOS: ['CUDAExecutionProvider', 'CPUExecutionProvider']` com uma sessao a correr.

## COMO SE PROVA QUAL A DLL QUE FALTA (sem abrir o programa)
`tool_dependencias_do_programa` no `site-packages/onnxruntime/capi/onnxruntime_providers_cuda.dll`: diz quantas bibliotecas pede, quais faltam e onde cada uma foi encontrada. Foi o que provou o diagnostico em 3 segundos.

## O SEGUNDO PERIGO: o `onnxruntime` CPU
O projeto usa `onnxruntime-gpu`, que instala o modulo `onnxruntime`. A `chromadb` declara `onnxruntime>=1.14.1` e o **`pymupdf 2.2` tambem declara `onnxruntime`** - qualquer instalacao que resolva um deles tenta pôr o wheel CPU por cima do GPU, no MESMO namespace. Por isso: `pymupdf` instala-se/atualiza-se com `--no-deps`, e a chromadb ignora-se o aviso.
O `requirements.txt` (linha 114) ja avisa disto e proibe subir o onnxruntime-gpu acima de 1.26.0.

## A REPARACAO QUE FUNCIONA (sem fechar o Axio)
1. `pip download onnxruntime-gpu==1.26.0 --no-deps -d <pasta>` e extrair o wheel.
2. Copiar ficheiro a ficheiro para site-packages; os presos dao PermissionError.
3. **O Windows permite RENOMEAR um ficheiro carregado** (nao permite apagar/substituir): renomear para `.preso` e copiar o novo por cima.
Normalmente so 3-4 ficheiros .py divergem (de um pip abortado a meio); o .pyd e as DLLs ficam certos.
A via normal (`pip install "onnxruntime-gpu==1.26.0" --no-deps`) tambem funcionou com o app aberto: o pip renomeia o que esta preso.

## AS REGRAS QUE SAEM DAQUI
1. **NUNCA correr um pip install com varios pacotes enquanto o Axio esta aberto** - um ficheiro preso aborta o lote a meio e leva adiante os que ja desinstalou. Um a um, com `--no-deps`.
2. Os que tem DLL/.pyd carregados (opencv `cv2.pyd`, onnxruntime, PIL `~il`) falham sempre com o app aberto.
3. `pip` deixa pastas `~nome` em site-packages quando falha a desinstalar; so saem com o app fechado.
4. Prova, depois de mexer: `import` de cada consumidor + `tool_auditar_rotas` + o leitor real (OCR na GPU, PDF no preview, IFC gravado e relido).

## ESTA RESTRICAO PASSOU A SER DETETADA PELA FERRAMENTA
`src/backend/tools/pacotes.py` tem agora `_EXIGENCIA_DE_CUDA` + `_trava_do_sistema` (ao lado de `_preso_por`/`_marcar_presos`): cruza a versao publicada com o teto de CUDA do driver e marca o pacote como `preso` com dono "CUDA do driver". O `tool_verificar_dependencias` e o painel de informacoes do projeto passam a mostrar:
`onnxruntime-gpu: 1.32.0 -> 1.32.0 [TRAVADO: CUDA do driver exige CUDA 13.x a partir da 1.27 (este driver suporta 12.9; ultima compativel: 1.26.x)]`
Regra: **uma exigencia que nao esta em nenhuma Requires-Dist (CUDA, driver, SO) e uma trava de SISTEMA** - o pip nao a ve, e por isso ela tem de viver numa tabela propria e ser cruzada com o que a maquina mede.

## O QUE NAO SE ATUALIZA SOZINHO, E POR QUE
- `tailwindcss` 3->4: o v4 e uma reescrita (config no CSS, CLI propria); o nosso `tailwind.css` e compilado e versionado.
- `electron` 44->45: sem restricao, mas se falhar o utilizador fica sem app. So no INICIO de uma sessao.
- `archicad` 28->30: exige o Archicad 30 instalado.
- `nvidia-cudnn-cu12`: DLL presa com o app aberto e o CUDA ja esta provado; sem ganho medido.

## OS TRAVADOS POR OUTRO PACOTE (9) - NAO FORCAR
cadquery-ocp (cadquery <8.0), cadquery-ocp-proxy (==7.9.3.1.1), google-genai (aiplatform <3.0.0), mpmath (sympy <1.4), multimethod (cadquery <2.0), python-dateutil (bigquery <3.0.0), tenacity (google-genai <9.2.0), vtk (cadquery-ocp ==9.6.2), websockets (google-genai <17.0).

## NOTA DE MEMPALACE (mesma data)
`ImportError: cannot import name 'CHUNKER_VERSIONS' from 'mempalace.palace'` no thread do minerador NAO e defeito permanente: foi a janela em que o pacote estava a meio de ser escrito por um pip. Verificado depois: mempalace 3.12.0, `from mempalace.convo_miner import mine_convos` OK e `palace` com `CHUNKER_VERSIONS`. Antes de investigar um ImportError vindo de um thread, repetir o import hoje - se funcionar, foi a instalacao a meio.
