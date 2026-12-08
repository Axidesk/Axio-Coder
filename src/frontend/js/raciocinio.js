const EMBUTIDO = new URLSearchParams(location.search).get('embutido') === '1';
const PAI = EMBUTIDO && window.parent !== window ? window.parent : null;
const OUVINTES_DO_PAI = new Map();

function ouvirDoPai(tipo, fn) {
    if (!OUVINTES_DO_PAI.has(tipo)) OUVINTES_DO_PAI.set(tipo, []);
    OUVINTES_DO_PAI.get(tipo).push(fn);
}

function enviarAoPai(mensagem) {
    if (!PAI) return;
    try {
        PAI.postMessage(Object.assign({ origem: 'rc-embutido' }, mensagem), '*');
    } catch (erro) {}
}

if (PAI) {
    window.addEventListener('message', (evento) => {
        const dados = evento.data;
        if (!dados || dados.origem !== 'axio-raciocinio') return;
        const ouvintes = OUVINTES_DO_PAI.get(dados.tipo);
        if (!ouvintes) return;
        for (const fn of ouvintes) fn(dados);
    });
}

function transporteEmbutido() {
    return {
        aoAbrir: (fn) => ouvirDoPai('abrir', () => fn()),
        aoEvento: (fn) => ouvirDoPai('evento', (dados) => fn(dados.evento)),
        aoHistorico: (fn) => ouvirDoPai('historico', (dados) => fn(dados.eventos || [])),
        aoRecolha: (fn) => ouvirDoPai('recolha', (dados) => fn(!!dados.valor)),
        aoAnimando: (fn) => ouvirDoPai('animando', (dados) => fn(!!dados.valor)),
        aoSair: (fn) => ouvirDoPai('sair', () => fn()),
        aoLargo: (fn) => ouvirDoPai('largo', (dados) => fn(!!dados.valor)),
        aoEscala: () => {},
        alternar: () => {
            definirRecolha(!recolhido);
            enviarAoPai({ tipo: 'estado', recolhido, largo: document.body.classList.contains('rc-largo') });
        },
        largo: () => {
            const alvo = !document.body.classList.contains('rc-largo');
            definirLargo(alvo);
            enviarAoPai({ tipo: 'estado', recolhido, largo: alvo });
        }
    };
}

const api = window.raciocinio || (PAI ? transporteEmbutido() : {
    aoAbrir: () => {},
    aoEvento: () => {},
    aoHistorico: () => {},
    aoRecolha: () => {},
    aoLargo: () => {},
    aoAnimando: () => {},
    aoSair: () => {},
    aoEscala: () => {},
    alternar: () => {},
    largo: () => {}
});

const botao = document.getElementById('rc-recolher');
const botaoLargo = document.getElementById('rc-largo');
const contador = document.getElementById('rc-contador');
const registo = document.getElementById('rc-registo');

const MARGEM_DO_FIM_PX = 4;
const VIGIA_DA_ENTRADA_MS = 1000;

let recolhido = true;
let passos = 0;
let colado = true;
let pendentes = [];
let agendado = 0;
let entradaResolvida = false;
let escala = 1;

function limpar() {
    if (agendado) {
        cancelAnimationFrame(agendado);
        agendado = 0;
    }
    pendentes = [];
    while (registo.firstChild) registo.removeChild(registo.firstChild);
    registo.classList.remove('rc-por-cima');
    registo.scrollTop = 0;
    passos = 0;
    contador.textContent = '';
    colado = true;
}

function noFimDoRegisto() {
    return registo.scrollHeight - registo.scrollTop - registo.clientHeight <= MARGEM_DO_FIM_PX;
}

function marcarCorteNoTopo() {
    registo.classList.toggle('rc-por-cima', registo.scrollTop > 2);
}

function colarAoFundo() {
    registo.scrollTop = registo.scrollHeight;
    marcarCorteNoTopo();
}

function marcarGesto() {
    colado = false;
}

function acompanharRolagem() {
    marcarCorteNoTopo();
    colado = noFimDoRegisto();
}

function linhaDaFerramenta(evento) {
    const linha = document.createElement('div');
    linha.className = 'rc-ferramenta';
    const nome = document.createElement('span');
    nome.className = 'rc-nome';
    nome.textContent = evento.nome || '';
    linha.appendChild(nome);
    if (evento.resumo) {
        const resumo = document.createElement('span');
        resumo.className = 'rc-resumo';
        resumo.textContent = evento.resumo;
        linha.appendChild(resumo);
    }
    return linha;
}

function linhaDoPensamento(evento) {
    const linha = document.createElement('p');
    linha.className = 'rc-pensamento';
    linha.textContent = evento.texto || '';
    return linha;
}

function despejar() {
    agendado = 0;
    const lista = pendentes;
    pendentes = [];
    if (!lista.length) return;
    for (const evento of lista) {
        registo.appendChild(evento.tipo === 'ferramenta' ? linhaDaFerramenta(evento) : linhaDoPensamento(evento));
        passos += 1;
    }
    contador.textContent = String(passos);
    contador.title = passos === 1 ? '1 passo' : passos + ' passos';
    if (colado) colarAoFundo();
}

