"""Renderiza um .php no preview: chama o php-cgi.exe instalado e devolve cabecalhos e corpo."""

import os
import re
import subprocess
from urllib.parse import urljoin

from src.backend.services.executaveis import php as executavel_php

_TEMPO_MAXIMO = 25
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_RAIZ_NO_ATRIBUTO = re.compile(r'(\b(?:href|src|background|action)\s*=\s*"|\.src\s*=\s*")(/(?!/))', re.I)
_ESQUEMA = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
EXTS_PHP = (".php", ".phtml")


def e_php(caminho):
    return os.path.splitext(str(caminho or ""))[1].lower() in EXTS_PHP


def raiz_do_site(caminho, raiz_da_area):
    """A pasta que o site trata como '/' - a mais proxima (ate a raiz da area) com index.php."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    limite = os.path.normcase(os.path.abspath(raiz_da_area)) if raiz_da_area else ""
    while True:
        if os.path.isfile(os.path.join(pasta, "index.php")):
            return pasta
        if not limite or os.path.normcase(os.path.abspath(pasta)) == limite:
            break
        pai = os.path.dirname(pasta)
        if pai == pasta:
            break
        pasta = pai
    return os.path.dirname(os.path.abspath(caminho))


def _cgi():
    exe = executavel_php()
    if not exe:
        return ""
    cgi = os.path.join(os.path.dirname(exe), "php-cgi.exe")
    return cgi if os.path.isfile(cgi) else ""


def _ambiente(caminho, docroot, consulta):
    rel = "/" + os.path.relpath(caminho, docroot).replace(os.sep, "/")
    env = os.environ.copy()
    env.update({
        "REDIRECT_STATUS": "1",
        "REQUEST_METHOD": "GET",
        "SCRIPT_FILENAME": caminho,
        "SCRIPT_NAME": rel,
        "QUERY_STRING": consulta or "",
        "REQUEST_URI": rel + ("?" + consulta if consulta else ""),
        "DOCUMENT_ROOT": docroot,
        "SERVER_PROTOCOL": "HTTP/1.1",
        "GATEWAY_INTERFACE": "CGI/1.1",
        "HTTP_HOST": "127.0.0.1:5000",
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": "5000",
    })
    return env


def _separar_resposta(saida):
    if b"\r\n\r\n" in saida:
        frente, _, corpo = saida.partition(b"\r\n\r\n")
    elif b"\n\n" in saida:
        frente, _, corpo = saida.partition(b"\n\n")
    else:
        frente, corpo = b"", saida
    estado = 200
    cabecalhos = {}
    for linha in frente.decode("utf-8", "replace").splitlines():
        if ":" not in linha:
            continue
        nome, valor = linha.split(":", 1)
        nome = nome.strip().lower()
        valor = valor.strip()
        if nome == "status":
            try:
                estado = int(valor.split()[0])
            except ValueError:
                pass
        else:
            cabecalhos[nome] = valor
    return {"estado": estado, "cabecalhos": cabecalhos, "corpo": corpo.decode("utf-8", "replace")}


def renderizar(caminho, docroot, consulta):
    cgi = _cgi()
    if not cgi:
        return None
    try:
        r = subprocess.run([cgi], cwd=os.path.dirname(caminho),
                           env=_ambiente(caminho, docroot, consulta),
                           capture_output=True, timeout=_TEMPO_MAXIMO,
                           creationflags=_SEM_JANELA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return _separar_resposta(r.stdout)


def apontar_para_o_preview(corpo, prefixo):
    """Reescreve os caminhos do site que comecam por '/' para o prefixo do preview."""
    return _RAIZ_NO_ATRIBUTO.sub(lambda m: m.group(1) + prefixo + m.group(2), corpo)


def destino_do_redirecionamento(resposta, prefixo, url_do_script):
    local = (resposta.get("cabecalhos") or {}).get("location") or ""
    if not local:
        return ""
    if _ESQUEMA.match(local) or local.startswith("//"):
        return local
    if local.startswith("/"):
        return prefixo + local
    return urljoin(url_do_script, local)
