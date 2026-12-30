import { SVG_CADEADO, SVG_CADEADO_ABERTO, SVG_OLHO, SVG_OLHO_RISCADO, SVG_SETA_MENU } from './icones.js';
import { abaAtiva, criarFiltro } from './filtro_lista.js';
import { criarVigiaDeFim } from './rolagem_infinita.js';
import { seloDeItem } from './selo.js';
import { contar } from './texto.js';
import { trocarVista } from './troca_suave.js';
import { showAlert, showConfirm } from './ui.js';
import { pedirEmCache } from './precarga.js';

const LIMITE = 30;

const estado = {
    termo: '',
    cursor: '',
    catalogo: [],
    instalados: [],
    travada: false,
    runtimes: {},
    pedindo: false,
    ocupados: new Set(),
    revelar: localStorage.getItem('axio-mcp-revelar') === '1',
};

let _assinaturaInstalados = '';
let _instaladosCarregados = false;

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

function correr(acao, corpo) {
    return pedirJson(acao, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corpo),
    });
}

function cartaoDoCatalogo(servidor) {
    const cartao = el('div', 'mcp-cartao');
    const topo = el('div', 'mcp-cartao-topo mcp-abre');
    topo.dataset.acao = 'configurar';
    topo.dataset.nome = servidor.nome;
    topo.appendChild(seloDeItem(servidor.nome, servidor.icone));
    const texto = el('div', 'mcp-cartao-texto');
    texto.appendChild(el('div', 'mcp-cartao-titulo', servidor.titulo || servidor.nome));
    const instalado = estado.instalados.some((s) => s.nome === servidor.nome);
    const ocupado = estado.ocupados.has(servidor.nome);
    texto.appendChild(el('div', 'mcp-cartao-sub', instalado ? 'Instalado' : 'Não instalado'));
    topo.appendChild(texto);

    const acoes = el('div', 'mcp-cartao-acoes');
    if (!servidor.instalavel) {
        acoes.appendChild(el('span', 'conectores-selo pendente', 'Sem instalador'));
    } else if (!instalado) {
        const botao = el('button', 'conectores-botao');
        botao.type = 'button';
        botao.dataset.acao = 'instalar';
        botao.dataset.nome = servidor.nome;
        botao.textContent = ocupado ? 'A instalar…' : 'Instalar';
        botao.disabled = ocupado;
        acoes.appendChild(botao);
    }
    topo.appendChild(acoes);
    cartao.appendChild(topo);
    cartao.appendChild(montarResumo(servidor));
    return cartao;
}