function agendarDespejo() {
    if (agendado) return;
    agendado = requestAnimationFrame(despejar);
}

function aplicar(evento) {
    if (!evento || !evento.tipo || evento.tipo === 'estado') return;
    if (evento.tipo === 'ferramenta' || evento.tipo === 'pensamento') {
        pendentes.push(evento);
        agendarDespejo();
        return;
    }
    limpar();
    if (evento.tipo === 'inicio') definirRecolha(true);
}

function rotuloDaRecolha() {
    return recolhido ? 'Exibir' : 'Recolher';
}

function definirRecolha(valor) {
    recolhido = !!valor;
    document.body.classList.toggle('rc-recolhido', recolhido);
    rotular(botao, rotuloDaRecolha());
}

function alternarRecolha() {
    api.alternar();
}

function alternarLargo() {
    api.largo();
}

function definirLargo(valor) {
    const alvo = !!valor;
    document.body.classList.toggle('rc-largo', alvo);
    const texto = alvo ? 'Restaurar' : 'Maximizar';
    rotular(botaoLargo, texto);
}

function definirAnimando(valor) {
    document.body.classList.toggle('rc-animando', !!valor);
}

const dica = document.createElement('div');
dica.id = 'rc-dica';
document.body.appendChild(dica);

let dicaAgendada = 0;

function mostrarDica(alvo) {
    const texto = alvo.dataset.ajuda;
    if (!texto) return;
    dica.textContent = texto;
    dica.style.left = '0px';
    dica.style.top = '0px';
    dica.classList.add('rc-dica-visivel');
    const caixa = alvo.getBoundingClientRect();
    const largura = dica.offsetWidth;
    const altura = dica.offsetHeight;
    let esquerda = caixa.left + caixa.width / 2 - largura / 2;
    let topo = caixa.top - altura - 8;
    if (esquerda < 8) esquerda = 8;
    if (esquerda + largura > window.innerWidth - 8) esquerda = window.innerWidth - 8 - largura;
    if (topo < 8) topo = caixa.bottom + 8;
    dica.style.left = esquerda + 'px';
    dica.style.top = topo + 'px';
}

function esconderDica() {
    clearTimeout(dicaAgendada);
    dica.classList.remove('rc-dica-visivel');
}

function rotular(alvo, texto) {
    alvo.dataset.ajuda = texto;
    alvo.setAttribute('aria-label', texto);
}

function instalarDica(alvo) {
    const titulo = alvo.getAttribute('title');
    if (titulo) alvo.dataset.ajuda = titulo;
    alvo.removeAttribute('title');
    alvo.addEventListener('pointerenter', () => {
        clearTimeout(dicaAgendada);
        dicaAgendada = setTimeout(() => mostrarDica(alvo), 500);
    });
    alvo.addEventListener('pointerleave', esconderDica);
    alvo.addEventListener('pointerdown', esconderDica);
}

function animarEntrada() {
    entradaResolvida = true;
    document.body.classList.remove('rc-saindo');
}

function aplicarEscala(zoom) {
    escala = zoom > 0 && zoom < 4 ? zoom : 1;
    document.documentElement.style.setProperty('--rc-zoom', String(escala));
}

function sair() {
    document.body.classList.add('rc-saindo');
    setTimeout(() => {
        if (document.body.classList.contains('rc-saindo')) animarEntrada();
    }, VIGIA_DA_ENTRADA_MS + 200);
}

botao.addEventListener('click', alternarRecolha);
botaoLargo.addEventListener('click', alternarLargo);
instalarDica(botao);
instalarDica(botaoLargo);
registo.addEventListener('scroll', acompanharRolagem, { passive: true });
registo.addEventListener('wheel', marcarGesto, { passive: true });
registo.addEventListener('pointerdown', marcarGesto, { passive: true });
new ResizeObserver(marcarCorteNoTopo).observe(registo);
definirRecolha(true);
document.body.classList.add('rc-saindo');
setTimeout(() => {
    if (!entradaResolvida) animarEntrada();
}, VIGIA_DA_ENTRADA_MS);
function _tentar(fn) {
    try {
        fn();
    } catch (erro) {
        console.error('raciocinio: ligacao falhou', erro);
    }
}
_tentar(() => api.aoAbrir(animarEntrada));
_tentar(() => api.aoEscala(aplicarEscala));
_tentar(() => api.aoSair(sair));
_tentar(() => api.aoRecolha(definirRecolha));
_tentar(() => api.aoLargo(definirLargo));
_tentar(() => api.aoAnimando(definirAnimando));
_tentar(() => api.aoEvento(aplicar));
_tentar(() => api.aoHistorico((lista) => {
    limpar();
    for (const evento of lista) aplicar(evento);
}));
if (EMBUTIDO) {
    document.body.classList.add('rc-embutido');
    animarEntrada();
    enviarAoPai({ tipo: 'pronto' });
}
