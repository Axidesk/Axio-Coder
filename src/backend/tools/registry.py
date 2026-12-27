"""Registro central das ferramentas do agente (padrao Registry / Open-Closed).

Cada tool declara-se junto do proprio codigo, no modulo onde vive:

    @register(
        "tool_ler_arquivo",
        "Le o conteudo completo do arquivo.",
        {"caminho_relativo": {"tipo": "STRING", "obrig": True, "padrao": ""}},
    )
    def tool_ler_arquivo(caminho_relativo):
        ...

O decorador guarda handler + descricao + esquema em TOOL_REGISTRY, e dai saem as
duas pontas que antes viviam (e se desalinhavam) dentro do ai/loop.py:

  * build_function_declarations(types, ...) - a lista de FunctionDeclaration que o
    modelo ve, ja filtrada pela disponibilidade de cada tool;
  * dispatch(nome, args) - chama o handler com os parametros declarados, aplicando
    o 'padrao' de cada um quando o modelo o omite.

Chaves de cada parametro:
  tipo   -> STRING | INTEGER | NUMBER | BOOLEAN (coage o valor antes de chamar)
  desc   -> descricao mostrada ao modelo (opcional)
  enum   -> valores aceitos (opcional)
  obrig  -> entra no 'required' do esquema
  padrao -> valor, ou callable(args), usado quando o modelo omite o parametro

Disponibilidade ('disponivel'):
  sempre | edicao (todas as de edicao: modo != 'guided') | semi (so no modo
  semi-automatico) | web (exige um provedor de busca configurado e DeepSeek).

Adicionar uma ferramenta passou a ser: 1 funcao no modulo dela + este decorador
acima dela.
"""
import difflib
import importlib
import os
import threading
import time
import traceback

from src.backend.ai import territorio
from src.backend.services.transferencia import duracao_texto
from src.backend.state import (chave_do_workspace, emit_event, estado, ligar_area_da_thread,
                               no_diretorio_do_axio, set_turn_id, turn_id_atual)

TOOL_REGISTRY = {}

_DISPONIBILIDADES = ("sempre", "edicao", "semi", "web", "computer")

_VIGIA_SEGUNDOS = 15
_VIGIA_AVISO = 120

_COLISOES = []


def _origem(fn):
    return f"{getattr(fn, '__module__', '?')}.{getattr(fn, '__qualname__', '?')}"


def register(nome, descricao, params=None, disponivel="sempre", familia=None):
    """Registra a ferramenta decorada. `params` None = declaracao sem parametros.

    `disponivel` aceita tambem uma funcao sem argumentos, para a ferramenta
    existir no prompt so quando o estado do turno a justifica (ex: multiagentes
    ligado). E avaliada em cada montagem das declaracoes.
    """
    if not callable(disponivel) and disponivel not in _DISPONIBILIDADES:
        raise ValueError(f"disponibilidade invalida: {disponivel!r} (use {_DISPONIBILIDADES})")

    def decorator(fn):
        anterior = TOOL_REGISTRY.get(nome)
        if anterior is not None and anterior["handler"] is not fn:
            _COLISOES.append((nome, _origem(anterior["handler"]), _origem(fn)))
        TOOL_REGISTRY[nome] = {
            "handler": fn,
            "descricao": descricao,
            "params": params,
            "disponivel": disponivel,
            "familia": familia,
        }
        return fn

    return decorator


def tool_names():
    return list(TOOL_REGISTRY.keys())


def collisions():
    """Nomes registados por dois handlers diferentes (o segundo sobrescreveu o primeiro)."""
    return list(_COLISOES)


TETO_DESCRICAO_COM_MANUAL = 600
TETO_DESCRICAO_SEM_MANUAL = 600
TETO_DESCRICAO_PARAMETROS = 2500
LIMITE_DESCRICAO_SEM_MANUAL = 450


def _pasta_dos_manuais():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "manuais")