function montarFormulario(servidor) {
    const caixa = el('div', 'mcp-form hidden');
    caixa.dataset.form = servidor.nome;
    juntarResumoDoServidor(caixa, servidor);

    if (!servidor.url) {
        caixa.appendChild(el('div', 'mcp-form-rotulo', 'Argumentos (um por linha, {projeto} = pasta do projeto aberto)'));
        const linhaArgs = el('div', 'mcp-form-linha');
        const campoArgs = el('textarea', 'settings-input mcp-form-area');
        campoArgs.rows = 2;
        campoArgs.dataset.campo = 'argumentos';
        campoArgs.value = (servidor.argumentos || []).join('\n');
        campoArgs.placeholder = 'ex.: C:\\projetos\\meu';
        linhaArgs.appendChild(campoArgs);
        caixa.appendChild(linhaArgs);
    }

    if (servidor.url) {
        caixa.appendChild(el('div', 'mcp-form-rotulo', 'Token de acesso'));
        const linhaToken = el('div', 'mcp-form-linha');
        const campoToken = el('input', 'settings-input');
        campoToken.type = estado.revelar ? 'text' : 'password';
        campoToken.dataset.campo = 'token';
        campoToken.dataset.sensivel = '1';
        campoToken.value = servidor.token || '';
        campoToken.placeholder = 'ex.: ghp_xxxxxxxx';
        linhaToken.appendChild(campoToken);
        caixa.appendChild(linhaToken);
    }

    (servidor.ambiente || []).forEach((variavel) => {
        caixa.appendChild(el('div', 'mcp-form-rotulo', variavel.nome + (variavel.obrigatoria ? ' · obrigatória' : '')));
        const linha = el('div', 'mcp-form-linha');
        const campo = el('input', 'settings-input');
        campo.type = variavel.secreta && !estado.revelar ? 'password' : 'text';
        if (variavel.secreta) campo.dataset.sensivel = '1';
        campo.dataset.campo = 'ambiente';
        campo.dataset.variavel = variavel.nome;
        campo.value = variavel.valor || '';
        campo.placeholder = variavel.descricao || variavel.nome;
        linha.appendChild(campo);
        caixa.appendChild(linha);
    });

    const acoes = el('div', 'mcp-form-linha mcp-form-botoes');
    const testar = el('button', 'conectores-botao');
    testar.type = 'button';
    testar.dataset.acao = 'testar';
    testar.dataset.nome = servidor.nome;
    testar.textContent = 'Testar a ligação';
    acoes.appendChild(testar);

    if (servidor.url) {
        const sessao = el('button', 'conectores-botao');
        sessao.type = 'button';
        sessao.dataset.acao = servidor.token ? 'sair' : 'entrar';
        sessao.dataset.nome = servidor.nome;
        sessao.textContent = servidor.token ? 'Sair' : 'Entrar';
        acoes.appendChild(sessao);
    }

    const guardar = el('button', 'conectores-botao hidden');
    guardar.type = 'button';
    guardar.dataset.acao = 'guardar';
    guardar.dataset.nome = servidor.nome;
    guardar.textContent = 'Guardar';
    acoes.appendChild(guardar);

    const cancelar = el('button', 'conectores-botao hidden');
    cancelar.type = 'button';
    cancelar.dataset.acao = 'cancelar';
    cancelar.dataset.nome = servidor.nome;
    cancelar.textContent = 'Cancelar';
    acoes.appendChild(cancelar);
    caixa.appendChild(acoes);
    caixa.dataset.inicial = JSON.stringify(valoresDoFormulario(caixa));
    return caixa;
}

function montarMenu(servidor) {
    const menu = el('div', 'mcp-menu hidden');
    const opcao = el('button', 'mcp-menu-item');
    opcao.type = 'button';
    opcao.dataset.acao = 'ligar';
    opcao.dataset.nome = servidor.nome;
    opcao.textContent = servidor.ligado ? 'Desligar' : 'Ligar';
    const remover = el('button', 'mcp-menu-item perigo');
    remover.type = 'button';
    remover.dataset.acao = 'desinstalar';
    remover.dataset.nome = servidor.nome;
    remover.textContent = 'Desinstalar';
    menu.append(opcao, remover);
    return menu;
}

function cartaoInstalado(servidor) {
    const cartao = el('div', 'mcp-cartao' + (servidor.ligado ? '' : ' desligado'));
    const topo = el('div', 'mcp-cartao-topo mcp-abre');
    topo.dataset.acao = 'configurar';
    topo.dataset.nome = servidor.nome;
    topo.appendChild(seloDeItem(servidor.nome, servidor.icone));
    const texto = el('div', 'mcp-cartao-texto');
    texto.appendChild(el('div', 'mcp-cartao-titulo', servidor.titulo || servidor.nome));
    texto.appendChild(el('div', 'mcp-cartao-sub', legendaComTipo(servidor.ligado ? 'Ligado' : 'Desligado', servidor)));
    topo.appendChild(texto);

    const acoes = el('div', 'mcp-cartao-acoes');
    const botao = el('button', 'conectores-botao mcp-menu-botao');
    botao.type = 'button';
    botao.dataset.acao = 'menu';
    botao.dataset.nome = servidor.nome;
    botao.title = 'Opções';
    botao.appendChild(el('span', 'conectores-rotulo', servidor.ligado ? 'Instalado' : 'Desligado'));
    const seta = el('span', 'mcp-menu-seta');
    seta.innerHTML = SVG_SETA_MENU;
    botao.appendChild(seta);
    acoes.appendChild(botao);
    acoes.appendChild(montarMenu(servidor));
    topo.appendChild(acoes);

    cartao.appendChild(topo);
    cartao.appendChild(montarFormulario(servidor));
    return cartao;
}

