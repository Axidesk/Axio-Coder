import { SVG_CADEADO, SVG_CADEADO_ABERTO, SVG_OLHO, SVG_OLHO_RISCADO } from './icones.js';
import { showAlert } from './ui.js';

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

function correr(acao, corpo) {
    return pedirJson(acao, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corpo),
    });
}

function iniciaisDoServidor(nome) {
    const produto = (nome || '').includes('/') ? nome.split('/').pop() : (nome || '');
    const partes = (produto || nome || '?').split(/[-_.\s]+/).filter(Boolean);
    if (!partes.length) return '?';
    const letras = partes.length > 1 ? partes[0][0] + partes[1][0] : partes[0].slice(0, 2);
    return letras.toUpperCase();
}

function tomDoServidor(nome) {
    let soma = 0;
    for (let i = 0; i < (nome || '').length; i += 1) soma = (soma * 31 + nome.charCodeAt(i)) % 360;
    return soma;
}

function seloDoServidor(servidor) {
    const nome = servidor.nome || '';
    const selo = el('div', 'mcp-selo', iniciaisDoServidor(nome));
    const tom = tomDoServidor(nome);
    selo.style.background = `hsl(${tom} 42% 28%)`;
    selo.style.color = `hsl(${tom} 62% 86%)`;
    if (servidor.icone) {
        const marca = el('img', 'mcp-selo-marca');
        marca.src = servidor.icone;
        marca.alt = '';
        marca.loading = 'lazy';
        marca.referrerPolicy = 'no-referrer';
        marca.addEventListener('error', () => marca.remove());
        marca.addEventListener('load', () => selo.classList.add('com-marca'));
        selo.appendChild(marca);
    }
    return selo;
}

function cartaoDoCatalogo(servidor) {
    const cartao = el('div', 'mcp-cartao');
    cartao.appendChild(seloDoServidor(servidor));
    const texto = el('div', 'mcp-cartao-texto');
    texto.appendChild(el('div', 'mcp-cartao-titulo', servidor.titulo || servidor.nome));
    if (servidor.descricao) texto.appendChild(el('div', 'mcp-cartao-desc', servidor.descricao));
    const meta = [];
    if (servidor.manual) meta.push('adicionado à mão');
    meta.push(servidor.nome);
    if (servidor.transporte) meta.push(servidor.transporte);
    if (servidor.runtime) meta.push(servidor.runtime);
    if (servidor.versao) meta.push('v' + servidor.versao);
    texto.appendChild(el('div', 'mcp-cartao-meta', meta.join(' · ')));
    cartao.appendChild(texto);

    const acoes = el('div', 'mcp-cartao-acoes');
    if (!servidor.instalavel) {
        acoes.appendChild(el('span', 'mcp-cartao-meta', 'sem instalador'));
    } else {
        const instalado = estado.instalados.some((s) => s.nome === servidor.nome);
        const ocupado = estado.ocupados.has(servidor.nome);
        const botao = el('button', 'mcp-botao');
        botao.type = 'button';
        botao.dataset.acao = instalado ? 'desinstalar' : 'instalar';
        botao.dataset.nome = servidor.nome;
        botao.textContent = ocupado ? (instalado ? 'a remover...' : 'a instalar...') : (instalado ? 'Desinstalar' : 'Instalar');
        botao.disabled = ocupado;
        if (instalado) botao.classList.add('aceso');
        acoes.appendChild(botao);
    }
    cartao.appendChild(acoes);
    return cartao;
}

function montarFormulario(servidor) {
    const caixa = el('div', 'mcp-form hidden');
    caixa.dataset.form = servidor.nome;

    caixa.appendChild(el('div', 'mcp-form-rotulo', 'Argumentos (um por linha, {projeto} = pasta do projeto aberto)'));
    const linhaArgs = el('div', 'mcp-form-linha');
    const campoArgs = el('textarea', 'settings-input mcp-form-area');
    campoArgs.rows = 2;
    campoArgs.dataset.campo = 'argumentos';
    campoArgs.value = (servidor.argumentos || []).join('\n');
    campoArgs.placeholder = 'ex.: C:\\projetos\\meu';
    linhaArgs.appendChild(campoArgs);
    caixa.appendChild(linhaArgs);

    if (servidor.url) {
        caixa.appendChild(el('div', 'mcp-form-rotulo', 'Token de acesso'));
        const linhaToken = el('div', 'mcp-form-linha');
        const campoToken = el('input', 'settings-input');
        campoToken.type = 'password';
        campoToken.dataset.campo = 'token';
        campoToken.value = servidor.token || '';
        campoToken.placeholder = 'ex.: ghp_xxxxxxxx';
        linhaToken.appendChild(campoToken);
        caixa.appendChild(linhaToken);
    }

    (servidor.ambiente || []).forEach((variavel) => {
        caixa.appendChild(el('div', 'mcp-form-rotulo', variavel.nome + (variavel.obrigatoria ? ' · obrigatória' : '')));
        const linha = el('div', 'mcp-form-linha');
        const campo = el('input', 'settings-input');
        campo.type = variavel.secreta ? 'password' : 'text';
        campo.dataset.campo = 'ambiente';
        campo.dataset.variavel = variavel.nome;
        campo.value = variavel.valor || '';
        campo.placeholder = variavel.descricao || variavel.nome;
        linha.appendChild(campo);
        caixa.appendChild(linha);
    });

    const acoes = el('div', 'mcp-form-linha');
    const guardar = el('button', 'mcp-botao');
    guardar.type = 'button';
    guardar.dataset.acao = 'guardar';
    guardar.dataset.nome = servidor.nome;
    guardar.textContent = 'Guardar';
    acoes.appendChild(guardar);
    const cancelar = el('button', 'mcp-botao');
    cancelar.type = 'button';
    cancelar.dataset.acao = 'cancelar';
    cancelar.dataset.nome = servidor.nome;
    cancelar.textContent = 'Cancelar';
    acoes.appendChild(cancelar);
    caixa.appendChild(acoes);
    return caixa;
}

