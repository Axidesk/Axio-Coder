"""Operacao rapida no IQ Broker (trade.iqbroker.eu) pelo preview do Axio.

Em uma chamada faz o que o preview faria em 3-4: le o estado (preco/spread/saldo/
posicoes), compra, vende, fecha, troca de ativo, muda o tempo de vela / intervalo
e adiciona indicador. Usa a ponte do preview (avaliar) e cliques por JS nos
botoes React do proprio app - sem print e sem mapa.
"""

import base64
import json
import time

from src.backend.services import ponte_preview
from src.backend.services.imagem import codificar_para_envio
from src.backend.state import emit_event
from src.backend.tools.iqbroker_velas import texto_velas
from src.backend.tools.registry import register

_JS_ESTADO = r"""
(() => {
  const t = (s) => { const e = document.querySelector(s); return e ? (e.innerText || '').replace(/\s+/g, ' ').trim() : null; };
  const num = (x) => { if (!x) return null; const m = x.replace(/,/g, '').match(/\d+(\.\d+)?/); return m ? parseFloat(m[0]) : null; };
  const compra = num(t('[data-testid="buyButton"]'));
  const venda = num(t('[data-testid="sellButton"]'));
  const posTxt = [...document.querySelectorAll('[data-testid="positions-info"]')].map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim());
  const invTxt = [...document.querySelectorAll('[data-testid="investment"]')].map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim());
  const pnlTxt = [...document.querySelectorAll('[data-testid="pnl"]')].map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim());
  const ats = posTxt.map((p, i) => [p, invTxt[i], pnlTxt[i]].filter(Boolean).join(' | '));
  const fechar = [...document.querySelectorAll('button')].filter((x) => (x.innerText || '').trim() === 'Fechar').length;
  const velaEl = document.querySelector('[data-testid="chartSettings"]');
  return JSON.stringify({
    url: location.pathname,
    ativo: t('[data-testid="assetInfo-name"]'),
    compra: compra, venda: venda,
    spread: (compra != null && venda != null) ? +(compra - venda).toFixed(5) : null,
    vela: velaEl ? velaEl.innerText.trim() : null,
    intervalo: t('[data-testid="timeframe"]'),
    investimento: t('[data-testid="HeaderBalanceInvestment"]'),
    disponivel: t('[data-testid="HeaderBalanceAvailable"]'),
    pnl_total: t('[data-testid="HeaderBalancePnl"]'),
    posicoes: ats,
    fechar_botoes: fechar
  });
})()
"""


def _avaliar(js, tempo=0):
    dados, erro = ponte_preview.pedir("avaliar", js=js, tela="preview", tempo=int(tempo or 0))
    if erro:
        return None, erro
    if not dados.get("ok"):
        return None, str(dados.get("erro") or "a pagina nao respondeu")
    return dados.get("resultado"), ""


def _ler_estado(espera_max=8):
    """Le o estado; espera a pagina acabar de carregar (depois de um reinicio o traderoom ainda esta a montar)."""
    limite = time.time() + max(0, float(espera_max or 0))
    estado = None
    ultimo_erro = ""
    while True:
        resultado, erro = _avaliar(_JS_ESTADO)
        if erro:
            ultimo_erro = erro
        else:
            try:
                estado = json.loads(resultado) if isinstance(resultado, str) else resultado
            except Exception as exp:
                estado = None
                ultimo_erro = f"estado ilegivel ({exp})"
        pronto = bool(estado) and (
            estado.get("ativo") or estado.get("disponivel") or estado.get("posicoes")
            or estado.get("compra") is not None
        )
        if pronto:
            return estado, ""
        if time.time() >= limite:
            break
        time.sleep(0.5)
    if estado:
        return estado, ""
    return None, ultimo_erro


_URL_TRADEROOM = "https://trade.iqbroker.eu/traderoom"


def _no_traderoom(est):
    return "traderoom" in str((est or {}).get("url") or "").lower()


def _carregar_traderoom():
    dados, falha = ponte_preview.pedir("carregar", alvo=_URL_TRADEROOM)
    if falha or not (dados or {}).get("ok"):
        return falha or (dados or {}).get("erro") or "sem resposta"
    return ""


