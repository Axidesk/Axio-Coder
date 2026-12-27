import argparse
import json
import os
import re
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from src.backend.ai import instructions as _inst
from src.backend.ai import loop
from src.backend.ai.base import converter_schema_google_para_openai
from src.backend.ai.deepseek import get_deepseek_client
from src.backend.ai.turno import config_do_turno
from src.backend.state import estado
from src.backend.tools import registry
from src.backend.tools.web import busca_configurada

MODELO = "deepseek-flash"

FERRAMENTAS_QUENTES = [
    "tool_listar_pasta",
    "tool_ler_arquivo",
    "tool_pesquisar_no_projeto",
    "tool_localizar_arquivos",
    "tool_salvar_arquivo",
    "tool_substituir_texto",
    "tool_executar_python",
    "tool_buscar_web",
]

AVISO_DEFERIDO = (
    "\n\n=== FERRAMENTAS ADICIONAIS ===\n"
    "A lista de ferramentas acima e so a das mais usadas. Ha muitas outras que podes encontrar com "
    "tool_buscar_ferramenta: arquivos e codigo (editar, mover, auditar, similaridade, linter), "
    "processos e janelas do Windows, preview do navegador, imagens e videos (gerar, ver, medir, OCR), "
    "web (buscar, baixar, publicar), git, memoria/cofre/plano, MCP e agentes, projeto nativo, ambiente.\n"
    "Quando a ferramenta necessaria nao estiver na lista acima, chame tool_buscar_ferramenta com o "
    "termo do que queres fazer; as encontradas ficam disponiveis para uso.\n"
)


def _ferramentas_openai(declaracoes):
    return [
        {
            "type": "function",
            "function": {
                "name": f.name,
                "description": f.description or "",
                "parameters": converter_schema_google_para_openai(getattr(f, "parameters", None)),
            },
        }
        for f in declaracoes
    ]


def _chamar(cliente, sistema, ferramentas, pergunta, tentativas=3):
    mensagens = [{"role": "system", "content": sistema}, {"role": "user", "content": pergunta}]
    return _chamar_mensagens(cliente, mensagens, ferramentas, tentativas)


def _chamar_mensagens(cliente, mensagens, ferramentas, tentativas=3):
    ultimo = None
    for n in range(tentativas):
        try:
            return cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=ferramentas, temperature=0), None
        except Exception as erro:
            ultimo = erro
            time.sleep(2 + 3 * n)
    return None, ultimo


def _uso(resposta):
    u = getattr(resposta, "usage", None)
    if u is None:
        return {}
    return {
        "entrada": getattr(u, "prompt_tokens", 0) or 0,
        "saida": getattr(u, "completion_tokens", 0) or 0,
        "cache_hit": getattr(u, "prompt_cache_hit_tokens", 0) or 0,
        "cache_miss": getattr(u, "prompt_cache_miss_tokens", 0) or 0,
    }


