import { esconderIconTooltip, mostrarIconTooltip, resetSendButton, showAlert } from './ui.js';
import { state } from './state.js';
import { btnSend, inputText } from './dom.js';
import { abrirCamada, fecharCamada, registrarCamada } from './camadas.js';

const INTERVALO_DE_SINCRONIA = 30000;
const TOLERANCIA = 60;
const TEXTO_DO_CADEADO = 'Agente hibernando';
const SVG_LIXEIRA = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>';
const SVG_CADEADO_DO_ENVIO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>';

let _alvo = 0;
let _total = 0;
let _relogio = null;
let _relogioDeSincronia = null;
let _modo = 'fixo';
let _rotulo = '';
let _motivo = '';
let _nota = '';
let _areaDoAlarme = '';
let _pastaDoAlarme = '';
let _alarmes = [];
let _assinatura = '';
let _visivel = false;
let _pillAberta = false;
let _suspenso = false;
let _fechandoTimer = null;
let _sincroniaAtrasada = null;
let _travaAplicada = false;
const _destravadas = new Set();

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

/* Cada papel existe UMA vez por vista (chat e terminal): a pintura e a mesma
   para todas as copias, por isso se le por papel e nunca por id. */
function _todos(papel) {
    return Array.from(document.querySelectorAll(`[data-despertador="${papel}"]`));
}

