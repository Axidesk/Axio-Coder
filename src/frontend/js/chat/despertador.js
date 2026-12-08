import { showAlert } from './ui.js';
import { state } from './state.js';

const INTERVALO_DE_SINCRONIA = 30000;
const TOLERANCIA = 60;

let _alvo = 0;
let _relogio = null;
let _relogioDeSincronia = null;
let _modo = 'fixo';
let _rotulo = '';
let _tipo = '';
let _motivo = '';
let _nota = '';
let _areaDoAlarme = '';
let _pastaDoAlarme = '';
let _visivel = false;
let _sincroniaAtrasada = null;

function _areaAtiva() {
    return typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : '';
}

function _nomeDaPasta(caminho) {
    const partes = String(caminho || '').replace(/\\/g, '/').split('/').filter(Boolean);
    return partes.length ? partes[partes.length - 1] : '';
}

function _sufixoDeOutraArea() {
    if (!_areaDoAlarme || !_pastaDoAlarme) return '';
    if (_areaAtiva() === _areaDoAlarme) return '';
    return ' · ' + _nomeDaPasta(_pastaDoAlarme);
}

function _elementos() {
    return {
        linha: document.querySelector('.despertador-linha'),
        barra: document.getElementById('despertador-barra'),
        texto: document.getElementById('despertador-texto'),
        tempo: document.getElementById('despertador-tempo'),
        cancelar: document.getElementById('btn-despertador-cancelar'),
        detalhe: document.getElementById('despertador-detalhe'),
        nota: document.getElementById('despertador-nota'),
        botaoDetalhe: document.getElementById('btn-despertador-detalhe'),
        tituloLinha: document.getElementById('despertador-titulo-linha'),
    };
}

function _humano(segundos) {
    segundos = Math.max(0, Math.round(segundos || 0));
    if (segundos < 60) return `${segundos} s`;
    const minutos = Math.floor(segundos / 60);
    if (minutos < 60) return `${minutos} min`;
    const horas = Math.floor(minutos / 60);
    const resto = minutos % 60;
    if (horas < 24) return resto ? `${horas} h ${resto} min` : `${horas} h`;
    const dias = Math.floor(horas / 24);
    return `${dias} d`;
}

function _descricao() {
    if (_modo === 'restante' && _motivo) return _motivo;
    return _rotulo;
}

function _textoDaContagem(restante) {
    if (_modo === 'decorrido') return `há ${_humano(Date.now() / 1000 - _alvo)}`;
    if (_motivo) return `volto em ${_humano(restante)}`;
    return `faltam ${_humano(restante)}`;
}

function _pintarContagem() {
    const { texto, tempo } = _elementos();
    if (!texto) return;
    const restante = _alvo - Date.now() / 1000;
    const acabou = _modo !== 'decorrido' && restante <= 0;
    texto.textContent = acabou ? 'a acordar' : _descricao() + _sufixoDeOutraArea();
    if (tempo) {
        tempo.textContent = acabou ? '…' : _textoDaContagem(restante);
        tempo.classList.toggle('expirou', acabou);
    }
}

function _pintarNota() {
    const { nota, botaoDetalhe, detalhe } = _elementos();
    const conteudo = String(_nota || '').trim();
    if (nota) nota.textContent = conteudo;
    if (botaoDetalhe) botaoDetalhe.hidden = !conteudo;
    if (!conteudo && detalhe) detalhe.classList.remove('aberta');
    if (!conteudo && botaoDetalhe) botaoDetalhe.classList.remove('active');
}

function _alternarDetalhe() {
    const { detalhe, botaoDetalhe } = _elementos();
    if (!detalhe || !_nota) return;
    const abrir = !detalhe.classList.contains('aberta');
    detalhe.classList.toggle('aberta', abrir);
    if (botaoDetalhe) {
        botaoDetalhe.classList.toggle('active', abrir);
        botaoDetalhe.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    }
}

function _pararRelogio() {
    if (_relogio) clearInterval(_relogio);
    _relogio = null;
}

async function _sincronizar() {
    if (!_visivel) return;
    try {
        const resposta = await fetch('/api/despertador');
        const dados = await resposta.json();
        if (!dados || !dados.ok) return;
        if (!dados.armado) {
            if (dados.estado === 'disparado') return;
            _esconder();
            return;
        }
        const noServidor = Number(dados.falta) || 0;
        const aqui = Math.max(0, _alvo - Date.now() / 1000);
        if (_modo !== 'fixo' && Math.abs(noServidor - aqui) < TOLERANCIA) return;
        _mostrar(dados);
    } catch (erro) {
        return;
    }
}

function _vigiarSincronia() {
    if (!_relogioDeSincronia) {
        _relogioDeSincronia = setInterval(_sincronizar, INTERVALO_DE_SINCRONIA);
    }
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) _sincronizar();
    });
}

function _reagendarSincronia(ms) {
    if (_sincroniaAtrasada) clearTimeout(_sincroniaAtrasada);
    _sincroniaAtrasada = setTimeout(() => {
        _sincroniaAtrasada = null;
        _sincronizar();
    }, ms);
}

function _semPrazo(descricao) {
    return String(descricao || '').replace(/\s*\(no maximo [^)]*\)/i, '');
}

