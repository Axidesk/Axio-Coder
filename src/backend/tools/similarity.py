"""Codigo duplicado: blocos literais (jscpd) ou funcoes com a mesma forma (codeknit).

Os dois motores respondem a perguntas diferentes. O jscpd compara tokens e apanha
blocos copiados entre ficheiros; o codeknit compara a FORMA das funcoes, por isso
encontra a copia que teve as variaveis renomeadas. O codeknit corre do binario
local quando ele existe; sem ele, cai no esqueleto exato do indice de simbolos,
que nao precisa de nada instalado.
"""
import os
import re
import subprocess

from src.backend.services import indice_simbolos
from src.backend.services.file_service import resolver_caminho
from src.backend.state import emit_event, estado
from src.backend.tools.process import run_com_timeout
from src.backend.tools.registry import register

_RAIZ_AXIO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_CODEKNIT = os.path.join(_RAIZ_AXIO, ".axio", "ferramentas", "codeknit.exe")
_SAIDA_CODEKNIT = os.path.join(_RAIZ_AXIO, ".axio", "ferramentas", "duplicatas.skt")
_RE_PAR = re.compile(r"similarity:(\d+)%\s+(.+?)::(\S+)\s+<->\s+(.+?)::(\S+)\s*$")


def _raiz(raiz):
    return raiz or estado.get("pasta_raiz") or indice_simbolos.raiz_do_projeto()


def _pares_do_codeknit(raiz, caminho, semelhanca):
    if not os.path.isfile(_CODEKNIT):
        return None
    try:
        os.makedirs(os.path.dirname(_SAIDA_CODEKNIT), exist_ok=True)
        proc = subprocess.run(
            [_CODEKNIT, "fingerprint", caminho, "-o", _SAIDA_CODEKNIT,
             "--min-similarity", str(semelhanca), "--workers", str(min(8, os.cpu_count() or 4))],
            capture_output=True, text=True, timeout=300, cwd=raiz,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return "ERRO do codeknit: " + (proc.stderr or proc.stdout or "")[:300]
    pares = []
    try:
        with open(_SAIDA_CODEKNIT, encoding="utf-8", errors="ignore") as ficheiro:
            for linha in ficheiro:
                achado = _RE_PAR.match(linha)
                if not achado:
                    continue
                pct, fa, na, fb, nb = achado.groups()
                pares.append((int(pct), os.path.relpath(fa, raiz).replace("\\", "/"), na,
                              os.path.relpath(fb, raiz).replace("\\", "/"), nb))
    except OSError:
        return None
    return pares


def _pares_do_indice(raiz):
    dados = indice_simbolos.carregar(raiz)
    grupos = {}
    for relativo, item in dados["ficheiros"].items():
        for simbolo in item.get("simbolos", []):
            if len(simbolo) > 4 and simbolo[4]:
                grupos.setdefault(simbolo[4], []).append((relativo, simbolo[0]))
    pares = []
    for lista in grupos.values():
        for i in range(len(lista)):
            for j in range(i + 1, len(lista)):
                pares.append((100, lista[i][0], lista[i][1], lista[j][0], lista[j][1]))
    pares.sort()
    return pares


def _texto_estrutural(pares, fonte):
    if isinstance(pares, str):
        return pares
    if not pares:
        return f"Nenhuma funcao duplicada (fonte: {fonte})."
    linhas = [f"{len(pares)} par(es) de funcoes iguais ou parecidas (fonte: {fonte}):"]
    for pct, fa, na, fb, nb in pares[:60]:
        linhas.append(f"  {pct}%  {fa}::{na}  <->  {fb}::{nb}")
    linhas.append("AVISO: em funcoes de 2-4 linhas o fuzzy da muito falso positivo - olhe o corpo")
    linhas.append("antes de mesclar. Mesmo NOME em dois sitios e o sinal mais forte.")
    return "\n".join(linhas)


@register(
    "tool_analisar_similaridade",
    "Acha codigo duplicado: motor 'jscpd' compara blocos literais; motor 'estrutural' compara a FORMA das funcoes (apanha a copia com variaveis renomeadas) em Python/JS/TS/C/C++/Rust. LEIA O MANUAL: tool_manual('tool_analisar_similaridade').",
    {
        'caminho_relativo': {"tipo": "STRING", "desc": 'Caminho do arquivo ou pasta a ser analisado', "obrig": True, "padrao": ""},
        'min_linhas': {"tipo": "INTEGER", "desc": 'Numero minimo de linhas para considerar como duplicado (padrao: 5)', "padrao": 5},
        'motor': {"tipo": "STRING", "enum": ["jscpd", "estrutural"], "desc": "'jscpd' = blocos literais (por token); 'estrutural' = funcoes com a mesma forma, mesmo com nomes trocados.", "padrao": "jscpd"},
        'semelhanca': {"tipo": "INTEGER", "desc": "So no motor estrutural: percentagem minima (padrao 90). Abaixo de 85 vem ruido.", "padrao": 90},
    },
    disponivel="edicao",
)
def tool_analisar_similaridade(caminho_relativo, min_linhas=5, motor="jscpd", semelhanca=90):
    if (motor or "jscpd").strip().lower() == "estrutural":
        raiz = _raiz("")
        alvo = caminho_relativo or raiz
        if not os.path.isabs(alvo):
            alvo = os.path.join(raiz, alvo)
        pares = _pares_do_codeknit(raiz, alvo, int(semelhanca))
        fonte = "codeknit"
        if pares is None:
            pares = _pares_do_indice(raiz)
            fonte = "esqueleto do indice (codeknit ausente)"
        emit_event("executing", function=f"Duplicatas estruturais: {caminho_relativo}")
        return _texto_estrutural(pares, fonte)

    emit_event("executing", function=f"Auditando similaridade: {caminho_relativo}")
    abs_path, erro = resolver_caminho(caminho_relativo)
    if erro:
        return erro
    cmd = f"npx --yes jscpd \"{abs_path}\" --min-lines {min_linhas} --reporters console"
    try:
        proc = run_com_timeout(cmd, timeout=120)
        saida = (proc.stdout or "").strip() + "\n" + (proc.stderr or "").strip()
        return f"Resultado da Analise de Similaridade (jscpd):\n{saida}"
    except subprocess.TimeoutExpired:
        return "ERRO: a analise de similaridade (jscpd) excedeu 120s e foi interrompida. Tente uma pasta menor ou verifique a conexao (primeira execucao baixa o pacote)."
    except Exception as e:
        return f"Erro ao executar jscpd: {e}"