function resumoDoInstalado(servidor) {
    const meta = [servidor.nome];
    if ((servidor.projeto || '').trim()) meta.push(servidor.projeto.trim());
    if (servidor.transporte) meta.push(servidor.transporte);
    if (servidor.comando && servidor.comando.length) meta.push(servidor.comando[0]);
    if (servidor.url) meta.push(servidor.url);
    if (servidor.versao) meta.push('v' + servidor.versao);
    const faltam = (servidor.ambiente || []).filter((v) => v.obrigatoria && !v.valor);
    if (faltam.length) meta.push('falta ' + faltam.map((v) => v.nome).join(', '));
    if (servidor.url && servidor.token) meta.push('conectado');
    return meta.join(' · ');
}

function legendaComTipo(rotulo, servidor) {
    if (servidor.url) return rotulo + ' · Remoto';
    if ((servidor.comando || []).length) return rotulo + ' · Local';
    return rotulo;
}

export function ajustarRecuoDasAcoes(cartao) {
    const acoes = cartao.querySelector('.mcp-cartao-acoes');
    if (!acoes) return;
    const largura = acoes.offsetWidth;
    if (largura) cartao.style.setProperty('--recuo-acoes', largura + 12 + 'px');
}

function ajustarRecuosDaLista(lista) {
    if (!lista) return;
    lista.querySelectorAll('.mcp-cartao').forEach(ajustarRecuoDasAcoes);
}

function juntarResumoDoServidor(caixa, servidor) {
    const resumo = el('div', 'mcp-form-resumo');
    if (servidor.descricao) resumo.appendChild(el('div', 'mcp-form-desc', servidor.descricao));
    resumo.appendChild(el('div', 'mcp-form-meta', resumoDoInstalado(servidor)));
    caixa.appendChild(resumo);
}

function montarResumo(servidor) {
    const caixa = el('div', 'mcp-form hidden');
    caixa.dataset.form = servidor.nome;
    juntarResumoDoServidor(caixa, servidor);
    return caixa;
}

function valoresDoFormulario(form) {
    const valores = {};
    form.querySelectorAll('[data-campo]').forEach((campo) => {
        const chave = campo.dataset.campo === 'ambiente'
            ? 'ambiente.' + campo.dataset.variavel
            : campo.dataset.campo;
        valores[chave] = campo.value;
    });
    return valores;
}

function marcarAlteracoes(form, mudou) {
    form.querySelectorAll('[data-acao="guardar"], [data-acao="cancelar"]').forEach((botao) => {
        botao.classList.toggle('hidden', !mudou);
    });
}

function temAlteracoes(form) {
    return JSON.stringify(valoresDoFormulario(form)) !== (form.dataset.inicial || '{}');
}

const vigiarFim = criarVigiaDeFim({
    haMais: () => !!estado.cursor,
    ocupado: () => estado.pedindo,
    quantidade: () => estado.catalogo.length,
    teto: LIMITE * 3,
    classe: 'mcp-sentinela',
    aoChegar: () => buscar(estado.termo, true),
});

function ordenarComIconePrimeiro(lista) {
    const peso = (servidor) => (String(servidor.icone || '').trim() ? 0 : 1);
    return lista.slice().sort((a, b) => peso(a) - peso(b));
}

function pintarCatalogo() {
    const lista = document.getElementById('mcp-resultados');
    if (!lista) return;
    lista.innerHTML = '';
    if (!estado.catalogo.length) {
        lista.appendChild(el('div', 'mcp-vazio', estado.pedindo ? 'A procurar...' : 'Nenhum MCP encontrado.'));
        pintarContagem();
        return;
    }
    ordenarComIconePrimeiro(estado.catalogo).forEach((servidor) => {
        const cartao = cartaoDoCatalogo(servidor);
        lista.appendChild(cartao);
        ajustarRecuoDasAcoes(cartao);
    });
    vigiarFim(lista);
    pintarContagem();
}

function pintarInstalados() {
    const lista = document.getElementById('mcp-instalados-lista');
    if (!lista) return;
    lista.innerHTML = '';
    if (!estado.instalados.length) {
        lista.appendChild(el('div', 'mcp-vazio', 'Nenhum MCP instalado. Use a aba Disponível e clique em Instalar.'));
        pintarContagem();
        return;
    }
    estado.instalados.forEach((servidor) => {
        const cartao = cartaoInstalado(servidor);
        lista.appendChild(cartao);
        ajustarRecuoDasAcoes(cartao);
    });
    filtroDeMcps.aplicar();
    pintarContagem();
}