def _garantir_traderoom(espera=8):
    """Le o estado e, se o preview estiver sem pagina ou noutra pagina do IQ Broker, abre o traderoom de volta."""
    est, erro = _ler_estado(espera_max=espera)
    if erro:
        if "pagina no preview" not in erro.lower():
            return None, erro
        falha = _carregar_traderoom()
        if falha:
            return None, f"o preview estava sem pagina e nao abriu o traderoom: {falha}"
        est, erro = _ler_estado(espera_max=12)
        if erro:
            return None, erro
        return est, ""
    if est.get("ativo") or est.get("compra") is not None or _no_traderoom(est):
        return est, ""
    falha = _carregar_traderoom()
    if falha:
        return est, (f"o preview esta em {est.get('url')} (fora do traderoom) e nao abriu o traderoom: {falha}")
    time.sleep(1.0)
    est2, erro2 = _ler_estado(espera_max=10)
    if erro2:
        return None, erro2
    return est2, ""


def _texto_estado(est):
    linhas = []
    preco = ""
    if est.get("compra") is not None and est.get("venda") is not None:
        preco = f" | compra {est['compra']} | venda {est['venda']} | spread {est.get('spread')}"
    linhas.append(f"IQ Broker ({est.get('url')}) | {est.get('ativo') or 'sem ativo'}{preco}")
    if not est.get("ativo"):
        linhas.append("NOTA: a pagina nao mostrou ativo/precos - se nao for o traderoom, "
                      "confirme com capturar=True antes de concluir que nao ha posicao.")
    linhas.append(
        f"vela {est.get('vela') or '-'} | intervalo {est.get('intervalo') or '-'} | "
        f"{est.get('investimento') or '-'} | {est.get('disponivel') or '-'}"
    )
    if est.get("pnl_total"):
        linhas.append(f"lucros/perdas: {est['pnl_total']}")
    pos = est.get("posicoes") or []
    linhas.append("posicoes: " + (" | ".join(pos) if pos else "nenhuma"))
    return "\n".join(linhas)


def _clicar_js(expr):
    """Corre uma expressao JS que faz .click() num elemento; devolve o texto do resultado."""
    js = "(() => { try { " + expr + " } catch (e) { return 'ERRO JS: ' + e.message; } })()"
    resultado, erro = _avaliar(js)
    if erro:
        return "", erro
    return (resultado if isinstance(resultado, str) else json.dumps(resultado)), ""


def _set_input_js(valor, indice):
    return (
        "(() => {"
        " const ins = [...document.querySelectorAll('[data-testid=\"inputValue-input\"]')].filter(e => e.offsetParent !== null);"
        f" const el = ins[{indice}];"
        " if (!el) return 'sem input ' + " + str(indice) + ";"
        " const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;"
        f" s.call(el, {json.dumps(str(valor))});"
        " el.dispatchEvent(new Event('input', {bubbles: true}));"
        " el.dispatchEvent(new Event('change', {bubbles: true}));"
        " return el.value;"
        " })()"
    )


def _marcar_tpsl(campo):
    return _clicar_js(
        "const raiz = document.querySelector('[data-testid=\"TpslConfigurator-" + campo + "\"]');"
        "if (!raiz) return 'sem TpslConfigurator-" + campo + "';"
        "const cb = raiz.querySelector('input[type=\"checkbox\"]');"
        "if (cb && !cb.checked) cb.click();"
        "return 'ok';"
    )


def _escrever_tpsl(campo, valor):
    return _avaliar(
        "(() => { try {"
        " const raiz = document.querySelector('[data-testid=\"TpslConfigurator-" + campo + "\"]');"
        " if (!raiz) return 'sem TpslConfigurator-" + campo + "';"
        " const el = raiz.querySelector('[data-testid=\"valueInput-input\"]');"
        " if (!el) return 'sem input de " + campo + "';"
        " const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;"
        f" s.call(el, {json.dumps(str(valor))});"
        " el.dispatchEvent(new Event('input', {bubbles: true}));"
        " el.dispatchEvent(new Event('change', {bubbles: true}));"
        " const d = raiz.querySelector('[data-testid=\"valueInput-description\"]');"
        " return (el.value || '') + (d && d.innerText ? ' :: ' + d.innerText.replace(/\\s+/g, ' ') : '');"
        " } catch (e) { return 'ERRO JS: ' + e.message; } })()"
    )


_JS_EDITAR_POSICAO = r"""
(() => {
  const form = document.querySelector('[data-testid="EditMarginalPositionForm"]');
  if (!form) return JSON.stringify({erro: 'sem formulario de edicao'});
  const campo = (nome) => {
    const r = form.querySelector('[data-testid="TpslConfigurator-' + nome + '"]');
    if (!r) return null;
    const el = r.querySelector('input[data-testid="valueInput-input"]') || r.querySelector('input[type="text"]');
    const d = r.querySelector('[data-testid="valueInput-description"]');
    const sw = r.querySelector('[data-testid="signSwitch"]');
    return {
      valor: el ? el.value : null,
      desc: d ? d.innerText.replace(/\s+/g, ' ').trim() : null,
      modo: sw ? sw.getAttribute('aria-label') : null
    };
  };
  const inv = document.querySelector('[data-testid="investment"]');
  return JSON.stringify({
    investimento: inv ? inv.innerText.replace(/\s+/g, ' ').trim() : null,
    takeProfit: campo('takeProfit'),
    stopLoss: campo('stopLoss')
  });
})()
"""


