import { showAlert } from './ui.js';
import { closeSettingsModal } from './settings.js';
import { abrirAbaWeb } from '../editor/preview_abas.js';

let _ultimo = null;
let _assinatura = '';
let _vigia = null;
let _abrindo = false;
let _aba = 'disponivel';

const SVG = {
    youtube: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="M10.5 9.6 15 12l-4.5 2.4z"/></svg>',
    instagram: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="3.6"/><circle cx="17.2" cy="6.8" r="0.9" fill="currentColor" stroke="none"/></svg>',
    tiktok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4v10.4a3.6 3.6 0 1 1-3.6-3.6"/><path d="M14 4c.5 2.7 2.3 4.1 4.7 4.4"/></svg>',
    gmail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5.5" width="18" height="13" rx="3"/><path d="m4.5 7.5 7.5 5.4 7.5-5.4"/></svg>',
    agenda: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M8 3.2v3.4M16 3.2v3.4M3.5 10h17"/></svg>',
    drive: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4.5 21 19.5H3z"/></svg>'
};

function novo(tag, classe, texto) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (texto !== undefined && texto !== null) el.textContent = texto;
    return el;
}

async function iniciarConexao(id, botao) {
    if (_abrindo) return;
    _abrindo = true;
    const rotulo = botao.textContent;
    botao.disabled = true;
    botao.textContent = 'Abrindo\u2026';
    try {
        const resp = await fetch('/api/conectores/' + encodeURIComponent(id) + '/conectar', { method: 'POST' });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) throw new Error((dados && dados.erro) || 'falha ao iniciar o login');
        abrirAbaWeb(dados.url);
        if (window.WorkspaceView && typeof window.WorkspaceView.setView === 'function') {
            window.WorkspaceView.setView('preview');
        }
        closeSettingsModal();
    } catch (erro) {
        showAlert('N\u00e3o consegui iniciar a conex\u00e3o: ' + erro.message);
        botao.disabled = false;
        botao.textContent = rotulo;
    } finally {
        _abrindo = false;
    }
}

function iconeDe(id, classe) {
    const caixa = novo('span', classe || 'conectores-icone');
    caixa.dataset.rede = id;
    caixa.innerHTML = SVG[id] || '';
    return caixa;
}

async function desconectar(id, botao) {
    if (_abrindo) return;
    _abrindo = true;
    botao.disabled = true;
    try {
        const resp = await fetch('/api/conectores/' + encodeURIComponent(id) + '/desconectar', { method: 'POST' });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) throw new Error((dados && dados.erro) || 'falha ao desconectar');
        _aba = 'disponivel';
        await carregarConectores(true);
    } catch (erro) {
        showAlert('Não consegui desconectar: ' + erro.message);
        botao.disabled = false;
    } finally {
        _abrindo = false;
    }
}

function botaoDeConectar(c) {
    if (c.conectado) {
        const botao = novo('button', 'conectores-botao conectado');
        botao.type = 'button';
        botao.title = 'Clique para desconectar a conta';
        botao.appendChild(novo('span', 'conectores-rotulo conectado', 'Conectado'));
        botao.appendChild(novo('span', 'conectores-rotulo desconectar', 'Desconectar'));
        botao.addEventListener('click', () => desconectar(c.id, botao));
        return botao;
    }
    const botao = novo('button', 'conectores-botao', 'Conectar');
    botao.type = 'button';
    botao.title = 'Abre o login da plataforma na aba de preview e guarda o token no Axio';
    botao.addEventListener('click', () => iniciarConexao(c.id, botao));
    return botao;
}

function linhaDoConector(c) {
    const linha = novo('div', 'conectores-linha');
    linha.dataset.conector = c.id;
    linha.appendChild(iconeDe(c.id));
    const texto = novo('div', 'skills-texto');
    texto.appendChild(novo('div', 'skills-nome', c.nome));
    const partes = [];
    if (c.conectado && c.conta) partes.push(c.conta);
    if (c.detalhe) partes.push(c.detalhe);
    texto.appendChild(novo('div', 'skills-descricao', partes.join(' \u00b7 ')));
    linha.appendChild(texto);
    const lado = novo('div', 'conectores-lado');
    if (!c.conectado && !c.pode_conectar) {
        const pendente = novo('span', 'conectores-selo pendente', 'Pendente');
        if (c.nota) pendente.title = c.nota;
        lado.appendChild(pendente);
    }
    if (c.pode_conectar) lado.appendChild(botaoDeConectar(c));
    linha.appendChild(lado);
    return linha;
}

