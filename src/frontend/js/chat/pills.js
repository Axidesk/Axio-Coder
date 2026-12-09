import { state } from './state.js';
import { enviarInstrucaoAoVivo } from './messages.js';

/* A pill do pedido tem de aparecer em QUALQUER vista da janela, acima do input
   que estiver visivel. Para isso ha uma zona .pills-zona por vista - #chat-pills
   (dentro do #chat-mode) e #chat-pills-terminal (acima do #term-input) - e este
   modulo pinta apenas a da vista visivel, limpando a outra: a lista /api/pedido
   e o desenho sao os mesmos, nunca ha duas pills duplicadas ao mesmo tempo. */
const ZONA_CLASSE = 'pills-zona';
const ZONAS_CONHECIDAS = ['chat-pills', 'chat-pills-terminal'];
const INTERVALO_BUSCA = 3000;
const INTERVALO_RELOGIO = 1000;

let pedidos = [];
let recebidoEm = 0;
let temporizadorBusca = null;
let temporizadorRelogio = null;
let vistaPintada = null;

function zonasDasPills() {
    const porClasse = Array.from(document.querySelectorAll(`.${ZONA_CLASSE}`));
    if (porClasse.length) return porClasse;
    return ZONAS_CONHECIDAS.map((id) => document.getElementById(id)).filter(Boolean);
}

function vistaAtiva() {
    const terminal = document.getElementById('terminal-mode');
    if (terminal && !terminal.classList.contains('hidden')) return 'terminal';
    return 'chat';
}

function vistaDaZona(zona) {
    const marcada = (zona.dataset && zona.dataset.vista)
        || (zona.getAttribute ? zona.getAttribute('data-vista') : null);
    if (marcada) return marcada;
    return zona.id === 'chat-pills-terminal' ? 'terminal' : 'chat';
}

function zonaDaVista(vista) {
    return zonasDasPills().find((zona) => vistaDaZona(zona) === vista) || null;
}

function idDoPedido(pedido) {
    return String(pedido.id);
}

function pillsDaZona(zona) {
    return Array.from(zona.children).filter((filho) => filho.dataset.pedido !== undefined);
}

function limparZona(zona) {
    for (const filho of pillsDaZona(zona)) filho.remove();
}

function segundosRestantes(pedido) {
    const decorrido = (performance.now() - recebidoEm) / 1000;
    return Math.max(0, Math.round((pedido.restante ?? pedido.segundos ?? 30) - decorrido));
}

function elementoDoPedido(pedido) {
    const id = idDoPedido(pedido);
    const pill = document.createElement('div');
    pill.className = `chat-pill tipo-${pedido.tipo || 'acao'}`;
    pill.dataset.pedido = id;
    pill.setAttribute('data-pedido', id);

    const ponto = document.createElement('span');
    ponto.className = 'chat-pill-ponto';

    const texto = document.createElement('span');
    texto.className = 'chat-pill-texto';
    texto.textContent = pedido.texto || '';

    const tempo = document.createElement('span');
    tempo.className = 'chat-pill-tempo';
    tempo.dataset.papel = 'tempo';
    tempo.setAttribute('data-papel', 'tempo');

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
    const zona = zonaDaVista(vistaPintada || vistaAtiva());
    if (!zona) return;
    for (const pedido of pedidos) {
        const pill = zona.querySelector(`[data-pedido="${idDoPedido(pedido)}"]`);
        if (!pill) continue;
        const alvo = pill.querySelector('[data-papel="tempo"]');
        if (!alvo) continue;
        const segundos = segundosRestantes(pedido);
        alvo.textContent = segundos > 0 ? `${segundos}s` : 'expirado';
        alvo.classList.toggle('expirou', segundos <= 0);
    }
}

function sincronizarZona(zona) {
    const ordenados = [...pedidos].reverse();
    const vivos = new Set(ordenados.map(idDoPedido));

    for (const filho of pillsDaZona(zona)) {
        if (!vivos.has(String(filho.dataset.pedido))) filho.remove();
    }

    for (const pedido of ordenados) {
        if (zona.querySelector(`[data-pedido="${idDoPedido(pedido)}"]`)) continue;
        zona.append(elementoDoPedido(pedido));
    }

    const presentes = pillsDaZona(zona).map((el) => String(el.dataset.pedido));
    const desejados = ordenados.map(idDoPedido);
    if (presentes.join('|') !== desejados.join('|')) {
        for (const id of desejados) {
            const el = zona.querySelector(`[data-pedido="${id}"]`);
            if (el) zona.append(el);
        }
    }
}