const filtroDeMcps = criarFiltro({
    chave: 'axio.mcp.soLigados',
    idBotao: 'btn-mcp-todas',
    idLista: 'mcp-instalados-lista',
    seletorItem: '.mcp-cartao',
    classeOculta: 'desligado',
    tituloLigado: 'Mostrar todos os MCPs',
    tituloDesligado: 'Mostrar apenas os MCPs ligados',
});



function pintarContagem() {
    const contagem = document.getElementById('mcp-contagem');
    if (!contagem) return;
    if (abaAtiva('data-mcp-aba', 'catalogo') === 'instalados') {
        contagem.textContent = contar(estado.instalados.length, 'instalado', 'instalados');
        return;
    }
    if (!estado.catalogo.length) {
        contagem.textContent = estado.pedindo ? 'a procurar...' : '';
        return;
    }
    const quantos = estado.catalogo.length;
    contagem.textContent = `${quantos}${estado.cursor ? '+' : ''} ${quantos === 1 ? 'MCP' : 'MCPs'}`;
}

function pintarRevelar() {
    const botao = document.getElementById('btn-mcp-revelar');
    if (!botao) return;
    botao.classList.toggle('hidden', !estado.instalados.length);
    botao.classList.toggle('aceso', estado.revelar);
    botao.setAttribute('aria-pressed', estado.revelar ? 'true' : 'false');
    botao.title = estado.revelar ? 'Ocultar valores' : 'Mostrar valores';
    botao.innerHTML = estado.revelar ? SVG_OLHO_RISCADO : SVG_OLHO;
}

function alternarRevelar() {
    estado.revelar = !estado.revelar;
    localStorage.setItem('axio-mcp-revelar', estado.revelar ? '1' : '0');
    pintarRevelar();
    document.querySelectorAll('#mcp-instalados-lista [data-sensivel="1"]').forEach((campo) => {
        campo.type = estado.revelar ? 'text' : 'password';
    });
}

function pintarCadeado() {
    const botao = document.getElementById('btn-mcp-cadeado');
    if (!botao) return;
    botao.classList.remove('hidden');
    botao.classList.toggle('aceso', estado.travada);
    botao.setAttribute('aria-pressed', estado.travada ? 'true' : 'false');
    botao.title = estado.travada
        ? 'Cadeado fechado: os MCPs ficam como estão. Clique para me dar autonomia.'
        : 'Cadeado aberto: eu posso instalar e remover MCPs sozinho. Clique para travar.';
    botao.innerHTML = estado.travada ? SVG_CADEADO : SVG_CADEADO_ABERTO;
}

async function buscar(termo, acrescentar) {
    if (estado.pedindo) return;
    estado.pedindo = true;
    const lista = document.getElementById('mcp-resultados');
    if (lista && !acrescentar) {
        lista.innerHTML = '';
        lista.appendChild(el('div', 'mcp-vazio', 'A procurar...'));
    }
    try {
        const parametros = new URLSearchParams({ q: termo || '', limite: String(LIMITE) });
        if (acrescentar && estado.cursor) parametros.set('cursor', estado.cursor);
        const dados = await pedirJson('/api/mcp/buscar?' + parametros.toString());
        estado.runtimes = dados.runtimes || {};
        estado.catalogo = acrescentar ? estado.catalogo.concat(dados.servidores || []) : (dados.servidores || []);
        estado.cursor = dados.proximo || '';
        estado.termo = termo || '';
    } catch (e) {
        estado.catalogo = [];
        estado.cursor = '';
        if (lista) {
            lista.innerHTML = '';
            lista.appendChild(el('div', 'mcp-vazio', 'Não consegui consultar o registry: ' + e.message));
        }
        estado.pedindo = false;
        pintarContagem();
        return;
    }
    estado.pedindo = false;
    pintarCatalogo();
}

