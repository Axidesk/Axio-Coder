"""Ferramenta do orcamento: o teto de gasto do trabalho autonomo e o registo de cada despesa."""

from src.backend.services import orcamento
from src.backend.tools.registry import register


@register(
    "tool_gerenciar_orcamento",
    "O dinheiro do trabalho autonomo: teto do cartao, registo de cada gasto e o credito de API que resta. Use ANTES de qualquer despesa real (anuncio, dominio, assinatura) com acao='gastar' - ela RECUSA o que passa do teto. Sem teto definido, nenhum gasto passa. acao='saldo' mede o credito de API ao vivo. LEIA O MANUAL: tool_manual('tool_gerenciar_orcamento').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "ver | definir | gastar | listar | saldo",
            "enum": ["ver", "definir", "gastar", "listar", "saldo"],
            "padrao": "ver",
        },
        "valor": {
            "tipo": "STRING",
            "desc": "O valor em EUR: o teto (acao='definir') ou o que se vai gastar (acao='gastar'). Aceita '12,50'.",
            "padrao": "",
        },
        "motivo": {
            "tipo": "STRING",
            "desc": "Obrigatorio ao gastar: o que se compra e por que. E por ele que o dono audita o extrato.",
            "padrao": "",
        },
        "categoria": {
            "tipo": "STRING",
            "desc": "Rótulo livre para agrupar ('publicidade', 'api', 'dominio', 'ferramenta').",
            "padrao": "",
        },
    },
)
def tool_gerenciar_orcamento(acao="ver", valor="", motivo="", categoria=""):
    acao = (acao or "ver").strip().lower()
    if acao == "definir":
        resultado = orcamento.definir_teto(valor)
        if not resultado.get("ok"):
            return "Nao defini nada: " + str(resultado.get("erro") or "valor invalido.")
        return (f"Teto fixado em {orcamento.dinheiro(resultado.get('teto'))}. "
                f"Gasto ate agora: {orcamento.dinheiro(resultado.get('gasto'))}. "
                f"Resta: {orcamento.dinheiro(resultado.get('resta'))}.")
    if acao == "gastar":
        resultado = orcamento.registar(valor, motivo, categoria)
        if not resultado.get("ok"):
            return str(resultado.get("erro") or "Nao registei o gasto.")
        lancamento = resultado.get("lancamento") or {}
        resto = (f"Resta {orcamento.dinheiro(resultado.get('resta'))} "
                 f"de {orcamento.dinheiro(orcamento.retrato().get('teto'))}.")
        if resultado.get("fora_do_cartao"):
            resto = ("Isto e custo de operacao (credito de API), nao sai do cartao: "
                     + resto)
        return (f"Autorizado: {orcamento.dinheiro(lancamento.get('valor'))} em "
                f"'{lancamento.get('motivo', '')}' [{lancamento.get('categoria', 'geral')}]. "
                + resto)
    if acao == "saldo":
        saldo = orcamento.saldo_api(recarregar=True)
        if not saldo.get("ok"):
            return str(saldo.get("erro") or "Nao consegui medir o credito de API.")
        gasto = saldo.get("gasto_desde")
        travessia = ""
        if gasto is not None:
            travessia = (f" Desde a leitura anterior ({saldo.get('anterior'):.2f} em "
                         f"{saldo.get('anterior_em', '?')}): {gasto:.2f} {saldo.get('moeda')}.")
        return (f"Credito de API: {saldo.get('saldo'):.2f} {saldo.get('moeda')} "
                f"(oferta {saldo.get('ofertado'):.2f}, carregado {saldo.get('carregado'):.2f}) "
                f"- lido {saldo.get('lido_em')}."
                + travessia + " "
                + ("Conta ativa." if saldo.get("disponivel") else "ATENCAO: a conta responde indisponivel."))
    if acao == "listar":
        retrato = orcamento.retrato()
        lancamentos = retrato.get("lancamentos") or []
        if not lancamentos:
            return "Nenhum gasto registado."
        linhas = [f"{len(lancamentos)} lancamento(s):", ""]
        for lancamento in lancamentos:
            linhas.append(
                f"  {lancamento.get('quando', '')}  {orcamento.dinheiro(lancamento.get('valor'))}"
                f"  [{lancamento.get('categoria', 'geral')}]  {lancamento.get('motivo', '')}"
            )
        return "\n".join(linhas)
    return orcamento.texto_do_retrato()