def _ler_chamadas(mensagem):
    chamadas = []
    for tc in (getattr(mensagem, "tool_calls", None) or []):
        try:
            args = json.loads(tc.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        chamadas.append((tc.function.name, args))
    return chamadas


_PALAVRAS_PARADAS = {
    "que", "com", "para", "uma", "dos", "das", "por", "mais", "como", "meu", "minha", "seu", "sua",
    "num", "numa", "tem", "sao", "esta", "este", "isso", "isto", "voce", "quero", "preciso", "faz",
    "faca", "ja", "no", "na", "nos", "nas", "os", "as", "um", "em", "do", "da", "de", "ou", "se",
    "ao", "a", "o", "e", "pra", "me", "mim", "so", "sobre", "pelo", "pela",
    "quais", "qual", "onde", "existe", "existem", "coisa", "coisas", "pode", "posso", "favor",
}


def _normalizar_busca(texto):
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _tokens_busca(texto):
    return [
        t for t in re.findall(r"[a-z0-9]+", _normalizar_busca(texto))
        if len(t) >= 3 and t not in _PALAVRAS_PARADAS
    ]


def _casa(a, b):
    if a == b:
        return True
    if len(a) < 4 or len(b) < 4:
        return False
    return a.startswith(b) or b.startswith(a)


def _pontuar_ferramenta(declaracao, consulta):
    nome = _tokens_busca(declaracao.name.replace("_", " "))
    descricao = _tokens_busca(declaracao.description or "")
    pontos = 0
    for p in consulta:
        if any(_casa(p, w) for w in nome):
            pontos += 4
        achados = sum(1 for w in descricao if _casa(p, w))
        if achados:
            pontos += min(achados, 3)
    return pontos


def _buscar_ferramentas(declaracoes, termo, limite=6):
    consulta = _tokens_busca(termo)
    if not consulta:
        return []
    pontuadas = [
        (p, d)
        for p, d in ((_pontuar_ferramenta(d, consulta), d) for d in declaracoes)
        if p > 0
    ]
    pontuadas.sort(key=lambda par: -par[0])
    return [d for _, d in pontuadas[:limite]]


def _ferramenta_busca_openai():
    return {
        "type": "function",
        "function": {
            "name": "tool_buscar_ferramenta",
            "description": "Procura ferramentas pelo que se quer fazer e devolve ate 6 definicoes encontradas. Use quando a ferramenta necessaria nao estiver na lista; depois chame a ferramenta encontrada.",
            "parameters": {
                "type": "object",
                "properties": {
                    "termo": {"type": "string", "description": "O que se quer fazer, em palavras (ex: 'medir video', 'gerar imagem', 'cofre')"},
                },
                "required": ["termo"],
            },
        },
    }


def _mensagem_assistente(mensagem):
    extra = getattr(mensagem, "model_extra", None) or {}
    dados = {
        "role": "assistant",
        "content": getattr(mensagem, "content", "") or "",
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in (getattr(mensagem, "tool_calls", None) or [])
        ],
    }
    raciocinio = extra.get("reasoning_content")
    if raciocinio:
        dados["reasoning_content"] = raciocinio
    return dados


def _somar_uso(acumulado, novo):
    soma = dict(acumulado or {})
    for chave in ("entrada", "saida", "cache_hit", "cache_miss"):
        soma[chave] = soma.get(chave, 0) + (novo or {}).get(chave, 0)
    return soma


def _parametros(nome):
    return registry.TOOL_REGISTRY.get(nome, {}).get("params") or {}


def _faltam_obrigatorios(nome, args):
    return [p for p, meta in _parametros(nome).items()
            if meta.get("obrig") and (p not in args or args[p] in (None, ""))]


def _enums_invalidos(nome, args):
    errados = []
    for p, meta in _parametros(nome).items():
        opcoes = meta.get("enum")
        if opcoes and p in args and args[p] not in opcoes:
            errados.append(p)
    return errados


