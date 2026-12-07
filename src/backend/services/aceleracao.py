"""Aceleracao por GPU para o que corre dentro do Python do Axio: registo das DLLs do
runtime CUDA, pre-carga do cuDNN e veredicto por inferencia real.
"""
import ctypes
import os
import re
import sysconfig
from pathlib import Path

from src.backend.services.aquecimento import depois_do_arranque

MODELOS_DE_SONDA = ("PP-OCRv6_det_small.onnx", "PP-OCRv6_rec_small.onnx")

MAX_ERRO = 220

_ESTADO = {}
_PRE_CARGA = None


def _site_packages():
    return Path(sysconfig.get_paths()["purelib"])


def _pastas_bin():
    """As pastas bin/ do runtime CUDA instalado pelo pip, lidas do disco: a lista de
    subpacotes nao fica escrita aqui, para nao envelhecer com a versao."""
    raiz = _site_packages() / "nvidia"
    if not raiz.is_dir():
        return []
    return sorted(pasta / "bin" for pasta in raiz.iterdir() if (pasta / "bin").is_dir())


def _por_no_path(pastas):
    """Antepoe as pastas ao PATH do processo: e por ai que o onnxruntime procura as
    dependencias das suas DLLs de provedor quando carrega o CUDA/cuDNN."""
    caminho = os.environ.get("PATH", "")
    for pasta in pastas:
        texto = str(pasta)
        if texto not in caminho:
            caminho = texto + os.pathsep + caminho
    return caminho


def registar_dlls():
    """Regista as pastas bin/ do runtime CUDA instalado pelo pip. Devolve quantas existem."""
    pastas = [pasta for pasta in _pastas_bin() if pasta.is_dir()]
    os.environ["PATH"] = _por_no_path(pastas)
    registadas = 0
    for pasta in pastas:
        try:
            _ESTADO.setdefault("handles", []).append(os.add_dll_directory(str(pasta)))
            registadas += 1
        except (OSError, AttributeError):
            pass
    return registadas


def _dlls_cudnn(pasta):
    """As DLLs do cuDNN: as sub-bibliotecas primeiro e o carregador no fim, que e quem as
    procura ao carregar. Os nomes saem do disco - o '_9' da versao nao fica no codigo."""
    carregador = re.compile(r"^cudnn\d+_\d+\.dll$")
    nomes = sorted(alvo.name for alvo in pasta.glob("*.dll"))
    return ([nome for nome in nomes if not carregador.match(nome)]
            + [nome for nome in nomes if carregador.match(nome)])

def precarregar_cudnn():
    """Carrega as sub-bibliotecas do cuDNN por ordem de dependencia. Devolve as que falharam."""
    pasta = _site_packages() / "nvidia" / "cudnn" / "bin"
    if not pasta.is_dir():
        return ["cuDNN ausente"]
    falhadas = []
    for nome in _dlls_cudnn(pasta):
        try:
            ctypes.CDLL(str(pasta / nome))
        except OSError:
            falhadas.append(nome)
    return falhadas


def _veredicto(registadas, falhadas):
    if falhadas:
        return (False, "DLLs do cuDNN que nao carregaram: " + ", ".join(falhadas[:3]))
    if not registadas:
        return (False, "runtime CUDA do pip ausente (pip install onnxruntime-gpu[cuda,cudnn])")
    return (True, f"{registadas} pasta(s) de runtime registadas")


def _carregar_cudnn():
    try:
        _ESTADO["falhadas"] = precarregar_cudnn()
    except Exception:
        _ESTADO["falhadas"] = ["falha ao pre-carregar o cuDNN"]

