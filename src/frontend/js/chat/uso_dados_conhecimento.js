import { showAlert } from './ui.js';
import { linhaDeOpcao } from './memorias.js';

let _expandido = false;
let _notaAberta = null;
let _editandoNota = false;
let _notas = null;
let _texto = '';

export function conhecimentoOcupado() {
    return _expandido || _editandoNota;
}

export function fecharConhecimento() {
    if (!_expandido) return;
    _expandido = false;
    _notaAberta = null;
    _editandoNota = false;
    const clip = document.getElementById('dados-conhecimento-clip');
    if (clip) clip.classList.remove('aberto');
    const lista = listaDeNotas();
    if (lista) lista.style.maxHeight = '';
}

function listaDeNotas() {
    return document.querySelector('#dados-conhecimento-clip .dados-notas');
}

function limiteDaJanela() {
    const modal = document.getElementById('settings-modal-content');
    return (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
}

function ajustarAlturaDaLista() {
    if (!_expandido) return;
    const lista = listaDeNotas();
    if (!lista) return;
    if (!_notaAberta) {
        lista.style.maxHeight = '';
        return;
    }
    const topo = lista.getBoundingClientRect().top;
    lista.style.maxHeight = Math.max(240, Math.floor(limiteDaJanela() - topo - 10)) + 'px';
}

function ajustarAlturaDoEditorDaNota() {
    if (!_expandido || !_editandoNota) return;
    const area = document.querySelector('#dados-conhecimento-clip .dados-nota-editor');
    if (!area) return;
    const acoes = area.parentElement.querySelector('.dados-editor-acoes');
    const topo = area.getBoundingClientRect().top;
    const abaixo = 8 + (acoes ? acoes.getBoundingClientRect().height : 32) + 12;
    area.style.height = Math.max(240, Math.floor(limiteDaJanela() - topo - abaixo)) + 'px';
}

window.addEventListener('resize', () => {
    ajustarAlturaDaLista();
    ajustarAlturaDoEditorDaNota();
});

export function pintarConhecimento(bloco) {
    _expandido = false;
    _notaAberta = null;
    _editandoNota = false;
    _notas = null;
    const alvo = document.getElementById('dados-conhecimento');
    if (!alvo) return;
    alvo.innerHTML = '';
    if (!bloco) return;
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao dados-cartao-conhecimento';
    const linha = linhaDeOpcao(bloco, 'usar_conhecimento', 'Conhecimento');
    const caixa = linha.querySelector('.skills-texto');
    if (caixa) {
        caixa.classList.add('dados-clicavel');
        caixa.title = 'Ver as notas do conhecimento';
        caixa.addEventListener('click', () => alternar());
    }
    cartao.appendChild(linha);
    const clip = document.createElement('div');
    clip.className = 'dados-editor-clip';
    clip.id = 'dados-conhecimento-clip';
    const interno = document.createElement('div');
    interno.className = 'dados-editor-inner';
    const corpo = document.createElement('div');
    corpo.className = 'dados-conhecimento-corpo';
    interno.appendChild(corpo);
    clip.appendChild(interno);
    cartao.appendChild(clip);
    alvo.appendChild(cartao);
}

async function alternar() {
    if (_editandoNota) return;
    if (_expandido) {
        fecharConhecimento();
        return;
    }
    _expandido = true;
    _notaAberta = null;
    const clip = document.getElementById('dados-conhecimento-clip');
    if (clip) clip.classList.add('aberto');
    await carregarNotas();
}

async function carregarNotas() {
    const corpo = document.querySelector('#dados-conhecimento-clip .dados-conhecimento-corpo');
    if (!corpo) return;
    corpo.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'dados-vazio';
    aviso.textContent = 'A carregar...';
    corpo.appendChild(aviso);
    try {
        const resp = await fetch('/api/memorias/conhecimento');
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        _notas = r.notas || [];
    } catch (e) {
        showAlert('N\u00e3o consegui ler as notas: ' + e.message);
        corpo.innerHTML = '';
        return;
    }
    desenhar(corpo);
}

function desenhar(corpo) {
    corpo.innerHTML = '';
    if (!_notas || !_notas.length) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Nenhuma nota ainda. Eu escrevo aqui o que aprendo do projeto.';
        corpo.appendChild(vazio);
        return;
    }
    const lista = document.createElement('div');
    lista.className = 'dados-notas';
    for (const nota of _notas) lista.appendChild(caixaDaNota(nota));
    corpo.appendChild(lista);
    if (_notaAberta) {
        const existe = Array.from(lista.children).some((c) => c.dataset.titulo === _notaAberta);
        if (existe) abrirNota(_notaAberta);
        else _notaAberta = null;
    }
}

function caixaDe(titulo) {
    if (!titulo) return null;
    return Array.from(document.querySelectorAll('#dados-conhecimento-clip .dados-nota-caixa'))
        .find((c) => c.dataset.titulo === titulo) || null;
}

