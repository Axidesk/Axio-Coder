import { criarVigiaDeFim } from './rolagem_infinita.js';
import { seloDeItem } from './selo.js';
import { trocarVista } from './troca_suave.js';
import { abaAtiva } from './filtro_lista.js';
import { showAlert } from './ui.js';
import { pedirEmCache } from './precarga.js';
import { ajustarRecuoDasAcoes } from './mcp.js';

const PAGINA = 30;

const estado = {
    termo: '',
    itens: [],
    total: 0,
    proximo: 0,
    pedindo: false,
    ocupados: new Set(),
    instaladas: new Set(),
    nomesPorId: new Map(),
};

function el(tag, classe, texto) {
    const no = document.createElement(tag);
    if (classe) no.className = classe;
    if (texto != null) no.textContent = texto;
    return no;
}

async function pedirJson(endereco, opcoes) {
    const resposta = await fetch(endereco, opcoes);
    const dados = await resposta.json().catch(() => ({ ok: false, error: 'resposta inválida do servidor' }));
    if (!dados.ok) throw new Error(dados.error || 'falha na chamada');
    return dados;
}

function anunciarMudanca() {
    document.dispatchEvent(new CustomEvent('axio-skills-mudaram'));
}

function ehLink(texto) {
    return /^https?:\/\//i.test((texto || '').trim());
}

function nomeDoLink(link) {
    try {
        const url = new URL(link.trim());
        const partes = url.pathname.split('/').filter(Boolean);
        let base = partes.length ? partes[partes.length - 1] : url.hostname;
        if (base.toLowerCase().endsWith('.md')) base = base.slice(0, -3);
        return base || url.hostname || 'skill';
    } catch (e) {
        return 'skill';
    }
}

function cartaoManual(link) {
    const nome = nomeDoLink(link);
    return {
        id: 'link:' + link,
        nome,
        titulo: 'Skill de ' + nome,
        descricao: 'Instalar a skill que está neste endereço: um SKILL.md, um .zip ou um repositório do GitHub.',
        autor: 'adicionada à mão',
        categoria: 'link',
        instalacoes: 0,
        link: link.trim(),
    };
}

function cartaoDaSkill(skill) {
    const cartao = el('div', 'mcp-cartao');
    const topo = el('div', 'mcp-cartao-topo mcp-abre');
    topo.dataset.acao = 'ver';
    topo.dataset.id = String(skill.id);
    topo.appendChild(seloDeItem(skill.nome));
    const texto = el('div', 'mcp-cartao-texto');
    texto.appendChild(el('div', 'mcp-cartao-titulo', skill.titulo || skill.nome));
    const instalada = estaInstalada(skill);
    texto.appendChild(el('div', 'mcp-cartao-sub', instalada ? 'Adicionado' : 'Não adicionado'));
    topo.appendChild(texto);

    const acoes = el('div', 'mcp-cartao-acoes');
    if (!instalada) {
        const ocupado = estado.ocupados.has(skill.id);
        const botao = el('button', 'conectores-botao');
        botao.type = 'button';
        botao.dataset.acao = 'instalar';
        botao.dataset.id = String(skill.id);
        botao.textContent = ocupado ? 'A adicionar…' : 'Adicionar';
        botao.disabled = ocupado;
        acoes.appendChild(botao);
    }
    topo.appendChild(acoes);
    cartao.appendChild(topo);
    cartao.appendChild(resumoDaSkill(skill));
    return cartao;
}

function resumoDaSkill(skill) {
    const caixa = el('div', 'mcp-form hidden');
    caixa.dataset.form = 'skill:' + skill.id;
    const resumo = el('div', 'mcp-form-resumo');
    if (skill.descricao) resumo.appendChild(el('div', 'mcp-form-desc', skill.descricao));
    const meta = [];
    if (skill.autor) meta.push(skill.autor);
    if (skill.categoria) meta.push(skill.categoria);
    if (skill.instalacoes) meta.push(skill.instalacoes + ' instalações');
    if (meta.length) resumo.appendChild(el('div', 'mcp-form-meta', meta.join(' · ')));
    caixa.appendChild(resumo);
    return caixa;
}