def _carregar_e_anunciar():
    """Fecho do aquecimento: fixa o veredicto - que o `provar` reusa - e diz no arranque se a
    GPU esta disponivel. NAO corre a inferencia de prova: essa abre um contexto CUDA, o que
    acorda a placa e a mantem acesa (medido a 2026-12-06: 2143 MB de VRAM no processo do Axio
    e 27 processos do Windows a ganharem contexto nela). Adiada, a placa dorme ate ao primeiro
    OCR a serio, e a prova corre ai, onde o custo ja esta a ser pago."""
    _carregar_cudnn()
    _ESTADO["preparado"] = _veredicto(_ESTADO.get("registadas", 0), _ESTADO.get("falhadas") or [])
    if "CUDAExecutionProvider" in provedores():
        print("[gpu] Aceleracao por GPU: disponivel (a placa fica em repouso e acorda no "
              "primeiro OCR, onde a prova corre).", flush=True)
        return
    print("[gpu] Aceleracao por GPU: NAO - o modulo carregado nao tem CUDA.", flush=True)
    print("[gpu] o wheel 'onnxruntime' (CPU) ocupou o lugar do 'onnxruntime-gpu'. "
          "Receita: data/skills/reparar-cuda-onnxruntime.", flush=True)


def iniciar_preparacao():
    """Regista as pastas bin/ do runtime CUDA. Nao carrega DLL nenhuma: e so apontar o
    caminho, por isso cabe no arranque - a carga do cuDNN (1,1 GB) fica para depois."""
    aplicar_preferencia()
    if "preparado" in _ESTADO or "registadas" in _ESTADO:
        return
    try:
        _ESTADO["registadas"] = registar_dlls()
    except Exception as erro:
        _ESTADO["preparado"] = (False, f"falhou ao preparar as DLLs ({type(erro).__name__})")


def aquecer_em_segundo_plano(porta=5000, espera=20.0):
    """Carrega o cuDNN SO depois de o servidor estar a atender, com a espera pedida a frente.
    As 10 DLLs do cuDNN somam 1,1 GB e, a competir com os imports e com a propria pagina a
    carregar, levavam o arranque de segundos a minutos - medido: 130s com a thread a puxar
    pelo disco. A espera pela porta e o tempo vivem no aquecimento generico; aqui fica a tarefa."""
    global _PRE_CARGA
    if _PRE_CARGA is not None or "preparado" in _ESTADO:
        return
    _PRE_CARGA = depois_do_arranque(porta, _carregar_e_anunciar, espera=espera, nome="pre-carga-cudnn")


def preparar():
    """(ok, motivo): regista as pastas e pre-carrega o cuDNN uma so vez por processo.
    Se a pre-carga estiver a decorrer em segundo plano, espera por ela - o veredicto
    nunca sai antes de as DLLs estarem carregadas."""
    if "preparado" in _ESTADO:
        return _ESTADO["preparado"]
    iniciar_preparacao()
    if "preparado" in _ESTADO:
        return _ESTADO["preparado"]
    if _PRE_CARGA is None:
        _carregar_cudnn()
    else:
        _PRE_CARGA.join()
    _ESTADO["preparado"] = _veredicto(_ESTADO.get("registadas", 0), _ESTADO.get("falhadas") or [])
    return _ESTADO["preparado"]


def _resumir(erro):
    texto = " ".join(str(erro).split())
    for marca in ("Failed to initialize CUDNN Frontend", "Could not locate", "CUDA error", "CUDNN_BACKEND"):
        if marca in texto:
            resto = texto[texto.find(marca):texto.find(marca) + MAX_ERRO]
            return resto
    return texto[:MAX_ERRO]


def _modelo_de_sonda():
    """O det do OCR (uma convolucao - e isso que falha sem o cuDNN completo) e, quando ele
    nao existe nesta maquina, um exemplo que viaja dentro do proprio onnxruntime."""
    pasta = _site_packages() / "rapidocr" / "models"
    for nome in MODELOS_DE_SONDA:
        alvo = pasta / nome
        if alvo.is_file():
            return alvo
    try:
        from onnxruntime.datasets import get_example

        return Path(get_example("logreg_iris.onnx"))
    except Exception:
        return None


def esquecer():
    """O interruptor mudou: esquece o veredicto e desmonta o que ja estava construido
    com o modo antigo - a prova, a funcao de embedding e o motor do OCR.

    Sem isto o interruptor so valia para as chamadas NOVAS: a sessao do OCR e a funcao
    de embedding ficam guardadas em cache de processo e continuam a usar a placa."""
    _ESTADO.pop("prova", None)
    _ESTADO.pop("modo_embedder", None)
    aplicar_preferencia()
    _esquecer_motor_do_ocr()