def _abrir_formulario_edicao():
    texto, falha = _clicar_js(
        "const b = [...document.querySelectorAll('[data-testid=\"edit\"]')].filter(e => e.offsetParent !== null)[0];"
        " if (!b) return 'sem botao edit'; b.click(); return 'ok';"
    )
    if falha:
        return "", falha
    if texto.startswith("sem "):
        return "", texto
    if not _esperar("document.querySelector('[data-testid=\"EditMarginalPositionForm\"]')"):
        return "", "o formulario de editar posicao nao abriu (sem EditMarginalPositionForm)"
    return "ok", ""


def _fechar_formulario_edicao():
    _clicar_js(
        "const form = document.querySelector('[data-testid=\"EditMarginalPositionForm\"]');"
        " if (!form) return 'ja fechado';"
        " const b = [...document.querySelectorAll('[data-testid=\"edit\"]')].filter(e => e.offsetParent !== null)[0];"
        " if (!b) return 'sem edit'; b.click(); return 'ok';"
    )


def _ler_formulario_edicao():
    resultado, erro = _avaliar(_JS_EDITAR_POSICAO)
    if erro:
        return None, erro
    try:
        return (json.loads(resultado) if isinstance(resultado, str) else resultado), ""
    except Exception as exp:
        return None, f"formulario de edicao ilegivel ({exp})"


def _escrever_campo_do_edicao(campo, valor):
    return _avaliar(
        "(() => { try {"
        " const form = document.querySelector('[data-testid=\"EditMarginalPositionForm\"]');"
        " if (!form) return 'sem formulario de edicao';"
        " const r = form.querySelector('[data-testid=\"TpslConfigurator-" + campo + "\"]');"
        " if (!r) return 'sem TpslConfigurator-" + campo + "';"
        " const el = r.querySelector('input[data-testid=\"valueInput-input\"]') || r.querySelector('input[type=\"text\"]');"
        " if (!el) return 'sem input de " + campo + "';"
        " const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;"
        " s.call(el, " + json.dumps(str(valor)) + ");"
        " el.dispatchEvent(new Event('input', {bubbles: true}));"
        " el.dispatchEvent(new Event('change', {bubbles: true}));"
        " const d = r.querySelector('[data-testid=\"valueInput-description\"]');"
        " return (el.value || '') + ' :: ' + (d && d.innerText ? d.innerText : '');"
        " } catch (e) { return 'ERRO JS: ' + e.message; } })()"
    )


def _alternar_modo_do_stop():
    return _clicar_js(
        "const form = document.querySelector('[data-testid=\"EditMarginalPositionForm\"]');"
        " if (!form) return 'sem formulario de edicao';"
        " const r = form.querySelector('[data-testid=\"TpslConfigurator-stopLoss\"]');"
        " const sw = r && r.querySelector('[data-testid=\"signSwitch\"]');"
        " if (!sw) return 'sem signSwitch';"
        " sw.click(); return 'ok';"
    )


def _texto_dialogo():
    r, _ = _avaliar(
        "(() => { const c = document.querySelector('[data-testid=\"confirmButton\"]');"
        " if (!c) return '';"
        " const m = c.closest('[role=\"dialog\"], .mantine-Modal-content, [class*=\"Modal\"]') || c.parentElement?.parentElement?.parentElement;"
        " return m ? (m.innerText || '').replace(/\\s+/g, ' ').slice(0, 400) : ''; })()"
    )
    texto = r if isinstance(r, str) else ""
    if "Preço de abertura" in texto:
        texto = texto[texto.index("Preço de abertura"):]
    if "Sempre abrir com um clique" in texto:
        texto = texto[:texto.index("Sempre abrir com um clique")].strip()
    return texto


def _esperar(expr, tentativas=30, pausa=0.3):
    for _ in range(tentativas):
        r, _ = _avaliar("(() => { try { return !!(%s); } catch (e) { return false; } })()" % expr)
        if r is True or r == "true":
            return True
        time.sleep(pausa)
    return False


def _abrir_ticket():
    return _clicar_js("const b = document.querySelector('[data-testid=\"allSettingsButton\"]'); if (!b) return 'sem allSettingsButton'; b.click(); return 'aberto';")