function estaInstalada(skill) {
    if (estado.instaladas.has(skill.nome)) return true;
    const real = skill.instaladaComo || estado.nomesPorId.get(String(skill.id));
    return !!real && estado.instaladas.has(real);
}

const vigiarFim = criarVigiaDeFim({
    haMais: () => !!estado.proximo,
    ocupado: () => estado.pedindo,
    quantidade: () => estado.itens.length,
    teto: PAGINA * 3,
    aoChegar: () => buscar(estado.termo, true),
});

function pintar() {
    const lista = document.getElementById('skills-resultados');
    if (!lista) return;
    lista.innerHTML = '';
    if (!estado.itens.length) {
        lista.appendChild(el('div', 'mcp-vazio', estado.pedindo ? 'A procurar...' : 'Nenhuma skill encontrada.'));
        pintarContagem();
        return;
    }
    estado.itens.forEach((skill) => lista.appendChild(cartaoDaSkill(skill)));
    vigiarFim(lista);
    pintarContagem();
}

function pintarContagem() {
    const alvo = document.getElementById('skills-contagem');
    if (!alvo || abaAtiva('data-skills-aba', 'disponivel') !== 'disponivel') return;
    if (!estado.itens.length) {
        alvo.textContent = estado.pedindo ? 'a procurar...' : '';
        return;
    }
    const total = estado.total ? Number(estado.total) : null;
    const escrito = total === null ? '?' : total.toLocaleString('pt-BR');
    alvo.textContent = `${estado.itens.length} de ${escrito} ${total === 1 ? 'skill' : 'skills'}`;
}

async function buscar(termo, acrescentar) {
    if (estado.pedindo) return;
    if (!acrescentar && ehLink(termo)) {
        estado.itens = [cartaoManual(termo)];
        estado.total = 1;
        estado.proximo = 0;
        estado.termo = termo;
        pintar();
        return;
    }
    estado.pedindo = true;
    const lista = document.getElementById('skills-resultados');
    if (lista && !acrescentar) {
        lista.innerHTML = '';
        lista.appendChild(el('div', 'mcp-vazio', 'A procurar...'));
    }
    try {
        const parametros = new URLSearchParams({ q: termo || '', limite: String(PAGINA) });
        if (acrescentar && estado.proximo) parametros.set('offset', String(estado.proximo));
        const dados = await pedirJson('/api/skills/buscar?' + parametros.toString());
        estado.itens = acrescentar ? estado.itens.concat(dados.skills || []) : (dados.skills || []);
        estado.total = dados.total || 0;
        estado.proximo = dados.proximo || 0;
        estado.termo = termo || '';
    } catch (e) {
        estado.itens = [];
        estado.proximo = 0;
        estado.pedindo = false;
        if (lista) {
            lista.innerHTML = '';
            lista.appendChild(el('div', 'mcp-vazio', 'Não consegui consultar o catálogo: ' + e.message));
        }
        pintarContagem();
        return;
    }
    estado.pedindo = false;
    pintar();
}

async function instalar(skill) {
    estado.ocupados.add(skill.id);
    pintar();
    try {
        const endereco = skill.link ? '/api/skills/instalar-link' : '/api/skills/catalogo/instalar';
        const corpo = skill.link ? { link: skill.link } : { id: skill.id, autor: skill.autor };
        const dados = await pedirJson(endereco, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(corpo),
        });
        const nomeReal = dados.nome || skill.nome;
        estado.instaladas.add(nomeReal);
        estado.nomesPorId.set(String(skill.id), nomeReal);
        skill.instaladaComo = nomeReal;
        anunciarMudanca();
        if (dados.nota) showAlert('Instalei a skill, mas a receita veio incompleta: ' + dados.nota);
    } catch (e) {
        showAlert('Não consegui instalar: ' + e.message);
    } finally {
        estado.ocupados.delete(skill.id);
        pintar();
    }
}

