"""Onde cada programa guarda os seus projetos, e a licenca para escrever la.

Os projetos de fora (Unreal, Blender, ArchiCAD) vivem na pasta que o programa
dono escolhe, nunca dentro do Axio. Detetar essa pasta a partir da instalacao
evita varrer o disco e evita um caminho fixo no codigo: no Unreal, o manifesto
do launcher da Epic diz onde estao os motores, e a pasta de projetos esta ao
lado deles. Sem nada detetado, vale a pasta padrao do sistema.
"""

import glob
import json
import os

try:
    import winreg  # import-local: modulo que so existe no Windows
except ImportError:
    winreg = None

from src.backend.services.settings import load_settings

NOMES_DE_PASTA_DE_PROJETOS = ("PROJETOS", "Projects", "Unreal Projects", "UnrealProjects")

MARCADORES = {
    "unreal": "*.uproject",
    "blender": "*.blend",
    "archicad": "*.pln",
}

PASTA_PADRAO = {
    "unreal": "Unreal Projects",
    "blender": "Blender",
    "archicad": "ArchiCAD",
}

_cache = {}


def _documentos():
    perfil = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    for nome in ("Documents", "Documentos"):
        candidata = os.path.join(perfil, nome)
        if os.path.isdir(candidata):
            return candidata
    return perfil


def _manifesto_epic():
    base = os.environ.get("ProgramData") or r"C:\ProgramData"
    return os.path.join(base, "Epic", "UnrealEngineLauncher", "LauncherInstalled.dat")


def _motores_no_registo():
    """Builds registados pelo proprio Unreal (HKCU Software\\Epic Games\\Unreal Engine\\Builds).

    O manifesto do launcher pode vir com a lista vazia (foi o caso nesta maquina) e os
    builds continuam registados aqui - sem isto a pasta de projetos caia em Documentos.
    """
    if winreg is None:
        return []
    try:
        chave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Epic Games\Unreal Engine\Builds")
    except OSError:
        return []
    achados = []
    with chave:
        i = 0
        while True:
            try:
                _, valor, _ = winreg.EnumValue(chave, i)
            except OSError:
                break
            i += 1
            local = str(valor or "")
            if local and os.path.isfile(os.path.join(local, "Engine", "Binaries", "Win64", "UnrealEditor.exe")):
                achados.append(local)
    return achados


def motores_unreal():
    """Pastas de instalacao do Unreal, lidas do manifesto do launcher e do registo do proprio engine."""
    motores = []
    try:
        with open(_manifesto_epic(), "r", encoding="utf-8") as ficheiro:
            dados = json.load(ficheiro)
    except (OSError, ValueError):
        dados = {}
    for item in dados.get("InstallationList") or []:
        local = str(item.get("InstallLocation") or "")
        if local and os.path.isfile(os.path.join(local, "Engine", "Binaries", "Win64", "UnrealEditor.exe")):
            motores.append(local)
    for local in _motores_no_registo():
        if local not in motores:
            motores.append(local)
    return motores


def _tem_projetos(pasta, padrao):
    return bool(glob.glob(os.path.join(pasta, padrao))) or bool(glob.glob(os.path.join(pasta, "*", padrao)))


def _detetar_unreal():
    for motor in motores_unreal():
        vizinha = os.path.dirname(os.path.normpath(motor))
        for nome in NOMES_DE_PASTA_DE_PROJETOS:
            candidata = os.path.join(vizinha, nome)
            if os.path.isdir(candidata):
                return candidata
        if _tem_projetos(vizinha, MARCADORES["unreal"]):
            return vizinha
    return os.path.join(_documentos(), PASTA_PADRAO["unreal"])


def _detetar_simples(programa):
    for nome in NOMES_DE_PASTA_DE_PROJETOS:
        candidata = os.path.join(_documentos(), nome)
        if _tem_projetos(candidata, MARCADORES[programa]):
            return candidata
    return os.path.join(_documentos(), PASTA_PADRAO[programa])


DETETORES = {
    "unreal": _detetar_unreal,
    "blender": lambda: _detetar_simples("blender"),
    "archicad": lambda: _detetar_simples("archicad"),
}


def pasta_de_projetos(programa):
    """Pasta onde os projetos daquele programa nascem: a configurada, a detetada ou a padrao."""
    chave = str(programa or "").strip().lower()
    if chave in _cache:
        return _cache[chave]
    configurada = ((load_settings().get("programas") or {}).get(chave) or {}).get("pasta_de_projetos") or ""
    if configurada:
        caminho = os.path.expandvars(os.path.expanduser(str(configurada)))
    elif chave in DETETORES:
        caminho = DETETORES[chave]()
    else:
        caminho = os.path.join(_documentos(), str(programa or "").strip() or "Projetos")
    _cache[chave] = caminho
    return caminho


def pastas_permitidas():
    """Pastas de projeto de fora, ja existentes, onde o Axio pode escrever."""
    configuradas = (load_settings().get("programas") or {})
    chaves = list(DETETORES) + [c for c in configuradas if c not in DETETORES]
    pastas = []
    for chave in chaves:
        caminho = pasta_de_projetos(chave)
        if caminho and os.path.isdir(caminho):
            pastas.append(caminho)
    return pastas


def limpar_cache():
    _cache.clear()
