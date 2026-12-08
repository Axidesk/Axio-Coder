import { showAlert } from './ui.js';
import { state } from './state.js';

const INTERVALO_DE_SINCRONIA = 30000;
const TOLERANCIA = 60;

let _alvo = 0;
let _total = 0;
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
let _pillAberta = false;
let _fechandoTimer = null;
let _sincroniaAtrasada = null;

function _areaAtiva() {
    return typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : '';
}

function _nomeDaPasta(caminho) {
    const partes = String(caminho || '').replace(/\\/g, '/').split('/').filter(Boolean);
    return partes.length ? partes[partes.length - 1] : '';
}

function _nomeDoProjeto() {
    if (!_areaDoAlarme || !_pastaDoAlarme) return '';
    if (_areaAtiva() === _areaDoAlarme) return '';
    return _nomeDaPasta(_pastaDoAlarme);
}

function _elementos() {
    return {
        linha: document.querySelector('.despertador-linha'),
        barra: document.getElementById('despertador-barra'),
        texto: document.getElementById('despertador-texto'),
        quando: document.getElementById('despertador-quando'),
        projeto: document.getElementById('despertador-projeto'),
        cancelar: document.getElementById('btn-despertador-cancelar'),
        detalhe: document.getElementById('despertador-detalhe'),
        nota: document.getElementById('despertador-nota'),
        tituloLinha: document.getElementById('despertador-titulo-linha'),
        icone: document.getElementById('btn-despertador-icone'),
        anel: document.getElementById('despertador-icone-anel'),
        ponteiroHora: document.getElementById('despertador-icone-hora'),
        ponteiroMinuto: document.getElementById('despertador-icone-minuto'),
        ponteiroSegundo: document.getElementById('despertador-icone-segundo'),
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

function _horaCurta(ts) {
    const d = new Date(ts * 1000);
    return `${String(d.getHours()).padStart(2, '0')}h${String(d.getMinutes()).padStart(2, '0')}`;
}

function _horaDoRelogio(ts) {
    const d = new Date(ts * 1000);
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function _textoDaContagem(restante) {
    if (_modo === 'decorrido') return `acordei há ${_humano(Date.now() / 1000 - _alvo)} (${_horaDoRelogio(_alvo)})`;
    return `volto em ${_humano(restante)} (${_horaDoRelogio(_alvo)})`;
}

function _pintarContagem() {
    const { texto, quando } = _elementos();
    if (!texto) return;
    const restante = _alvo - Date.now() / 1000;
    const acabou = _modo !== 'decorrido' && restante <= 0;
    texto.textContent = acabou ? 'a acordar' : _descricao();
    if (quando) {
        quando.textContent = acabou ? 'a acordar agora' : _textoDaContagem(restante);
        quando.classList.toggle('expirou', acabou);
    }
    _pintarProjeto();
    _pintarSegundos();
    if (acabou) _pintarAnel(1);
    else if (_modo === 'restante' && _total > 0) _pintarAnel(1 - Math.max(0, restante) / _total);
    else _pintarAnel(0);
}

function _pintarPonteiros() {
    const { ponteiroHora, ponteiroMinuto } = _elementos();
    if (!ponteiroHora || !ponteiroMinuto || _modo !== 'restante') return;
    const d = new Date(_alvo * 1000);
    const minutos = d.getMinutes() + d.getSeconds() / 60;
    const horas = (d.getHours() % 12) + minutos / 60;
    ponteiroMinuto.setAttribute('transform', `rotate(${(minutos * 6).toFixed(2)} 18 18)`);
    ponteiroHora.setAttribute('transform', `rotate(${(horas * 30).toFixed(2)} 18 18)`);
}

function _pintarSegundos() {
    const { ponteiroSegundo } = _elementos();
    if (!ponteiroSegundo) return;
    const agora = new Date();
    const segundos = agora.getSeconds() + agora.getMilliseconds() / 1000;
    ponteiroSegundo.setAttribute('transform', `rotate(${(segundos * 6).toFixed(2)} 18 18)`);
}

function _pintarAnel(fracao) {
    const { anel } = _elementos();
    if (!anel) return;
    const limite = Math.max(0, Math.min(1, fracao));
    anel.style.strokeDashoffset = String(100 - limite * 100);
}

function _pintarProjeto() {
    const { projeto } = _elementos();
    if (!projeto) return;
    const nome = _nomeDoProjeto();
    projeto.textContent = nome;
    projeto.hidden = !nome;
}

function _aplicarPill() {
    const { linha, barra, icone } = _elementos();
    const aberta = _visivel && _pillAberta;
    if (_fechandoTimer) {
        clearTimeout(_fechandoTimer);
        _fechandoTimer = null;
    }
    if (aberta) {
        if (linha) linha.hidden = false;
        if (barra) {
            barra.hidden = false;
            barra.classList.remove('despertador-sai');
        }
    } else if (barra && !barra.hidden) {
        barra.classList.add('despertador-sai');
        _fechandoTimer = setTimeout(() => {
            _fechandoTimer = null;
            if (barra) {
                barra.hidden = true;
                barra.classList.remove('despertador-sai');
            }
            if (linha) linha.hidden = true;
        }, 150);
    } else {
        if (linha) linha.hidden = true;
        if (barra) barra.hidden = true;
    }
    if (!icone) return;
    icone.hidden = !_visivel;
    icone.classList.toggle('despertador-icone-aceso', aberta);
    icone.setAttribute('aria-expanded', aberta ? 'true' : 'false');
}

function _rotularIcone() {
    const { icone } = _elementos();
    if (!icone) return;
    if (_modo === 'restante') icone.title = `Despertador — volto às ${_horaCurta(_alvo)}`;
    else if (_modo === 'decorrido') icone.title = `Despertador — acordei às ${_horaCurta(_alvo)}`;
    else icone.title = 'Despertador';
}

function _pintarNota() {
    const { nota, tituloLinha, detalhe } = _elementos();
    const conteudo = String(_nota || '').trim();
    if (nota) nota.textContent = conteudo;
    if (tituloLinha) {
        tituloLinha.classList.toggle('despertador-titulo-clicavel', !!conteudo);
        tituloLinha.setAttribute('aria-expanded', 'false');
    }
    if (!conteudo && detalhe) detalhe.classList.remove('aberta');
}

function _alternarDetalhe() {
    const { detalhe, tituloLinha } = _elementos();
    if (!detalhe || !_nota) return;
    const abrir = !detalhe.classList.contains('aberta');
    detalhe.classList.toggle('aberta', abrir);
    if (tituloLinha) tituloLinha.setAttribute('aria-expanded', abrir ? 'true' : 'false');
}

function _alternarPill() {
    if (!_visivel) return;
    _pillAberta = !_pillAberta;
    _aplicarPill();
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
    const { barra, texto, quando, cancelar } = _elementos();
    if (!barra || !texto) return;
    _visivel = true;
    barra.title = 'Despertador';
    _nota = String((dados && dados.nota) || '');
    _pintarNota();
    _areaDoAlarme = String((dados && dados.area) || '');
    _pastaDoAlarme = String((dados && dados.pasta) || '');
    if (cancelar) {
        const nome = _nomeDoProjeto();
        cancelar.title = nome
            ? `Cancelar o despertar da área ${nome}`
            : 'Cancelar o despertar agendado';
    }
    _pintarProjeto();
    const falta = Number(dados && dados.falta) || 0;
    const totalDoServidor = Number(dados && dados.total) || 0;
    const decorrido = Number(dados && dados.decorrido) || 0;
    const alvoDoServidor = Number(dados && dados.gatilho && dados.gatilho.alvo_ts) || 0;
    _rotulo = _semPrazo(dados && dados.descricao) || 'agendado';
    _tipo = String((dados && dados.tipo) || '');
    _motivo = _semPrazo(dados && dados.motivo) || '';
    _pararRelogio();
    if (falta > 0) {
        _modo = 'restante';
        const novoAlvo = alvoDoServidor > 0 ? alvoDoServidor : Date.now() / 1000 + falta;
        _alvo = novoAlvo;
        _total = totalDoServidor > 0 ? totalDoServidor : falta;
        _pintarPonteiros();
        _pintarContagem();
        _aplicarPill();
        _rotularIcone();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    if (decorrido > 0) {
        _modo = 'decorrido';
        _alvo = Date.now() / 1000 - decorrido;
        _pintarAnel(1);
        _pintarContagem();
        _aplicarPill();
        _rotularIcone();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    _modo = 'fixo';
    _pintarAnel(0);
    texto.textContent = _rotulo;
    if (quando) quando.textContent = _rotulo;
    _aplicarPill();
    _rotularIcone();
}

function _esconder() {
    const { linha, barra, detalhe } = _elementos();
    _visivel = false;
    _pillAberta = false;
    _pararRelogio();
    if (_sincroniaAtrasada) {
        clearTimeout(_sincroniaAtrasada);
        _sincroniaAtrasada = null;
    }
    if (detalhe) detalhe.classList.remove('aberta');
    if (barra) barra.hidden = true;
    if (linha) linha.hidden = true;
    _aplicarPill();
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
        _pillAberta = true;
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
    if (!_visivel) return false;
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
            _pillAberta = true;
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
    const { cancelar, tituloLinha, icone } = _elementos();
    if (cancelar && cancelar.dataset.ligado !== '1') {
        cancelar.dataset.ligado = '1';
        cancelar.addEventListener('click', _cancelar);
    }
    if (tituloLinha && tituloLinha.dataset.ligado !== '1') {
        tituloLinha.dataset.ligado = '1';
        tituloLinha.addEventListener('click', _alternarDetalhe);
    }
    if (icone && icone.dataset.ligado !== '1') {
        icone.dataset.ligado = '1';
        icone.addEventListener('click', _alternarPill);
    }
    _vigiarSincronia();
    _carregar();
}