export async function carregarMcp() {
    if (_instaladosCarregados) {
        const lista = document.getElementById('mcp-instalados-lista');
        if (lista && !lista.childElementCount) pintarInstalados();
    }
    if (estado.catalogo.length) {
        const resultados = document.getElementById('mcp-resultados');
        if (resultados && !resultados.childElementCount) pintarCatalogo();
    }
    try {
        const dados = await pedirJson('/api/mcp/instalados');
        _aplicarInstalados(dados);
    } catch (e) {
        const contagem = document.getElementById('mcp-contagem');
        if (contagem) contagem.textContent = 'erro ao ler';
        return;
    }
    if (!estado.catalogo.length) await buscar(estado.termo, false);
}

function _aplicarInstalados(dados) {
    const assinatura = JSON.stringify(dados);
    estado.instalados = dados.servidores || [];
    estado.travada = !!dados.travada;
    estado.runtimes = dados.runtimes || {};
    _instaladosCarregados = true;
    pintarCadeado();
    pintarRevelar();
    const botaoFiltro = document.getElementById('btn-mcp-todas');
    if (botaoFiltro) botaoFiltro.classList.toggle('hidden', !estado.instalados.length);
    const lista = document.getElementById('mcp-instalados-lista');
    if (assinatura === _assinaturaInstalados && lista && lista.childElementCount) return;
    _assinaturaInstalados = assinatura;
    filtroDeMcps.pintar();
    pintarInstalados();
}

export function precarregarMcp() {
    const catalogo = '/api/mcp/buscar?' + new URLSearchParams({ q: '', limite: String(LIMITE) }).toString();
    return Promise.all([pedirEmCache('/api/mcp/instalados'), pedirEmCache(catalogo)])
        .then(([instalados, resposta]) => {
            _aplicarInstalados(instalados);
            if (estado.catalogo.length) return;
            estado.catalogo = resposta.servidores || [];
            estado.cursor = resposta.proximo || '';
            estado.runtimes = resposta.runtimes || estado.runtimes;
            estado.termo = '';
            pintarCatalogo();
        });
}

async function instalar(servidor) {
    estado.ocupados.add(servidor.nome);
    pintarCatalogo();
    try {
        await correr('/api/mcp/instalar', { servidor });
        await carregarMcp();
    } catch (e) {
        showAlert('Não consegui instalar: ' + e.message);
    } finally {
        estado.ocupados.delete(servidor.nome);
        pintarCatalogo();
    }
}

function desinstalar(nome, titulo) {
    showConfirm(`Desinstalar o MCP "${titulo || nome}"?`, 'Desinstalar', async () => {
        estado.ocupados.add(nome);
        pintarCatalogo();
        try {
            await correr('/api/mcp/remover', { nome });
            await carregarMcp();
        } catch (e) {
            showAlert('Não consegui desinstalar: ' + e.message);
        } finally {
            estado.ocupados.delete(nome);
            pintarCatalogo();
        }
    });
}

async function ligar(nome, ligado) {
    try {
        await correr('/api/mcp/ligar', { nome, ligado });
        await carregarMcp();
    } catch (e) {
        showAlert('Não consegui mudar o estado: ' + e.message);
    }
}

async function testar(nome, botao) {
    botao.disabled = true;
    botao.title = 'A testar...';
    try {
        const dados = await correr('/api/mcp/testar', { nome });
        const nomes = (dados.ferramentas || []).map((f) => f.nome);
        showAlert(`${dados.servidor || nome}: ${nomes.length} ferramenta(s)\n\n` + nomes.slice(0, 14).join('\n'));
    } catch (e) {
        showAlert('A ligação falhou: ' + e.message);
    } finally {
        botao.disabled = false;
        botao.title = 'Testar a ligação';
    }
}

function formularioDe(nome, raiz) {
    const onde = raiz || document;
    return Array.from(onde.querySelectorAll('.mcp-form')).find((form) => form.dataset.form === nome) || null;
}

function alternarFormulario(nome, abrir, raiz) {
    const form = formularioDe(nome, raiz);
    if (!form) return;
    const mostrar = abrir === undefined ? form.classList.contains('hidden') : abrir;
    form.classList.toggle('hidden', !mostrar);
}