function pintarPills() {
    const vista = vistaAtiva();
    for (const zona of zonasDasPills()) {
        if (vistaDaZona(zona) === vista) sincronizarZona(zona);
        else limparZona(zona);
    }
    vistaPintada = vista;
    atualizarTemposDasPills();
    ajustarRodapeDaConversa();
}

function pintaSeATrocarDeVista() {
    if (vistaAtiva() === vistaPintada) return;
    pintarPills();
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

export async function atenderPedido(id) {
    const alvo = String(id);
    // O OK E UMA RESPOSTA: o que esta escrito no #input-text e as imagens
    // anexadas seguem como instrucao ao vivo para o agente. A pill so fecha
    // depois de essa entrega sair - antes, o OK marcava o pedido como atendido
    // e deitava fora o texto e as imagens que o utilizador tinha escrito.
    const resposta = textoDoCampo().trim();
    await enviarRespostaDoPedido();
    for (const zona of zonasDasPills()) {
        const pill = zona.querySelector(`[data-pedido="${alvo}"]`);
        if (!pill) continue;
        pill.classList.add('saindo');
        setTimeout(() => pill.remove(), 170);
    }
    pedidos = pedidos.filter((p) => idDoPedido(p) !== alvo);
    try {
        await fetch('/api/pedido/ok', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id, resposta }),
        });
    } catch (erro) {
        /* sem rede: a pill volta na proxima busca */
    }
}

/* O Enter no #input-text vale como o OK da pill (ver renderer.js): estas duas
   funcoes deixam o renderer saber se ha pedido a espera e qual e, sem este
   modulo precisar de saber nada do teclado. Devolvem sempre o pedido do TOPO
   (o ultimo da lista, que sincronizarZona pinta em primeiro lugar). */
export function pedidoPendente() {
    return pedidos.length ? pedidos[pedidos.length - 1] : null;
}

export function haPedidoPendente() {
    return pedidos.length > 0;
}

function textoDoCampo() {
    const campo = document.getElementById('input-text');
    return campo && typeof campo.value === 'string' ? campo.value : '';
}

function anexosDoEstado() {
    return Array.isArray(state.attachedImages) ? state.attachedImages.slice() : [];
}

async function enviarRespostaDoPedido() {
    const texto = textoDoCampo().trim();
    const anexos = anexosDoEstado();
    if (!texto && !anexos.length) return;
    // Nao se esvazia o campo aqui: quem o limpa (e as imagens) e a propria
    // enviarInstrucaoAoVivo, que le o texto e os anexos do estado e os devolve
    // ao rascunho se o servidor recusar. Limpar antes so servia para perder a
    // resposta quando a trava anti-repeticao a bloqueasse.
    await enviarInstrucaoAoVivo(texto);
}

let _alturaDoRodape = 0;

function ajustarRodapeDaConversa() {
    const rodape = document.getElementById('input-footer');
    const conversa = document.getElementById('chat-container-left');
    if (!rodape || !conversa) return;
    const altura = Math.ceil(rodape.getBoundingClientRect().height);
    const alvo = Math.max(96, altura + 16);
    if (alvo === _alturaDoRodape) return;
    _alturaDoRodape = alvo;
    const seguia = conversa.scrollHeight - conversa.scrollTop - conversa.clientHeight <= 80;
    conversa.style.paddingBottom = `${alvo}px`;
    if (seguia) conversa.scrollTop = conversa.scrollHeight;
}

function seguirAlturaDoRodape() {
    const rodape = document.getElementById('input-footer');
    if (!rodape || typeof ResizeObserver === 'undefined') return;
    const vigia = new ResizeObserver(ajustarRodapeDaConversa);
    vigia.observe(rodape);
    window.addEventListener('resize', ajustarRodapeDaConversa);
    ajustarRodapeDaConversa();
}

/* A vista troca por classes no #terminal-mode (showWorkspaceView): a mudanca de
   classe deixa de ser um caso especial da busca de 3s. */
function seguirTrocaDeVista() {
    const terminal = document.getElementById('terminal-mode');
    if (terminal && typeof MutationObserver !== 'undefined') {
        const vigia = new MutationObserver(pintaSeATrocarDeVista);
        vigia.observe(terminal, { attributes: true, attributeFilter: ['class'] });
    }
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
        window.addEventListener('focus', pintaSeATrocarDeVista);
    }
}

function iniciarPills() {
    if (temporizadorBusca) return;
    buscarPedidos();
    seguirAlturaDoRodape();
    seguirTrocaDeVista();
    temporizadorBusca = setInterval(buscarPedidos, INTERVALO_BUSCA);
    temporizadorRelogio = setInterval(() => {
        pintaSeATrocarDeVista();
        atualizarTemposDasPills();
    }, INTERVALO_RELOGIO);
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', iniciarPills);
} else {
    iniciarPills();
}