def _permitida():
    try:
        from src.backend.services.settings import gpu_local

        return gpu_local()
    except Exception:
        return True


def modo_atual():
    return "auto" if _permitida() else "cpu"


def aplicar_preferencia():
    """Leva o interruptor da GPU aos consumidores que NAO passam por `provar`.

    As embeddings que pesquisam a memoria e o codigo sao servidas pelo mempalace, que
    escolhe o dispositivo por `MEMPALACE_EMBEDDING_DEVICE` (ou por `embedding_device` no
    config.json, onde vem ausente e resolve para 'auto' - e 'auto' escolhe CUDA). Era
    por ai que a placa continuava a ser usada com o interruptor desligado.

    Medido a 2026-12-07 com 'cpu' aplicado em runtime: os provedores passam a
    ['CPUExecutionProvider'], o vetor sai com as mesmas 384 dimensoes - mesmo modelo,
    mesmos pesos, mesma qualidade - e a unica coisa que muda e o tempo."""
    modo = modo_atual()
    os.environ["MEMPALACE_EMBEDDING_DEVICE"] = modo
    if _ESTADO.get("modo_embedder") != modo:
        _ESTADO["modo_embedder"] = modo
        _limpar_cache_de_embeddings()
    return modo


def _limpar_cache_de_embeddings():
    """O `get_embedding_function` guarda a funcao por (modelo, provedores): sem esvaziar
    esta cache, trocar o interruptor continua a servir a funcao construida com CUDA."""
    try:
        from mempalace import embedding as _emb

        _emb._EF_CACHE.clear()
    except Exception:
        pass


def _esquecer_motor_do_ocr():
    try:
        from src.backend.tools import ocr as _ocr

        _ocr.esquecer_motor()
    except Exception:
        pass


def provar():
    """(ok, motivo): corre uma inferencia REAL na GPU. A lista de provedores nao prova nada,
    porque o onnxruntime cai para CPU em silencio quando uma DLL do cuDNN falta."""
    if "prova" in _ESTADO:
        return _ESTADO["prova"]
    if not _permitida():
        _ESTADO["prova"] = (False, "desligada nas Configuracoes - tudo corre na CPU")
        return _ESTADO["prova"]
    pronto, motivo = preparar()
    if not pronto:
        _ESTADO["prova"] = (False, motivo)
        return _ESTADO["prova"]
    modelo = _modelo_de_sonda()
    if modelo is None:
        _ESTADO["prova"] = (False, "sem modelo de sonda no disco para provar a GPU")
        return _ESTADO["prova"]
    try:
        import numpy
        import onnxruntime

        opcoes = onnxruntime.SessionOptions()
        opcoes.log_severity_level = 3
        sessao = onnxruntime.InferenceSession(
            str(modelo), sess_options=opcoes, providers=["CUDAExecutionProvider"])
        entrada = sessao.get_inputs()[0]
        forma = [1 if not isinstance(d, int) else d for d in entrada.shape]
        if len(forma) != 4:
            forma = [1, 3, 64, 64]
        else:
            forma[0] = 1
            forma[2] = forma[3] = 64
        sessao.run(None, {entrada.name: numpy.zeros(forma, dtype=numpy.float32)})
        _ESTADO["prova"] = (True, f"inferencia real na GPU com {modelo.name}")
    except Exception as erro:
        _ESTADO["prova"] = (False, _resumir(erro))
    return _ESTADO["prova"]


def provedores():
    try:
        import onnxruntime
        return list(onnxruntime.get_available_providers())
    except Exception:
        return []


def versao_onnxruntime():
    try:
        import onnxruntime
        return getattr(onnxruntime, "__version__", "")
    except Exception:
        return ""


def resumo():
    """Uma linha para o relato de hardware, com o veredicto da sonda e nao da lista."""
    ok, motivo = provar()
    versao = versao_onnxruntime() or "ausente"
    if ok:
        return f"Aceleracao por GPU no Python: SIM - onnxruntime {versao}, {motivo}."
    return (f"Aceleracao por GPU no Python: NAO - onnxruntime {versao}; {motivo}. "
            "Tudo o que se importa aqui (OCR, visao, malhas) corre na CPU.")
