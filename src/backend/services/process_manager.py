from collections import deque
import os
import re
import shlex
import shutil
import threading
import time

from flask import request

from src.backend.state import (estado, chave_do_workspace, ligar_workspace, desligar_workspace,
                               CHAVE_DO_PRINCIPAL)
from src.backend.extensions import socketio
from src.backend.services.file_service import venv_projeto


def comando_inicia_axio(cmd):
    c = re.sub(r"\s+", " ", (cmd or "").strip().lower())
    if re.match(r"^npm\s+(start|run\b)", c):
        return True
    if re.match(r"^(npx\s+)?electron(\s|$)", c):
        return True
    if re.match(r"^flask\s+run", c) or re.match(r"^(python|python3|py)\s+-m\s+flask\s+run", c):
        return True
    if re.match(r"^(python|python3|py)\s+(app\.py|ax\.py)(\s|$)", c):
        return True
    return False

def tokenizar_linha(comando):
    """Divide o comando em tokens, limpando as aspas que o shlex preserva.

    Com posix=False o token fica com as aspas coladas (ex: "C:/x/python.exe"),
    o que estragava _normalizar_exe: sobrava um python.exe\" que nao casava com
    nenhuma regra da allowlist e a mensagem devolvida nao dizia o verdadeiro
    motivo. O strip alinha com o que config.py e file_service.py ja fazem.
    """
    cmd = (comando or "").strip()
    if not cmd:
        return []
    try:
        partes = shlex.split(cmd, posix=False)
        if partes:
            return [p.strip('"').strip("'") for p in partes]
    except ValueError:
        pass
    return [p.strip('"').strip("'") for p in cmd.split()]

_shell_caminho_cache = {}
_shell_caminho_lock = threading.Lock()

def shell_caminho(nome):
    """O executavel de um shell, procurado no PATH UMA vez por processo.

    `shutil.which` percorre as 79 pastas do PATH (vezes cada extensao do PATHEXT):
    medido, 45-50 ms a cada chamada, e o /api/env_info responde isto a CADA aviso
    de ficheiros alterados - com 3+ subagentes a escrever, isso eram varios
    segundos por segundo de CPU dentro do GIL, atras das rotas leves. O PATH nao
    muda a meio de uma sessao: memoriza-se o resultado (inclusive o "nao existe").
    """
    nome = (nome or "").strip().lower()
    if not nome:
        return None
    if os.sep not in nome and "/" not in nome:
        with _shell_caminho_lock:
            memorizado = _shell_caminho_cache.get(nome, "")
        if memorizado:
            return memorizado or None
        achado = _procurar_shell(nome)
        with _shell_caminho_lock:
            _shell_caminho_cache[nome] = achado
        return achado
    return _procurar_shell(nome)