function cartaoInstalado(servidor) {
    const cartao = el('div', 'mcp-cartao' + (servidor.ligado ? '' : ' desligado'));
    cartao.appendChild(seloDoServidor(servidor));
    const texto = el('div', 'mcp-cartao-texto');
    texto.appendChild(el('div', 'mcp-cartao-titulo', servidor.titulo || servidor.nome));
    if (servidor.descricao) texto.appendChild(el('div', 'mcp-cartao-desc', servidor.descricao));
    const meta = [servidor.nome];
    if (servidor.transporte) meta.push(servidor.transporte);
    if (servidor.comando && servidor.comando.length) meta.push(servidor.comando[0]);
    if (servidor.url) meta.push(servidor.url);
    const faltam = (servidor.ambiente || []).filter((v) => v.obrigatoria && !v.valor);
    if (faltam.length) meta.push('falta ' + faltam.map((v) => v.nome).join(', '));
    if (servidor.url && servidor.token) meta.push('conectado');
    texto.appendChild(el('div', 'mcp-cartao-meta', meta.join(' · ')));
    cartao.appendChild(texto);

    const acoes = el('div', 'mcp-cartao-acoes');

    if (servidor.url) {
        const sessao = el('button', 'mcp-botao' + (servidor.token ? '' : ' aceso'));
        sessao.type = 'button';
        sessao.dataset.acao = servidor.token ? 'sair' : 'entrar';
        sessao.dataset.nome = servidor.nome;
        sessao.textContent = servidor.token ? 'Sair' : 'Entrar';
        acoes.appendChild(sessao);
    }

    const configurar = el('button', 'mcp-botao');
    configurar.type = 'button';
    configurar.dataset.acao = 'configurar';
    configurar.dataset.nome = servidor.nome;
    configurar.textContent = 'Configurar';
    acoes.appendChild(configurar);

    const testar = el('button', 'mcp-botao');
    testar.type = 'button';
    testar.dataset.acao = 'testar';
    testar.dataset.nome = servidor.nome;
    testar.textContent = 'Testar';
    acoes.appendChild(testar);

    const olho = el('button', 'skills-acao');
    olho.type = 'button';
    olho.dataset.acao = 'ligar';
    olho.dataset.nome = servidor.nome;
    olho.title = servidor.ligado ? 'Desligar' : 'Ligar';
    olho.setAttribute('aria-pressed', servidor.ligado ? 'true' : 'false');
    olho.innerHTML = servidor.ligado ? SVG_OLHO : SVG_OLHO_RISCADO;
    acoes.appendChild(olho);

    const remover = el('button', 'skills-acao skills-remover');
    remover.type = 'button';
    remover.dataset.acao = 'desinstalar';
    remover.dataset.nome = servidor.nome;
    remover.title = 'Desinstalar';
    remover.textContent = '×';
    acoes.appendChild(remover);

    cartao.appendChild(acoes);
    cartao.appendChild(montarFormulario(servidor));
    return cartao;
}

function pintarCatalogo() {
    const lista = document.getElementById('mcp-resultados');
    if (!lista) return;
    lista.innerHTML = '';
    if (!estado.catalogo.length) {
        lista.appendChild(el('div', 'mcp-vazio', estado.pedindo ? 'A procurar...' : 'Nenhum MCP encontrado.'));
        const mais = document.getElementById('btn-mcp-mais');
        if (mais) mais.classList.add('hidden');
        return;
    }
    estado.catalogo.forEach((servidor) => lista.appendChild(cartaoDoCatalogo(servidor)));
    const mais = document.getElementById('btn-mcp-mais');
    if (mais) mais.classList.toggle('hidden', !estado.cursor);
}

