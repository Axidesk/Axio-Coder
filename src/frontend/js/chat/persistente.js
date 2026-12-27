let _ultimo = null;
let _relogio = null;

function _duracao(segundos) {
    const s = Math.max(0, Math.floor(Number(segundos) || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    if (h) return `${h}h${String(m).padStart(2, '0')}min`;
    if (m) return `${m}min${String(r).padStart(2, '0')}s`;
    return `${r}s`;
}

function _tempo(dados) {
    const inicio = Number(dados && dados.inicio) || 0;
    if (!inicio) return _duracao(0);
    const fim = Number(dados && dados.fim) || 0;
    const agora = fim || Math.floor(Date.now() / 1000);
    return _duracao(agora - inicio);
}

function _texto(dados) {
    return `Tarefa ${dados.volta || 1}: ${_tempo(dados)}`;
}

function _pararRelogio() {
    if (_relogio) {
        clearInterval(_relogio);
        _relogio = null;
    }
}

async function _carregar() {
    try {
        const resposta = await fetch('/api/persistente');
        const dados = await resposta.json();
        if (dados && dados.ok) {
            _ultimo = dados;
            _pintar(dados);
        }
    } catch (erro) {
        return;
    }
}

function _pintar(dados) {
    const secao = document.getElementById('context-popup-persistente');
    const texto = document.getElementById('persistente-texto');
    const item = document.getElementById('persistente-item');
    const visivel = !!(dados && dados.situacao && dados.situacao !== 'vazia');
    if (secao) secao.hidden = !visivel;
    if (texto && visivel) texto.textContent = _texto(dados);
    const ativa = visivel && dados.situacao === 'ativa';
    if (item) item.dataset.estado = ativa ? 'a trabalhar' : 'parado';
    _pararRelogio();
    if (ativa) {
        _relogio = setInterval(() => {
            if (!_ultimo) return;
            const alvo = document.getElementById('persistente-texto');
            if (alvo) alvo.textContent = _texto(_ultimo);
        }, 1000);
    }
}

export function tratarPersistente(data) {
    if (!data) return;
    _ultimo = data;
    _pintar(data);
}

export function iniciarPersistente() {
    _carregar();
    document.addEventListener('workspace:mudou', _carregar);
    document.addEventListener('workspace:fechada', _carregar);
}