def _fechar_ticket():
    return _clicar_js("const x = document.querySelector('[data-testid=\"AdvancedOpenPosition-header-closeButton\"]'); if (!x) return ''; x.click(); return 'fechado';")


def _confirmar(espera=5.0):
    if not _esperar('[data-testid="confirmButton"]', tentativas=max(1, int(espera / 0.3)), pausa=0.3):
        return "sem confirmButton", ""
    return _clicar_js("const c = [...document.querySelectorAll('[data-testid=\"confirmButton\"]')].find(e => e.offsetParent !== null); if (!c) return 'sem confirmButton'; c.click(); return 'confirmado';")


def _dialogo_fechou(espera=5.0):
    return _esperar("!document.querySelector('[data-testid=\"confirmButton\"]')",
                    tentativas=max(1, int(espera / 0.3)), pausa=0.3)


def _botao(lado):
    chave = "buyButton" if lado == "compra" else "sellButton"
    return _clicar_js(
        "const b = [...document.querySelectorAll('[data-testid=\"" + chave + "\"]')].find(e => e.offsetParent !== null); "
        "if (!b) return 'sem botao'; b.click(); return b.innerText.replace(/\\s+/g, ' ');"
    )


def _lado_no_ticket(lado):
    alvo = "sell" if lado == "venda" else "buy"
    return _clicar_js(
        "const pd = document.querySelector('[data-testid=\"PositionDirection\"]');"
        "if (!pd) return 'sem PositionDirection';"
        "const inp = pd.querySelector('input[value=\"" + alvo + "\"]');"
        "if (!inp) return 'sem input " + alvo + "';"
        "if (inp.checked) return 'lado " + alvo + " ja estava';"
        "const etiqueta = inp.id ? pd.querySelector('label[for=\"' + inp.id + '\"]') : null;"
        "(etiqueta || inp).click();"
        "return 'lado " + alvo + " escolhido';"
    )


def _capturar_print():
    dados, erro = ponte_preview.pedir("print", tela="preview")
    if erro:
        return None, f"ERRO ao tirar o print: {erro}."
    if not dados.get("ok"):
        return None, f"ERRO ao tirar o print: {dados.get('erro') or 'a pagina nao devolveu imagem'}."
    bruto = base64.b64decode(dados.get("base64") or "")
    if not bruto:
        return None, "ERRO ao tirar o print: imagem vazia."
    base64_img, mime, _ = codificar_para_envio(bruto)
    return {"base64": base64_img, "mime": mime, "rotulo": "[Print do IQ Broker]"}, ""


@register(
    "tool_iqbroker",
    "Opera o IQ Broker (trade.iqbroker.eu) pelo preview em 1 chamada: estado (preco, spread, saldo, posicoes), "
    "comprar/vender (valor $, alavancagem e take_profit/stop_loss em % do investimento), fechar, ativo (trocar pelo nome/ticker), "
    "vela (segundos; troca o tempo e devolve o OHLC das ultimas 6 velas), velas (segundos; so o OHLC), intervalo (segundos) e indicador (ex. RSI). "
    "Com capturar=True tira um print do preview na mesma chamada. LEIA O MANUAL: tool_manual('tool_iqbroker').",
    {
        "acao": {"tipo": "STRING", "desc": "estado, comprar, vender, fechar, ajustar (muda TP/SL de posicao aberta, em % do investimento), ativo, vela, velas, intervalo ou indicador",
                 "enum": ["estado", "comprar", "vender", "fechar", "ajustar", "ativo", "vela", "velas", "intervalo", "indicador"], "padrao": "estado"},
        "nome": {"tipo": "STRING", "desc": "Para acao 'ativo': nome/ticker a procurar (ex. EUR/USD, BTC, NVDA). Para 'indicador': nome (ex. RSI, MACD)", "padrao": ""},
        "valor": {"tipo": "STRING", "desc": "Para comprar/vender: investimento em $ (ex. '1', '5'). Para vela/intervalo: segundos (60, 300, 900, 3600...)", "padrao": ""},
        "alavancagem": {"tipo": "STRING", "desc": "Para comprar/vender: alavancagem (ex. '30' no forex, '2' cripto). Vazio = a que estiver no ticket", "padrao": ""},
        "take_profit": {"tipo": "STRING", "desc": "Para comprar/vender/ajustar: Take Profit em % do investimento (ex. '3' = +$0.03 em $1; a tela mostra o preco). Vazio = sem TP", "padrao": ""},
        "stop_loss": {"tipo": "STRING", "desc": "Para comprar/vender/ajustar: Stop Loss em % do investimento (ex. '1.5'). Em 'ajustar', '+1.5' (com mais) = trava LUCRO de 1,5%; sem sinal = perda. Vazio = sem SL", "padrao": ""},
        "confirmar": {"tipo": "BOOLEAN", "desc": "Para comprar/vender/fechar: True (padrao) confirma o dialogo; False so abre o dialogo e para", "padrao": True},
        "capturar": {"tipo": "BOOLEAN", "desc": "True = tira um print do preview logo depois de executar a acao e devolve a imagem na mesma chamada (poupa uma chamada extra)", "padrao": False},
    },
)
def tool_iqbroker(acao="estado", nome="", valor="", alavancagem="", take_profit="", stop_loss="", confirmar=True, capturar=False):
    texto = _executar_iqbroker(acao, nome, valor, alavancagem, take_profit, stop_loss, confirmar)
    if not capturar:
        return texto
    time.sleep(0.5)
    imagem, erro = _capturar_print()
    if erro:
        return texto + "\n" + erro
    return {"texto": texto + "\n(Print do grafico anexado nesta resposta.)", "imagem": imagem}


