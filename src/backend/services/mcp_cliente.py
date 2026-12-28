import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from src.backend.state import estado

VERSAO_DO_PROTOCOLO = "2025-06-18"
TEMPO_LIMITE = 60

_FILA = threading.Lock()

_ABERTOS = {}


class ErroMcp(RuntimeError):
    pass


def achar_executavel(nome):
    achado = shutil.which(nome)
    if achado:
        return achado
    pasta = os.path.dirname(sys.executable)
    for sufixo in ("", ".exe", ".cmd", ".bat"):
        candidato = os.path.join(pasta, nome + sufixo)
        if os.path.isfile(candidato):
            return candidato
    return ""


_CARACTERES_DE_SHELL = frozenset("&|<>^%\n\r")


def _preparar(base):
    comando = [str(parte) for parte in (base or [])]
    if not comando:
        raise ErroMcp("comando vazio")
    achado = achar_executavel(comando[0])
    if achado:
        comando[0] = achado
    for parte in comando:
        if any(caractere in _CARACTERES_DE_SHELL for caractere in parte):
            raise ErroMcp(f"argumento recusado por seguranca: {parte!r}")
    if os.name == "nt" and comando[0].lower().endswith((".cmd", ".bat")):
        return subprocess.list2cmdline(comando), True
    return comando, False


