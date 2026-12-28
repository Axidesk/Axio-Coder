import { state } from '../state.js';
import { esconderIconTooltip, mostrarIconTooltip } from '../ui.js';
import { svgDoRestauro } from '../icones.js';
import { requestGitRestore } from './restauro.js';
import { diaDoCommit } from './marcas_envio.js';
import { tituloDaTarefaDoCommit, partesDoTituloDoCommit, turnosComCommit } from './cards.js';
import { areaAtiva } from '../../js/area.js';

const LIMITE = 20;
const TETO_PAGINAS = 6;
const TITULO = 'Mais antigo';

let alvoComBalao = null;
const estadosPorArea = new Map();

function _estadoDaArea(area) {
    const chave = area || areaAtiva();
    let estado = estadosPorArea.get(chave);
    if (!estado) {
        estado = {
            chave,
            commitsAMostrar: LIMITE,
            diasVisiveis: [],
            repositorio: null,
            leituraValida: false,
            pedidoEmCurso: null,
            commitsCarregados: [],
            totalNoRepo: 0,
            paginaEmCurso: null,
            paginasPedidas: 0,
        };
        estadosPorArea.set(chave, estado);
    }
    return estado;
}

    async function carregarRepositorio(forcar, area) {
        const chave = area || areaAtiva();
        const st = _estadoDaArea(chave);
        if (!forcar && st.leituraValida) return st.repositorio;
        if (st.pedidoEmCurso) return st.pedidoEmCurso;
        st.pedidoEmCurso = fetch('/api/git/estado', { __area: chave })
            .then(r => r.json())
            .then(d => {
                const estado = (d && d.estado) || {};
                st.repositorio = estado.repo
                    ? { commits: estado.commits || [], tags: estado.tags || [] }
                    : { commits: [], tags: [] };
                st.leituraValida = !!estado.repo;
                st.commitsCarregados = st.repositorio.commits.slice();
                st.totalNoRepo = Number(estado.total_commits) > 0 ? Number(estado.total_commits) : st.commitsCarregados.length;
                return st.repositorio;
            })
            .catch(() => {
                st.repositorio = { commits: [], tags: [] };
                st.leituraValida = false;
                st.commitsCarregados = [];
                st.totalNoRepo = 0;
                return st.repositorio;
            })
            .finally(() => { st.pedidoEmCurso = null; });
        return st.pedidoEmCurso;
    }
    async function carregarMais(area) {
        const st = _estadoDaArea(area);
        if (st.paginaEmCurso) return st.paginaEmCurso;
        if (st.commitsCarregados.length >= st.totalNoRepo) return false;
        const vistos = new Set(st.commitsCarregados.map(c => c.hash));
        st.paginaEmCurso = fetch('/api/git/commits?skip=' + st.commitsCarregados.length, { __area: st.chave })
            .then(r => r.json())
            .then(d => {
                const novos = (d && d.commits) || [];
                novos.forEach(c => {
                    if (c && c.hash && !vistos.has(c.hash)) {
                        vistos.add(c.hash);
                        st.commitsCarregados.push(c);
                    }
                });
                if (d && Number(d.total) > 0) st.totalNoRepo = Number(d.total);
                return novos.length > 0;
            })
            .catch(() => false)
            .finally(() => { st.paginaEmCurso = null; });
        return st.paginaEmCurso;
    }
    function _completarEmFundo(area) {
        const st = _estadoDaArea(area);
        if (st.paginasPedidas >= TETO_PAGINAS || st.commitsCarregados.length >= st.totalNoRepo) return;
        carregarMais(st.chave).then(cresceu => {
            if (!cresceu) return;
            st.paginasPedidas += 1;
            if (areaAtiva() !== st.chave) return;
            const atual = document.querySelector('.history-antigos');
            if (atual) _preencher(atual);
        });
    }
    function _hashesComCard(st) {
        const comCard = new Set();
        turnosComCommit().forEach(t => {
            if (st.diasVisiveis.indexOf(t.__date) !== -1) comCard.add(t.commit);
        });
        Object.keys(state.commitsDosTurnos || {}).forEach(id => comCard.add(state.commitsDosTurnos[id]));
        (state.currentTurnLogs || []).forEach(l => {
            if (l.commit) comCard.add(l.commit);
        });
        return comCard;
    }
    function commitsAntigos(st) {
        const comCard = _hashesComCard(st);
        return st.commitsCarregados.filter(c => {
            const dia = diaDoCommit(c.data);
            const diaNosCards = !!dia && st.diasVisiveis.indexOf(dia) !== -1;
            return !comCard.has(c.hash) && !diaNosCards;
        });
    }
    function _tituloDoCommit(commit) {
        return tituloDaTarefaDoCommit(commit.hash, commit.mensagem) || commit.mensagem || '';
    }
    function _partesDoCommit(commit) {
        const partes = partesDoTituloDoCommit(commit.hash, commit.mensagem);
        if (!partes.base && !partes.resumo) return { base: '', resumo: commit.mensagem || '' };
        return partes;
    }
    function _tagsDoCommit(st, hash) {
        return ((st.repositorio && st.repositorio.tags) || [])
            .filter(t => t && typeof t === 'object' && t.ponto === hash)
            .map(t => t.nome)
            .filter(Boolean);
    }
    function _linha(commit, st) {
        const linha = document.createElement('div');
        linha.className = 'history-antigo-linha';
        const topo = document.createElement('div');
        topo.className = 'history-antigo-topo';
        const hash = document.createElement('span');
        hash.className = 'history-antigo-hash';
        hash.textContent = commit.curto || String(commit.hash).slice(0, 7);
        const partes = _partesDoCommit(commit);
        const tarefa = document.createElement('span');
        tarefa.className = 'history-antigo-tarefa';
        tarefa.textContent = partes.base;
        const mensagem = document.createElement('span');
        mensagem.className = 'history-antigo-msg';
        mensagem.textContent = partes.resumo;
        mensagem.dataset.info = _tituloDoCommit(commit);
        const restaurar = document.createElement('button');
        restaurar.type = 'button';
        restaurar.className = 'history-round-restore-icon focus:outline-none';
        restaurar.dataset.info = 'Restaurar este ponto';
        restaurar.innerHTML = svgDoRestauro('h-3.5 w-3.5');
        restaurar.addEventListener('click', (evento) => {
            evento.stopPropagation();
            requestGitRestore(commit.hash, _tituloDoCommit(commit) || hash.textContent, '');
        });
        topo.appendChild(hash);
        if (partes.base) topo.appendChild(tarefa);
        _tagsDoCommit(st, commit.hash).forEach(nome => {
            const chip = document.createElement('span');
            chip.className = 'history-antigo-tag';
            chip.textContent = nome;
            topo.appendChild(chip);
        });
        topo.appendChild(restaurar);
        linha.appendChild(topo);
        linha.appendChild(mensagem);
        return linha;
    }
    function _ligarBaloes(raiz) {
        if (raiz.__baloesLigados) return;
        raiz.__baloesLigados = true;
        raiz.addEventListener('mouseover', (evento) => {
            const alvo = evento.target && evento.target.closest ? evento.target.closest('[data-info]') : null;
            if (!alvo || alvo === alvoComBalao) return;
            if (alvo.classList.contains('history-antigo-msg') && alvo.scrollWidth <= alvo.clientWidth + 1) return;
            alvoComBalao = alvo;
            mostrarIconTooltip(alvo, alvo.dataset.info);
        });
        raiz.addEventListener('mouseout', (evento) => {
            if (!alvoComBalao) return;
            const destino = evento.relatedTarget;
            if (destino && alvoComBalao.contains(destino)) return;
            if (destino && destino.closest && destino.closest('[data-info]')) return;
            alvoComBalao = null;
            esconderIconTooltip();
        });
    }
    function _pintar(clip, st) {
        clip.innerHTML = '';
        const lista = commitsAntigos(st);
        const visiveis = lista.slice(0, st.commitsAMostrar);
        let diaAtual = '';
        visiveis.forEach(commit => {
            const dia = diaDoCommit(commit.data);
            if (dia && dia !== diaAtual) {
                diaAtual = dia;
                const marca = document.createElement('div');
                marca.className = 'history-antigos-dia';
                marca.textContent = dia;
                clip.appendChild(marca);
            }
            clip.appendChild(_linha(commit, st));
        });
        const restantes = lista.length - visiveis.length;
        const porLer = st.commitsCarregados.length < st.totalNoRepo;
        if (restantes > 0 || porLer) {
            const acoes = document.createElement('div');
            acoes.className = 'git-acoes';
            const botao = document.createElement('button');
            botao.type = 'button';
            botao.className = 'git-pill';
            botao.textContent = restantes > 0
                ? 'Ver mais ' + Math.min(restantes, LIMITE) + ' de ' + restantes + (porLer ? '+' : '')
                : 'Ver mais';
            botao.addEventListener('click', async () => {
                st.commitsAMostrar += LIMITE;
                if (st.commitsAMostrar > lista.length && st.commitsCarregados.length < st.totalNoRepo) {
                    botao.disabled = true;
                    botao.textContent = 'A carregar…';
                    await carregarMais(st.chave);
                }
                _pintar(clip, st);
            });
            acoes.appendChild(botao);
            clip.appendChild(acoes);
        }
        _ligarBaloes(clip);
    }
    function _bloco(area) {
        const bloco = document.createElement('div');
        bloco.className = 'projeto-grupo history-antigos';
        bloco.dataset.area = area;
        const cabecalho = document.createElement('div');
        cabecalho.className = 'projeto-cabecalho history-antigos-cabecalho';
        cabecalho.innerHTML = '<span class="projeto-secao-titulo">' + TITULO + '</span>'
            + '<span class="projeto-secao-sep">|</span>'
            + '<span class="projeto-secao-resumo"></span>'
            + '<span class="projeto-mais">+</span>';
        const filhos = document.createElement('div');
        filhos.className = 'projeto-filhos card-collapsible';
        const clip = document.createElement('div');
        clip.className = 'card-collapsible-clip';
        const sinal = cabecalho.querySelector('.projeto-mais');
        const resumo = cabecalho.querySelector('.projeto-secao-resumo');
        let pintado = false;
        cabecalho.addEventListener('click', () => {
            const aberto = bloco.classList.toggle('projeto-aberto');
            sinal.textContent = aberto ? '−' : '+';
            if (!aberto || pintado) return;
            pintado = true;
            _pintar(clip, _estadoDaArea(area));
        });
        filhos.appendChild(clip);
        bloco.appendChild(cabecalho);
        bloco.appendChild(filhos);
        bloco.dataset.resumo = 'pendente';
        bloco._resumo = resumo;
        bloco._clip = clip;
        return bloco;
    }
    function montarHistoricoAntigo(container, dias) {
        if (!container) return;
        const area = areaAtiva();
        const st = _estadoDaArea(area);
        st.diasVisiveis = dias || [];
        st.commitsAMostrar = LIMITE;
        st.paginasPedidas = 0;
        const anterior = container.querySelector('.history-antigos');
        if (anterior) anterior.remove();
        const bloco = _bloco(area);
        container.appendChild(bloco);
        if (st.leituraValida) {
            _preencher(bloco);
            return;
        }
        carregarRepositorio(false, area).then(() => { _preencher(bloco); });
    }
    function atualizarHistoricoAntigo() {
        const bloco = document.querySelector('.history-antigos');
        if (!bloco) return;
        const area = bloco.dataset.area || areaAtiva();
        const st = _estadoDaArea(area);
        if (st.leituraValida) {
            _preencher(bloco);
            return;
        }
        carregarRepositorio(false, area).then(() => { _preencher(bloco); });
    }
    function _preencher(bloco) {
        if (!bloco.isConnected) return;
        const area = bloco.dataset.area || areaAtiva();
        const st = _estadoDaArea(area);
        const total = commitsAntigos(st).length;
        const porLer = st.commitsCarregados.length < st.totalNoRepo;
        if (st.leituraValida && !total && !porLer) {
            bloco.remove();
            return;
        }
        bloco.style.display = st.leituraValida ? '' : 'none';
        bloco._resumo.textContent = porLer ? total + '+' : String(total);
        bloco.dataset.resumo = st.leituraValida ? 'pronto' : 'pendente';
        if (st.leituraValida && bloco.classList.contains('projeto-aberto')) _pintar(bloco._clip, st);
        if (st.leituraValida && porLer) _completarEmFundo(area);
    }

export {
    carregarRepositorio,
    montarHistoricoAntigo,
    atualizarHistoricoAntigo
};