export function fecharMenus() {
    document.querySelectorAll('.mcp-menu').forEach((menu) => {
        menu.classList.add('hidden');
        const botao = menu.parentElement ? menu.parentElement.querySelector('.mcp-menu-botao') : null;
        if (botao) botao.classList.remove('aberto');
    });
}

async function guardarFormulario(nome, formDado) {
    const form = formDado || formularioDe(nome);
    if (!form) return;
    const campoArgs = form.querySelector('[data-campo="argumentos"]');
    const argumentos = campoArgs
        ? campoArgs.value.split('\n').map((linha) => linha.trim()).filter(Boolean)
        : null;
    const ambiente = {};
    form.querySelectorAll('[data-campo="ambiente"]').forEach((campo) => {
        ambiente[campo.dataset.variavel] = campo.value;
    });
    const campToken = form.querySelector('[data-campo="token"]');
    try {
        await correr('/api/mcp/configurar', { nome, argumentos, ambiente });
        if (campToken) await correr('/api/mcp/token', { nome, token: campToken.value.trim() });
        form.dataset.inicial = JSON.stringify(valoresDoFormulario(form));
        marcarAlteracoes(form, false);
        await carregarMcp();
    } catch (e) {
        showAlert('Não consegui guardar: ' + e.message);
    }
}

function servidorDoCatalogo(nome) {
    return estado.catalogo.find((s) => s.nome === nome) || null;
}

let sonda = null;

function aguardarLogin(nome, botao, original) {
    if (sonda) clearInterval(sonda);
    let voltas = 0;
    sonda = setInterval(async () => {
        voltas += 1;
        if (voltas > 120) {
            clearInterval(sonda);
            sonda = null;
            botao.disabled = false;
            botao.textContent = original;
            showAlert('O login não voltou a tempo. Se a janela do navegador ainda estiver aberta, conclua lá e clique em Entrar outra vez.');
            return;
        }
        let dados = null;
        try {
            const resposta = await fetch('/api/mcp/entrar/estado?nome=' + encodeURIComponent(nome));
            dados = await resposta.json();
        } catch (e) {
            clearInterval(sonda);
            sonda = null;
            botao.disabled = false;
            botao.textContent = original;
            showAlert('Perdi o contacto com o servidor: ' + e.message);
            return;
        }
        if (dados.estado === 'pronto') {
            clearInterval(sonda);
            sonda = null;
            await carregarMcp();
            return;
        }
        if (dados.estado === 'erro' || dados.estado === 'parado') {
            clearInterval(sonda);
            sonda = null;
            botao.disabled = false;
            botao.textContent = original;
            if (dados.error) showAlert('O login falhou: ' + dados.error);
        }
    }, 1000);
}

async function entrar(nome, botao) {
    const original = botao.textContent;
    botao.disabled = true;
    botao.textContent = 'A abrir o navegador...';
    try {
        const dados = await correr('/api/mcp/entrar', { nome });
        const janela = window.open(dados.endereco, '_blank', 'width=560,height=780');
        if (!janela) {
            showAlert('O navegador foi bloqueado. Abra este endereço à mão:\n\n' + dados.endereco);
        }
        botao.textContent = 'À espera do login...';
        aguardarLogin(nome, botao, original);
    } catch (e) {
        botao.disabled = false;
        botao.textContent = original;
        showAlert('Não consegui iniciar o login: ' + e.message);
    }
}

async function sair(nome) {
    try {
        await correr('/api/mcp/sair', { nome });
        await carregarMcp();
    } catch (e) {
        showAlert('Não consegui terminar a sessão: ' + e.message);
    }
}

function mostrarAba(alvo) {
    document.querySelectorAll('[data-mcp-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.mcpAba === alvo);
    });
    const catalogo = document.getElementById('mcp-vista-catalogo');
    const instalados = document.getElementById('mcp-vista-instalados');
    trocarVista([catalogo, instalados], alvo === 'catalogo' ? catalogo : instalados);
    ajustarRecuosDaLista(document.getElementById(alvo === 'catalogo' ? 'mcp-resultados' : 'mcp-instalados-lista'));
    pintarContagem();
}

