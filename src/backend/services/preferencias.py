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
import os
import time
import unicodedata

from src.backend.config import APP_ROOT, caminho_data
from src.backend.services.persistencia import gravar_json_atomico

NOME_ARQUIVO = "preferencias.json"


def _escopo(escopo):
    return "projeto" if str(escopo or "").strip().lower() == "projeto" else "global"


def _caminho(escopo="global"):
    if _escopo(escopo) == "projeto":
        from src.backend.state import caminho_estado_projeto
        return caminho_estado_projeto(NOME_ARQUIVO) or os.path.join(APP_ROOT, ".axio", NOME_ARQUIVO)
    return caminho_data(NOME_ARQUIVO)


def caminho(escopo="global"):
    return _caminho(escopo)


def carregar(escopo="global"):
    try:
        with open(_caminho(escopo), "r", encoding="utf-8") as f:
            dados = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        dados = {}
    itens = dados.get("itens") if isinstance(dados, dict) else None
    return {"itens": itens if isinstance(itens, list) else []}


def _gravar(itens, escopo="global"):
    destino = _caminho(escopo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    gravar_json_atomico(destino, {"itens": itens})
    return {"itens": itens}


def _chave(area):
    return (area or "").strip().lower()


CATEGORIAS = (
    "INTERFACE",
    "TEXTO E IDIOMA",
    "METODO",
    "MEMORIA E PLANOS",
    "CONFIGURACOES",
    "ARQUIVOS E PASTAS",
    "OUTROS",
)


def categoria_de(item):
    bruto = str((item or {}).get("categoria") or "").strip().upper()
    return bruto or "OUTROS"


def areas_por_categoria(itens=None):
    """Agrupa as preferencias pela categoria, na ordem fixa de CATEGORIAS."""
    itens = carregar()["itens"] if itens is None else itens
    grupos = {}
    for item in itens:
        grupos.setdefault(categoria_de(item), []).append(item)
    ordem = [c for c in CATEGORIAS if c in grupos]
    ordem += sorted(c for c in grupos if c not in CATEGORIAS)
    return [(c, grupos[c]) for c in ordem]


def _titulo_padrao(area):
    return str(area or "").strip().replace("-", " ").upper()


def titulo_de(item):
    return str(item.get("titulo") or _titulo_padrao(item.get("area"))).strip().upper()


def data_de(item):
    bruto = str(item.get("atualizado") or "")
    if len(bruto) >= 10 and bruto[4] == "-" and bruto[7] == "-":
        return f"{bruto[8:10]}/{bruto[5:7]}/{bruto[0:4]}"
    return ""


def escrever(area, texto, titulo="", categoria="", escopo="global"):
    """Cria ou atualiza UMA preferencia, identificada pela 'area'.

    A area e a chave: escrever na mesma area SUBSTITUI o texto em vez de o
    acumular. 'titulo' e a frase curta em maiusculas; 'categoria' agrupa a
    preferencia no indice (INTERFACE, METODO, ...). 'escopo'='projeto' grava no
    .axio do projeto aberto (so carrega quando esse projeto esta aberto).
    """
    chave = _chave(area)
    texto = (texto or "").strip()
    categoria = str(categoria or "").strip().upper()
    escopo = _escopo(escopo)
    if not chave:
        raise ValueError("a preferencia precisa de uma 'area' curta (ex: 'bordas')")
    if not texto:
        raise ValueError("a preferencia precisa de 'texto'")
    itens = carregar(escopo)["itens"]
    agora = time.strftime("%Y-%m-%d %H:%M:%S")
    item = next((i for i in itens if _chave(i.get("area")) == chave), None)
    if item is None:
        item = {"area": chave, "titulo": (titulo or _titulo_padrao(chave)).strip().upper(),
                "categoria": categoria or "OUTROS"}
        itens.append(item)
    else:
        if titulo:
            item["titulo"] = titulo.strip().upper()
        if categoria:
            item["categoria"] = categoria
    item.update({"texto": texto, "atualizado": agora})
    _gravar(itens, escopo)
    return item


def acrescentar(area, texto, escopo="global"):
    """Acrescenta um paragrafo ao texto de uma area, sem o redigitar."""
    chave = _chave(area)
    texto = (texto or "").strip()
    escopo = _escopo(escopo)
    if not chave:
        raise ValueError("a preferencia precisa de uma 'area' curta (ex: 'bordas')")
    if not texto:
        raise ValueError("a preferencia precisa de 'texto'")
    itens = carregar(escopo)["itens"]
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
    _gravar(itens, escopo)
    return item


def remover(area, escopo="global"):
    chave = _chave(area)
    escopo = _escopo(escopo)
    itens = carregar(escopo)["itens"]
    restantes = [i for i in itens if _chave(i.get("area")) != chave]
    if len(restantes) == len(itens):
        return False
    _gravar(restantes, escopo)
    return True


def substituir(itens, escopo="global"):
    """Substitui a lista inteira de preferencias (edicao manual na aba Memorias)."""
    return _gravar(itens, _escopo(escopo))


def _sem_acentos(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto or ""))
                   if not unicodedata.combining(c)).lower()