function caixaDaNota(nota) {
    const caixa = document.createElement('div');
    caixa.className = 'dados-nota-caixa' + (nota.titulo === _notaAberta ? ' aberta' : '');
    caixa.dataset.titulo = nota.titulo;
    const cabeca = document.createElement('div');
    cabeca.className = 'dados-nota';
    const nome = document.createElement('div');
    nome.className = 'dados-nota-nome';
    nome.textContent = nota.titulo;
    const meta = document.createElement('div');
    meta.className = 'dados-nota-meta';
    meta.textContent = `${nota.data} \u00b7 ${String(nota.kb).replace('.', ',')} KB`;
    const editar = document.createElement('button');
    editar.type = 'button';
    editar.className = 'conectores-botao dados-nota-editar';
    editar.textContent = 'Editar';
    editar.title = 'Editar o texto da nota';
    editar.addEventListener('click', (e) => {
        e.stopPropagation();
        entrarEmEdicaoDaNota();
    });
    cabeca.append(nome, meta, editar);
    cabeca.addEventListener('click', () => {
        if (_editandoNota) return;
        if (_notaAberta === nota.titulo) fecharNota();
        else abrirNota(nota.titulo);
    });
    const clip = document.createElement('div');
    clip.className = 'dados-nota-clip';
    const interno = document.createElement('div');
    interno.className = 'dados-nota-inner';
    const corpo = document.createElement('div');
    corpo.className = 'dados-nota-corpo';
    interno.appendChild(corpo);
    clip.appendChild(interno);
    caixa.append(cabeca, clip);
    return caixa;
}

function marcarAberta(titulo) {
    document.querySelectorAll('#dados-conhecimento-clip .dados-nota-caixa').forEach((el) => {
        el.classList.toggle('aberta', el.dataset.titulo === titulo);
    });
}

function fecharNota() {
    _notaAberta = null;
    _editandoNota = false;
    marcarAberta(null);
    const lista = listaDeNotas();
    if (lista) lista.style.maxHeight = '';
}

async function abrirNota(titulo) {
    _notaAberta = titulo;
    _editandoNota = false;
    const caixa = caixaDe(titulo);
    if (!caixa) return;
    marcarAberta(titulo);
    const corpo = caixa.querySelector('.dados-nota-corpo');
    corpo.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'dados-vazio';
    aviso.textContent = 'A carregar...';
    corpo.appendChild(aviso);
    ajustarAlturaDaLista();
    try {
        const resp = await fetch('/api/memorias/conhecimento/nota?titulo=' + encodeURIComponent(titulo));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_notaAberta !== titulo) return;
        _texto = r.texto || '';
    } catch (e) {
        showAlert('N\u00e3o consegui ler a nota: ' + e.message);
        fecharNota();
        return;
    }
    mostrarNota();
}

function mostrarNota() {
    const caixa = caixaDe(_notaAberta);
    if (!caixa) return;
    const corpo = caixa.querySelector('.dados-nota-corpo');
    corpo.innerHTML = '';
    const texto = document.createElement('div');
    texto.className = 'dados-nota-texto';
    if (_texto.trim()) {
        texto.textContent = _texto;
    } else {
        texto.textContent = '(nota vazia)';
        texto.classList.add('vazia');
    }
    corpo.appendChild(texto);
    ajustarAlturaDaLista();
}

function entrarEmEdicaoDaNota() {
    const caixa = caixaDe(_notaAberta);
    if (!caixa) return;
    _editandoNota = true;
    const corpo = caixa.querySelector('.dados-nota-corpo');
    corpo.innerHTML = '';
    const area = document.createElement('textarea');
    area.className = 'dados-editor dados-nota-editor';
    area.spellcheck = false;
    area.setAttribute('autocomplete', 'off');
    area.setAttribute('aria-label', _notaAberta);
    area.value = _texto;
    const acoes = document.createElement('div');
    acoes.className = 'dados-editor-acoes';
    const dica = document.createElement('span');
    dica.className = 'dados-editor-dica';
    dica.textContent = 'Guardar atualiza a nota e volta a index\u00e1-la na mem\u00f3ria.';
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', (e) => {
        e.stopPropagation();
        _editandoNota = false;
        mostrarNota();
    });
    const salvar = document.createElement('button');
    salvar.type = 'button';
    salvar.className = 'conectores-botao';
    salvar.textContent = 'Guardar';
    salvar.addEventListener('click', (e) => {
        e.stopPropagation();
        salvarNota(area);
    });
    acoes.append(dica, cancelar, salvar);
    corpo.append(area, acoes);
    ajustarAlturaDaLista();
    ajustarAlturaDoEditorDaNota();
    area.focus();
    area.setSelectionRange(0, 0);
    area.scrollTop = 0;
}

async function salvarNota(area) {
    const titulo = _notaAberta;
    if (!titulo) return;
    try {
        const resp = await fetch('/api/memorias/conhecimento/nota', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ titulo, texto: area.value }),
        });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
        _texto = area.value;
        _editandoNota = false;
        await carregarNotas();
    } catch (e) {
        showAlert('N\u00e3o consegui gravar: ' + e.message);
    }
}