function _mostrar(dados) {
    const { linha, barra, texto, tempo, cancelar } = _elementos();
    if (!barra || !texto) return;
    _visivel = true;
    if (linha) linha.hidden = false;
    barra.hidden = false;
    barra.title = 'Despertador';
    _nota = String((dados && dados.nota) || '');
    _pintarNota();
    _areaDoAlarme = String((dados && dados.area) || '');
    _pastaDoAlarme = String((dados && dados.pasta) || '');
    if (cancelar) {
        const sufixo = _sufixoDeOutraArea();
        cancelar.title = sufixo
            ? `Cancelar o despertar da área ${sufixo.replace(' · ', '')}`
            : 'Cancelar o despertar agendado';
    }
    const falta = Number(dados && dados.falta) || 0;
    const decorrido = Number(dados && dados.decorrido) || 0;
    _rotulo = _semPrazo(dados && dados.descricao) || 'agendado';
    _tipo = String((dados && dados.tipo) || '');
    _motivo = _semPrazo(dados && dados.motivo) || '';
    _pararRelogio();
    if (falta > 0) {
        _modo = 'restante';
        _alvo = Date.now() / 1000 + falta;
        _pintarContagem();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    if (decorrido > 0) {
        _modo = 'decorrido';
        _alvo = Date.now() / 1000 - decorrido;
        _pintarContagem();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    _modo = 'fixo';
    texto.textContent = _rotulo + _sufixoDeOutraArea();
    if (tempo) tempo.textContent = '';
}

function _esconder() {
    const { linha, barra, detalhe, botaoDetalhe } = _elementos();
    _visivel = false;
    _pararRelogio();
    if (_sincroniaAtrasada) {
        clearTimeout(_sincroniaAtrasada);
        _sincroniaAtrasada = null;
    }
    if (detalhe) detalhe.classList.remove('aberta');
    if (botaoDetalhe) botaoDetalhe.classList.remove('active');
    if (barra) barra.hidden = true;
    if (linha) linha.hidden = true;
}


function _adotarTurno(turnId) {
    if (!turnId) return;
    state.currentTurnId = turnId;
    state.isGenerating = true;
    window.currentRoundStartedAt = Date.now();
}

export function tratarDespertador(data) {
    const estado = String(data.estado || '');
    if (estado === 'armado') {
        _mostrar(data);
        return;
    }
    if (estado === 'disparado') {
        _mostrar({ descricao: 'acordei agora', area: data.area, pasta: data.pasta });
        if (!data.area || data.area === _areaAtiva()) {
            _adotarTurno(data.proximo_turno || '');
        } else if (typeof window.__axioMarcarTurnoDaArea === 'function') {
            window.__axioMarcarTurnoDaArea(data.area, data.proximo_turno || '');
        }
        fetch('/api/despertador/entregue', { method: 'POST' }).catch(() => {});
        _reagendarSincronia(4000);
        return;
    }
    if (estado === 'cancelado' || estado === 'entregue') {
        _esconder();
    }
}

export async function cancelarDespertador() {
    const { barra } = _elementos();
    if (!barra || barra.hidden) return false;
    const minha = _areaAtiva();
    if (_areaDoAlarme && _areaDoAlarme !== minha) return false;
    _pararRelogio();
    _esconder();
    try {
        await fetch('/api/despertador?area=' + encodeURIComponent(minha), { method: 'DELETE' });
        return true;
    } catch (e) {
        return false;
    }
}

async function _carregar() {
    try {
        const resposta = await fetch('/api/despertador');
        const dados = await resposta.json();
        if (!dados || !dados.ok) return;
        if (dados.armado) {
            _mostrar(dados);
            return;
        }
        if (dados.estado === 'disparado') {
            _mostrar({ descricao: 'acordei agora' });
            fetch('/api/despertador/entregue', { method: 'POST' }).catch(() => {});
            return;
        }
        _esconder();
    } catch (erro) {
        _esconder();
    }
}

async function _cancelar() {
    try {
        const resposta = await fetch('/api/despertador', { method: 'DELETE' });
        const dados = await resposta.json();
        if (!dados.ok) {
            showAlert('Nao consegui cancelar o despertar.');
            return;
        }
        _esconder();
    } catch (erro) {
        showAlert('Servidor indisponivel para cancelar o despertar: ' + erro.message);
    }
}

export function iniciarDespertador() {
    const { cancelar, botaoDetalhe, tituloLinha } = _elementos();
    if (cancelar && cancelar.dataset.ligado !== '1') {
        cancelar.dataset.ligado = '1';
        cancelar.addEventListener('click', _cancelar);
    }
    if (botaoDetalhe && botaoDetalhe.dataset.ligado !== '1') {
        botaoDetalhe.dataset.ligado = '1';
        botaoDetalhe.addEventListener('click', (e) => {
            e.stopPropagation();
            _alternarDetalhe();
        });
    }
    if (tituloLinha && tituloLinha.dataset.ligado !== '1') {
        tituloLinha.dataset.ligado = '1';
        tituloLinha.addEventListener('click', _alternarDetalhe);
    }
    _vigiarSincronia();
    _carregar();
}
