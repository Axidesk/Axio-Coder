"""Preferencias de layout e estilo do utilizador, sempre injetadas no prompt.

Isto nao e conhecimento de um projeto: e o GOSTO do utilizador, que vale em todos
os projetos e por isso vive no DATA_DIR do Axio (ao lado do glossario), nunca na
pasta aberta. E injetado em TODAS as rodadas porque e curto e porque so assim
sobrevive a mudanca de assunto dentro da mesma sessao - a alternativa (uma nota
de knowledge) so aparece quando uma busca semantica a chama, e uma preferencia de
layout raramente e procurada: e aplicada.

REGRA DE ENTRADA: cada linha tem de ser ACIONAVEL e CONFERIVEL no codigo - uma
cor, uma borda, um tempo, um gesto. 'Bonito' e 'moderno' nao entram: daqui sai o
que eu consigo aplicar e o utilizador consegue confirmar a olhar.
"""

import json
import time

from src.backend.config import caminho_data
from src.backend.services.persistencia import gravar_json_atomico

NOME_ARQUIVO = "preferencias.json"


def _caminho():
    return caminho_data(NOME_ARQUIVO)


def carregar():
    try:
        with open(_caminho(), "r", encoding="utf-8") as f:
            dados = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        dados = {}
    itens = dados.get("itens") if isinstance(dados, dict) else None
    return {"itens": itens if isinstance(itens, list) else []}


def _gravar(itens):
    gravar_json_atomico(_caminho(), {"itens": itens})
    return {"itens": itens}


def _chave(area):
    return (area or "").strip().lower()


def _titulo_padrao(area):
    return str(area or "").strip().replace("-", " ").upper()


def titulo_de(item):
    return str(item.get("titulo") or _titulo_padrao(item.get("area"))).strip().upper()


def data_de(item):
    bruto = str(item.get("atualizado") or "")
    if len(bruto) >= 10 and bruto[4] == "-" and bruto[7] == "-":
        return f"{bruto[8:10]}/{bruto[5:7]}/{bruto[0:4]}"
    return ""


def escrever(area, texto, titulo=""):
    """Cria ou atualiza UMA preferencia, identificada pela 'area'.

    A area e a chave: escrever na mesma area SUBSTITUI o texto em vez de o
    acumular. Duas linhas a dizer o mesmo com palavras diferentes sao ruido
    injetado em todas as rodadas seguintes. 'titulo' e a frase curta que o
    utilizador le no editor (ex: 'SEM BORDAS: SEPARAR POR COR E FUNDO').
    """
    chave = _chave(area)
    texto = (texto or "").strip()
    if not chave:
        raise ValueError("a preferencia precisa de uma 'area' curta (ex: 'bordas')")
    if not texto:
        raise ValueError("a preferencia precisa de 'texto'")
    itens = carregar()["itens"]
    agora = time.strftime("%Y-%m-%d %H:%M:%S")
    item = next((i for i in itens if _chave(i.get("area")) == chave), None)
    if item is None:
        item = {"area": chave, "titulo": (titulo or _titulo_padrao(chave)).strip().upper()}
        itens.append(item)
    elif titulo:
        item["titulo"] = titulo.strip().upper()
    item.update({"texto": texto, "atualizado": agora})
    _gravar(itens)
    return item


def acrescentar(area, texto):
    """Acrescenta um paragrafo ao texto de uma area, sem o redigitar."""
    chave = _chave(area)
    texto = (texto or "").strip()
    if not chave:
        raise ValueError("a preferencia precisa de uma 'area' curta (ex: 'bordas')")
    if not texto:
        raise ValueError("a preferencia precisa de 'texto'")
    itens = carregar()["itens"]
    agora = time.strftime("%Y-%m-%d %H:%M:%S")
    item = next((i for i in itens if _chave(i.get("area")) == chave), None)
    if item is None:
        item = {"area": chave, "titulo": _titulo_padrao(chave), "texto": texto, "atualizado": agora}
        itens.append(item)
    else:
        atual = (item.get("texto") or "").rstrip()
        if texto in atual:
            return item
        item["texto"] = (atual + "\n\n" + texto).strip() if atual else texto
        item["atualizado"] = agora
    _gravar(itens)
    return item


def remover(area):
    chave = _chave(area)
    itens = carregar()["itens"]
    restantes = [i for i in itens if _chave(i.get("area")) != chave]
    if len(restantes) == len(itens):
        return False
    _gravar(restantes)
    return True


def substituir(itens):
    """Substitui a lista inteira de preferencias (edicao manual na aba Uso de dados)."""
    return _gravar(itens)


RESUMO_TETO = 420


def resumir_texto(texto, teto=RESUMO_TETO):
    """Corta um texto longo preservando o inicio (as regras escritas primeiro)."""
    t = str(texto or "").strip()
    if len(t) <= teto:
        return t
    partes = []
    usado = 0
    for linha in (l.strip() for l in t.splitlines() if l.strip()):
        if usado + len(linha) <= teto:
            partes.append(linha)
            usado += len(linha) + 1
            continue
        sobra = teto - usado
        if sobra > 60:
            partes.append(linha[:sobra].rsplit(" ", 1)[0] + "…")
        break
    return " ".join(partes).strip() or t[:teto]


def bloco(compacto=True):
    """Bloco pronto a injetar no prompt. Vazio quando nao ha nada registado.

    O titulo vem DENTRO do bloco de proposito: assim um cofre sem preferencias
    nao deixa um cabecalho orfao no prompt. Em modo 'compacto' cada area entra
    resumida (texto completo em data/preferencias.json) para o prompt caber no
    limite de tokens por minuto dos modelos gratuitos.
    """
    itens = carregar()["itens"]
    if not itens:
        return ""
    linhas = []
    for item in itens:
        texto = item.get('texto')
        if compacto:
            texto = resumir_texto(texto)
        linhas.append(f"- {item.get('area')} · {titulo_de(item)}: {texto}")
    nota = (" (resumo; o texto completo de cada area esta em data/preferencias.json -"
            " leia-o com tool_ler_arquivo quando precisar do detalhe)") if compacto else ""
    return (
        "=== PREFERENCIAS DE LAYOUT DO USUARIO (permanentes, valem em qualquer projeto) ===\n"
        + "\n".join(linhas)
        + f"\n(Aplique-as SEM esperar que ele as repita. Ao perceber uma nova - ou quando ele corrigir "
        f"o que fiz - registe-a na mesma rodada com tool_gerenciar_preferencias(acao='escrever').){nota}\n"
    )


def tamanho():
    itens = carregar()["itens"]
    return {"areas": len(itens), "chars_completos": len(bloco(compacto=False)),
            "chars_compactos": len(bloco(compacto=True))}
