import { state } from '../state.js';
import * as dom from '../dom.js';
import { createChildBalloon } from '../files.js';
import { vistaDe } from '../colunas.js';
import { isHistoryOpen } from '../layout.js';
import { escapeHtml, showQuestionPanel } from '../messages.js';
import { openFilesPanel, selectHistoryTask, updateActionButtons } from './acoes.js';
import { epochDeId, estadoAplicado, marcarCheckpoint } from './checkpoint.js';
import { esquecerCache as esquecerMarcasDeEnvio, marcasDeEnvio, registarLeitura, semearSeVazio } from './marcas_envio.js';
import { fetchSessionHistoryData } from './estado.js';
import { svgDoPonto, svgDoAviao, svgDoRestauro } from '../icones.js';

const { historyLogsWrapper } = dom;

const TENTATIVAS_DA_RODADA = 8;
const ESPERA_DA_RODADA_MS = 500;
const ESPERA_DO_SERVIDOR_MS = 400;
const ESPERA_MAXIMA_DO_SERVIDOR_MS = 20000;

let sincronizacaoDoEnvio = null;
let apiDeRestauro = null;
let cacheDoUltimoEnviado = '';
let cacheDoUltimoEnviadoValida = false;

    function rebuildGroupFromSaved(saved) {
        return {
            id: saved.id,
            turnId: saved.turnId || '',
            timestamp: saved.timestamp,
            title: saved.title || '',
            name: saved.name || '',
            displayName: saved.displayName || '',
            __session: saved.__session || '',
            __date: saved.__date || '',
            __saved: saved,
            snapshot: saved.snapshot || {},
            aiResponse: saved.aiResponse || '',
            salvo: !!saved.salvo,
            commit: saved.commit || '',
            commitNome: saved.commit_nome || '',
            duration: saved.duration || 0,
            nFerramentas: saved.nFerramentas,
            tools: saved.tools || [],
            thoughts: saved.thoughts || [],
            questions: saved.questions || [],
            files: filesDoSaved(saved)
        };
    }
    function filesDoSaved(saved) {
        return (saved.files || []).map(f => ({
            name: f.name,
            deleted: !!f.deleted,
            pendente: !!f.pendente,
            diffElements: (f.diffs || []).map(d => createChildBalloon(
                d.title, d.htmlContent, d.snippetHtml, d.rawTextOld, d.rawTextNew, d.fileName,
                null, d.fullOriginalText, d.fullNewText, d.deletedLines, d.addedLines, d.origToMod, d.modToOrig, d.subtitle
            ))
        }));
    }
    function createLogGroupCard(group) {
        const card = document.createElement('div');
        const cabeca = document.createElement('div');
        const timeSpan = document.createElement('span');
        const nameSpan = document.createElement('span');
        const titleSpan = document.createElement('span');
        const spinner = document.createElement('span');
        card.className = 'log-card relative flex flex-col gap-1 w-full text-left px-3.5 py-2.5 rounded-[10px] cursor-pointer text-sm';
        cabeca.className = 'flex items-baseline gap-2 min-w-0';
        timeSpan.className = 'text-[13px] font-semibold text-[var(--text-code-dark)] leading-tight shrink-0';
        nameSpan.className = 'text-[13px] font-semibold text-[var(--text-code-dark)] truncate leading-tight min-w-0 flex-1';
        titleSpan.className = 'text-[11px] text-[var(--text-usuario)] truncate leading-tight pr-6';
        spinner.className = 'hidden logs-spinner absolute top-2.5 right-3';
        spinner.title = 'Editando...';
        cabeca.appendChild(timeSpan);
        cabeca.appendChild(nameSpan);
        card.appendChild(cabeca);
        card.appendChild(titleSpan);
        card.appendChild(spinner);
        card.addEventListener('click', async () => {
            const vista = vistaDe('dock');
            const wasActive = card.classList.contains('log-card-active');
            const col2Open = !!vista.col2 && !vista.col2.classList.contains('panel-col-closed');
            if (wasActive && col2Open) {
                vista.fecharCol2();
                return;
            }
            document.querySelectorAll('.log-card').forEach(el => el.classList.remove('log-card-active'));
            card.classList.add('log-card-active');
            if (_precisaHidratar(group) && group.__saved.__session) {
                try {
                    await hidratarGroup(group);
                    group.__hidratado = !group.__saved.__leve;
                } catch (e) {
                    console.error('Falha ao carregar a rodada restaurada:', e);
                }
            }
            if (group.__saved && group.__saved.__leve) _limparPendencia(group);
            openFilesPanel(group, vista);
        });
        group.domElement = card;
        group.timeSpan = timeSpan;
        group.nameSpan = nameSpan;
        group.titleSpan = titleSpan;
        group.spinner = spinner;
        return card;
    }
    function nomeDoCardDoLog(group) {
        const salvo = group ? _salvoDoTurno(group) : null;
        const base = (group && (group.displayName || group.name))
            || (salvo && (salvo.displayName || salvo.name)) || nomeDoTurnoEmCurso(group);
        const resumo = (group && (group.commitNome || group.commit_nome))
            || (salvo && salvo.commit_nome) || '';
        return comporTitulo(base, resumoDoCommit(resumo));
    }
    function _pintarCardDoLog(group) {
        if (!group) return;
        if (group.timeSpan) group.timeSpan.textContent = group.timestamp || '';
        if (group.nameSpan) group.nameSpan.textContent = nomeDoCardDoLog(group);
        if (!group.titleSpan) return;
        if (_turnoEmCurso(group)) {
            group.titleSpan.textContent = 'Analisando...';
            group.titleSpan.className = 'text-[11px] text-[var(--text-mutado)] truncate leading-tight pr-6 italic';
            return;
        }
        group.titleSpan.innerHTML = roundMetaHtml(group);
        group.titleSpan.className = 'text-[11px] text-[var(--text-mutado)] truncate leading-tight pr-6';
    }
    function _aplicarSalvoNoLog(group, salvo) {
        group.timestamp = salvo.timestamp || group.timestamp;
        group.displayName = salvo.displayName || '';
        group.name = salvo.name || '';
        group.duration = salvo.duration || 0;
        group.nFerramentas = salvo.nFerramentas || group.nFerramentas;
        group.turnId = group.turnId || salvo.turnId || '';
        group.commit = group.commit || salvo.commit || '';
        group.commitNome = group.commitNome || salvo.commit_nome || '';
        group.__session = group.__session || salvo.__session || '';
        group.__saved = salvo;
    }
    function _hojeEmDiaMesAno() {
        const agora = new Date();
        return String(agora.getDate()).padStart(2, '0') + '/'
            + String(agora.getMonth() + 1).padStart(2, '0') + '/'
            + agora.getFullYear();
    }
    function _diaDoEpoch(ep) {
        const d = new Date(ep);
        return String(d.getDate()).padStart(2, '0') + '/'
            + String(d.getMonth() + 1).padStart(2, '0') + '/'
            + d.getFullYear();
    }
    function _epochDaRodada(g) {
        return epochDeId(g && g.turnId) || epochDeId(g && g.id);
    }
    function _chavesDaRodada(g) {
        const chaves = [];
        if (g && g.turnId) chaves.push('t:' + String(g.turnId));
        if (g && g.id) chaves.push('i:' + String(g.id));
        return chaves;
    }
    function _turnosDeHoje() {
        const hoje = _hojeEmDiaMesAno();
        const vistos = new Set();
        const lista = [];
        const juntar = (g) => {
            if (!g) return;
            const chaves = _chavesDaRodada(g);
            if (!chaves.length || chaves.some((c) => vistos.has(c))) return;
            chaves.forEach((c) => vistos.add(c));
            lista.push(g);
        };
        (state.sessionHistoryList || []).forEach((sessao) => {
            if (!String(sessao.datetime || '').startsWith(hoje)) return;
            (state.sessionDetailCache[sessao.filename] || []).forEach(juntar);
        });
        const noLog = Array.isArray(window.sessionLogsData) ? window.sessionLogsData : [];
        noLog.forEach((g) => {
            const ep = _epochDaRodada(g);
            if (ep && _diaDoEpoch(ep) !== hoje) return;
            juntar(g);
        });
        return lista;
    }
    function nomeDoTurnoEmCurso(group) {
        if (!group || !state.isGenerating) return '';
        const turno = String(state.currentTurnId || '');
        const doGrupo = String(group.turnId || '');
        const atual = window.currentGroupBalloon || null;
        const ehOAtual = (turno && doGrupo && doGrupo === turno)
            || !!(atual && atual.id && String(group.id || '') === String(atual.id));
        if (!ehOAtual) return '';
        const minhas = new Set(_chavesDaRodada(group));
        if (!minhas.size) return '';
        const todos = _turnosDeHoje().filter((r) => !_chavesDaRodada(r).some((c) => minhas.has(c)));
        todos.push(group);
        todos.sort((a, b) => _epochDaRodada(a) - _epochDaRodada(b));
        const idx = todos.indexOf(group);
        return idx >= 0 ? 'Tarefa ' + (idx + 1) : '';
    }
    let _assinaturaDoDiaVista = '';
    let _atualizadorDoPainel = null;
    let _reagruparEmVoo = null;

    function registrarAtualizadorDoPainel(fn) {
        _atualizadorDoPainel = fn;
    }

    function _atualizarPainelDoHistorico() {
        if (_atualizadorDoPainel) return _atualizadorDoPainel();
        return reagruparPilhaDoDia().catch(() => {});
    }

    function agendarAtualizacaoDoHistorico() {
        if (!isHistoryOpen()) return;
        if (_reagruparEmVoo) return;
        _reagruparEmVoo = setTimeout(() => {
            _reagruparEmVoo = null;
            if (isHistoryOpen()) _atualizarPainelDoHistorico();
        }, 400);
    }

    function _assinaturaDosLogs(logs) {
        return (logs || []).map((r) => [
            r.id, r.timestamp, r.duration, r.nFerramentas, r.name,
            r.displayName, r.commit, r.commit_nome, (r.files || []).length, r.turnId
        ].join(':')).sort().join('|');
    }

    async function sincronizarLogsComHistorico() {
        const wrapper = dom.currentLogsWrapper;
        if (!wrapper) return;
        try {
            await fetchSessionHistoryData();
            await carregarIndiceDeSessoes();
        } catch (erroDeSync) {
            console.error('Falha ao sincronizar os cards do log com o historico:', erroDeSync);
            return;
        }
        const hoje = _hojeEmDiaMesAno();
        const logsDeHoje = [];
        (state.sessionHistoryList || []).forEach((sessao) => {
            if (!String(sessao.datetime || '').startsWith(hoje)) return;
            (state.sessionDetailCache[sessao.filename] || []).forEach((r) => logsDeHoje.push(r));
        });
        if (!logsDeHoje.length) return;
        nomearTurnosDoDia(logsDeHoje);
        const salvosPorId = new Map(logsDeHoje.map((r) => [String(r.id), r]));
        const lista = Array.isArray(window.sessionLogsData) ? window.sessionLogsData : (window.sessionLogsData = []);
        const vivos = new Set([window.currentGroupBalloon, window.currentActiveLogGroup].filter(Boolean));
        for (let i = lista.length - 1; i >= 0; i--) {
            const grupo = lista[i];
            if (!grupo || !grupo.id) continue;
            const salvo = salvosPorId.get(String(grupo.id));
            if (salvo) {
                _aplicarSalvoNoLog(grupo, salvo);
                continue;
            }
            if (vivos.has(grupo) || (state.currentTurnLogs || []).includes(grupo)) continue;
            if (grupo.__session) continue;
            if (grupo.domElement && grupo.domElement.parentNode) grupo.domElement.parentNode.removeChild(grupo.domElement);
            lista.splice(i, 1);
        }
        const presentes = new Set(lista.map((g) => String((g && g.id) || '')));
        const emFalta = [];
        logsDeHoje.forEach((r) => {
            if (presentes.has(String(r.id))) return;
            const gemeo = r.turnId ? lista.find((g) => g && g.turnId === r.turnId) : null;
            if (gemeo) {
                _aplicarSalvoNoLog(gemeo, r);
                return;
            }
            emFalta.push(r);
        });
        emFalta.sort(_ordemDaRodada);
        emFalta.forEach((salvo) => {
            const grupo = rebuildGroupFromSaved(salvo);
            createLogGroupCard(grupo);
            _pintarCardDoLog(grupo);
            lista.push(grupo);
        });
        lista.sort(_ordemDaRodada);
        lista.slice().reverse().forEach((grupo) => {
            if (grupo && grupo.domElement) wrapper.appendChild(grupo.domElement);
        });
        lista.forEach(_pintarCardDoLog);
        atualizarMetaDosCardsDoHistorico();
        const assinatura = _assinaturaDosLogs(logsDeHoje)
            + '|em-curso:' + (state.isGenerating ? String(state.currentTurnId || '') : '');
        if (isHistoryOpen() && assinatura !== _assinaturaDoDiaVista) {
            _assinaturaDoDiaVista = assinatura;
            _atualizarPainelDoHistorico();
        }
    }
    function _vivoDoGrupo(group) {
        if (!group) return null;
        const id = String(group.id || '');
        const turno = String(group.turnId || '');
        const vivos = (state.currentTurnLogs || []).concat(window.currentGroupBalloon ? [window.currentGroupBalloon] : []);
        return vivos.find((g) => g && ((id && String(g.id) === id) || (turno && g.turnId && String(g.turnId) === turno))) || null;
    }
    function _turnoEmCurso(group) {
        if (!group || !state.isGenerating) return false;
        const turno = String(state.currentTurnId || '');
        const doGrupo = String(group.turnId || '');
        if (turno && doGrupo && doGrupo === turno) return true;
        const atual = window.currentGroupBalloon || null;
        return !!(atual && atual.id && String(group.id || '') === String(atual.id));
    }
    function _espelhosEmCurso() {
        if (!state.isGenerating) return [];
        return (state.currentTurnLogs || [])
            .concat(window.currentGroupBalloon ? [window.currentGroupBalloon] : [])
            .filter((g, i, arr) => g && g.id && arr.indexOf(g) === i && _turnoEmCurso(g))
            .map((g) => ({
                id: g.id,
                turnId: g.turnId || state.currentTurnId || '',
                timestamp: g.timestamp || '',
                title: g.title || '',
                name: g.name || '',
                displayName: g.displayName || '',
                __session: g.__session || '',
                __date: '',
                __emCurso: true,
                snapshot: g.snapshot || {},
                aiResponse: g.aiResponse || '',
                salvo: false,
                commit: g.commit || '',
                commitNome: g.commitNome || '',
                duration: g.duration || 0,
                nFerramentas: (g.tools || []).length || g.nFerramentas || 0,
                tools: g.tools || [],
                thoughts: g.thoughts || [],
                questions: g.questions || [],
                files: g.files || []
            }));
    }
    function atualizarMetaDosCardsDoHistorico() {
        document.querySelectorAll('.history-round-card').forEach((el) => {
            const grupo = el._group;
            if (!grupo) return;
            const alvo = _vivoDoGrupo(grupo) || grupo;
            if (el.nameEl) el.nameEl.textContent = tituloDaTarefa(alvo);
            const meta = el.querySelector('.history-round-meta');
            if (!meta) return;
            const emCurso = _turnoEmCurso(alvo);
            meta.textContent = roundMetaHtml(alvo);
            meta.classList.toggle('italic', emCurso);
        });
    }
    let _mapaDeSalvos = { cache: null, mapa: null };
    function _invalidarMapaDeSalvos() {
        _mapaDeSalvos = { cache: null, mapa: null };
    }
    function _salvosPorID() {
        const cache = state.sessionDetailCache || {};
        if (_mapaDeSalvos.cache === cache && _mapaDeSalvos.mapa) return _mapaDeSalvos.mapa;
        const mapa = new Map();
        Object.keys(cache).forEach((nome) => (cache[nome] || []).forEach((r) => {
            if (!r) return;
            if (r.id) mapa.set('i:' + String(r.id), r);
            if (r.turnId) mapa.set('t:' + String(r.turnId), r);
        }));
        _mapaDeSalvos = { cache, mapa };
        return mapa;
    }
    function _salvoDoTurno(group) {
        if (!group) return null;
        const mapa = _salvosPorID();
        const id = String(group.id || '');
        const turno = String(group.turnId || '');
        return (id && mapa.get('i:' + id)) || (turno && mapa.get('t:' + turno)) || null;
    }
    function registarSalvoLocal(group) {
        if (!group || !group.id) return null;
        const salvo = {
            id: group.id,
            turnId: group.turnId || '',
            timestamp: group.timestamp || '',
            duration: group.duration || 0,
            nFerramentas: (group.tools || []).length || group.nFerramentas || 0,
            commit: group.commit || '',
            commit_nome: group.commitNome || group.commit_nome || '',
            files: (group.files || []).map((f) => ({ name: f.name, deleted: !!f.deleted })),
            questions: group.questions || [],
            aiResponse: group.aiResponse || '',
            __session: group.__session || '',
            __leve: true
        };
        const cache = state.sessionDetailCache || (state.sessionDetailCache = {});
        const chave = salvo.__session || '';
        const lista = cache[chave] || (cache[chave] = []);
        const i = lista.findIndex((r) => r && String(r.id) === String(salvo.id));
        if (i >= 0) lista[i] = salvo; else lista.push(salvo);
        _invalidarMapaDeSalvos();
        return salvo;
    }
    function roundMetaHtml(group) {
        const emCurso = _turnoEmCurso(group);
        const salvo = emCurso ? null : _salvoDoTurno(group);
        const base = salvo || group || {};
        const fileCount = (base.files || []).length;
        const toolCount = (base.tools || []).length || base.nFerramentas || 0;
        const duracaoMs = salvo ? (salvo.duration || (group && group.duration)) : (group && group.duration);
        const duracao = emCurso ? 'Analisando...' : formatRoundDuration(duracaoMs);
        const textoArquivos = fileCount === 1 ? '1 arquivo' : `${fileCount} arquivos`;
        const textoFerramentas = toolCount === 1 ? '1 ferramenta' : `${toolCount} ferramentas`;
        return [textoArquivos, textoFerramentas, duracao].filter(Boolean).join(' - ');
    }
    function formatRoundDuration(duration) {
        const ms = Number(duration) || 0;
        if (ms <= 0 || ms > 24 * 3600 * 1000) return '';
        const sec = Math.round(ms / 1000);
        return `${Math.max(1, Math.round(sec / 60))}min`;
    }
    function createHistoryRoundCard(group, opcoes) {
        const absorvido = !!(opcoes && opcoes.absorvido);
        const sub = document.createElement('div');
        sub.className = 'history-round-card relative flex flex-col gap-1 w-full text-left px-3.5 py-2.5 rounded-[10px] cursor-pointer text-sm'
            + (absorvido ? ' history-round-card-absorvido' : '');
        const nome = escapeHtml(tituloDaTarefa(group));
        const content = document.createElement('div');
        content.className = 'flex-1 min-w-0';
        content.innerHTML = `
            <div class="text-[13px] leading-tight">
                <span class="history-round-name font-bold text-[var(--text-code-dark)]">${nome}</span>
            </div>
        `;
        if (!absorvido) {
            const meta = document.createElement('div');
            meta.className = 'history-round-meta text-[11px] text-[var(--text-mutado)] truncate leading-tight'
                + (_turnoEmCurso(group) ? ' italic' : '');
            meta.textContent = roundMetaHtml(group);
            content.appendChild(meta);
        }
        const rodape = document.createElement('div');
        rodape.className = 'text-[11px] text-[var(--text-mutado)] leading-tight';
        rodape.textContent = `${group.timestamp || '—'}${group.__date ? ' - ' + group.__date : ''}`;
        content.appendChild(rodape);
        const row = document.createElement('div');
        row.className = 'flex items-start gap-2';
        row.appendChild(content);
        sub.appendChild(row);
        _marcasDoCard(sub, group);
        if (!absorvido && group.absorveu && group.absorveu.length) {
            sub.appendChild(montarGaveta(group.absorveu));
        }
        sub.dataset.turnId = group.id;
        group.domElement = sub;
        group.nameEl = sub.querySelector('.history-round-name');
        sub._group = group;
        marcarCheckpoint(sub, group.id);
        sub.addEventListener('click', async (evento) => {
            evento.stopPropagation();
            const vista = vistaDe('historico');
            const isSelected = state.currentSelectedHistoryGroup === group;
            if (!isSelected) {
                selectHistoryTask(group, sub);
                const hidratado = await hidratarGroup(group);
                if (state.currentSelectedHistoryGroup !== group) return;
                openFilesPanel(hidratado, vista);
                return;
            }
            if (vista.col3Aberta()) {
                vista.fecharCol3();
                return;
            }
            showQuestionPanel(group, vista);
        });
        return sub;
    }
    function montarGaveta(absorbidos) {
        const gaveta = document.createElement('div');
        gaveta.className = 'history-absorvidos';
        const cabecalho = document.createElement('button');
        cabecalho.type = 'button';
        cabecalho.className = 'history-absorvidos-cabecalho';
        const quantas = absorbidos.length === 1 ? '1 tarefa absorvida' : `${absorbidos.length} tarefas absorvidas`;
        cabecalho.innerHTML = `<span>${quantas}</span><span class="history-absorvidos-sinal">+</span>`;
        const corpo = document.createElement('div');
        corpo.className = 'card-collapsible';
        const clip = document.createElement('div');
        clip.className = 'card-collapsible-clip';
        const lista = document.createElement('div');
        lista.className = 'history-absorvidos-lista';
        absorbidos.forEach(g => lista.appendChild(createHistoryRoundCard(g, { absorvido: true })));
        clip.appendChild(lista);
        corpo.appendChild(clip);
        gaveta.appendChild(cabecalho);
        gaveta.appendChild(corpo);
        const sinal = cabecalho.querySelector('.history-absorvidos-sinal');
        cabecalho.addEventListener('click', (evento) => {
            evento.stopPropagation();
            const aberto = corpo.classList.toggle('card-collapsible-open');
            sinal.textContent = aberto ? '-' : '+';
        });
        return gaveta;
    }
    function setupAccordion(card, header, body, bodyInner, toggleIcon, loadCallback) {
        function collapse() {
            body.classList.remove('card-collapsible-open');
            header.classList.remove('session-history-active');
            card.classList.remove('session-history-expanded');
            if (toggleIcon) toggleIcon.textContent = '+';
        }
        async function expand() {
            document.querySelectorAll('.session-history-body').forEach(b => {
                if (b === body) return;
                if (b.classList.contains('card-collapsible-open')) {
                    b.classList.remove('card-collapsible-open');
                    const otherHeader = b.parentElement.querySelector('.session-history-header');
                    if (otherHeader) {
                        otherHeader.classList.remove('session-history-active');
                        otherHeader.parentElement.classList.remove('session-history-expanded');
                    }
                    const otherIcon = b.parentElement.querySelector('.session-history-toggle-icon');
                    if (otherIcon) otherIcon.textContent = '+';
                }
            });
            header.classList.add('session-history-active');
            if (toggleIcon) toggleIcon.textContent = '...';
            if (loadCallback) await loadCallback();
            body.classList.add('card-collapsible-open');
            card.classList.add('session-history-expanded');
            if (toggleIcon) toggleIcon.textContent = '-';
        }
        if (toggleIcon) {
            toggleIcon.addEventListener('click', (e) => {
                e.stopPropagation();
                if (body.classList.contains('card-collapsible-open')) collapse(); else expand();
            });
        }
        header.addEventListener('click', () => {
            if (body.classList.contains('card-collapsible-open')) collapse(); else expand();
        });
    }
    function mountCollapsibleCard(card, header, loadCallback) {
        const body = document.createElement('div');
        body.className = 'session-history-body card-collapsible';
        const bodyClip = document.createElement('div');
        bodyClip.className = 'card-collapsible-clip';
        const bodyInner = document.createElement('div');
        bodyInner.className = 'p-2 flex flex-col gap-2';
        bodyClip.appendChild(bodyInner);
        body.appendChild(bodyClip);
        let loaded = false;
        const toggleIcon = header.querySelector('.session-history-toggle-icon');
        setupAccordion(card, header, body, bodyInner, toggleIcon, async () => {
            if (!loaded) {
                loaded = true;
                await loadCallback(bodyInner);
            }
        });
        card.appendChild(header);
        card.appendChild(body);
        historyLogsWrapper.appendChild(card);
    }
    function _injectMarcas(el, grupo, titulo, tag, enviado) {
        el.querySelectorAll('.history-round-saved-icon, .history-round-enviado-icon, .history-round-restore-icon, .history-round-tag').forEach(m => m.remove());
        const row = el.firstElementChild;
        if (!row) return;
        if (tag) {
            const chip = document.createElement('span');
            chip.className = 'shrink-0 mt-0.5 history-round-tag';
            chip.textContent = tag;
            row.appendChild(chip);
        }
        if (titulo && !enviado) {
            const salvo = document.createElement('span');
            salvo.className = 'shrink-0 mt-0.5 history-round-saved-icon';
            salvo.title = titulo;
            salvo.innerHTML = svgDoPonto('h-3.5 w-3.5 text-[var(--text-suave)]');
            row.appendChild(salvo);
        }
        if (apiDeRestauro && apiDeRestauro.pode(grupo)) {
            const restaurar = document.createElement('button');
            restaurar.type = 'button';
            restaurar.className = 'shrink-0 mt-0.5 history-round-restore-icon cursor-pointer text-[var(--text-mutado)] hover:text-[var(--oliva)] transition-colors focus:outline-none';
            restaurar.title = 'Restaurar esta tarefa';
            restaurar.innerHTML = svgDoRestauro('h-3.5 w-3.5');
            restaurar.addEventListener('click', (evento) => {
                evento.stopPropagation();
                apiDeRestauro.restaurar(grupo);
            });
            row.appendChild(restaurar);
        }
        if (!enviado) return;
        const naNuvem = document.createElement('span');
        naNuvem.className = 'shrink-0 mt-0.5 history-round-enviado-icon';
        naNuvem.title = 'Ja enviada para o GitHub';
        naNuvem.innerHTML = svgDoAviao('h-3.5 w-3.5 text-[var(--text-suave)]');
        row.appendChild(naNuvem);
    }
    function enviadaParaOServidor(hash) {
        if (!hash || !state.temRemotoGit || !state.porSubirLido) return false;
        if (state.porSubirTruncado) return false;
        return !(state.commitsPorSubir || []).includes(hash);
    }
    function _esquecerUltimoEnviado() {
        cacheDoUltimoEnviadoValida = false;
    }
    function ultimoEnviadoParaOServidor() {
        if (cacheDoUltimoEnviadoValida) return cacheDoUltimoEnviado;
        let melhor = '';
        let melhorEpoch = -1;
        turnosComCommit().forEach(turno => {
            if (!turno.commit || !enviadaParaOServidor(turno.commit)) return;
            const epoch = epochDeId(turno.id);
            if (epoch < melhorEpoch) return;
            melhorEpoch = epoch;
            melhor = turno.commit;
        });
        cacheDoUltimoEnviado = melhor;
        cacheDoUltimoEnviadoValida = true;
        return melhor;
    }
    function _semearMarcaDeEnvio() {
        if (!state.gitRemoto) return;
        const hash = ultimoEnviadoParaOServidor();
        if (!hash) return;
        const turno = turnosComCommit().find(t => t.commit === hash);
        semearSeVazio(state.gitRemoto, hash, turno ? turno.__date : '');
    }
    function _marcasDoCard(el, grupo) {
        const commit = grupo && grupo.commit ? grupo.commit : '';
        if (!commit) {
            _injectMarcas(el, grupo, '', '', false);
            return;
        }
        const enviado = enviadaParaOServidor(commit) || marcasDeEnvio().porCommit.has(commit);
        _injectMarcas(el, grupo, enviado ? '' : 'Salvo localmente', tagDoCommit(commit), enviado);
    }
    function _marcasDoDia(el) {
        const anterior = el.querySelector('.history-day-saved-icon');
        if (anterior) anterior.remove();
        if (!marcasDeEnvio().porDia.has(el.dataset.dia || '')) return;
        const row = el.firstElementChild;
        if (!row) return;
        const aviao = document.createElement('span');
        aviao.className = 'shrink-0 mt-0.5 history-day-saved-icon';
        aviao.title = 'O envio automatico levou o trabalho deste dia';
        aviao.innerHTML = svgDoAviao('h-3.5 w-3.5 text-[var(--text-suave)]');
        row.appendChild(aviao);
    }
    function atualizarMarcasDosCards() {
        _esquecerUltimoEnviado();
        esquecerMarcasDeEnvio();
        document.querySelectorAll('.history-round-card').forEach(el => {
            if (!el._group) return;
            _marcasDoCard(el, el._group);
            if (el.nameEl) el.nameEl.textContent = tituloDaTarefa(el._group);
        });
        document.querySelectorAll('.session-history-card[data-dia]').forEach(_marcasDoDia);
        _semearMarcaDeEnvio();
        if (sincronizacaoDoEnvio) sincronizacaoDoEnvio();
    }
    function registrarSincronizacaoDoEnvio(fn) {
        sincronizacaoDoEnvio = fn;
    }
    function registrarRestauroDaTarefa(api) {
        apiDeRestauro = api;
    }
    function updateRoundCardCommitByTurnId(turnId, hash) {
        _esquecerUltimoEnviado();
        document.querySelectorAll('.history-round-card').forEach(el => {
            if (String(el.dataset.turnId) !== String(turnId)) return;
            const g = el._group;
            if (g) g.commit = hash || '';
            if (g) _marcasDoCard(el, g);
            if (g && el.nameEl) el.nameEl.textContent = tituloDaTarefa(g);
        });
    }
    const CHAVE_LEMBRETE = 'axio.git.lembrete-visto';

    function turnosSemCommit() {
        const todos = [];
        state.sessionHistoryList.forEach(sessao => {
            todos.push(...(state.sessionDetailCache[sessao.filename] || []));
        });
        todos.sort((a, b) => epochDeId(a.id) - epochDeId(b.id));
        let semPonto = 0;
        for (let i = todos.length - 1; i >= 0 && !todos[i].commit; i--) semPonto++;
        return semPonto;
    }

    async function talvezLembrarDeGuardar() {
        const balao = document.getElementById('git-lembrete-chip');
        if (!balao || localStorage.getItem(CHAVE_LEMBRETE)) return;
        const semPonto = turnosSemCommit();
        if (semPonto < 3) {
            balao.classList.remove('balao-visible');
            return;
        }
        let modo = null;
        try {
            modo = await (await fetch('/api/git/modo')).json();
        } catch (e) {
            return;
        }
        if (!modo || modo.automatico) return;
        balao.textContent = `${semPonto} tarefas ficaram sem ponto de salvamento. Clica para as guardar.`;
        balao.classList.add('balao-visible');
        if (balao.dataset.ligado) return;
        balao.dataset.ligado = 'true';
        balao.addEventListener('click', () => {
            balao.classList.remove('balao-visible');
            localStorage.setItem(CHAVE_LEMBRETE, '1');
            const botao = document.getElementById('btn-show-git-history');
            if (botao) botao.click();
        });
    }

    function turnosComCommit() {
        const turnos = [];
        for (const sessao of state.sessionHistoryList) {
            const logs = state.sessionDetailCache[sessao.filename] || [];
            logs.forEach(l => {
                if (l.commit) turnos.push({ ...l, __session: sessao.filename, __date: (sessao.datetime || '').split(' ')[0] || '' });
            });
        }
        return turnos;
    }
    function turnoDoCommit(hash) {
        if (!hash) return null;
        const daLista = (lista) => (lista || []).find(l => _logTemCommit(l, hash)
            || (state.commitsDosTurnos || {})[String(l.id)] === hash) || null;
        const doTurnoAtual = daLista(state.currentTurnLogs);
        if (doTurnoAtual) return doTurnoAtual;
        for (const sessao of state.sessionHistoryList) {
            const achado = daLista(state.sessionDetailCache[sessao.filename]);
            if (achado) return achado;
        }
        return null;
    }
    function _logTemCommit(log, hash) {
        if (!log) return false;
        if (log.commit === hash) return true;
        return (log.commits || []).some(c => c && c.hash === hash);
    }
    function nomeDaTarefaDoCommit(hash) {
        return nomeDoTurno(turnoDoCommit(hash));
    }
    function commitForaDoCheckpoint(hash) {
        const turno = turnoDoCommit(hash);
        return !!turno && !estadoAplicado(turno.id);
    }
    function nomeDoTurno(turno) {
        if (!turno) return '';
        if (turno.displayName || turno.name) return turno.displayName || turno.name;
        _nomearTurnos();
        return turno.displayName || turno.name || _nomeDoMesmoTurnoNaCache(turno.id);
    }
    function _nomeDoMesmoTurnoNaCache(id) {
        if (id === undefined || id === null) return '';
        for (const sessao of state.sessionHistoryList) {
            const logs = state.sessionDetailCache[sessao.filename];
            if (!logs) continue;
            const igual = logs.find(l => l && String(l.id) === String(id));
            if (igual && (igual.displayName || igual.name)) return igual.displayName || igual.name;
        }
        return '';
    }
    function resumoDoCommit(texto) {
        return String(texto || '').trim().split(/\s+/).join(' ');
    }
    function tituloDaTarefa(group) {
        const salvo = _salvoDoTurno(group);
        const base = (group && (group.displayName || group.name))
            || (salvo && (salvo.displayName || salvo.name))
            || nomeDoTurnoEmCurso(group) || 'Tarefa';
        const resumo = (group && (group.commitNome || group.commit_nome))
            || (salvo && salvo.commit_nome) || '';
        return comporTitulo(base, resumoDoCommit(resumo));
    }
    function partesDoTituloDoCommit(hash, resumoDoPonto) {
        const turno = turnoDoCommit(hash);
        const base = nomeDoTurno(turno);
        const resumo = resumoDoCommit(resumoDoPonto) || resumoDoCommit(resumoDoCommitDoLog(hash, turno));
        return { base: base, resumo: base ? _semPrefixoDeTarefa(resumo) : resumo };
    }
    function tituloDaTarefaDoCommit(hash, resumoDoPonto) {
        const partes = partesDoTituloDoCommit(hash, resumoDoPonto);
        return comporTitulo(partes.base, partes.resumo);
    }
    function resumoDoCommitDoLog(hash, turno) {
        if (!turno) return '';
        const daLista = (turno.commits || []).find(c => c && c.hash === hash);
        if (daLista) return daLista.nome || '';
        return turno.commit === hash ? (turno.commitNome || '') : '';
    }
    function _semPrefixoDeTarefa(texto) {
        return String(texto || '').replace(/^Tarefa\s+\d+\b\s*[-:]?\s*/i, '').trim();
    }
    function comporTitulo(base, resumo) {
        return [base, resumo].filter(Boolean).join(' - ');
    }
    function tagDoCommit(hash) {
        if (!hash || !state.versoesGit) return '';
        const tag = (state.versoesGit.tags || []).find(t => t.ponto === hash);
        return tag ? tag.nome : '';
    }
    function assignDisplayNamesByDay() {
        const logsPorDia = new Map();
        for (const sessao of state.sessionHistoryList) {
            const logs = state.sessionDetailCache[sessao.filename] || [];
            const dia = (sessao.datetime || '').split(' ')[0] || 'Data desconhecida';
            if (!logsPorDia.has(dia)) logsPorDia.set(dia, []);
            logsPorDia.get(dia).push(...logs);
        }
        logsPorDia.forEach(nomearTurnosDoDia);
    }
    function nomearTurnosDoDia(logs) {
        [...logs].sort(_ordemDaRodada).forEach((log, idx) => {
            log.displayName = log.name || ('Tarefa ' + (idx + 1));
        });
    }
    function _ordemDaRodada(a, b) {
        const ea = _epochDaRodada(a);
        const eb = _epochDaRodada(b);
        if (ea && eb) return ea - eb;
        return String(a.timestamp || '').localeCompare(String(b.timestamp || ''));
    }
    function _nomearTurnos() {
        if (!_haTurnoSemNome()) return;
        assignDisplayNamesByDay();
    }
    function _haTurnoSemNome() {
        for (const sessao of state.sessionHistoryList) {
            const logs = state.sessionDetailCache[sessao.filename];
            if (!logs) continue;
            if (logs.some(l => l && !l.displayName && !l.name)) return true;
        }
        return false;
    }
    function marcarTagsNosCards() {
        document.querySelectorAll('.history-round-card').forEach(el => {
            const grupo = el._group;
            if (!grupo || !grupo.commit) return;
            _marcasDoCard(el, grupo);
        });
    }
    async function sincronizarEtiquetasNosCards() {
        await carregarVersoes();
        marcarTagsNosCards();
    }
    async function ensureSessionDetailsLoaded() {
        await carregarPorSubir();
        if (!state.sessionHistoryList.some(s => state.sessionDetailCache[s.filename] === undefined)) return;
        if (!state.sessionIndiceEmCurso) state.sessionIndiceEmCurso = carregarIndiceDeSessoes();
        try {
            await state.sessionIndiceEmCurso;
        } finally {
            state.sessionIndiceEmCurso = null;
        }
    }
    async function carregarIndiceDeSessoes() {
        const area = window.__axioAreaAtiva ? window.__axioAreaAtiva() : '';
        try {
            const cabecalhos = {};
            if (state.sessionIndiceEtag) cabecalhos['If-None-Match'] = state.sessionIndiceEtag;
            const resp = await fetch('/api/sessions_index', { __area: area, headers: cabecalhos });
            if (resp.status === 304) return;
            const data = await resp.json();
            if (area && window.__axioAreaAtiva && window.__axioAreaAtiva() !== area) return;
            state.sessionIndiceEtag = resp.headers.get('ETag') || '';
            (data.sessions || []).forEach(s => {
                state.sessionDetailCache[s.filename] = (s.rounds || []).map(r => ({ ...r, __session: s.filename, __leve: true, __area: area }));
            });
            _invalidarMapaDeSalvos();
        } catch (e) {
            console.error('Erro ao carregar o índice de sessões:', e);
        }
    }
    async function carregarVersoes() {
        if (state.versoesGit) return state.versoesGit;
        if (!state.versoesEmCurso) {
            state.versoesEmCurso = fetch('/api/git/versoes')
                .then(r => r.json())
                .then(d => (d && d.status === 'ok'
                    ? { tags: d.tags || [], ramos: d.ramos || [] }
                    : { tags: [], ramos: [], semRepo: true }))
                .catch(() => ({ tags: [], ramos: [], erro: true }))
                .finally(() => { state.versoesEmCurso = null; });
        }
        state.versoesGit = await state.versoesEmCurso;
        return state.versoesGit;
    }
    async function carregarPorSubir(forcar) {
        if (!forcar && state.porSubirLido) return;
        if (!forcar && state.porSubirEmCurso) return state.porSubirEmCurso;
        state.porSubirEmCurso = fetch('/api/git/por_subir')
            .then(r => r.json())
            .then(d => {
                if (!d || d.status !== 'ok') return;
                state.temRemotoGit = !!d.remoto;
                state.gitRemoto = d.remoto || '';
                state.commitsPorSubir = (d.commits ? d.commits : []).map(c => c.hash);
                state.porSubirTruncado = !!d.truncado;
                state.porSubirLido = true;
                registarLeitura(d.remoto, d.commits || [], !!d.truncado);
                atualizarMarcasDosCards();
            })
            .catch(() => {})
            .finally(() => { state.porSubirEmCurso = null; });
        return state.porSubirEmCurso;
    }
    async function carregarRodadaCompleta(saved) {
        if (!saved || !saved.__leve || !saved.__session) return saved;
        if (!saved.__pesadaEmCurso) saved.__pesadaEmCurso = _buscarRodadaCompleta(saved);
        try {
            return await saved.__pesadaEmCurso;
        } finally {
            delete saved.__pesadaEmCurso;
        }
    }
    async function _buscarRodadaCompleta(saved) {
        for (let tentativa = 0; tentativa < TENTATIVAS_DA_RODADA; tentativa++) {
            try {
                const resp = await fetch(`/api/session_round?file=${encodeURIComponent(saved.__session)}&id=${encodeURIComponent(saved.id)}`, { __area: saved.__area });
                if (resp.status === 404) return saved;
                const data = await resp.json();
                if (data && !data.error) {
                    if (!saved.turnId && data.turnId) saved.turnId = data.turnId;
                    saved.files = data.files || [];
                    saved.snapshot = data.snapshot || {};
                    saved.tools = data.tools || [];
                    saved.thoughts = data.thoughts || [];
                    saved.questions = data.questions || saved.questions || [];
                    saved.aiResponse = data.aiResponse || saved.aiResponse || '';
                    delete saved.__leve;
                    return saved;
                }
            } catch (e) {
                // servidor ainda a arrancar: o retry cobre
            }
            if (tentativa < TENTATIVAS_DA_RODADA - 1) {
                await new Promise(r => setTimeout(r, ESPERA_DA_RODADA_MS * (tentativa + 1)));
            }
        }
        console.error('Nao foi possivel carregar a rodada ' + saved.id + ' do disco.');
        return saved;
    }
    async function hidratarGroup(group) {
        if (!group || !group.__saved) return group;
        if (!group.__session && group.__saved.__session) group.__session = group.__saved.__session;
        const saved = await carregarRodadaCompleta(group.__saved);
        if (!saved || saved.__leve) return group;
        group.turnId = group.turnId || saved.turnId || '';
        group.snapshot = saved.snapshot || {};
        group.aiResponse = saved.aiResponse || '';
        group.tools = saved.tools || [];
        group.thoughts = saved.thoughts || [];
        group.questions = saved.questions || [];
        group.nFerramentas = group.tools.length || saved.nFerramentas || 0;
        group.files = filesDoSaved(saved);
        return group;
    }
    async function _mapaDeRodadasPorSessao() {
        if (state.mapaRodadasPorSessao) return state.mapaRodadasPorSessao;
        const mapa = new Map();
        try {
            const resp = await fetch('/api/sessions_index', { __area: window.__axioAreaAtiva ? window.__axioAreaAtiva() : '' });
            const dados = await resp.json();
            (dados.sessions || []).forEach(s => {
                (s.rounds || []).forEach(r => {
                    if (r && r.id) mapa.set(String(r.id), s.filename);
                });
            });
        } catch (e) {
            console.error('Falha a indexar as rodadas por sessao:', e);
        }
        state.mapaRodadasPorSessao = mapa;
        return mapa;
    }
    function _precisaHidratar(group) {
        return !!(group && group.__saved && !group.__hidratacaoFalhou
            && (!group.__hidratado || group.__saved.__leve));
    }
    function _limparPendencia(grupo) {
        if (!grupo) return;
        grupo.__hidratacaoFalhou = true;
        (grupo.files || []).forEach(f => { f.pendente = false; });
    }
    async function _esperarServidor(limiteMs) {
        const fim = Date.now() + limiteMs;
        while (Date.now() < fim) {
            try {
                const resp = await fetch('/api/env_info', { cache: 'no-store' });
                if (resp.ok) return true;
            } catch (e) {
                // servidor ainda a arrancar: espera e repete
            }
            await new Promise(r => setTimeout(r, ESPERA_DO_SERVIDOR_MS));
        }
        return false;
    }
    async function hidratarGruposRestaurados(grupos) {
        const pendentes = (grupos || []).filter(_precisaHidratar);
        if (!pendentes.length) return;
        await _esperarServidor(ESPERA_MAXIMA_DO_SERVIDOR_MS);
        const semSessao = pendentes.filter(g => !g.__saved.__session);
        if (semSessao.length) {
            const mapa = await _mapaDeRodadasPorSessao();
            semSessao.forEach(g => {
                const arquivo = mapa.get(String(g.id));
                if (arquivo) {
                    const areaDoMapa = window.__axioAreaAtiva ? window.__axioAreaAtiva() : '';
                    g.__session = arquivo;
                    g.__saved = { id: g.id, __leve: true, __session: arquivo, __area: areaDoMapa };
                }
            });
        }
        for (const grupo of pendentes) {
            if (grupo.__saved.__session) {
                try {
                    await hidratarGroup(grupo);
                } catch (e) {
                    console.error('Falha ao carregar a rodada restaurada:', e);
                }
            }
            if (grupo.__saved.__leve) {
                _limparPendencia(grupo);
            } else {
                grupo.__hidratado = true;
            }
            const vista = vistaDe('dock');
            const painelAberto = vista.col2 && !vista.col2.classList.contains('panel-col-closed');
            if (painelAberto && window.currentActiveLogGroup === grupo) openFilesPanel(grupo, vista);
        }
    }
    async function selectHistoryTaskInPile(dia, turnId) {
        if (!dia || !turnId) return null;
        const dayCard = Array.from(document.querySelectorAll('.session-history-card')).find(c => c.dataset.dia === dia);
        if (!dayCard) return null;
        const header = dayCard.querySelector('.session-history-header');
        const body = dayCard.querySelector('.session-history-body');
        if (!header || !body) return null;
        const selectRound = () => {
            const round = Array.from(body.querySelectorAll('.history-round-card')).find(el => el.dataset.turnId === turnId);
            if (!round) return null;
            document.querySelectorAll('.history-round-card').forEach(el => el.classList.remove('history-round-selected'));
            round.classList.add('history-round-selected');
            state.currentSelectedHistoryGroup = round._group || null;
            state.currentSelectedHistoryEl = round;
            updateActionButtons();
            round.scrollIntoView({ block: 'nearest' });
            return round._group || null;
        };
        if (!body.classList.contains('card-collapsible-open')) {
            header.click();
        }
        const direto = selectRound();
        if (direto) return direto;
        for (let tentativas = 0; tentativas < 30; tentativas++) {
            await new Promise(resolve => setTimeout(resolve, 100));
            const grupo = selectRound();
            if (grupo) return grupo;
        }
        return null;
    }
    function aplicarAbsorvidos(groups) {
        const cronologico = [...groups].sort((a, b) => epochDeId(a.id) - epochDeId(b.id));
        let dono = null;
        const recolhidos = new Set();
        for (let i = cronologico.length - 1; i >= 0; i--) {
            const g = cronologico[i];
            if (g.commit) {
                dono = g;
                continue;
            }
            if (!dono) continue;
            if (!dono.absorveu) dono.absorveu = [];
            dono.absorveu.unshift(g);
            recolhidos.add(g.id);
        }
        if (!recolhidos.size) return groups;
        return groups.filter(g => !recolhidos.has(g.id));
    }
    async function renderDayRoundCards(savedLogs, body) {
        _esquecerUltimoEnviado();
        esquecerMarcasDeEnvio();
        if (!savedLogs || savedLogs.length === 0) {
            body.innerHTML = '<div class="p-3 text-xs text-[var(--text-mutado)] font-mono">Nenhuma rodada de edição neste dia.</div>';
            return;
        }
        nomearTurnosDoDia(savedLogs);
        const groups = savedLogs.map(saved => rebuildGroupFromSaved(saved));
        _espelhosEmCurso().forEach((espelho) => {
            let i = groups.findIndex(g => String(g.id) === String(espelho.id));
            if (i < 0 && espelho.turnId) {
                i = groups.findIndex(g => g.turnId && String(g.turnId) === String(espelho.turnId));
            }
            if (i >= 0) groups.splice(i, 1, espelho);
            else groups.push(espelho);
        });
        groups.sort((a, b) => _epochDaRodada(b) - _epochDaRodada(a));
        const vistos = new Set();
        const semRepetidos = groups.filter((g) => {
            const chave = g.turnId ? 't:' + g.turnId : 'i:' + g.id;
            if (vistos.has(chave)) return false;
            vistos.add(chave);
            return true;
        });
        const visiveis = aplicarAbsorvidos(semRepetidos);
        body.innerHTML = '';
        visiveis.forEach(group => body.appendChild(createHistoryRoundCard(group)));
    }
    async function loadDayRoundCards(sessoes, body) {
        await ensureSessionDetailsLoaded();
        body.classList.add('history-day-rounds');
        body.__sessoes = sessoes;
        const savedLogs = [];
        sessoes.forEach(sessao => {
            savedLogs.push(...(state.sessionDetailCache[sessao.filename] || []));
        });
        await renderDayRoundCards(savedLogs, body);
        talvezLembrarDeGuardar();
    }
    async function reagruparPilhaDoDia() {
        const selecionado = state.currentSelectedHistoryGroup ? String(state.currentSelectedHistoryGroup.id) : '';
        for (const body of Array.from(document.querySelectorAll('.history-day-rounds'))) {
            if (body.__sessoes) await loadDayRoundCards(body.__sessoes, body);
        }
        if (!selecionado) return;
        const card = Array.from(document.querySelectorAll('.history-round-card'))
            .find(el => String(el.dataset.turnId) === selecionado);
        if (!card) return;
        card.classList.add('history-round-selected');
        state.currentSelectedHistoryEl = card;
        state.currentSelectedHistoryGroup = card._group || state.currentSelectedHistoryGroup;
    }


export {
    createLogGroupCard,
    roundMetaHtml,
    registarSalvoLocal,
    loadDayRoundCards,
    mountCollapsibleCard,
    sincronizarEtiquetasNosCards,
    nomeDaTarefaDoCommit,
    partesDoTituloDoCommit,
    tituloDaTarefaDoCommit,
    assignDisplayNamesByDay,
    ensureSessionDetailsLoaded,
    hidratarGroup,
    hidratarGruposRestaurados,
    rebuildGroupFromSaved,
    selectHistoryTaskInPile,
    updateRoundCardCommitByTurnId,
    carregarPorSubir,
    atualizarMarcasDosCards,
    registrarSincronizacaoDoEnvio,
    registrarRestauroDaTarefa,
    enviadaParaOServidor,
    commitForaDoCheckpoint,
    turnosComCommit,
    talvezLembrarDeGuardar,
    reagruparPilhaDoDia,
    nomeDoCardDoLog,
    sincronizarLogsComHistorico,
    atualizarMetaDosCardsDoHistorico,
    registrarAtualizadorDoPainel,
    agendarAtualizacaoDoHistorico,
    _hojeEmDiaMesAno
};