function pintarInstalados() {
    const lista = document.getElementById('mcp-instalados-lista');
    const contagem = document.getElementById('mcp-contagem');
    if (contagem) contagem.textContent = `${estado.instalados.length} instalado(s)`;
    if (!lista) return;
    lista.innerHTML = '';
    if (!estado.instalados.length) {
        lista.appendChild(el('div', 'mcp-vazio', 'Nenhum MCP instalado. Use a aba Buscar e clique em Instalar.'));
        return;
    }
    estado.instalados.forEach((servidor) => lista.appendChild(cartaoInstalado(servidor)));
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
        return;
    }
    estado.pedindo = false;
    pintarCatalogo();
}

export async function carregarMcp() {
    try {
        const dados = await pedirJson('/api/mcp/instalados');
        estado.instalados = dados.servidores || [];
        estado.travada = !!dados.travada;
        estado.runtimes = dados.runtimes || {};
        pintarCadeado();
        pintarInstalados();
    } catch (e) {
        const contagem = document.getElementById('mcp-contagem');
        if (contagem) contagem.textContent = 'erro ao ler';
        return;
    }
    if (!estado.catalogo.length) await buscar(estado.termo, false);
    else pintarCatalogo();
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

async function desinstalar(nome, titulo) {
    if (!confirm(`Desinstalar o MCP "${titulo || nome}"?`)) return;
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
    const original = botao.textContent;
    botao.disabled = true;
    botao.textContent = 'A testar...';
    try {
        const dados = await correr('/api/mcp/testar', { nome });
        const nomes = (dados.ferramentas || []).map((f) => f.nome);
        showAlert(`${dados.servidor || nome}: ${nomes.length} ferramenta(s)\n\n` + nomes.slice(0, 14).join('\n'));
    } catch (e) {
        showAlert('A ligação falhou: ' + e.message);
    } finally {
        botao.disabled = false;
        botao.textContent = original;
    }
}

function formularioDe(nome) {
    return Array.from(document.querySelectorAll('.mcp-form')).find((form) => form.dataset.form === nome) || null;
}

function alternarFormulario(nome, abrir) {
    const form = formularioDe(nome);
    if (!form) return;
    const mostrar = abrir === undefined ? form.classList.contains('hidden') : abrir;
    form.classList.toggle('hidden', !mostrar);
}

async function guardarFormulario(nome) {
    const form = formularioDe(nome);
    if (!form) return;
    const campoArgs = form.querySelector('[data-campo="argumentos"]');
    const argumentos = (campoArgs ? campoArgs.value : '').split('\n').map((linha) => linha.trim()).filter(Boolean);
    const ambiente = {};
    form.querySelectorAll('[data-campo="ambiente"]').forEach((campo) => {
        ambiente[campo.dataset.variavel] = campo.value;
    });
    const campToken = form.querySelector('[data-campo="token"]');
    try {
        await correr('/api/mcp/configurar', { nome, argumentos, ambiente });
        if (campToken) await correr('/api/mcp/token', { nome, token: campToken.value.trim() });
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

function ligarEventos() {
    document.querySelectorAll('[data-mcp-aba]').forEach((botao) => {
        botao.addEventListener('click', () => {
            document.querySelectorAll('[data-mcp-aba]').forEach((outro) => {
                outro.classList.toggle('active', outro === botao);
            });
            const catalogo = document.getElementById('mcp-vista-catalogo');
            const instalados = document.getElementById('mcp-vista-instalados');
            if (catalogo) catalogo.classList.toggle('hidden', botao.dataset.mcpAba !== 'catalogo');
            if (instalados) instalados.classList.toggle('hidden', botao.dataset.mcpAba !== 'instalados');
        });
    });

    const campo = document.getElementById('mcp-busca');
    if (campo) {
        let relogio = null;
        campo.addEventListener('input', () => {
            clearTimeout(relogio);
            relogio = setTimeout(() => buscar(campo.value.trim(), false), 400);
        });
        campo.addEventListener('keydown', (evento) => {
            if (evento.key !== 'Enter') return;
            evento.preventDefault();
            clearTimeout(relogio);
            buscar(campo.value.trim(), false);
        });
    }

    const mais = document.getElementById('btn-mcp-mais');
    if (mais) mais.addEventListener('click', () => buscar(estado.termo, true));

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

    document.addEventListener('click', async (evento) => {
        const botao = evento.target.closest('#mcp-resultados [data-acao], #mcp-instalados-lista [data-acao]');
        if (!botao) return;
        const nome = botao.dataset.nome;
        const titulo = (servidorDoCatalogo(nome) || {}).titulo;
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
            alternarFormulario(nome);
            return;
        }
        if (botao.dataset.acao === 'cancelar') {
            alternarFormulario(nome, false);
            return;
        }
        if (botao.dataset.acao === 'guardar') {
            await guardarFormulario(nome);
        }
    });
}

ligarEventos();