function ligarEventos() {
    document.querySelectorAll('[data-mcp-aba]').forEach((botao) => {
        botao.addEventListener('click', () => mostrarAba(botao.dataset.mcpAba));
    });

    const campo = document.getElementById('mcp-busca');
    if (campo) {
        let relogio = null;
        const buscarDoCampo = () => {
            if (abaAtiva('data-mcp-aba', 'catalogo') !== 'catalogo') mostrarAba('catalogo');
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

    const filtro = document.getElementById('btn-mcp-todas');
    if (filtro) {
        filtro.addEventListener('click', () => {
            filtroDeMcps.alternar();
        });
    }

    const olho = document.getElementById('btn-mcp-revelar');
    if (olho) olho.addEventListener('click', alternarRevelar);

    const cadeado = document.getElementById('btn-mcp-cadeado');
    if (cadeado) {
        cadeado.addEventListener('click', async () => {
            try {
                const dados = await correr('/api/mcp/cadeado', { travada: !estado.travada });
                estado.travada = !!dados.travada;
                pintarCadeado();
            } catch (e) {
                showAlert(e.message);
            }
        });
    }

    document.addEventListener('input', (evento) => {
        const form = evento.target.closest('.mcp-form');
        if (!form || form.dataset.inicial === undefined) return;
        marcarAlteracoes(form, temAlteracoes(form));
    });

    document.addEventListener('click', (evento) => {
        if (evento.target.closest('.mcp-menu-botao')) return;
        fecharMenus();
    });

    document.addEventListener('click', async (evento) => {
        const botao = evento.target.closest('#mcp-resultados [data-acao], #mcp-instalados-lista [data-acao]');
        if (!botao) return;
        const nome = botao.dataset.nome;
        const titulo = (servidorDoCatalogo(nome) || {}).titulo;
        if (botao.dataset.acao === 'menu') {
            const caixa = botao.parentElement;
            const menu = caixa ? caixa.querySelector('.mcp-menu') : null;
            if (!menu) return;
            const estavaFechado = menu.classList.contains('hidden');
            fecharMenus();
            menu.classList.toggle('hidden', !estavaFechado);
            botao.classList.toggle('aberto', estavaFechado);
            if (estavaFechado) {
                menu.classList.remove('cima');
                const area = botao.closest('.mcp-lista');
                if (area && menu.getBoundingClientRect().bottom > area.getBoundingClientRect().bottom) {
                    menu.classList.add('cima');
                }
            }
            return;
        }
        if (botao.dataset.acao === 'instalar') {
            const servidor = servidorDoCatalogo(nome);
            if (servidor) await instalar(servidor);
            return;
        }
        if (botao.dataset.acao === 'desinstalar') {
            await desinstalar(nome, titulo);
            return;
        }
        if (botao.dataset.acao === 'ligar') {
            const instalado = estado.instalados.find((s) => s.nome === nome);
            await ligar(nome, !(instalado && instalado.ligado));
            return;
        }
        if (botao.dataset.acao === 'testar') {
            await testar(nome, botao);
            return;
        }
        if (botao.dataset.acao === 'entrar') {
            await entrar(nome, botao);
            return;
        }
        if (botao.dataset.acao === 'sair') {
            await sair(nome);
            return;
        }
        if (botao.dataset.acao === 'configurar') {
            if (evento.target.closest('.mcp-cartao-acoes')) return;
            const cartao = botao.closest('.mcp-cartao');
            ajustarRecuoDasAcoes(cartao);
            alternarFormulario(nome, undefined, cartao);
            return;
        }
        if (botao.dataset.acao === 'cancelar') {
            const cartao = botao.closest('.mcp-cartao');
            const form = cartao ? cartao.querySelector('.mcp-form') : null;
            if (form) {
                const inicial = JSON.parse(form.dataset.inicial || '{}');
                form.querySelectorAll('[data-campo]').forEach((campo) => {
                    const chave = campo.dataset.campo === 'ambiente'
                        ? 'ambiente.' + campo.dataset.variavel
                        : campo.dataset.campo;
                    if (inicial[chave] !== undefined) campo.value = inicial[chave];
                });
                marcarAlteracoes(form, false);
            }
            alternarFormulario(nome, false, cartao);
            return;
        }
        if (botao.dataset.acao === 'guardar') {
            await guardarFormulario(nome, botao.closest('.mcp-form'));
        }
    });
}

ligarEventos();
pintarRevelar();