class ServidorStdio:
    def __init__(self, comando, ambiente=None, tempo_limite=TEMPO_LIMITE):
        self.comando, self.pelo_shell = _preparar(comando)
        self.ambiente = dict(os.environ)
        self.ambiente.update({k: str(v) for k, v in (ambiente or {}).items() if v not in (None, "")})
        self.tempo_limite = tempo_limite
        self.ferramentas = []
        self.informacao = {}
        self.erro_do_servidor = ""
        self._fila = queue.Queue()
        self._processo = None
        self._proximo_id = 0

    def abrir(self):
        self._processo = subprocess.Popen(
            self.comando,
            shell=self.pelo_shell,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.ambiente,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=os.path.expanduser("~"),
        )
        threading.Thread(target=self._ler_saida, daemon=True).start()
        threading.Thread(target=self._ler_erros, daemon=True).start()
        resultado = self._pedir("initialize", {
            "protocolVersion": VERSAO_DO_PROTOCOLO,
            "capabilities": {},
            "clientInfo": {"name": "axio", "version": "1.0"},
        })
        self.informacao = resultado.get("serverInfo") or {}
        self._enviar({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        return resultado

    def _ler_saida(self):
        try:
            for linha in self._processo.stdout:
                linha = (linha or "").strip()
                if not linha:
                    continue
                try:
                    self._fila.put(json.loads(linha))
                except ValueError:
                    continue
        except Exception:
            return

    def _ler_erros(self):
        try:
            for linha in self._processo.stderr:
                if linha and linha.strip():
                    self.erro_do_servidor = linha.strip()[-400:]
        except Exception:
            return

    def _enviar(self, mensagem):
        if not self._processo or self._processo.poll() is not None:
            detalhe = f" ({self.erro_do_servidor})" if self.erro_do_servidor else ""
            raise ErroMcp(f"o servidor MCP nao arrancou{detalhe}")
        self._processo.stdin.write(json.dumps(mensagem) + "\n")
        self._processo.stdin.flush()

    def _pedir(self, metodo, parametros):
        self._proximo_id += 1
        identificador = self._proximo_id
        self._enviar({"jsonrpc": "2.0", "id": identificador, "method": metodo, "params": parametros})
        limite = time.time() + self.tempo_limite
        while time.time() < limite:
            try:
                mensagem = self._fila.get(timeout=0.2)
            except queue.Empty:
                continue
            if mensagem.get("id") != identificador:
                continue
            if "error" in mensagem:
                raise ErroMcp((mensagem.get("error") or {}).get("message") or "erro do servidor MCP")
            return mensagem.get("result") or {}
        detalhe = f" - {self.erro_do_servidor}" if self.erro_do_servidor else ""
        raise ErroMcp(f"{metodo} nao respondeu em {self.tempo_limite}s{detalhe}")

    def listar_ferramentas(self):
        ferramentas = []
        cursor = ""
        while True:
            parametros = {"cursor": cursor} if cursor else {}
            resultado = self._pedir("tools/list", parametros)
            ferramentas.extend(resultado.get("tools") or [])
            cursor = resultado.get("nextCursor") or ""
            if not cursor or len(ferramentas) > 3000:
                break
        self.ferramentas = ferramentas
        return self.ferramentas

    def chamar(self, nome, argumentos):
        return self._pedir("tools/call", {"name": nome, "arguments": argumentos or {}})

    def fechar(self):
        processo, self._processo = self._processo, None
        if not processo:
            return
        try:
            processo.terminate()
            processo.wait(timeout=5)
        except Exception:
            try:
                processo.kill()
            except Exception:
                pass


class ServidorHttp:
    def __init__(self, url, cabecalhos=None, tempo_limite=TEMPO_LIMITE):
        self.url = url
        self.cabecalhos = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self.cabecalhos.update({k: str(v) for k, v in (cabecalhos or {}).items() if v not in (None, "")})
        self.tempo_limite = tempo_limite
        self.ferramentas = []
        self.informacao = {}
        self._proximo_id = 0
        self._sessao = ""

    def abrir(self):
        resultado = self._pedir("initialize", {
            "protocolVersion": VERSAO_DO_PROTOCOLO,
            "capabilities": {},
            "clientInfo": {"name": "axio", "version": "1.0"},
        })
        self.informacao = resultado.get("serverInfo") or {}
        self._enviar_so({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        return resultado

    def _enviar_so(self, corpo):
        cabecalhos = dict(self.cabecalhos)
        if self._sessao:
            cabecalhos["Mcp-Session-Id"] = self._sessao
        pedido = urllib.request.Request(
            self.url,
            data=json.dumps(corpo).encode("utf-8"),
            headers=cabecalhos,
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido, timeout=self.tempo_limite) as resposta:
                sessao = resposta.headers.get("Mcp-Session-Id")
                if sessao:
                    self._sessao = sessao
                return resposta.headers.get("Content-Type") or "", resposta.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            corpo_erro = e.read().decode("utf-8", "replace")[:300]
            if e.code == 401:
                raise ErroMcp(
                    "HTTP 401: este servidor exige login. Abra a janela MCP, "
                    "clique em Entrar no cartao dele e conclua no navegador."
                )
            raise ErroMcp(f"HTTP {e.code} do servidor MCP: {corpo_erro}")
        except urllib.error.URLError as e:
            raise ErroMcp(f"nao alcancei o servidor MCP: {e.reason}")

    def _pedir(self, metodo, parametros):
        self._proximo_id += 1
        identificador = self._proximo_id
        tipo, texto = self._enviar_so({
            "jsonrpc": "2.0",
            "id": identificador,
            "method": metodo,
            "params": parametros,
        })
        return _extrair_resultado(texto, tipo, identificador)

    def listar_ferramentas(self):
        ferramentas = []
        cursor = ""
        while True:
            parametros = {"cursor": cursor} if cursor else {}
            resultado = self._pedir("tools/list", parametros)
            ferramentas.extend(resultado.get("tools") or [])
            cursor = resultado.get("nextCursor") or ""
            if not cursor or len(ferramentas) > 3000:
                break
        self.ferramentas = ferramentas
        return self.ferramentas

    def chamar(self, nome, argumentos):
        return self._pedir("tools/call", {"name": nome, "arguments": argumentos or {}})

    def fechar(self):
        return None


def _resolver(mensagem, identificador):
    if "error" in mensagem:
        raise ErroMcp((mensagem.get("error") or {}).get("message") or "erro do servidor MCP")
    return mensagem.get("result") or {}


def _extrair_resultado(texto, tipo, identificador):
    limpo = (texto or "").strip()
    if not limpo:
        return {}
    if "text/event-stream" in (tipo or "").lower() or limpo.startswith(("event:", "data:")):
        for linha in limpo.splitlines():
            if not linha.startswith("data:"):
                continue
            corpo = linha[5:].strip()
            if not corpo:
                continue
            try:
                mensagem = json.loads(corpo)
            except ValueError:
                continue
            if mensagem.get("id") == identificador:
                return _resolver(mensagem, identificador)
        raise ErroMcp("a resposta do servidor MCP veio sem resultado")
    try:
        mensagem = json.loads(limpo)
    except ValueError:
        raise ErroMcp("resposta invalida do servidor MCP")
    if isinstance(mensagem, list):
        for item in mensagem:
            if item.get("id") == identificador:
                return _resolver(item, identificador)
        return {}
    return _resolver(mensagem, identificador)


def _ambiente_do(registro):
    return {
        v.get("nome"): v.get("valor")
        for v in registro.get("ambiente") or []
        if v.get("nome")
    }


def _argumentos_do(registro):
    argumentos = [str(parte) for parte in (registro.get("argumentos") or [])]
    if not any("{projeto}" in parte for parte in argumentos):
        return argumentos
    raiz = (estado.get("pasta_raiz") or "").strip()
    if not raiz or not os.path.isdir(raiz):
        raise ErroMcp(
            f"o MCP {registro.get('nome')} usa {{projeto}}, mas nao ha pasta de projeto aberta"
        )
    return [parte.replace("{projeto}", raiz) for parte in argumentos]


def _token_do_registro(registro):
    token = (registro.get("token") or "").strip()
    oauth = registro.get("oauth") or {}
    expira_em = float(oauth.get("expira_em") or 0)
    if not oauth.get("refresh") or not oauth.get("token_endpoint"):
        return token
    if not expira_em or time.time() < expira_em - 60:
        return token
    from src.backend.services import mcp as servico
    from src.backend.services import mcp_oauth
    novo = mcp_oauth.renovar(oauth)
    registro["token"] = novo["token"]
    registro["oauth"] = novo
    try:
        servico.definir_credencial(registro.get("nome") or "", token=novo["token"], oauth=novo)
    except Exception:
        pass
    return novo["token"]


def abrir_servidor(registro, tempo_limite=TEMPO_LIMITE):
    if not registro:
        raise ErroMcp("servidor desconhecido")
    if not registro.get("ligado", True):
        raise ErroMcp(f"o MCP {registro.get('nome')} esta desligado")
    ambiente = _ambiente_do(registro)
    if registro.get("url"):
        cabecalhos = dict(ambiente)
        token = _token_do_registro(registro)
        if token:
            cabecalhos["Authorization"] = f"Bearer {token}"
        return ServidorHttp(registro["url"], cabecalhos, tempo_limite)
    comando = list(registro.get("comando") or [])
    if not comando:
        raise ErroMcp(f"o MCP {registro.get('nome')} nao tem comando nem url")
    comando.extend(_argumentos_do(registro))
    return ServidorStdio(comando, ambiente, tempo_limite)


def testar(registro, tempo_limite=TEMPO_LIMITE):
    with _FILA:
        servidor = abrir_servidor(registro, tempo_limite)
        try:
            servidor.abrir()
            ferramentas = servidor.listar_ferramentas()
            return {
                "servidor": servidor.informacao.get("name") or "",
                "versao": servidor.informacao.get("version") or "",
                "ferramentas": [
                    {
                        "nome": f.get("name") or "",
                        "descricao": (f.get("description") or "").strip(),
                    }
                    for f in ferramentas
                ],
            }
        finally:
            servidor.fechar()


def _chave_de(registro):
    return (
        str(registro.get("url") or ""),
        " ".join(str(parte) for parte in registro.get("comando") or []),
        str(registro.get("nome") or ""),
    )


def _descartar(chave):
    servidor = _ABERTOS.pop(chave, None)
    if servidor is not None:
        try:
            servidor.fechar()
        except Exception:
            pass


def _servidor_vivo(registro, tempo_limite):
    """O servidor ja aberto, ou um novo que fica no cache para as chamadas seguintes.

    Reabrir a cada chamada custa um initialize inteiro: medido no Unreal, 1313 ms
    por chamada reabrindo contra 331 ms na mesma conexao. Num agente que da oito
    passos sao oito handshakes a bloquear o editor sem nenhuma necessidade.
    """
    chave = _chave_de(registro)
    servidor = _ABERTOS.get(chave)
    if servidor is not None:
        return chave, servidor
    servidor = abrir_servidor(registro, tempo_limite)
    servidor.abrir()
    _ABERTOS[chave] = servidor
    return chave, servidor


def _com_servidor(registro, acao, tempo_limite):
    with _FILA:
        chave, servidor = _servidor_vivo(registro, tempo_limite)
        try:
            return acao(servidor)
        except ErroMcp as erro:
            texto = str(erro)
            if "Unknown tool" in texto or "recusou" in texto:
                raise
            _descartar(chave)
            chave, servidor = _servidor_vivo(registro, tempo_limite)
            return acao(servidor)


def listar_ferramentas(registro, tempo_limite=TEMPO_LIMITE):
    return _com_servidor(registro, lambda servidor: servidor.listar_ferramentas(), tempo_limite)


def chamar(registro, ferramenta, argumentos, tempo_limite=TEMPO_LIMITE):
    return _com_servidor(
        registro, lambda servidor: servidor.chamar(ferramenta, argumentos), tempo_limite
    )
