import { showAlert } from './ui.js';
import { linhaDeOpcao } from './uso_dados.js';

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
}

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
        const resp = await fetch('/api/uso_dados/conhecimento');
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        _notas = r.notas || [];
    } catch (e) {
        showAlert('Não consegui ler as notas: ' + e.message);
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
    for (const nota of _notas) lista.appendChild(linhaDaNota(nota));
    corpo.appendChild(lista);
    const painel = document.createElement('div');
    painel.className = 'dados-nota-painel oculto';
    painel.id = 'dados-nota-painel';
    corpo.appendChild(painel);
    if (_notaAberta) abrirNota(_notaAberta);
}

function linhaDaNota(nota) {
    const linha = document.createElement('div');
    linha.className = 'dados-nota' + (nota.titulo === _notaAberta ? ' selecionada' : '');
    linha.dataset.titulo = nota.titulo;
    const nome = document.createElement('div');
    nome.className = 'dados-nota-nome';
    nome.textContent = nota.titulo;
    const meta = document.createElement('div');
    meta.className = 'dados-nota-meta';
    meta.textContent = `${nota.data} · ${String(nota.kb).replace('.', ',')} KB`;
    linha.append(nome, meta);
    linha.addEventListener('click', () => {
        if (_editandoNota) return;
        if (_notaAberta === nota.titulo) {
            fecharNota();
            return;
        }
        abrirNota(nota.titulo);
    });
    return linha;
}

function marcarSelecionada() {
    document.querySelectorAll('#dados-conhecimento-clip .dados-nota').forEach((el) => {
        el.classList.toggle('selecionada', el.dataset.titulo === _notaAberta);
    });
}

function fecharNota() {
    _notaAberta = null;
    _editandoNota = false;
    const painel = document.getElementById('dados-nota-painel');
    if (painel) {
        painel.classList.add('oculto');
        painel.innerHTML = '';
    }
    marcarSelecionada();
}

async function abrirNota(titulo) {
    _notaAberta = titulo;
    _editandoNota = false;
    marcarSelecionada();
    const painel = document.getElementById('dados-nota-painel');
    if (!painel) return;
    painel.classList.remove('oculto');
    painel.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'dados-vazio';
    aviso.textContent = 'A carregar...';
    painel.appendChild(aviso);
    try {
        const resp = await fetch('/api/uso_dados/conhecimento/nota?titulo=' + encodeURIComponent(titulo));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_notaAberta !== titulo) return;
        _texto = r.texto || '';
    } catch (e) {
        showAlert('Não consegui ler a nota: ' + e.message);
        fecharNota();
        return;
    }
    mostrarNota();
}

function mostrarNota() {
    const painel = document.getElementById('dados-nota-painel');
    if (!painel) return;
    painel.innerHTML = '';
    const topo = document.createElement('div');
    topo.className = 'dados-nota-topo';
    const nome = document.createElement('div');
    nome.className = 'dados-nota-titulo';
    nome.textContent = _notaAberta || '';
    const editar = document.createElement('button');
    editar.type = 'button';
    editar.className = 'conectores-botao dados-nota-editar';
    editar.textContent = 'Editar';
    editar.title = 'Editar o texto da nota';
    editar.addEventListener('click', () => entrarEmEdicaoDaNota());
    topo.append(nome, editar);
    painel.appendChild(topo);
    const texto = document.createElement('div');
    texto.className = 'dados-nota-texto';
    if (_texto.trim()) {
        texto.textContent = _texto;
    } else {
        texto.textContent = '(nota vazia)';
        texto.classList.add('vazia');
    }
    painel.appendChild(texto);
}

function entrarEmEdicaoDaNota() {
    const painel = document.getElementById('dados-nota-painel');
    if (!painel || !_notaAberta) return;
    _editandoNota = true;
    painel.innerHTML = '';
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
    dica.textContent = 'Guardar atualiza a nota e volta a indexá-la na memória.';
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', () => {
        _editandoNota = false;
        mostrarNota();
    });
    const salvar = document.createElement('button');
    salvar.type = 'button';
    salvar.className = 'conectores-botao';
    salvar.textContent = 'Guardar';
    salvar.addEventListener('click', () => salvarNota(area));
    acoes.append(dica, cancelar, salvar);
    painel.append(area, acoes);
    area.focus();
    area.setSelectionRange(0, 0);
    area.scrollTop = 0;
}

async function salvarNota(area) {
    const titulo = _notaAberta;
    if (!titulo) return;
    try {
        const resp = await fetch('/api/uso_dados/conhecimento/nota', {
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
        showAlert('Não consegui gravar: ' + e.message);
    }
}