def peso_das_descricoes():
    """Quanto cada ferramenta ocupa no prompt e quais passaram do teto.

    Uma descricao gorda custa em TODA chamada e nao aparece como defeito em sitio
    nenhum: sem este medidor ela volta a crescer calada, como ja cresceu ate 1086
    caracteres numa ferramenta so. O que passa do teto mora no manual.
    """
    pasta = _pasta_dos_manuais()
    itens = []
    for nome, entry in TOOL_REGISTRY.items():
        descricao = entry.get("descricao") or ""
        parametros = sum(
            len((meta or {}).get("desc") or "")
            for meta in (entry.get("params") or {}).values()
        )
        tem_manual = os.path.isfile(os.path.join(pasta, nome + ".md"))
        teto = TETO_DESCRICAO_COM_MANUAL if tem_manual else TETO_DESCRICAO_SEM_MANUAL
        itens.append(
            {
                "nome": nome,
                "descricao": len(descricao),
                "parametros": parametros,
                "total": len(descricao) + parametros,
                "manual": tem_manual,
                "teto": teto,
                "acima": len(descricao) > teto or parametros > TETO_DESCRICAO_PARAMETROS,
            }
        )
    itens.sort(key=lambda item: -item["total"])
    return {
        "ferramentas": len(itens),
        "descricoes": sum(item["descricao"] for item in itens),
        "parametros": sum(item["parametros"] for item in itens),
        "acima_do_teto": [item for item in itens if item["acima"]],
        "maiores": itens[:5],
        "sem_manual_gordas": [
            {"nome": item["nome"], "descricao": item["descricao"]}
            for item in itens
            if not item["manual"] and item["descricao"] > LIMITE_DESCRICAO_SEM_MANUAL
        ],
    }


_PALAVRAS_DA_FAMILIA = {
    "tibia": ("tibia",),
    "unreal": ("unreal",),
}

_MARCAS_DA_FAMILIA = {
    "tibia": (".otbm", ".mon"),
    "unreal": (".uproject",),
}

_PASTAS_SEM_VARRER = {
    "node_modules", ".venv", "venv", ".git", "build", "dist", "target",
    "obj", "bin", "intermediate", "saved", "gerados", "__pycache__",
}

_CACHE_DA_FAMILIA = {}


def _tem_marca_de_familia(raiz, extensoes):
    if not raiz or not extensoes:
        return False
    raiz = os.path.abspath(raiz)
    niveis = raiz.rstrip("\\/").count(os.sep)
    vistos = 0
    for base, pastas, arquivos in os.walk(raiz):
        if base.rstrip("\\/").count(os.sep) - niveis >= 4:
            pastas[:] = []
            continue
        pastas[:] = [p for p in pastas
                     if p.lower() not in _PASTAS_SEM_VARRER and not p.startswith(".")]
        for nome in arquivos:
            vistos += 1
            if nome.lower().endswith(extensoes):
                return True
        if vistos >= 3000:
            break
    return False


def _familia_ativa(familia):
    if not familia:
        return True
    foco = str(estado.get("projeto_material") or "").strip().lower()
    raiz = estado.get("pasta_raiz", "") or ""
    chave = (familia, foco, raiz)
    if chave in _CACHE_DA_FAMILIA:
        return _CACHE_DA_FAMILIA[chave]
    pasta = os.path.basename(os.path.normpath(raiz)).lower() if raiz else ""
    palavras = _PALAVRAS_DA_FAMILIA.get(familia, (familia,))
    ativa = any(p in foco or p in pasta for p in palavras)
    if not ativa and raiz and not no_diretorio_do_axio():
        ativa = _tem_marca_de_familia(raiz, _MARCAS_DA_FAMILIA.get(familia, ()))
    _CACHE_DA_FAMILIA[chave] = ativa
    return ativa


def familias_ativas():
    return [f for f in _PALAVRAS_DA_FAMILIA if _familia_ativa(f)]