def _avaliar(caso, chamadas):
    if caso.get("sem_ferramenta"):
        acertou = not chamadas
        return {
            "acerto_ferramenta": acertou,
            "acerto_argumentos": acertou,
            "acerto_total": acertou,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "" if acertou else "chamou ferramenta sem precisar",
            "obtida": chamadas[0][0] if chamadas else "",
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    if not chamadas:
        return {
            "acerto_ferramenta": False,
            "acerto_argumentos": False,
            "acerto_total": False,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "respondeu sem chamar ferramenta",
            "obtida": "",
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    nome, args = chamadas[0]
    esperadas = caso.get("esperada") or []
    via_manual = nome == "tool_manual" and str(args.get("nome", "")) in esperadas
    via_preparo = nome in (caso.get("preparo") or [])
    acertou = nome in esperadas or via_manual or via_preparo
    if not acertou:
        return {
            "acerto_ferramenta": False,
            "acerto_argumentos": False,
            "acerto_total": False,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "ferramenta errada",
            "obtida": nome,
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    base = str(args.get("nome")) if via_manual else nome
    faltam = [] if via_manual else _faltam_obrigatorios(base, args)
    desconhecidos = [] if via_manual else [x[0] for x in registry.argumentos_desconhecidos(_parametros(base), args)]
    invalidos = [] if via_manual else _enums_invalidos(base, args)
    total = not faltam and not desconhecidos and not invalidos
    return {
        "acerto_ferramenta": True,
        "acerto_argumentos": total,
        "acerto_total": total,
        "via_manual": via_manual,
        "via_preparo": via_preparo,
        "motivo": "" if total else "argumentos incorretos",
        "obtida": nome,
        "faltam": faltam,
        "desconhecidos": desconhecidos,
        "enum_invalido": invalidos,
    }


def _neutralizar_blocos_da_sessao():
    _inst._bloco_plano = lambda: ""
    _inst._bloco_pendencias = lambda: ""
    _inst._bloco_modo_persistente = lambda: ""
    _inst._bloco_sessao = lambda: ""
    _inst.bloco_atrito = lambda: ""


def _resultado_erro(cabecalho, erro, uso=None, buscas=0, encontradas=None, rodadas=0, termo_busca=""):
    return dict(cabecalho, erro=str(erro), motivo="erro de API", acerto_ferramenta=False,
                acerto_argumentos=False, acerto_total=False, via_manual=False, via_preparo=False,
                obtida="", faltam=[], desconhecidos=[], enum_invalido=[], uso=uso or {}, buscas=buscas,
                encontradas=encontradas or [], argumentos={}, texto="", rodadas=rodadas,
                termo_busca=termo_busca)


def _correr(casos, workers):
    cliente = get_deepseek_client()
    estado["multi_agentes"] = True
    _neutralizar_blocos_da_sessao()
    instrucao = loop.build_system_instructions(
        "auto", "", "", "", tem_web_search=busca_configurada(), use_deepseek=True,
        mensagem_usuario="", ai_model=MODELO,
    )
    declaracoes, _config = config_do_turno(instrucao, "auto", True, MODELO)
    ferramentas = _ferramentas_openai(declaracoes)
    print(f"ferramentas visiveis: {len(declaracoes)} | instrucao: {len(instrucao)} chars | casos: {len(casos)}")

    def um(caso):
        cabecalho = {
            "id": caso["id"], "pergunta": caso["pergunta"], "esperada": caso.get("esperada") or [],
            "sem_ferramenta": bool(caso.get("sem_ferramenta")),
        }
        resposta, erro = _chamar(cliente, instrucao, ferramentas, caso["pergunta"])
        if erro is not None:
            return _resultado_erro(cabecalho, erro)
        mensagem = resposta.choices[0].message
        chamadas = _ler_chamadas(mensagem)
        resultado = _avaliar(caso, chamadas)
        resultado.update({
            "id": caso["id"],
            "pergunta": caso["pergunta"],
            "esperada": caso.get("esperada") or [],
            "sem_ferramenta": bool(caso.get("sem_ferramenta")),
            "argumentos": chamadas[0][1] if chamadas else {},
            "texto": (getattr(mensagem, "content", "") or "")[:200],
            "uso": _uso(resposta),
        })
        return resultado

    resultados = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(um, casos):
            resultados.append(r)
            marca = "OK " if r["acerto_total"] else ("~  " if r["acerto_ferramenta"] else "ERR")
            print(f"{marca} {r['id']}: pediu={r['obtida'] or '-'} esperado={','.join(r['esperada']) or 'nenhuma'} {r['motivo']}", flush=True)
    return resultados, len(declaracoes)


def _resumir(resultados):
    validos = [r for r in resultados if r.get("motivo") != "erro de API"]
    com = [r for r in validos if not r["sem_ferramenta"]]
    sem = [r for r in validos if r["sem_ferramenta"]]
    acertos_ferramenta = sum(1 for r in com if r["acerto_ferramenta"])
    acertos_argumentos = sum(1 for r in com if r["acerto_argumentos"])
    acertos_totais = sum(1 for r in com if r["acerto_total"])
    via_manual = sum(1 for r in com if r["via_manual"])
    sem_acerto = sum(1 for r in sem if r["acerto_total"])
    return {
        "casos": len(resultados),
        "erros_de_api": len(resultados) - len(validos),
        "com_ferramenta": len(com),
        "acerto_ferramenta": acertos_ferramenta,
        "taxa_acerto_ferramenta": round(100.0 * acertos_ferramenta / len(com), 1) if com else 0,
        "acerto_argumentos": acertos_argumentos,
        "taxa_acerto_argumentos": round(100.0 * acertos_argumentos / len(com), 1) if com else 0,
        "acerto_total": acertos_totais,
        "taxa_acerto_total": round(100.0 * acertos_totais / len(com), 1) if com else 0,
        "via_manual": via_manual,
        "via_preparo": sum(1 for r in com if r.get("via_preparo")),
        "sem_ferramenta": len(sem),
        "acerto_sem_ferramenta": sem_acerto,
        "entrada_total": sum((r.get("uso") or {}).get("entrada", 0) for r in resultados),
        "saida_total": sum((r.get("uso") or {}).get("saida", 0) for r in resultados),
        "cache_hit_total": sum((r.get("uso") or {}).get("cache_hit", 0) for r in resultados),
        "cache_miss_total": sum((r.get("uso") or {}).get("cache_miss", 0) for r in resultados),
    }


def _correr_deferido(casos, workers, quentes):
    cliente = get_deepseek_client()
    estado["multi_agentes"] = True
    _neutralizar_blocos_da_sessao()
    instrucao = loop.build_system_instructions(
        "auto", "", "", "", tem_web_search=busca_configurada(), use_deepseek=True,
        mensagem_usuario="", ai_model=MODELO,
    )
    declaracoes, _config = config_do_turno(instrucao, "auto", True, MODELO)
    por_nome = {d.name: d for d in declaracoes}
    quentes_decl = [por_nome[n] for n in quentes if n in por_nome]
    quentes_oai = _ferramentas_openai(quentes_decl)
    busca_oai = _ferramenta_busca_openai()
    nomes_quentes = {q.name for q in quentes_decl}
    candidatas = [d for d in declaracoes if d.name not in nomes_quentes]
    instrucao = instrucao + AVISO_DEFERIDO
    print(f"deferido: quentes={len(quentes_decl)} de {len(declaracoes)} | instrucao={len(instrucao)} chars | casos: {len(casos)}")

    def um(caso):
        cabecalho = {
            "id": caso["id"], "pergunta": caso["pergunta"], "esperada": caso.get("esperada") or [],
            "sem_ferramenta": bool(caso.get("sem_ferramenta")),
        }
        mensagens = [{"role": "system", "content": instrucao}, {"role": "user", "content": caso["pergunta"]}]
        ferramentas = quentes_oai + [busca_oai]
        uso = {}
        buscas = 0
        termo_busca = ""
        encontradas = []
        decididas = []
        texto = ""
        rodadas = 0
        for _ in range(4):
            rodadas += 1
            resposta, erro = _chamar_mensagens(cliente, mensagens, ferramentas)
            if erro is not None:
                return _resultado_erro(cabecalho, erro, uso=uso, buscas=buscas,
                                       encontradas=encontradas, rodadas=rodadas, termo_busca=termo_busca)
            uso = _somar_uso(uso, _uso(resposta))
            mensagem = resposta.choices[0].message
            chamadas = _ler_chamadas(mensagem)
            texto = getattr(mensagem, "content", "") or ""
            de_busca = [args for nome, args in chamadas if nome == "tool_buscar_ferramenta"]
            if not chamadas or not de_busca:
                decididas = chamadas
                break
            mensagens.append(_mensagem_assistente(mensagem))
            novas = []
            for tc in (mensagem.tool_calls or []):
                if tc.function.name != "tool_buscar_ferramenta":
                    mensagens.append({"role": "tool", "tool_call_id": tc.id, "content": "nao executada neste teste"})
                    continue
                buscas += 1
                try:
                    args_tc = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args_tc = {}
                termo = str(args_tc.get("termo") or args_tc.get("query") or args_tc.get("consulta") or "")
                if not termo_busca:
                    termo_busca = termo
                achadas = _buscar_ferramentas(candidatas, termo, limite=6)
                for d in achadas:
                    if d.name not in encontradas:
                        encontradas.append(d.name)
                        novas.append(d)
                lista = [d.name for d in achadas] or ["nenhuma"]
                mensagens.append({
                    "role": "tool", "tool_call_id": tc.id,
                    "content": "Ferramentas encontradas: " + ", ".join(lista)
                               + ". As definicoes abaixo ja estao disponiveis; chame a ferramenta certa agora.",
                })
            ferramentas = ferramentas + _ferramentas_openai(novas)
        else:
            ultimas = _ler_chamadas(mensagem)
            decididas = [c for c in ultimas if c[0] != "tool_buscar_ferramenta"] or ultimas
        resultado = _avaliar(caso, decididas)
        if caso.get("sem_ferramenta") and buscas:
            resultado.update(acerto_ferramenta=False, acerto_argumentos=False, acerto_total=False,
                             motivo="chamou busca sem precisar", obtida="tool_buscar_ferramenta")
        resultado.update(cabecalho)
        resultado.update({
            "argumentos": decididas[0][1] if decididas else {},
            "texto": texto[:200],
            "buscas": buscas,
            "termo_busca": termo_busca,
            "encontradas": encontradas,
            "rodadas": rodadas,
            "uso": uso,
        })
        return resultado

    resultados = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(um, casos):
            resultados.append(r)
            marca = "OK " if r["acerto_total"] else ("~  " if r["acerto_ferramenta"] else "ERR")
            marca_busca = f" busca[{','.join(r.get('encontradas') or [])}]" if r.get("buscas") else ""
            print(f"{marca} {r['id']}: pediu={r['obtida'] or '-'} esperado={','.join(r['esperada']) or 'nenhuma'} {r['motivo']}{marca_busca}", flush=True)
    return resultados, len(quentes_decl)


def _resumir_deferido(resultados):
    resumo = _resumir(resultados)
    validos = [r for r in resultados if r.get("motivo") != "erro de API"]
    com = [r for r in validos if not r["sem_ferramenta"]]
    buscaram = [r for r in com if r.get("buscas")]
    resumo.update({
        "buscas": len(buscaram),
        "acerto_apos_busca": sum(1 for r in buscaram if r["acerto_total"]),
        "acerto_de_primeira": sum(1 for r in com if not r.get("buscas") and r["acerto_total"]),
        "rodadas_total": sum(r.get("rodadas", 0) for r in resultados),
    })
    return resumo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--casos", default=os.path.join("scripts", "tarefas_das_ferramentas.json"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limite", type=int, default=0)
    parser.add_argument("--ids", default="")
    parser.add_argument("--saida", default="")
    parser.add_argument("--deferido", action="store_true")
    parser.add_argument("--quentes", default=",".join(FERRAMENTAS_QUENTES))
    args = parser.parse_args()

    with open(args.casos, "r", encoding="utf-8") as f:
        casos = json.load(f)
    if args.limite:
        casos = casos[:args.limite]
    if args.ids:
        queridos = {x.strip() for x in args.ids.split(",") if x.strip()}
        casos = [c for c in casos if c.get("id") in queridos]

    if args.deferido:
        quentes = [x.strip() for x in args.quentes.split(",") if x.strip()]
        resultados, visiveis = _correr_deferido(casos, args.workers, quentes)
        resumo = _resumir_deferido(resultados)
    else:
        resultados, visiveis = _correr(casos, args.workers)
        resumo = _resumir(resultados)
    resumo["ferramentas_visiveis"] = visiveis
    resumo["entrada_media_por_caso"] = int(resumo["entrada_total"] / resumo["casos"]) if resumo["casos"] else 0

    saida = args.saida or os.path.join(
        "gerados", "coder", "relatorios", time.strftime("avaliar_ferramentas_%Y%m%d_%H%M%S.json")
    )
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"resumo": resumo, "resultados": resultados}, f, ensure_ascii=False, indent=2)

    print()
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    print(f"relatorio: {saida}")


if __name__ == "__main__":
    main()