function cartaoDeDestaque(c) {
    const cartao = novo('button', 'conectores-cartao');
    cartao.type = 'button';
    cartao.dataset.conector = c.id;
    cartao.appendChild(iconeDe(c.id, 'conectores-cartao-icone'));
    cartao.appendChild(novo('span', 'conectores-cartao-nome', c.nome));
    cartao.appendChild(novo('span', 'conectores-cartao-desc', c.descricao || ''));
    if (c.pode_conectar) {
        cartao.addEventListener('click', () => iniciarConexao(c.id, cartao));
    } else {
        cartao.disabled = true;
        cartao.title = c.nota || c.detalhe || '';
    }
    return cartao;
}

function agruparPorCategoria(lista) {
    const grupos = new Map();
    for (const c of lista) {
        const chave = c.categoria || 'Outros';
        if (!grupos.has(chave)) grupos.set(chave, []);
        grupos.get(chave).push(c);
    }
    return grupos;
}

function atualizarAbas() {
    for (const b of document.querySelectorAll('.conectores-aba')) {
        b.classList.toggle('ativa', (b.dataset.aba || 'disponivel') === _aba);
    }
}

function secaoDeLinhas(alvo, titulo, itens) {
    alvo.appendChild(novo('div', 'conectores-secao', titulo));
    const lista = novo('div', 'conectores-lista');
    for (const c of itens) lista.appendChild(linhaDoConector(c));
    alvo.appendChild(lista);
}

function pintar(dados) {
    const alvo = document.getElementById('conectores-conteudo');
    if (!alvo) return;
    alvo.innerHTML = '';
    atualizarAbas();
    if (!dados || !dados.ok) {
        alvo.appendChild(novo('div', 'dados-vazio', 'N\u00e3o consegui ler os conectores.'));
        return;
    }
    const todos = dados.conectores || [];
    if (_aba === 'conectado') {
        const conectados = todos.filter((c) => c.conectado);
        if (!conectados.length) {
            alvo.appendChild(novo('div', 'dados-vazio', 'Nenhum conector conectado ainda.'));
            return;
        }
        for (const [categoria, itens] of agruparPorCategoria(conectados)) {
            secaoDeLinhas(alvo, categoria, itens);
        }
        return;
    }
    const disponiveis = todos.filter((c) => !c.conectado);
    const destaques = disponiveis.filter((c) => c.destaque);
    if (destaques.length) {
        alvo.appendChild(novo('div', 'conectores-secao', 'Em destaque'));
        const grade = novo('div', 'conectores-cartoes');
        for (const c of destaques) grade.appendChild(cartaoDeDestaque(c));
        alvo.appendChild(grade);
    }
    for (const [categoria, itens] of agruparPorCategoria(disponiveis.filter((c) => !c.destaque))) {
        secaoDeLinhas(alvo, categoria, itens);
    }
    if (!disponiveis.length) {
        alvo.appendChild(novo('div', 'dados-vazio', 'Todos os conectores do cat\u00e1logo est\u00e3o conectados.'));
    }
}

document.addEventListener('click', (evento) => {
    const botao = evento.target && evento.target.closest ? evento.target.closest('.conectores-aba') : null;
    if (!botao) return;
    const aba = botao.dataset.aba === 'conectado' ? 'conectado' : 'disponivel';
    if (aba === _aba) return;
    _aba = aba;
    atualizarAbas();
    if (_ultimo) pintar(_ultimo);
});

function painelVisivel() {
    const painel = document.querySelector('[data-settings-panel="conectores"]');
    if (!painel || painel.classList.contains('hidden')) return false;
    const caixa = painel.getBoundingClientRect();
    return caixa.width > 0 && caixa.height > 0;
}

function vigiarConectores() {
    if (_vigia) return;
    _vigia = setInterval(() => {
        if (!painelVisivel()) {
            clearInterval(_vigia);
            _vigia = null;
            return;
        }
        carregarConectores();
    }, 3000);
}

window.addEventListener('focus', () => {
    if (painelVisivel()) carregarConectores(true);
});

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && painelVisivel()) carregarConectores(true);
});

export async function carregarConectores(forcar = false) {
    vigiarConectores();
    if (!forcar && _ultimo) pintar(_ultimo);
    try {
        const resp = await fetch('/api/conectores' + (forcar ? '?forcar=1' : ''));
        const dados = await resp.json();
        const assinatura = JSON.stringify(dados);
        if (!forcar && assinatura === _assinatura) return;
        _assinatura = assinatura;
        _ultimo = dados;
        pintar(dados);
    } catch (erro) {
        if (!_ultimo) pintar(null);
    }
}

export function precarregarConectores() {
    return fetch('/api/conectores')
        .then((resp) => resp.json())
        .then((dados) => {
            _ultimo = dados;
        });
}