def _disponivel_agora(disponivel, modo, use_deepseek, web_ok, ai_model):
    if callable(disponivel):
        try:
            return bool(disponivel())
        except Exception:
            return False
    if disponivel == "sempre":
        return True
    if disponivel == "edicao":
        return modo != "guided"
    if disponivel == "semi":
        return modo == "semi"
    if disponivel == "computer":
        if use_deepseek:
            return ai_model != "deepseek-v4-pro"
        return ai_model == "gemini-flash"
    return bool(use_deepseek and web_ok)


def _esquema_parametro(types, meta):
    campos = {"type": getattr(types.Type, meta.get("tipo") or "STRING")}
    if meta.get("desc"):
        campos["description"] = meta["desc"]
    if meta.get("enum"):
        campos["enum"] = list(meta["enum"])
    return types.Schema(**campos)


def build_function_declarations(types, modo="auto", use_deepseek=False, web_ok=False, ai_model="gemini", todas_as_familias=False):
    """Declaracoes para o SDK, na ordem de registo, filtradas pela disponibilidade."""
    decls = []
    for nome, entry in TOOL_REGISTRY.items():
        if not _disponivel_agora(entry["disponivel"], modo, use_deepseek, web_ok, ai_model):
            continue
        if not todas_as_familias and not _familia_ativa(entry.get("familia")):
            continue
        params = entry["params"]
        if params is None:
            decls.append(types.FunctionDeclaration(name=nome, description=entry["descricao"]))
            continue
        propriedades = {
            pnome: _esquema_parametro(types, pmeta) for pnome, pmeta in params.items()
        }
        obrigatorios = [pnome for pnome, pmeta in params.items() if pmeta.get("obrig")]
        decls.append(
            types.FunctionDeclaration(
                name=nome,
                description=entry["descricao"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties=propriedades,
                    required=obrigatorios,
                ),
            )
        )
    return decls


def _coagir(tipo, valor):
    if valor is None:
        return None
    if tipo == "BOOLEAN":
        if isinstance(valor, bool):
            return valor
        return str(valor).strip().lower() in ("true", "1", "sim", "yes")
    if tipo in ("INTEGER", "NUMBER"):
        try:
            return int(valor) if tipo == "INTEGER" else float(valor)
        except (TypeError, ValueError):
            return valor
    return valor if isinstance(valor, str) else str(valor)


def resolver_kwargs(params, args):
    """kwargs finais de uma chamada: valor do modelo ou o 'padrao', ja coagido.

    Puro (nao toca no registo) para poder ser provado sem despachar nada.
    """
    kwargs = {}
    for pnome, pmeta in (params or {}).items():
        padrao = pmeta.get("padrao")
        if pnome in args:
            valor = args[pnome]
        elif callable(padrao):
            valor = padrao(args)
        else:
            valor = padrao
        kwargs[pnome] = _coagir(pmeta.get("tipo"), valor)
    return kwargs


def argumentos_desconhecidos(params, args):
    """Nomes recebidos que o esquema nao declara, cada um com o parente mais proximo."""
    conhecidos = list((params or {}).keys())
    estranhos = []
    for nome in (args or {}):
        if nome in conhecidos:
            continue
        proximo = difflib.get_close_matches(nome, conhecidos, n=1)
        estranhos.append((nome, proximo[0] if proximo else None))
    return estranhos


def _aviso_dos_desconhecidos(params, args):
    estranhos = argumentos_desconhecidos(params, args)
    if not estranhos:
        return ""
    conhecidos = list((params or {}).keys())
    lista = ", ".join(conhecidos[:10]) + ("..." if len(conhecidos) > 10 else "")
    partes = [
        f"'{nome}'" + (f" (querias '{proximo}'?)" if proximo else "")
        for nome, proximo in estranhos
    ]
    return (
        "[AVISO] A ferramenta nao aceita "
        + ", ".join(partes)
        + f". Aceita: {lista}."
    )


def _adotar_nomes(params, args):
    """Adota o nome declarado quando a diferenca e so o plural (trecho -> trechos)."""
    conhecidos = list((params or {}).keys())
    if not args or not conhecidos:
        return args
    adotados = {}
    for nome, valor in args.items():
        if nome in conhecidos:
            adotados[nome] = valor
            continue
        raiz = nome.rstrip("s")
        gemeo = next((c for c in conhecidos if c.rstrip("s") == raiz), None)
        if gemeo and gemeo not in args and gemeo not in adotados:
            adotados[gemeo] = valor
        else:
            adotados[nome] = valor
    return adotados