def _executar_iqbroker(acao="estado", nome="", valor="", alavancagem="", take_profit="", stop_loss="", confirmar=True):
    emit_event("executing", function=f"IQ Broker: {acao}")
    pedido = str(acao or "").strip().lower()
    est_ini, erro_ini = _garantir_traderoom()
    if erro_ini:
        return f"ERRO: {erro_ini}."

    if pedido == "estado":
        return _texto_estado(est_ini)

    if pedido in ("comprar", "vender"):
        lado = "compra" if pedido == "comprar" else "venda"
        est = est_ini
        if est.get("compra") is None and est.get("venda") is None:
            return "ERRO: o traderoom do IQ Broker nao parece aberto no preview (sem buyButton/sellButton)."
        abriu_ticket = False
        if str(valor).strip() or str(alavancagem).strip() or str(take_profit).strip() or str(stop_loss).strip():
            texto, falha = _abrir_ticket()
            if falha:
                return f"ERRO: {falha}."
            if "sem allSettingsButton" not in texto:
                abriu_ticket = True
                time.sleep(0.5)
                texto_lado, falha_lado = _lado_no_ticket(lado)
                if falha_lado:
                    return f"ERRO ao escolher o lado no ticket: {falha_lado}."
                if texto_lado.startswith("sem "):
                    return f"ERRO: nao consegui escolher o lado no ticket ({texto_lado})."
                time.sleep(0.45)
                if str(valor).strip():
                    r, f = _avaliar(_set_input_js(valor, 0))
                    if f:
                        return f"ERRO ao escrever o investimento: {f}."
                    time.sleep(0.25)
                if str(alavancagem).strip():
                    r, f = _avaliar(_set_input_js(alavancagem, 1))
                    if f:
                        return f"ERRO ao escrever a alavancagem: {f}."
                    time.sleep(0.25)
                for campo_tpsl, valor_tpsl in (("takeProfit", take_profit), ("stopLoss", stop_loss)):
                    if not str(valor_tpsl).strip():
                        continue
                    _marcar_tpsl(campo_tpsl)
                    time.sleep(0.45)
                    r_t, f_t = _escrever_tpsl(campo_tpsl, valor_tpsl)
                    if f_t:
                        return f"ERRO ao escrever {campo_tpsl}: {f_t}."
                    if isinstance(r_t, str) and r_t.startswith("sem "):
                        return f"ERRO: {r_t}."
                    time.sleep(0.25)
        texto, falha = _botao(lado)
        if falha:
            return f"ERRO: {falha}."
        if "sem botao" in texto:
            return "ERRO: nao ha botao de compra/venda visivel no preview."
        time.sleep(0.45)
        if not confirmar:
            return f"Dialogo aberto ({texto}). Nao confirmei (confirmar=False)."
        dialogo = _texto_dialogo()
        texto_c, falha_c = _confirmar()
        if falha_c:
            return f"ERRO ao confirmar: {falha_c}."
        if "sem confirmButton" in texto_c:
            return "ERRO: o dialogo de confirmacao nao apareceu - nada foi confirmado."
        fechou = _dialogo_fechou(espera=5.0)
        time.sleep(0.8)
        if abriu_ticket:
            _fechar_ticket()
            time.sleep(0.3)
        est, erro = _ler_estado()
        if erro:
            return f"Ordem confirmada, mas nao consegui reler o estado: {erro}."
        res = f"Ordem de {lado} confirmada ({texto})."
        if not fechou:
            res += ("\nAVISO: o botao Confirmar continua na pagina - a ordem PODE ter sido processada. "
                    "NAO clique outra vez; confira as posicoes abaixo antes de tentar de novo.")
        if dialogo:
            res += f"\nConfirmacao: {dialogo}"
        return res + "\n" + _texto_estado(est)

    if pedido == "fechar":
        fechadas = 0
        for _ in range(5):
            texto, falha = _clicar_js(
                "const b = [...document.querySelectorAll('button')].find(x => (x.innerText || '').trim() === 'Fechar'); "
                "if (!b) return 'sem Fechar'; b.click(); return 'Fechar clicado';"
            )
            if falha:
                return f"ERRO: {falha}."
            if "sem Fechar" in texto:
                break
            time.sleep(0.5)
            if not confirmar:
                return "Dialogo de fechar aberto (confirmar=False)."
            texto_c, falha_c = _confirmar()
            if falha_c:
                return f"ERRO ao confirmar fechamento: {falha_c}."
            if "sem confirmButton" in texto_c:
                return "ERRO: o dialogo de confirmacao do fechamento nao apareceu."
            time.sleep(0.8)
            fechadas += 1
        if fechadas == 0:
            return "Nenhuma posicao aberta para fechar."
        est, erro = _ler_estado()
        if erro:
            return f"{fechadas} posicao(oes) fechada(s), mas nao consegui reler o estado: {erro}."
        return f"{fechadas} posicao(oes) fechada(s).\n" + _texto_estado(est)

    if pedido == "ajustar":
        if not str(take_profit).strip() and not str(stop_loss).strip():
            return ("ERRO: diga o que ajustar: take_profit e/ou stop_loss, em % do investimento "
                    "(ex. take_profit='5'; stop_loss='-1.5' = perda; stop_loss='+1.5' = trava lucro).")
        est = est_ini
        if not est.get("posicoes"):
            return "ERRO: nao ha posicao aberta para ajustar."
        _, falha_e = _abrir_formulario_edicao()
        if falha_e:
            return f"ERRO: {falha_e}."
        time.sleep(0.5)
        form, erro_f = _ler_formulario_edicao()
        if erro_f:
            _fechar_formulario_edicao()
            return f"ERRO: {erro_f}."
        if isinstance(form, dict) and form.get("erro"):
            _fechar_formulario_edicao()
            return f"ERRO: {form['erro']}."
        limpo = "".join(ch for ch in str((form or {}).get("investimento") or "") if ch.isdigit() or ch == ".")
        investimento = float(limpo) if limpo else 0.0
        if investimento <= 0:
            _fechar_formulario_edicao()
            return "ERRO: nao consegui ler o investimento da posicao (necessario para calcular a %)."

        def _pct(texto):
            bruto = str(texto or "").strip().replace("%", "").replace(",", ".")
            try:
                return float(bruto)
            except ValueError:
                return None

        linhas = []
        if str(take_profit).strip():
            pct = _pct(take_profit)
            if pct is None or pct <= 0:
                _fechar_formulario_edicao()
                return f"ERRO: take_profit '{take_profit}' nao e uma percentagem valida."
            dinheiro = round(pct / 100.0 * investimento, 2)
            r_t, f_t = _escrever_campo_do_edicao("takeProfit", dinheiro)
            if f_t or (isinstance(r_t, str) and r_t.startswith("sem ")):
                _fechar_formulario_edicao()
                return f"ERRO ao escrever o take_profit: {f_t or r_t}."
            time.sleep(0.35)
            form_t, _ = _ler_formulario_edicao()
            desc_t = ((form_t or {}).get("takeProfit") or {}).get("desc") or r_t
            linhas.append(f"Take Profit {pct:g}% (${dinheiro:g}) -> {desc_t}")

        if str(stop_loss).strip():
            bruto_sl = str(stop_loss).strip()
            pct = _pct(bruto_sl)
            if pct is None or pct == 0:
                _fechar_formulario_edicao()
                return f"ERRO: stop_loss '{stop_loss}' nao e uma percentagem valida."
            quer_lucro = bruto_sl.startswith("+")
            dinheiro = round(abs(pct) / 100.0 * investimento, 2)
            form_s, _ = _ler_formulario_edicao()
            modo = ((form_s or {}).get("stopLoss") or {}).get("modo") or ""
            if (quer_lucro and modo != "Lucro") or ((not quer_lucro) and modo == "Lucro"):
                _alternar_modo_do_stop()
                time.sleep(0.5)
            r_s, f_s = _escrever_campo_do_edicao("stopLoss", dinheiro)
            if f_s or (isinstance(r_s, str) and r_s.startswith("sem ")):
                _fechar_formulario_edicao()
                return f"ERRO ao escrever o stop_loss: {f_s or r_s}."
            time.sleep(0.35)
            form_s2, _ = _ler_formulario_edicao()
            desc_s = ((form_s2 or {}).get("stopLoss") or {}).get("desc") or r_s
            linhas.append(f"Stop Loss {'lucro' if quer_lucro else 'perda'} {abs(pct):g}% (${dinheiro:g}) -> {desc_s}")

        if not confirmar:
            _fechar_formulario_edicao()
            time.sleep(0.4)
            return "Formulario de edicao preenchido, SEM aplicar (confirmar=False):\n" + "\n".join(linhas)

        texto_ap, falha_ap = _clicar_js(
            "const b = document.querySelector('[data-testid=\"applyButton\"]');"
            " if (!b) return 'sem applyButton'; b.click(); return 'Aplicar clicado';"
        )
        if falha_ap:
            return f"ERRO ao aplicar: {falha_ap}."
        if "sem applyButton" in texto_ap:
            return "ERRO: o formulario de edicao nao tem botao Aplicar visivel."
        time.sleep(1.0)
        form_aberto, _ = _avaliar("!!document.querySelector('[data-testid=\"EditMarginalPositionForm\"]')")
        if form_aberto is True:
            _fechar_formulario_edicao()
            time.sleep(0.4)
        est2, erro2 = _ler_estado()
        if erro2:
            return "Ajuste aplicado, mas nao consegui reler o estado: " + erro2
        return "Posicao ajustada:\n" + "\n".join(linhas) + "\n" + _texto_estado(est2)

    if pedido == "ativo":
        alvo = str(nome or "").strip()
        if not alvo:
            return "ERRO: indique 'nome' (ex. EUR/USD, BTC, NVDA)."
        _clicar_js(
            "const i = document.querySelector('[data-testid=\"DesktopAssetSelectorSearch\"]');"
            "if (i) return 'ja aberto';"
            "const h = document.querySelector('[data-testid=\"HeaderSearch\"]'); if (h) { h.click(); return 'abriu'; } return 'sem HeaderSearch';"
        )
        time.sleep(0.6)
        _clicar_js(
            "const i = document.querySelector('[data-testid=\"DesktopAssetSelectorSearch\"]'); if (!i) return 'sem busca';"
            f" const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set; s.call(i, {json.dumps(alvo)});"
            " i.dispatchEvent(new Event('input', {bubbles: true})); return i.value;"
        )
        time.sleep(1.2)
        texto, falha = _clicar_js(
            "const rows = [...document.querySelectorAll('[data-testid$=\"-row\"]')].filter(e => e.offsetParent !== null);"
            f" const alvo = {json.dumps(alvo)}.toLowerCase();"
            " const r = rows.find(e => (e.innerText || '').toLowerCase().includes(alvo));"
            " if (!r) return 'sem resultado: ' + rows.length;"
            " r.click(); return (r.innerText || '').replace(/\\s+/g, ' ').trim();"
        )
        if falha:
            return f"ERRO: {falha}."
        time.sleep(0.9)
        est, erro = _ler_estado()
        if erro:
            return f"Cliquei em {alvo}, mas nao consegui reler o estado: {erro}."
        return f"Ativo escolhido: {texto}\n" + _texto_estado(est)

    if pedido in ("vela", "intervalo"):
        seg = str(valor or "").strip()
        if not seg.isdigit():
            return "ERRO: indique 'valor' em segundos (ex. 60, 300, 900, 3600)."
        if pedido == "vela":
            _clicar_js("const b = document.querySelector('[data-testid=\"chartSettings\"]'); if (b) b.click(); return b ? 'ok' : 'sem';")
            if not _esperar("document.querySelector('[data-testid=\"candleSize-" + seg + "\"]')", tentativas=10, pausa=0.25):
                _clicar_js("const b = document.querySelector('[data-testid=\"chartSettings\"]'); if (b) b.click(); return b ? 'ok' : 'sem';")
                _esperar("document.querySelector('[data-testid=\"candleSize-" + seg + "\"]')", tentativas=10, pausa=0.25)
            texto, falha = _clicar_js(
                f"const b = document.querySelector('[data-testid=\"candleSize-{seg}\"]'); if (!b) return 'sem candleSize-{seg}'; b.click(); return 'ok';"
            )
            time.sleep(0.4)
            _clicar_js("const x = document.querySelector('[data-testid=\"chartType-closeButton\"]'); if (x) x.click(); return '';")
        else:
            _clicar_js("const b = document.querySelector('[data-testid=\"timeframe\"]'); if (b) b.click(); return b ? 'ok' : 'sem';")
            time.sleep(0.45)
            texto, falha = _clicar_js(
                f"const b = document.querySelector('[data-testid=\"timeframe-{seg}\"]'); if (!b) return 'sem timeframe-{seg}'; b.click(); return 'ok';"
            )
            time.sleep(0.4)
            _clicar_js("const x = document.querySelector('[data-testid=\"timeframeHeader-closeButton\"]'); if (x) x.click(); return '';")
        if falha:
            return f"ERRO: {falha}."
        if "sem " in texto:
            return f"ERRO: {texto}."
        time.sleep(0.4)
        est, erro = _ler_estado()
        if erro:
            return f"Cliquei em {seg}s, mas nao consegui reler o estado: {erro}."
        if pedido == "vela":
            return _texto_estado(est) + "\n" + texto_velas(est.get("ativo"), int(seg))
        return _texto_estado(est)

    if pedido == "velas":
        seg = str(valor or "").strip()
        if not seg.isdigit():
            seg = "3600"
        est, erro = _ler_estado()
        if erro:
            return f"nao consegui ler o estado: {erro}."
        return _texto_estado(est) + "\n" + texto_velas(est.get("ativo"), int(seg))

    if pedido == "indicador":
        alvo = str(nome or "").strip()
        if not alvo:
            return "ERRO: indique 'nome' (ex. RSI, MACD, Bollinger Bands)."
        _clicar_js("const x = document.querySelector('[data-testid=\"header-closeButton\"]'); if (x) x.click(); return '';")
        time.sleep(0.5)
        _clicar_js("const b = document.querySelector('[data-testid=\"indicators\"]'); if (b) b.click(); return b ? 'ok' : 'sem indicators';")
        if not _esperar("document.querySelector('[data-testid=\"indicators-menuItem\"]')"):
            return "ERRO: o painel Analise do grafico nao abriu (sem indicators-menuItem)."
        _clicar_js("const b = document.querySelector('[data-testid=\"indicators-menuItem\"]'); if (b) b.click(); return b ? 'ok' : 'sem indicators-menuItem';")
        if not _esperar("document.querySelector('[data-testid=\"categoryLink-menuItem\"]')"):
            return "ERRO: a lista de categorias de indicadores nao abriu."
        _clicar_js("const b = document.querySelector('[data-testid=\"categoryLink-menuItem\"]'); if (b) b.click(); return b ? 'ok' : 'sem categoryLink';")
        if not _esperar("document.querySelectorAll('[data-testid^=\"IndicatorMenuItem-\"]').length > 3"):
            return "ERRO: a lista Popular de indicadores nao carregou."
        texto, falha = _clicar_js(
            "const items = [...document.querySelectorAll('[data-testid^=\"IndicatorMenuItem-\"]')];"
            f" const alvo = {json.dumps(alvo.lower())};"
            " const it = items.find(e => (e.innerText || '').toLowerCase().includes(alvo));"
            " if (!it) return 'sem indicador ' + alvo + ' (' + items.length + ' na lista)';"
            " it.click(); return (it.innerText || '').trim();"
        )
        if falha:
            return f"ERRO: {falha}."
        if texto.startswith("sem indicador"):
            return f"ERRO: {texto}."
        if not _esperar("document.querySelector('[data-testid$=\"-form-submitButton\"]')"):
            return "ERRO: a pagina de configuracao do indicador nao abriu (sem botao Aplicar)."
        texto_a, falha_a = _clicar_js(
            "const b = [...document.querySelectorAll('[data-testid$=\"-form-submitButton\"]')].find(e => e.offsetParent !== null);"
            " if (!b) return 'sem submit'; b.click(); return b.innerText.trim();"
        )
        if falha_a or "sem submit" in texto_a:
            return f"ERRO: nao achei o botao Aplicar ({falha_a or texto_a})."
        _esperar("document.querySelector('[data-testid=\"AppliedIndicators\"]')")
        time.sleep(0.3)
        aplicados, _ = _avaliar("(() => { const e = document.querySelector('[data-testid=\"AppliedIndicators\"]'); return e ? (e.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 200) : 'sem AppliedIndicators'; })()")
        _clicar_js("const x = document.querySelector('[data-testid=\"header-closeButton\"]'); if (x) x.click(); return '';")
        time.sleep(0.6)
        return f"Indicador aplicado: {texto}. Lista: {aplicados}"

    return f"ERRO: acao desconhecida '{acao}'. Use estado, comprar, vender, fechar, ativo, vela, intervalo ou indicador."
