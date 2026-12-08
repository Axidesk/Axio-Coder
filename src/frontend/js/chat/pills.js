const CAIXA_ID = 'chat-pills';
const INTERVALO_BUSCA = 3000;
const INTERVALO_RELOGIO = 1000;

let pedidos = [];
let recebidoEm = 0;
let temporizadorBusca = null;
let temporizadorRelogio = null;

function caixaDasPills() {
    return document.getElementById(CAIXA_ID);
}

function segundosRestantes(pedido) {
    const decorrido = (performance.now() - recebidoEm) / 1000;
    return Math.max(0, Math.round((pedido.restante ?? pedido.segundos ?? 30) - decorrido));
}

function elementoDoPedido(pedido) {
    const pill = document.createElement('div');
    pill.className = `chat-pill tipo-${pedido.tipo || 'acao'}`;
    pill.dataset.pedido = pedido.id;

    const ponto = document.createElement('span');
    ponto.className = 'chat-pill-ponto';

    const texto = document.createElement('span');
    texto.className = 'chat-pill-texto';
    texto.textContent = pedido.texto || '';

    const tempo = document.createElement('span');
    tempo.className = 'chat-pill-tempo';
    tempo.dataset.papel = 'tempo';

    const ok = document.createElement('button');
    ok.className = 'chat-pill-ok';
    ok.type = 'button';
    ok.textContent = 'OK';
    ok.title = 'Marcar como atendido';
    ok.addEventListener('click', () => atenderPedido(pedido.id));

    pill.append(ponto, texto, tempo, ok);
    return pill;
}

function atualizarTemposDasPills() {
    const pai = caixaDasPills();
    if (!pai) return;
    for (const pedido of pedidos) {
        const pill = pai.querySelector(`[data-pedido="${pedido.id}"]`);
        if (!pill) continue;
        const alvo = pill.querySelector('[data-papel="tempo"]');
        if (!alvo) continue;
        const segundos = segundosRestantes(pedido);
        alvo.textContent = segundos > 0 ? `${segundos}s` : 'expirado';
        alvo.classList.toggle('expirou', segundos <= 0);
    }
}

function pintarPills() {
    const pai = caixaDasPills();
    if (!pai) return;
    const vivos = new Set(pedidos.map((p) => p.id));

    for (const filho of Array.from(pai.children)) {
        if (filho.dataset.pedido === undefined) continue;
        if (!vivos.has(filho.dataset.pedido)) {
            filho.remove();
        }
    }

    const ordenados = [...pedidos].reverse();
    for (const pedido of ordenados) {
        const existente = pai.querySelector(`[data-pedido="${pedido.id}"]`);
        if (existente) continue;
        pai.append(elementoDoPedido(pedido));
    }

    const presentes = Array.from(pai.children)
        .map((el) => el.dataset.pedido)
        .filter((id) => id !== undefined);
    const desejados = ordenados.map((p) => p.id);
    if (presentes.join('|') !== desejados.join('|')) {
        for (const id of desejados) {
            const el = pai.querySelector(`[data-pedido="${id}"]`);
            if (el) pai.append(el);
        }
    }

    atualizarTemposDasPills();
    ajustarRodapeDaConversa();
}

async function buscarPedidos() {
    try {
        const resposta = await fetch('/api/pedido', { cache: 'no-store' });
        if (!resposta.ok) return;
        const dados = await resposta.json();
        pedidos = Array.isArray(dados.pedidos) ? dados.pedidos : [];
        recebidoEm = performance.now();
        pintarPills();
    } catch (erro) {
        /* rede em baixo: a proxima volta tenta de novo */
    }
}

async function atenderPedido(id) {
    const pai = caixaDasPills();
    const pill = pai ? pai.querySelector(`[data-pedido="${id}"]`) : null;
    if (pill) {
        pill.classList.add('saindo');
        setTimeout(() => pill.remove(), 170);
    }
    pedidos = pedidos.filter((p) => p.id !== id);
    try {
        await fetch('/api/pedido/ok', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id }),
        });
    } catch (erro) {
        /* sem rede: a pill volta na proxima busca */
    }
}

function ajustarRodapeDaConversa() {
    const rodape = document.getElementById('input-footer');
    const conversa = document.getElementById('chat-container-left');
    if (!rodape || !conversa) return;
    const altura = Math.ceil(rodape.getBoundingClientRect().height);
    conversa.style.paddingBottom = `${Math.max(96, altura + 16)}px`;
}

function seguirAlturaDoRodape() {
    const rodape = document.getElementById('input-footer');
    if (!rodape || typeof ResizeObserver === 'undefined') return;
    const vigia = new ResizeObserver(ajustarRodapeDaConversa);
    vigia.observe(rodape);
    window.addEventListener('resize', ajustarRodapeDaConversa);
    ajustarRodapeDaConversa();
}

function iniciarPills() {
    if (temporizadorBusca) return;
    buscarPedidos();
    seguirAlturaDoRodape();
    temporizadorBusca = setInterval(buscarPedidos, INTERVALO_BUSCA);
    temporizadorRelogio = setInterval(atualizarTemposDasPills, INTERVALO_RELOGIO);
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', iniciarPills);
} else {
    iniciarPills();
}