function _elementos() {
    return {
        linhas: _todos('linha'),
        barras: _todos('barra'),
        textos: _todos('texto'),
        quandos: _todos('quando'),
        projetos: _todos('projeto'),
        cancelares: _todos('cancelar'),
        detalhes: _todos('detalhe'),
        notas: _todos('nota'),
        titulos: _todos('titulo-linha'),
        relogios: _todos('relogio'),
        cards: _todos('cards'),
        topos: _todos('topo'),
        icone: document.getElementById('btn-despertador-icone'),
        anel: document.getElementById('despertador-icone-anel'),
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
    const { textos, quandos } = _elementos();
    if (!textos.length) return;
    const restante = _alvo - Date.now() / 1000;
    const acabou = _modo !== 'decorrido' && restante <= 0;
    for (const texto of textos) texto.textContent = acabou ? 'a acordar' : _descricao();
    for (const quando of quandos) {
        quando.textContent = acabou ? 'a acordar agora' : _textoDaContagem(restante);
        quando.classList.toggle('expirou', acabou);
    }
    _pintarProjeto();
    _pintarRelogio(_modo === 'fixo' ? 0 : _alvo);
    if (acabou) _pintarAnel(1);
    else if (_modo === 'restante' && _total > 0) _pintarAnel(1 - Math.max(0, restante) / _total);
    else _pintarAnel(0);
}

function _pintarRelogio(instante) {
    const { relogios } = _elementos();
    if (!relogios.length) return;
    const quando = instante > 0 ? new Date(instante * 1000) : new Date();
    const minutos = quando.getMinutes() + quando.getSeconds() / 60;
    const horas = (quando.getHours() % 12) + minutos / 60;
    for (const relogio of relogios) {
        const ponteiroMinuto = relogio.querySelector('[data-despertador="ponteiro-minuto"]');
        const ponteiroHora = relogio.querySelector('[data-despertador="ponteiro-hora"]');
        if (ponteiroMinuto) ponteiroMinuto.style.transform = `rotate(${(minutos * 6).toFixed(2)}deg)`;
        if (ponteiroHora) ponteiroHora.style.transform = `rotate(${(horas * 30).toFixed(2)}deg)`;
    }
}

function _pintarAnel(fracao) {
    const { anel } = _elementos();
    if (!anel) return;
    const limite = Math.max(0, Math.min(1, fracao));
    anel.style.strokeDashoffset = String(100 - limite * 100);
}

function _pintarProjeto() {
    const { projetos } = _elementos();
    if (!projetos.length) return;
    const lista = Array.isArray(_alarmes) ? _alarmes : [];
    const nome = lista.length > 1 ? '' : _nomeDoProjeto();
    for (const projeto of projetos) {
        projeto.textContent = nome;
        projeto.hidden = !nome;
    }
}

function _textoDoAlarme(item) {
    const alvo = Number(item && item.gatilho && item.gatilho.alvo_ts) || 0;
    const hora = alvo > 0 ? _horaDoRelogio(alvo) : '';
    if (item && item.estado === 'disparado') return hora ? `Acordou às ${hora}` : 'Acordou';
    return hora ? `Volto às ${hora}` : 'Volto em breve';
}

function _pintarCards() {
    const { cards, topos } = _elementos();
    if (!cards.length) return;
    const lista = Array.isArray(_alarmes) ? _alarmes : [];
    const mostrar = lista.length > 1;
    for (const topo of topos) topo.hidden = mostrar;
    for (const caixa of cards) {
        caixa.innerHTML = '';
        caixa.hidden = !mostrar;
        if (!mostrar) continue;
        for (const item of lista) {
            const botao = document.createElement('button');
            botao.type = 'button';
            botao.className = 'despertador-card' + (item.area === _areaDoAlarme ? ' escolhido' : '');
            const nome = document.createElement('span');
            nome.textContent = String(item.nome || item.area || '?');
            const hora = document.createElement('span');
            hora.className = 'despertador-card-hora';
            hora.textContent = item.estado === 'disparado'
                ? 'acordou'
                : _humano(Math.max(0, Number(item.falta) || 0));
            const lixeira = document.createElement('span');
            lixeira.className = 'despertador-card-lixeira';
            lixeira.setAttribute('role', 'button');
            lixeira.setAttribute('aria-label', 'Cancelar o despertar de ' + nome.textContent);
            lixeira.innerHTML = SVG_LIXEIRA;
            lixeira.addEventListener('click', (evento) => {
                evento.stopPropagation();
                esconderIconTooltip();
                _cancelarArea(item.area);
            });
            botao.append(nome, hora, lixeira);
            const ponto = { x: 0, y: 0 };
            const anotarPonto = (evento) => {
                ponto.x = evento.clientX;
                ponto.y = evento.clientY;
            };
            botao.addEventListener('mouseenter', (evento) => {
                anotarPonto(evento);
                mostrarIconTooltip(botao, _textoDoAlarme(item), false, ponto);
            });
            botao.addEventListener('mousemove', anotarPonto);
            botao.addEventListener('mouseleave', esconderIconTooltip);
            botao.addEventListener('click', (evento) => {
                evento.stopPropagation();
                esconderIconTooltip();
                _selecionarArea(item.area);
            });
            caixa.appendChild(botao);
        }
    }
}

function _areaHibernando() {
    const area = _areaAtiva();
    if (!area) return false;
    const vivos = Array.isArray(_alarmes) ? _alarmes : [];
    const meu = vivos.find((item) => item && item.area === area);
    return !!meu && meu.estado === 'armado';
}

function _travaDoEnvioDeveEstar() {
    return !state.isGenerating && _areaHibernando() && !_destravadas.has(_areaAtiva());
}

function _aplicarTravaDoEnvio() {
    if (!btnSend || !inputText) return;
    const travar = _travaDoEnvioDeveEstar();
    if (travar) {
        if (!_travaAplicada) {
            _travaAplicada = true;
            btnSend.innerHTML = SVG_CADEADO_DO_ENVIO;
            btnSend.title = 'O agente esta hibernando. Clique para destravar e escrever.';
            btnSend.classList.remove('opacity-50', 'cursor-default');
        }
        btnSend.disabled = false;
        inputText.placeholder = TEXTO_DO_CADEADO;
        inputText.disabled = true;
        return;
    }
    if (!_travaAplicada) return;
    _travaAplicada = false;
    inputText.disabled = false;
    inputText.placeholder = 'Digite seu comando aqui';
    if (!state.isGenerating) resetSendButton();
}

function _destravarEnvio() {
    if (!_travaAplicada) return;
    _destravadas.add(_areaAtiva());
    _aplicarTravaDoEnvio();
}

export function atualizarTravaDoEnvio() {
    _aplicarTravaDoEnvio();
}

export function envioTravado() {
    return _travaAplicada;
}

export function destravarEnvio() {
    _destravarEnvio();
}

async function _selecionarArea(area) {
    if (!area) return;
    try {
        const resposta = await fetch('/api/despertador?area=' + encodeURIComponent(area));
        const dados = await resposta.json();
        if (dados && dados.ok && (dados.armado || dados.estado === 'disparado')) _mostrar(dados);
    } catch (erro) {
        return;
    }
}

function _aplicarPill() {
    const { linhas, barras, icone } = _elementos();
    const aberta = _visivel && _pillAberta && !_suspenso;
    const fecharAgora = () => {
        for (const barra of barras) {
            barra.hidden = true;
            barra.classList.remove('despertador-sai');
        }
        for (const linha of linhas) linha.hidden = true;
    };
    if (_fechandoTimer) {
        clearTimeout(_fechandoTimer);
        _fechandoTimer = null;
    }
    if (aberta) {
        for (const linha of linhas) linha.hidden = false;
        for (const barra of barras) {
            barra.hidden = false;
            barra.classList.remove('despertador-sai');
        }
    } else if (barras.some((barra) => !barra.hidden)) {
        for (const barra of barras) barra.classList.add('despertador-sai');
        _fechandoTimer = setTimeout(() => {
            _fechandoTimer = null;
            fecharAgora();
        }, 150);
    } else {
        fecharAgora();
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
    const { notas, titulos, detalhes } = _elementos();
    const conteudo = String(_nota || '').trim();
    for (const nota of notas) nota.textContent = conteudo;
    for (const titulo of titulos) {
        titulo.classList.toggle('despertador-titulo-clicavel', !!conteudo);
        titulo.setAttribute('aria-expanded', 'false');
    }
    if (!conteudo) {
        for (const detalhe of detalhes) detalhe.classList.remove('aberta');
    }
}

function _alternarDetalhe() {
    const { detalhes, titulos } = _elementos();
    if (!detalhes.length || !_nota) return;
    const abrir = !detalhes[0].classList.contains('aberta');
    for (const detalhe of detalhes) detalhe.classList.toggle('aberta', abrir);
    for (const titulo of titulos) titulo.setAttribute('aria-expanded', abrir ? 'true' : 'false');
}

function _alternarPill() {
    if (!_visivel) return;
    if (_suspenso) {
        _suspenso = false;
        _pillAberta = true;
        abrirCamada('despertador');
        return;
    }
    if (_pillAberta) {
        _pillAberta = false;
        fecharCamada('despertador');
        _aplicarPill();
        return;
    }
    _pillAberta = true;
    abrirCamada('despertador');
}

function _pararRelogio() {
    if (_relogio) clearInterval(_relogio);
    _relogio = null;
}

async function _sincronizar() {
    if (!_visivel) return;
    try {
        const filtro = _areaDoAlarme ? '?area=' + encodeURIComponent(_areaDoAlarme) : '';
        const resposta = await fetch('/api/despertador' + filtro);
        const dados = await resposta.json();
        if (!dados || !dados.ok) return;
        const assinatura = (dados.todos || []).map((t) => `${t.area}:${t.estado || ''}`).join(',');
        if (!dados.armado && dados.estado !== 'disparado') {
            _esconder();
            return;
        }
        if (dados.estado === 'disparado') {
            if (assinatura !== _assinatura) _mostrar(dados);
            _confirmarEntrega(dados.area || _areaDoAlarme);
            _reagendarSincronia(2500);
            return;
        }
        if (assinatura !== _assinatura) {
            _mostrar(dados);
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

function _sincronizarCamadaDespertador() {
    if (!_visivel || !_pillAberta) {
        fecharCamada('despertador');
        return;
    }
    if (_suspenso) return;
    abrirCamada('despertador');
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
    const { barras, textos, cancelares } = _elementos();
    if (!barras.length || !textos.length) return;
    _visivel = true;
    _nota = String((dados && dados.nota) || '');
    _pintarNota();
    _areaDoAlarme = String((dados && dados.area) || '');
    _pastaDoAlarme = String((dados && dados.pasta) || '');
    if (dados && Array.isArray(dados.todos) && dados.todos.length) _alarmes = dados.todos;
    _assinatura = _alarmes.map((a) => `${a.area}:${a.estado || ''}`).join(',');
    _pintarCards();
    const nomeDoAlarme = _nomeDoProjeto();
    for (const cancelar of cancelares) {
        cancelar.title = nomeDoAlarme
            ? `Cancelar o despertar da área ${nomeDoAlarme}`
            : 'Cancelar o despertar agendado';
    }
    _pintarProjeto();
    const falta = Number(dados && dados.falta) || 0;
    const totalDoServidor = Number(dados && dados.total) || 0;
    const decorrido = Number(dados && dados.decorrido) || 0;
    const alvoDoServidor = Number(dados && dados.gatilho && dados.gatilho.alvo_ts) || 0;
    _rotulo = _semPrazo(dados && dados.descricao) || 'agendado';
    _motivo = _semPrazo(dados && dados.motivo) || '';
    _pararRelogio();
    if (falta > 0) {
        _modo = 'restante';
        const novoAlvo = alvoDoServidor > 0 ? alvoDoServidor : Date.now() / 1000 + falta;
        _alvo = novoAlvo;
        _total = totalDoServidor > 0 ? totalDoServidor : falta;
        _pintarContagem();
        _aplicarPill();
        _sincronizarCamadaDespertador();
        _rotularIcone();
        _aplicarTravaDoEnvio();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    if (decorrido > 0) {
        _modo = 'decorrido';
        _alvo = Date.now() / 1000 - decorrido;
        _pintarAnel(1);
        _pintarContagem();
        _aplicarPill();
        _sincronizarCamadaDespertador();
        _rotularIcone();
        _aplicarTravaDoEnvio();
        _relogio = setInterval(_pintarContagem, 1000);
        return;
    }
    _modo = 'fixo';
    _pintarAnel(0);
    _pintarRelogio();
    for (const texto of _elementos().textos) texto.textContent = _rotulo;
    for (const quando of _elementos().quandos) quando.textContent = _rotulo;
    _aplicarPill();
    _sincronizarCamadaDespertador();
    _rotularIcone();
    _aplicarTravaDoEnvio();
    _relogio = setInterval(_pintarRelogio, 1000);
}

function _esconder() {
    const { linhas, barras, detalhes } = _elementos();
    _visivel = false;
    _pillAberta = false;
    _suspenso = false;
    _pararRelogio();
    if (_sincroniaAtrasada) {
        clearTimeout(_sincroniaAtrasada);
        _sincroniaAtrasada = null;
    }
    for (const detalhe of detalhes) detalhe.classList.remove('aberta');
    for (const barra of barras) barra.hidden = true;
    for (const linha of linhas) linha.hidden = true;
    _aplicarPill();
    fecharCamada('despertador');
    _aplicarTravaDoEnvio();
}


function _adotarTurno(turnId) {
    if (!turnId) return;
    state.currentTurnId = turnId;
    state.isGenerating = true;
    window.currentRoundStartedAt = Date.now();
}

async function _atualizarDoServidor() {
    try {
        const resposta = await fetch('/api/despertador');
        const dados = await resposta.json();
        if (!dados || !dados.ok) return;
        if (dados.armado || dados.estado === 'disparado') _mostrar(dados);
        else _esconder();
    } catch (erro) {
        return;
    }
}

function _confirmarEntrega(area) {
    fetch('/api/despertador/entregue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ area: area || '' }),
    }).then((r) => r.json()).then((d) => {
        if (!d || !d.ok) _reagendarSincronia(2500);
    }).catch(() => _reagendarSincronia(2500));
}

export function tratarDespertador(data) {
    const estado = String(data.estado || '');
    if (estado === 'armado') {
        _destravadas.delete(String(data.area || ''));
        _mostrar(data);
        _atualizarDoServidor();
        return;
    }
    if (estado === 'disparado') {
        _pillAberta = true;
        _alarmes = (Array.isArray(_alarmes) ? _alarmes : []).map((item) => (
            item && item.area === data.area ? Object.assign({}, item, { estado: 'disparado' }) : item
        ));
        _mostrar({ descricao: 'acordei agora', area: data.area, pasta: data.pasta });
        if (!data.area || data.area === _areaAtiva()) {
            _adotarTurno(data.proximo_turno || '');
        } else if (typeof window.__axioMarcarTurnoDaArea === 'function') {
            window.__axioMarcarTurnoDaArea(data.area, data.proximo_turno || '');
        }
        _confirmarEntrega(data.area || '');
        _reagendarSincronia(4000);
        return;
    }
    if (estado === 'cancelado' || estado === 'entregue') {
        if (estado === 'cancelado') _destravadas.delete(String(data.area || ''));
        _atualizarDoServidor();
    }
}

export async function cancelarDespertador() {
    const minha = _areaAtiva();
    try {
        const resposta = await fetch('/api/despertador?area=' + encodeURIComponent(minha), { method: 'DELETE' });
        const dados = await resposta.json();
        if (!dados || !dados.ok) return false;
        _destravadas.delete(minha);
        const restante = await fetch('/api/despertador' + (minha ? '?area=' + encodeURIComponent(minha) : ''));
        const outros = await restante.json();
        if (outros && outros.ok && (outros.armado || outros.estado === 'disparado')) _mostrar(outros);
        else _esconder();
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
            fetch('/api/despertador/entregue', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ area: dados.area || '' }),
            }).catch(() => {});
            return;
        }
        _esconder();
    } catch (erro) {
        _esconder();
    }
}

async function _cancelar() {
    return _cancelarArea(_areaDoAlarme || _areaAtiva());
}

async function _cancelarArea(area) {
    try {
        const resposta = await fetch('/api/despertador?area=' + encodeURIComponent(area), { method: 'DELETE' });
        const dados = await resposta.json();
        if (!dados.ok) {
            showAlert('Nao consegui cancelar o despertar.');
            return;
        }
        _destravadas.delete(area);
        if (_areaDoAlarme === area) _areaDoAlarme = '';
        const restante = await fetch('/api/despertador' + (area ? '?area=' + encodeURIComponent(area) : ''));
        const outros = await restante.json();
        if (outros && outros.ok && (outros.armado || outros.estado === 'disparado')) _mostrar(outros);
        else _esconder();
    } catch (erro) {
        showAlert('Servidor indisponivel para cancelar o despertar: ' + erro.message);
    }
}

registrarCamada('despertador', {
    aberta: () => _visivel && _pillAberta,
    mostrar: () => {
        _suspenso = false;
        _aplicarPill();
    },
    esconder: () => {
        _suspenso = true;
        _aplicarPill();
    }
});

export function iniciarDespertador() {
    const { cancelares, titulos, icone } = _elementos();
    for (const cancelar of cancelares) {
        if (cancelar.dataset.ligado === '1') continue;
        cancelar.dataset.ligado = '1';
        cancelar.addEventListener('click', _cancelar);
    }
    for (const titulo of titulos) {
        if (titulo.dataset.ligado === '1') continue;
        titulo.dataset.ligado = '1';
        titulo.addEventListener('click', _alternarDetalhe);
    }
    if (icone && icone.dataset.ligado !== '1') {
        icone.dataset.ligado = '1';
        icone.addEventListener('click', _alternarPill);
    }
    if (btnSend && btnSend.dataset.travaDoEnvio !== '1') {
        btnSend.dataset.travaDoEnvio = '1';
        btnSend.addEventListener('click', (ev) => {
            if (!_travaAplicada) return;
            ev.stopImmediatePropagation();
            _destravarEnvio();
        });
    }
    if (!window.__axioDespertadorAMudarDeArea) {
        window.__axioDespertadorAMudarDeArea = true;
        document.addEventListener('workspace:mudou', () => {
            _atualizarDoServidor();
            _aplicarTravaDoEnvio();
        });
    }
    _vigiarSincronia();
    _carregar();
}