async function recarregarInstaladas() {
    try {
        const dados = await pedirEmCache('/api/skills');
        if (!dados || !dados.ok) return;
        estado.instaladas = new Set((dados.skills || []).map((s) => s.nome));
    } catch (e) {
        return;
    }
    estado.nomesPorId.forEach((nome, id) => {
        if (!estado.instaladas.has(nome)) estado.nomesPorId.delete(id);
    });
}

export async function carregarCatalogoSkills() {
    if (estado.itens.length) pintar();
    const antes = [...estado.instaladas].sort().join('|');
    await recarregarInstaladas();
    const depois = [...estado.instaladas].sort().join('|');
    if (!estado.itens.length) await buscar(estado.termo, false);
    else if (antes !== depois) pintar();
}

export function precarregarCatalogoSkills() {
    const parametros = new URLSearchParams({ q: '', limite: String(PAGINA) });
    return pedirEmCache('/api/skills/buscar?' + parametros.toString()).then((dados) => {
        if (estado.itens.length || !dados || !dados.ok) return;
        estado.itens = dados.skills || [];
        estado.total = dados.total || 0;
        estado.proximo = dados.proximo || 0;
        estado.termo = '';
    });
}

document.addEventListener('axio-skills-mudaram', async () => {
    await recarregarInstaladas();
    if (estado.itens.length) pintar();
});

function mostrarAbaDeSkills(alvo) {
    document.querySelectorAll('[data-skills-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.skillsAba === alvo);
    });
    const disponivel = document.getElementById('skills-vista-disponivel');
    const adicionado = document.getElementById('skills-vista-adicionado');
    trocarVista([disponivel, adicionado], alvo === 'disponivel' ? disponivel : adicionado);
    if (alvo === 'disponivel') carregarCatalogoSkills();
    else {
        document.querySelectorAll('#skills-corpo .mcp-cartao').forEach(ajustarRecuoDasAcoes);
        document.dispatchEvent(new CustomEvent('axio-skills-aba', { detail: 'adicionado' }));
    }
}

function ligarEventos() {
    document.querySelectorAll('[data-skills-aba]').forEach((botao) => {
        botao.addEventListener('click', () => mostrarAbaDeSkills(botao.dataset.skillsAba));
    });

    const campo = document.getElementById('skills-busca');
    if (campo) {
        let relogio = null;
        const buscarDoCampo = () => {
            if (abaAtiva('data-skills-aba', 'disponivel') !== 'disponivel') mostrarAbaDeSkills('disponivel');
            buscar(campo.value.trim(), false);
        };
        campo.addEventListener('input', () => {
            clearTimeout(relogio);
            relogio = setTimeout(buscarDoCampo, 400);
        });
        campo.addEventListener('keydown', (evento) => {
            if (evento.key !== 'Enter') return;
            evento.preventDefault();
            clearTimeout(relogio);
            buscarDoCampo();
        });
    }

    const resultados = document.getElementById('skills-resultados');
    if (resultados) {
        resultados.addEventListener('click', async (evento) => {
            const botao = evento.target.closest('[data-acao]');
            if (!botao) return;
            if (botao.dataset.acao === 'ver') {
                if (evento.target.closest('.mcp-cartao-acoes')) return;
                const cartao = botao.closest('.mcp-cartao');
                const resumo = cartao ? cartao.querySelector('.mcp-form') : null;
                if (resumo) resumo.classList.toggle('hidden');
                return;
            }
            if (botao.dataset.acao === 'instalar') {
                const skill = estado.itens.find((s) => String(s.id) === botao.dataset.id);
                if (skill) await instalar(skill);
            }
        });
    }
}

ligarEventos();
