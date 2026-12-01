"""Aquecimento em segundo plano depois de o servidor atender: espera que a porta responda e so
entao corre a tarefa. Assim o que e pesado e adiavel nao compete com os imports nem com a
primeira pagina a carregar - a janela abre sem pagar por trabalho que ninguem pediu ainda.
"""
import os
import socket
import threading
import time

from src.backend.services import indice_simbolos

_EM_CURSO = {}

_TETO_DA_ESPERA = 120.0
_PASSO_DA_SONDA = 0.2


def esperar_porta(porta, teto=_TETO_DA_ESPERA):
    """True quando alguem atende na porta, False quando o teto de espera se esgota."""
    limite = time.time() + teto
    while time.time() < limite:
        sonda = socket.socket()
        try:
            sonda.settimeout(_PASSO_DA_SONDA)
            sonda.connect(("127.0.0.1", porta))
            sonda.close()
            return True
        except OSError:
            sonda.close()
            time.sleep(_PASSO_DA_SONDA)
    return False


def depois_do_arranque(porta, tarefa, espera=0.0, nome="aquecimento"):
    """Corre a tarefa numa thread daemon, so depois de a porta responder e da espera pedida.
    Devolve a thread, ou None quando ja havia uma em curso com o mesmo nome (o arranque pode
    ser pedido duas vezes e a tarefa nao deve correr duas).

    Sem porta a tarefa arranca ja: quem ja tem o servidor no ar chama com porta=0 para nao
    pagar a espera do sondar."""
    if nome in _EM_CURSO and _EM_CURSO[nome].is_alive():
        return None

    def corrida():
        if porta:
            esperar_porta(porta)
        if espera:
            time.sleep(espera)
        try:
            tarefa()
        except Exception as erro:
            print(f"[{nome}] falhou: {type(erro).__name__}: {erro}")

    thread = threading.Thread(target=corrida, daemon=True, name=nome)
    _EM_CURSO[nome] = thread
    thread.start()
    return thread


def aquecer_contexto_do_turno(porta=0, espera=0.0):
    """Faz, fora do caminho da primeira mensagem, tudo o que a construcao do prompt
    pagaria a frio: carregar o modelo de embedding, materializar o indice de codigo,
    medir o hardware, correr a curadoria da memoria e ler o glossario.

    Medido a 2026-12-01 num processo novo: coletar_contexto 6,7s, build do prompt
    10,4s (5,6s de curadoria + 1,9s de hardware) e 3,7s so a abrir o mempalace. Somado
    dava ~17s na primeira mensagem e ~1,5s nas seguintes - a diferenca que o utilizador
    via. Tudo isto fica em cache de processo, logo aquece-lo antes e o mesmo trabalho
    pago uma vez, enquanto ele ainda esta a escrever.
    """
    def tarefa():
        # import-local: o arranque nao pode carregar a arvore do ai/ antes das rotas
        from src.backend.state import estado
        from src.backend.memory.vector import wing_da_pasta, buscar_memorias_com_timeout
        from src.backend.ai.coleta import (
            gerar_contexto_projeto,
            buscar_codigo_relevante_para_contexto,
        )
        from src.backend.ai import instructions
        from src.backend.ai.loop import _montar_bloco_continuidade

        raiz = estado.get("pasta_raiz") or os.getcwd()
        wing = wing_da_pasta(raiz)
        palace = os.path.expanduser("~/.mempalace/palace")
        passos = (
            ("mempalace", lambda: buscar_memorias_com_timeout("aquecimento", palace, wing, 1)),
            ("codigo", lambda: buscar_codigo_relevante_para_contexto("aquecimento")),
            ("projeto", gerar_contexto_projeto),
            ("hardware", instructions._bloco_maquina),
            ("curadoria", instructions._bloco_pendencias),
            ("continuidade", _montar_bloco_continuidade),
            ("glossario", lambda: instructions._formatar_glossario("aquecimento")),
            ("simbolos", lambda: indice_simbolos.construir(raiz)),
        )
        tempos = []
        total = time.time()
        for nome_passo, passo in passos:
            inicio = time.time()
            try:
                passo()
                tempos.append(f"{nome_passo} {(time.time() - inicio) * 1000:.0f}ms")
            except Exception as erro:
                tempos.append(f"{nome_passo} FALHOU ({type(erro).__name__})")
        print(f"[aquecimento] contexto do turno em {(time.time() - total) * 1000:.0f}ms: "
              + ", ".join(tempos))

    return depois_do_arranque(porta, tarefa, espera=espera, nome="contexto-do-turno")