def _areas_mencionadas(itens, mensagem, limite=6):
    """Areas cujo assunto a mensagem da rodada menciona pelo nome."""
    texto = _sem_acentos(mensagem)
    if not texto.strip():
        return []
    achadas = []
    for item in itens:
        frase = _sem_acentos(str(item.get("area") or "").replace("-", " "))
        palavras = [p for p in frase.split() if len(p) >= 4]
        if not palavras:
            continue
        casa = frase in texto
        if not casa and len(palavras) == 1:
            casa = len(palavras[0]) >= 5 and palavras[0] in texto
        if not casa and len(palavras) > 1:
            casa = all(p in texto for p in palavras)
        if casa:
            achadas.append(item)
    return achadas[:limite]


def _linhas_do_indice(itens):
    linhas = []
    for categoria, lista in areas_por_categoria(itens):
        linhas.append(f"[{categoria}]")
        for item in lista:
            linhas.append(f"- {item.get('area')} · {titulo_de(item)}")
    return linhas


def _detalhe_de(itens, mensagem):
    detalhe = []
    for item in _areas_mencionadas(itens, mensagem):
        texto = str(item.get("texto") or "").strip()
        if len(texto) > 900:
            texto = texto[:900].rstrip() + "..."
        detalhe.append(f"- {item.get('area')}: {texto}")
    return detalhe


def bloco(mensagem="", incluir_global=True, incluir_projeto=True):
    """Indice das preferencias para o prompt; o texto de cada area vai por ferramenta.

    O indice custa uma linha por area: o texto completo (dezenas de milhares de
    caracteres) ficaria em todas as chamadas. Quando a mensagem cita o assunto de
    uma area, o texto dela entra em DETALHE no fim do bloco. As globais entram
    sempre; as do projeto entram quando ha projeto aberto e tem item.
    """
    globais = carregar("global")["itens"] if incluir_global else []
    do_projeto = carregar("projeto")["itens"] if incluir_projeto else []
    if not globais and not do_projeto:
        return ""
    saida = []
    if globais:
        saida += [
            "=== PREFERENCIAS DO USUARIO (indice; so o que vale em qualquer projeto) ===",
            "Aplique-as SEM esperar que ele as repita. Regra que so vale num dominio ou "
            "projeto (jogo, site, publicacao, ferramenta) vive numa SKILL, nunca aqui. "
            "Texto de uma area: tool_gerenciar_preferencias(acao='ler', area='<area>').",
            *_linhas_do_indice(globais),
        ]
    if do_projeto:
        if saida:
            saida.append("")
        saida += [
            "=== PREFERENCIAS DO PROJETO (indice; so valem neste projeto aberto) ===",
            *_linhas_do_indice(do_projeto),
        ]
    detalhe = _detalhe_de(globais, mensagem) + _detalhe_de(do_projeto, mensagem)
    if detalhe:
        saida.append("")
        saida.append("DETALHE (areas que esta mensagem menciona):")
        saida.extend(detalhe)
    saida.append("(Ao perceber uma preferencia nova - ou quando ele corrigir o que fiz - "
                 "registe-a na mesma rodada com tool_gerenciar_preferencias(acao='escrever'); "
                 "use escopo='projeto' para o que so vale neste projeto.)")
    return "\n".join(saida) + "\n"


def tamanho(escopo="global"):
    itens = carregar(escopo)["itens"]
    completo = "\n".join(str(i.get("texto") or "") for i in itens)
    return {"areas": len(itens), "chars_completos": len(completo),
            "chars_compactos": len("\n".join(_linhas_do_indice(itens)))}