def _procurar_shell(nome):
    caminho = shutil.which(nome)
    if caminho:
        return caminho
    if os.path.isfile(nome):
        return nome
    if os.name == "nt":
        if nome == "cmd":
            return os.environ.get("COMSPEC") or "cmd.exe"
        sysroot = os.environ.get("SystemRoot") or r"C:\Windows"
        pf = os.environ.get("ProgramFiles") or r"C:\Program Files"
        extras = {
            "powershell": [os.path.join(sysroot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")],
            "pwsh": [os.path.join(pf, "PowerShell", "7", "pwsh.exe")],
        }
        for extra in extras.get(nome, []):
            if os.path.isfile(extra):
                return extra
    return None

def detectar_shell():
    if not (estado.get("terminal_shell") or "").strip():
        carregar_shell_persistido()
    preferido = (estado.get("terminal_shell") or "").strip() or os.environ.get("AXIO_TERM_SHELL", "").strip()
    if preferido:
        caminho = shell_caminho(preferido)
        if caminho:
            nome = os.path.splitext(os.path.basename(preferido))[0].lower()
            return {"cmd": caminho, "nome": nome}
    if os.name == "nt":
        for nome in ("pwsh", "powershell", "cmd"):
            caminho = shell_caminho(nome)
            if caminho:
                return {"cmd": caminho, "nome": nome}
        return {"cmd": os.environ.get("COMSPEC") or "cmd.exe", "nome": "cmd"}
    for nome in ("bash", "zsh", "sh"):
        caminho = shell_caminho(nome)
        if caminho:
            return {"cmd": caminho, "nome": nome}
    return {"cmd": "sh", "nome": "sh"}

_shell_do_disco = ""
_shell_do_disco_lido = False

def carregar_shell_persistido():
    """Restaura no boot o shell escolhido pelo usuario (data/settings.json).

    Le o disco uma unica vez por processo: o estado em RAM e reiniciado a cada
    Ctrl+Shift+B, e sem isto a escolha do dropdown voltaria sempre para 'auto'."""
    global _shell_do_disco, _shell_do_disco_lido
    if (estado.get("terminal_shell") or "").strip():
        return estado["terminal_shell"]
    if not _shell_do_disco_lido:
        _shell_do_disco_lido = True
        from src.backend.services.settings import load_settings
        try:
            _shell_do_disco = ((load_settings().get("terminal") or {}).get("shell") or "").strip().lower()
        except Exception:
            _shell_do_disco = ""
    if _shell_do_disco and shell_caminho(_shell_do_disco):
        estado["terminal_shell"] = _shell_do_disco
    return estado.get("terminal_shell", "") or ""

_LIMITE_HIST_PTY = 200000

class _SessaoPty:
    """O shell de UMA area de trabalho: o processo, o tamanho e o historico do ecra."""

    def __init__(self):
        self.proc = None
        self.dims = (24, 120)
        self.hist = deque()
        self.hist_len = 0
        self.aparado = False
        self.pump = False

pty_lock = threading.RLock()
_sessoes_pty = {}

def _sessao_pty(chave=None):
    chave = chave or chave_do_workspace()
    with pty_lock:
        sessao = _sessoes_pty.get(chave)
        if sessao is None:
            sessao = _SessaoPty()
            _sessoes_pty[chave] = sessao
        return sessao

def _chave_do_evento(data):
    if isinstance(data, dict):
        chave = (data.get("workspace") or "").strip()
        if chave:
            return chave
    return chave_do_workspace() or CHAVE_DO_PRINCIPAL

def _na_do_evento(data, acao):
    chave = _chave_do_evento(data)
    ligar_workspace(chave)
    try:
        return acao(chave)
    finally:
        desligar_workspace()

def _pty_env():
    return montar_env_processo(detectar_shell()["cmd"])

def cwd_atual():
    cwd = estado.get("cwd_terminal") or estado.get("pasta_raiz") or os.getcwd()
    if not os.path.isdir(cwd):
        cwd = estado.get("pasta_raiz") or os.getcwd()
    return os.path.abspath(cwd)

def _pty_spawn_locked(chave):
    sessao = _sessao_pty(chave)
    from winpty import PtyProcess
    shell = detectar_shell()
    cwd = cwd_atual()
    args = [shell["cmd"]]
    if shell["nome"] in ("powershell", "pwsh"):
        args += ["-NoLogo", "-NoProfile"]
    elif shell["nome"] == "cmd":
        args += ["/Q", "/D"]
    sessao.proc = PtyProcess.spawn(args, cwd=cwd, env=_pty_env(), dimensions=sessao.dims)
    from src.backend.tools.process import juntar_processo_ao_axio  # import-local: evita o ciclo services <-> tools
    juntar_processo_ao_axio(getattr(sessao.proc, "pid", None))
    _pty_hist_limpar(sessao)
    socketio.emit('pty:session', {'shell': shell['nome'], 'workspace': chave})
    return sessao.proc

def pty_kill_locked(chave=None):
    sessao = _sessao_pty(chave)
    proc = sessao.proc
    sessao.proc = None
    if proc is not None:
        try:
            from src.backend.tools.process import fechar_junta  # import-local: evita o ciclo services <-> tools
            fechar_junta(getattr(proc, "pid", None))
        except Exception:
            pass
        try:
            proc.terminate(force=True)
        except Exception:
            pass
        try:
            proc.close(force=True)
        except Exception:
            pass

def _pty_pump(chave):
    ligar_workspace(chave)
    while True:
        sessao = _sessao_pty(chave)
        with pty_lock:
            proc = sessao.proc
            if proc is None or not proc.isalive():
                pty_kill_locked(chave)
                try:
                    proc = _pty_spawn_locked(chave)
                except Exception as e:
                    socketio.emit('pty:output', {'data': '\r\n\x1b[31m[erro ao iniciar shell: %s]\x1b[0m\r\n' % e,
                                                 'workspace': chave})
                    time.sleep(1.0)
                    continue
        try:
            data = proc.read(2048)
            if isinstance(data, bytes):
                data = data.decode('utf-8', errors='replace')
            if data:
                with pty_lock:
                    _pty_hist_append(sessao, data)
                socketio.emit('pty:output', {'data': data, 'workspace': chave})
        except EOFError:
            with pty_lock:
                pty_kill_locked(chave)
            time.sleep(0.3)
        except Exception:
            time.sleep(0.2)

def _pty_ensure_pump(chave=None):
    chave = chave or chave_do_workspace()
    sessao = _sessao_pty(chave)
    if sessao.pump:
        return
    sessao.pump = True
    threading.Thread(target=_pty_pump, args=(chave,), daemon=True).start()

def _pty_hist_limpar(sessao):
    sessao.hist.clear()
    sessao.hist_len = 0
    sessao.aparado = False

def _pty_hist_append(sessao, data):
    sessao.hist.append(data)
    sessao.hist_len += len(data)
    while sessao.hist_len > _LIMITE_HIST_PTY and len(sessao.hist) > 1:
        sessao.hist_len -= len(sessao.hist.popleft())
        sessao.aparado = True

def _pty_hist_texto(sessao):
    if not sessao.hist:
        return ''
    texto = ''.join(sessao.hist)
    if sessao.aparado:
        corte = texto.find('\n')
        if corte != -1:
            texto = texto[corte + 1:]
    return texto

@socketio.on('connect')
def _pty_on_connect():
    return None

@socketio.on('pty:input')
def _pty_on_input(data):
    d = (data or {}).get('data') if isinstance(data, dict) else data
    if not d:
        return

    def escrever(chave):
        _pty_ensure_pump(chave)
        texto = d.replace('\n', '\r') if os.name == 'nt' else d
        with pty_lock:
            proc = _sessao_pty(chave).proc
        if proc is not None:
            try:
                proc.write(texto)
            except Exception:
                pass

    _na_do_evento(data, escrever)

@socketio.on('pty:resize')
def _pty_on_resize(data):
    d = data if isinstance(data, dict) else {}
    try:
        cols = int(d.get('cols') or 0)
        rows = int(d.get('rows') or 0)
    except (TypeError, ValueError):
        return
    if not (20 <= cols <= 1000 and 2 <= rows <= 500):
        return

    def dimensionar(chave):
        sessao = _sessao_pty(chave)
        sessao.dims = (rows, cols)
        with pty_lock:
            proc = sessao.proc
        if proc is None:
            return
        try:
            proc.setwinsize(rows, cols)
        except Exception as e:
            print(f"[pty] setwinsize falhou: {e}")

    _na_do_evento(data, dimensionar)

@socketio.on('pty:restart')
def _pty_on_restart(data=None):
    def reiniciar(chave):
        _pty_ensure_pump(chave)
        with pty_lock:
            pty_kill_locked(chave)

    _na_do_evento(data, reiniciar)

@socketio.on('pty:replay')
def _pty_on_replay(data=None):
    def repetir(chave):
        _pty_ensure_pump(chave)
        with pty_lock:
            texto = _pty_hist_texto(_sessao_pty(chave))
        socketio.emit('pty:replay', {'data': texto, 'workspace': chave}, to=request.sid)

    _na_do_evento(data, repetir)
def montar_env_processo(comando, porta_env=None, caminhos_extra=None, ambiente=None):
    """Ambiente do processo: o venv do projeto mais as pastas que tenham de vir a frente.

    'caminhos_extra' existe para programas FORA do Python que precisam das suas proprias
    bibliotecas no PATH para arrancar (um executavel de Qt precisa do <kit>/bin).
    """
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if porta_env:
        env["PORT"] = str(porta_env)
        env["FLASK_RUN_PORT"] = str(porta_env)
    venv = venv_projeto()
    if venv:
        env["VIRTUAL_ENV"] = venv["dir"]
    caminhos = [c for c in (caminhos_extra or []) if c and os.path.isdir(c)]
    if venv:
        caminhos.append(venv["scripts"])
    caminhos.extend(_pastas_de_toolchain())
    if caminhos:
        atual = env.get("PATH", "")
        novo = os.pathsep.join(caminhos)
        env["PATH"] = novo + os.pathsep + atual if atual else novo
    for nome, valor in (ambiente or {}).items():
        env[nome] = valor
    return env

def _pastas_de_toolchain():
    """Toolchains instalados numa pasta conhecida mas FORA do PATH desta maquina.

    O rustup desta maquina deixou o cargo e o rustc em ~/.rustup/toolchains/<nome>/bin sem
    os ligar ao PATH (medido a 2026-10-02): o comando existe, a allowlist aceita-o e o
    cmd.exe responde "'cargo' nao e reconhecido". Procurar aqui poupa a volta de descobrir
    o caminho a mao - e serve qualquer projeto Rust/Tauri, nao so o de hoje.
    """
    casa = os.path.expanduser("~")
    pastas = []
    do_cargo = os.path.join(casa, ".cargo", "bin")
    if os.path.isdir(do_cargo):
        pastas.append(do_cargo)
    raiz = os.path.join(casa, ".rustup", "toolchains")
    if os.path.isdir(raiz):
        try:
            nomes = sorted(os.listdir(raiz))
        except OSError:
            nomes = []
        for nome in nomes:
            binario = os.path.join(raiz, nome, "bin")
            if os.path.isdir(binario):
                pastas.append(binario)
    return pastas
