"""Controla o editor do Unreal ao vivo: abrir o projeto, dar play, parar, ver o estado e olhar para a cena com visao de modelo."""
import base64
import json
import os
import subprocess
import time
import winreg

from src.backend.config import DATA_DIR
from src.backend.services import cena
from src.backend.state import emit_event
from src.backend.tools import janelas, vision
from src.backend.tools.registry import register
from src.backend.tools.visao_modelo import _perguntar_ao_modelo

ARQUIVO_DO_UNREAL = os.path.join(DATA_DIR, "unreal.json")
PASTAS_COMUNS = ("D:\\Programas\\UE4", "C:\\Programas\\UE4", "C:\\Program Files\\Epic Games",
                 "D:\\Epic Games", "C:\\Epic Games", "D:\\UE5", "C:\\UE5")
LARGURA_DO_EDITOR = 1920
ALTURA_DO_EDITOR = 1080


def _ler_guardado():
    """O ultimo projeto e editor do Unreal que eu usei, para nao voltar a procura-los."""
    try:
        with open(ARQUIVO_DO_UNREAL, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
            return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _gravar_dados(dados):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(ARQUIVO_DO_UNREAL, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _gravar_guardado(projeto, editor):
    """Guarda projeto e editor SEM deitar fora o resto (o play_pid, por exemplo)."""
    dados = _ler_guardado()
    dados["projeto"], dados["editor"] = projeto, editor
    _gravar_dados(dados)


def _pids_do_editor():
    """Os pids dos UnrealEditor.exe vivos, do mais recente para o mais antigo.

    O play acontece no PROCESSO, nao na sessao do MCP: nenhuma resposta do editor
    distingue um que acabou de abrir de um que ja corre o jogo - so o pid distingue.
    """
    try:
        import psutil
    except Exception:
        return []
    achados = []
    try:
        for processo in psutil.process_iter(["name", "pid", "create_time"]):
            nome = str(processo.info.get("name") or "").lower()
            if nome not in ("unrealeditor.exe", "unrealeditor"):
                continue
            achados.append((processo.info.get("create_time") or 0,
                            int(processo.info.get("pid") or 0)))
    except Exception:
        return []
    return [pid for _, pid in sorted(achados, reverse=True) if pid]


def _identidade_do_editor():
    """O que distingue 'este editor ja levou play' de um editor novo.

    O hwnd vem primeiro porque e o unico que existe sempre: medido a 2026-12-08,
    o play respondia sem marcar pid nenhum (o `_pids_do_editor` nao via o
    UnrealEditor.exe) e o guard nunca armava - cada segundo play derrubava o
    Unreal com EXCEPTION_ACCESS_VIOLATION no CubemapCapture.
    """
    try:
        alvo, _ = janelas._janela("Unreal Editor")
        if isinstance(alvo, dict):
            hwnd = int(alvo.get("hwnd") or 0)
        else:
            hwnd = int(getattr(alvo, "hwnd", 0) or 0)
        if hwnd:
            return f"hwnd:{hwnd}"
    except Exception:
        pass
    pids = _pids_do_editor()
    return f"pid:{pids[0]}" if pids else ""


def _guardar_play_pid(pid):
    """Marca (ou desmarca, com None) o editor que ja levou play."""
    dados = _ler_guardado()
    if pid:
        dados["play_pid"] = str(pid)
    else:
        dados.pop("play_pid", None)
    return _gravar_dados(dados)


def _recusa_de_segundo_play():
    """O aviso quando este editor ja levou play, ou '' quando o play pode passar.

    Medido a 2026-12 no Teste: dois StartPIE no MESMO processo do editor matam o
    Unreal com EXCEPTION_ACCESS_VIOLATION, e cada queda custou uma rodada inteira
    (reabrir, recompilar shaders, refazer o nivel). O pid guardado e o que separa
    'editor novo' de 'editor que ja levou play'.
    """
    guardado = str(_ler_guardado().get("play_pid") or "")
    if not guardado:
        return ""
    atual = _identidade_do_editor()
    if not atual or atual != guardado:
        return ""
    return (f"Ja foi dado play neste editor ({guardado}). Um segundo play derruba o Unreal "
            "no CubemapCapture da SkyLight. Feche e reabra o editor (acao=abrir) antes de "
            "voltar a dar play - nao adianta parar e dar play outra vez.")


def _arrumar_janela(janela=""):
    """Poe a janela do editor em pelo menos Full HD.

    Medido a 2026-12-08: os prints saiam 946x675 porque a janela estava pequena, e a
    esse tamanho o detalhe que se quer julgar (um pe em cima da prancha) desaparece -
    foi o que deu falso positivo de "esta encostado" quando nao estava.
    """
    alvo, erro = janelas._janela(janela or "Unreal Editor")
    if alvo is None:
        return "Janela do editor nao encontrada para arrumar (" + (erro or "") + ")."
    return janelas._acao_mover(alvo, f"0,0,{LARGURA_DO_EDITOR},{ALTURA_DO_EDITOR}")


def _achar_editor():
    """O UnrealEditor.exe: o que ja guardei, o que o registo do Windows diz, ou o que houver nas pastas comuns."""
    guardado = (_ler_guardado().get("editor") or "")
    if guardado and os.path.isfile(guardado):
        return guardado
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\EpicGames\Unreal Engine") as chave:
            versoes = []
            while True:
                try:
                    versoes.append(winreg.EnumKey(chave, len(versoes)))
                except OSError:
                    break
        for versao in sorted(versoes, reverse=True):
            with winreg.OpenKey(chave, versao) as entrada:
                instalado, _ = winreg.QueryValueEx(entrada, "InstalledDirectory")
            executavel = os.path.join(instalado, "Engine", "Binaries", "Win64", "UnrealEditor.exe")
            if os.path.isfile(executavel):
                return executavel
    except Exception:
        pass
    for raiz in PASTAS_COMUNS:
        if not os.path.isdir(raiz):
            continue
        try:
            filhos = sorted(os.listdir(raiz), reverse=True)
        except Exception:
            continue
        for filho in filhos:
            executavel = os.path.join(raiz, filho, "Engine", "Binaries", "Win64", "UnrealEditor.exe")
            if os.path.isfile(executavel):
                return executavel
    return ""


def _abrir(projeto):
    alvo = (projeto or "").strip() or (_ler_guardado().get("projeto") or "")
    if not alvo:
        return ("ERRO: nao sei que projeto abrir. Passe 'projeto' com o caminho do .uproject "
                "(ex: D:\\Programas\\UE4\\PROJETOS\\Teste\\Teste.uproject) - ele fica guardado "
                "para as proximas rodadas.")
    if not os.path.isfile(alvo):
        return f"ERRO: o projeto '{alvo}' nao existe no disco."
    executavel = _achar_editor()
    if not executavel:
        return ("ERRO: nao achei o UnrealEditor.exe nem no registo do Windows nem nas pastas comuns. "
                "Diga-me o caminho dele e eu guardo.")
    _gravar_guardado(alvo, executavel)
    subprocess.Popen([executavel, alvo], close_fds=True,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    _guardar_play_pid(0)
    prazo = time.time() + 210
    while time.time() < prazo:
        try:
            cena._chamar(cena.APP, "IsPIERunning", {})
            return (f"Editor aberto e a responder ao MCP.\nprojeto: {alvo}\n{_estado()}\n"
                    + _arrumar_janela())
        except Exception:
            time.sleep(4)
    return (f"Editor lancado para '{alvo}' ({executavel}), mas o MCP ainda nao responde "
            "depois de 210s - ele pode ainda estar a compilar shaders.")

PERGUNTA_DA_CENA = (
    "Isto e o viewport do Unreal Engine a correr o jogo. Descreve o que se ve, em pontos curtos, "
    "e diz o que esta visivelmente errado: escala, objetos a flutuar ou enterrados, encaixe entre "
    "personagem e objetos, iluminacao, vazio na cena. Termina com a primeira coisa a corrigir."
)


def _captura(janela, regiao=""):
    resultado = vision._print_de_janela(janela or "Unreal Editor", regiao)
    if not isinstance(resultado, dict):
        return None, "nao consegui capturar o editor"
    codificado = (resultado.get("imagem") or {}).get("base64") or ""
    if not codificado:
        return None, str(resultado.get("texto") or resultado)[:300]
    return base64.b64decode(codificado), ""


def _estado():
    linhas = []
    try:
        a_correr = (cena._chamar(cena.APP, "IsPIERunning", {}) or {}).get("returnValue")
        linhas.append("play a correr: " + ("sim" if a_correr else "nao"))
    except Exception as falha:  # noqa: BLE001 - o editor pode estar fechado
        return "ERRO: o editor do Unreal nao respondeu (" + str(falha)[:200] + ")"
    try:
        nivel = (cena._chamar(cena.CENA, "get_current_level", {}) or {}).get("returnValue")
        linhas.append(f"nivel aberto: {nivel}")
    except Exception as falha:  # noqa: BLE001
        linhas.append("nivel: nao consegui ler (" + str(falha)[:120] + ")")
    try:
        visiveis = (cena._chamar(cena.APP, "GetVisibleActors", {}) or {}).get("returnValue") or []
        linhas.append(f"atores no enquadramento: {len(visiveis)}")
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(linhas)


def _log_do_editor(projeto=""):
    """O ficheiro de log mais recente do editor, ao lado do .uproject."""
    alvo = (projeto or "").strip() or (_ler_guardado().get("projeto") or "")
    if not alvo:
        return ""
    pasta = os.path.join(os.path.dirname(alvo), "Saved", "Logs")
    try:
        ficheiros = [os.path.join(pasta, nome) for nome in os.listdir(pasta)
                     if nome.lower().endswith(".log")]
    except Exception:
        return ""
    if not ficheiros:
        return ""
    return max(ficheiros, key=os.path.getmtime)


def _ultimas_linhas(caminho, bytes_de_cauda=400_000):
    with open(caminho, "rb") as arquivo:
        arquivo.seek(0, os.SEEK_END)
        tamanho = arquivo.tell()
        arquivo.seek(max(0, tamanho - bytes_de_cauda))
        bruto = arquivo.read()
    return bruto.decode("utf-8", errors="replace").splitlines()


def _erros_do_log(projeto="", filtro="", limite=40):
    """As linhas de erro e aviso do log do editor, lidas do proprio ficheiro.

    O painel do Unreal mostra este mesmo ficheiro: le-lo aqui evita depender de alguem o
    copiar para a conversa, e apanha o que passou antes de o MCP ligar - o socket partido,
    o asset que nao nasceu, o aviso do script.
    """
    caminho = _log_do_editor(projeto)
    if not caminho:
        return ("ERRO: nao achei o log do editor. Ele vive em <pasta do projeto>/Saved/Logs e so "
                "existe depois de o projeto ser aberto pelo menos uma vez.")
    marcas = ("error", "warning", "failed", "falhou", "exception", "fatal")
    procurado = str(filtro or "").strip().lower()
    linhas = _ultimas_linhas(caminho)
    achadas = [
        linha for linha in linhas
        if any(marca in linha.lower() for marca in marcas)
        and (not procurado or procurado in linha.lower())
    ]
    if not achadas:
        return f"Nenhum erro nem aviso no log ({len(linhas)} linhas lidas de {os.path.basename(caminho)})."
    cauda = achadas[-limite:]
    cabecalho = (f"{len(achadas)} linha(s) de erro/aviso em {os.path.basename(caminho)}"
                 f"{f', filtradas por {procurado!r}' if procurado else ''}"
                 f" (mostro as ultimas {len(cauda)}):")
    return cabecalho + "\n" + "\n".join("  " + linha.strip()[:220] for linha in cauda)


@register(
    "tool_editor_do_unreal",
    "Controla o editor do Unreal: 'abrir' (lanca o projeto guardado e poe a janela em 1920x1080), 'estado', 'play', 'parar', 'olhar' (modelo de visao critica a cena; 'regiao' recorta um detalhe antes de o modelo ver) e 'erros' (le os erros do log do disco). LEIA O MANUAL: tool_manual('tool_editor_do_unreal').",
    {
        "acao": {"tipo": "STRING", "obrig": True,
                 "desc": "'abrir', 'estado', 'play', 'parar', 'olhar' ou 'erros'. 'play' recusa um SEGUNDO play no mesmo editor (derruba o Unreal); para repetir, parar+reabrir."},
        "projeto": {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Com acao='abrir': caminho do .uproject. Vazio usa o ultimo guardado (data/unreal.json)."},
        "pergunta": {"tipo": "STRING", "obrig": False, "padrao": "",
                     "desc": "Com acao='olhar': o que quer saber da cena. Vazio faz a critica de cena padrao."},
        "janela": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Titulo da janela do editor quando ha mais de um projeto aberto (ex: 'Teste'). Vazio procura 'Unreal Editor'."},
        "filtro": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Com acao='erros': mostra so as linhas que contenham este termo (ex: 'ABP', 'socket', 'Skater')."},
        "regiao": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Com acao='olhar': recorta 'x,y,largura,altura' do print antes de o modelo ver - o caminho para julgar um detalhe (um pe, uma aresta) que a janela inteira esconde."},
    },
)
def tool_editor_do_unreal(acao, projeto="", pergunta="", janela="", filtro="", regiao=""):
    escolha = str(acao or "").strip().lower()
    emit_event("executing", function=f"Unreal: {escolha}")
    if escolha in ("abrir", "open"):
        return _abrir(projeto)
    if escolha in ("erros", "log", "avisos"):
        return _erros_do_log(projeto, filtro)
    if escolha in ("estado", "status"):
        return _estado()
    if escolha in ("play", "jogar", "iniciar"):
        recusa = _recusa_de_segundo_play()
        if recusa:
            return recusa
        try:
            cena._chamar(cena.APP, "StartPIE", {"options": {}})
        except Exception as falha:  # noqa: BLE001
            return "ERRO ao dar play: " + str(falha)[:300]
        identidade = _identidade_do_editor()
        if identidade:
            _guardar_play_pid(identidade)
        nota = (f" ({identidade} marcado - um segundo play neste editor derruba-o)"
                if identidade else " (nao consegui identificar o editor para marcar)")
        return "Play dado no editor." + nota + "\n" + _estado()
    if escolha in ("parar", "stop", "pausar"):
        try:
            cena._chamar(cena.APP, "StopPIE", {})
        except Exception as falha:  # noqa: BLE001
            return "ERRO ao parar: " + str(falha)[:300]
        return "Play parado no editor.\n" + _estado()
    if escolha in ("olhar", "ver", "analisar"):
        dados, erro = _captura(janela, regiao)
        if dados is None:
            return "ERRO: " + erro
        texto, falha = _perguntar_ao_modelo(dados, "image/png",
                                            str(pergunta or "").strip() or PERGUNTA_DA_CENA, "")
        if texto is None:
            return "ERRO: a visao do modelo falhou: " + falha
        return texto + "\n\n(estado do editor)\n" + _estado()
    return ("ERRO: acao desconhecida '" + escolha
            + "'. Usa 'abrir', 'estado', 'play', 'parar', 'olhar' ou 'erros'.")