def dispatch(nome, args):
    """Chama o handler registado. Devolve (resultado, conhecida)."""
    entry = TOOL_REGISTRY.get(nome)
    if entry is None:
        return None, False
    args = _adotar_nomes(entry["params"], args or {})
    bloqueio = territorio.bloqueio(nome, args)
    if bloqueio:
        return bloqueio, True
    try:
        resultado = _com_vigia(nome, entry["handler"], resolver_kwargs(entry["params"], args or {}))
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as erro:
        resultado = _texto_da_falha(nome, erro)
    aviso = _aviso_dos_desconhecidos(entry["params"], args or {})
    if aviso and isinstance(resultado, str):
        resultado = f"{aviso}\n\n{resultado}"
    return resultado, True


def _texto_da_falha(nome, erro):
    """Devolve a falha de uma ferramenta como RESULTADO, para ela nao matar o turno.

    Sem esta rede, qualquer excecao de um handler (um arquivo que nao existe, um indice
    fora da lista, uma lib que rebenta) sobe ate o loop e interrompe a rodada inteira: o
    utilizador perde o trabalho e a chamada seguinte ja nao acontece. Aqui o erro volta
    como texto, com o sitio onde rebentou, e a rodada continua.
    """
    marcas = traceback.extract_tb(erro.__traceback__)
    onde = ""
    if marcas:
        ultima = marcas[-1]
        onde = f" [em {ultima.filename}:{ultima.lineno} ({ultima.name})]"
    return (
        f"[FALHA DA FERRAMENTA] {nome}: {type(erro).__name__}: {erro}{onde}\n"
        "O turno NAO foi interrompido - este texto e o resultado da chamada. "
        "Corrija a causa (caminho errado, argumento invalido ou defeito da propria ferramenta) "
        "e repita apenas o que falhou, ou siga com o resto do trabalho."
    )


def _com_vigia(nome, handler, kwargs):
    """Corre a ferramenta com um vigia que republica o tempo decorrido na barra.

    Uma ferramenta pesada corre na linha do turno e nao devolve nada enquanto trabalha:
    sem isto a barra fica presa na frase do inicio e o turno parece congelado. O vigia
    nao interrompe a ferramenta - diz quanto tempo ela ja leva e, passado o aviso, que o
    turno pode ser parado.
    """
    parar = threading.Event()
    turno = turn_id_atual()
    origem = chave_do_workspace()
    inicio = time.monotonic()

    def bater():
        if origem:
            ligar_area_da_thread(origem)
        set_turn_id(turno)
        while not parar.wait(_VIGIA_SEGUNDOS):
            segundos = time.monotonic() - inicio
            recado = f"{nome}: ainda a trabalhar ({duracao_texto(segundos)})"
            if segundos >= _VIGIA_AVISO:
                recado += " - se nao valer a pena esperar, pare o turno"
            emit_event("executing", function=recado)

    vigia = threading.Thread(target=bater, daemon=True, name=f"vigia-{nome}")
    vigia.start()
    try:
        return handler(**kwargs)
    finally:
        parar.set()


def carregar_ferramentas_em_segundo_plano(porta=5000):
    """Importa o motor da IA - que arrasta o registo inteiro de ferramentas - so depois de o
    servidor atender. Sao ~550 modulos e ~1s de importacao que nao tem de atrasar a janela:
    quem despacha uma ferramenta e o proprio motor, logo o registo esta completo quando ele
    corre, e o primeiro turno nao paga a espera."""
    from src.backend.services.aquecimento import depois_do_arranque  # import-local: o registo nao pode depender de services no arranque

    def carregar():
        importlib.import_module("src.backend.ai.loop")

    return depois_do_arranque(porta, carregar, nome="ferramentas")
