import { showAlert } from './ui.js';
import { closeSettingsModal } from './settings.js';
import { abrirAbaWeb } from '../editor/preview_abas.js';

let _ultimo = null;
let _assinatura = '';
let _vigia = null;
let _abrindo = false;

const SVG = {
    youtube: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="M10.5 9.6 15 12l-4.5 2.4z"/></svg>',
    instagram: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="3.6"/><circle cx="17.2" cy="6.8" r="0.9" fill="currentColor" stroke="none"/></svg>',
    tiktok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4v10.4a3.6 3.6 0 1 1-3.6-3.6"/><path d="M14 4c.5 2.7 2.3 4.1 4.7 4.4"/></svg>'
};

async function iniciarConexaoYouTube(botao) {
    if (_abrindo) return;
    _abrindo = true;
    const rotulo = botao.textContent;
    botao.disabled = true;
    botao.textContent = 'Abrindo…';
    try {
        const resp = await fetch('/api/conectores/youtube/conectar', { method: 'POST' });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) throw new Error((dados && dados.erro) || 'falha ao iniciar o login');
        abrirAbaWeb(dados.url);
        if (window.WorkspaceView && typeof window.WorkspaceView.setView === 'function') {
            window.WorkspaceView.setView('preview');
        }
        closeSettingsModal();
    } catch (erro) {
        showAlert('Não consegui iniciar a conexão: ' + erro.message);
        botao.disabled = false;
        botao.textContent = rotulo;
    } finally {
        _abrindo = false;
    }
}

function seloDeEstado(c) {
    const selo = document.createElement('span');
    selo.className = 'conectores-selo' + (c.conectado ? '' : ' pendente');
    selo.textContent = c.conectado ? 'Conectado' : 'Pendente';
    if (!c.conectado && c.nota) selo.title = c.nota;
    return selo;
}

function botaoDeConectar(c) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'conectores-botao';
    botao.textContent = c.conectado ? 'Reconectar' : 'Conectar';
    botao.title = 'Abre o login do Google na aba de preview e guarda o token do canal no Axio';
    botao.addEventListener('click', () => iniciarConexaoYouTube(botao));
    return botao;
}

function linhaDoConector(c) {
    const linha = document.createElement('div');
    linha.className = 'conectores-linha';
    linha.dataset.conector = c.id;

    const icone = document.createElement('span');
    icone.className = 'conectores-icone';
    icone.dataset.rede = c.id;
    icone.innerHTML = SVG[c.id] || '';
    linha.appendChild(icone);

    const texto = document.createElement('div');
    texto.className = 'skills-texto';
    const nome = document.createElement('div');
    nome.className = 'skills-nome';
    nome.textContent = c.nome;
    texto.appendChild(nome);
    const detalhe = document.createElement('div');
    detalhe.className = 'skills-descricao';
    const partes = [];
    if (c.conectado && c.conta) partes.push(c.conta);
    if (c.detalhe) partes.push(c.detalhe);
    detalhe.textContent = partes.join(' · ');
    texto.appendChild(detalhe);
    linha.appendChild(texto);

    const lado = document.createElement('div');
    lado.className = 'conectores-lado';
    lado.appendChild(seloDeEstado(c));
    if (c.pode_conectar) lado.appendChild(botaoDeConectar(c));
    linha.appendChild(lado);
    return linha;
}

function pintar(dados) {
    const lista = document.getElementById('conectores-lista');
    if (!lista) return;
    _assinatura = JSON.stringify(dados);
    _ultimo = dados;
    lista.innerHTML = '';
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler os conectores.';
        lista.appendChild(vazio);
        return;
    }
    for (const c of (dados.conectores || [])) lista.appendChild(linhaDoConector(c));
}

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
        if (!forcar && JSON.stringify(dados) === _assinatura) return;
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
