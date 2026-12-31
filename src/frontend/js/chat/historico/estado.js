import { state } from '../state.js';

const etagsDoHistorico = new Map();

function _etagDoHistorico(area) {
    return etagsDoHistorico.get(area || '') || '';
}

function guardarEtagDoHistorico(area, etag) {
    if (etag) etagsDoHistorico.set(area || '', etag);
}

    async function fetchSessionHistoryData() {
        const area = window.__axioAreaAtiva ? window.__axioAreaAtiva() : '';
        const cabecalhos = {};
        const etag = state.sessionHistoryList && state.sessionHistoryList.length ? _etagDoHistorico(area) : '';
        if (etag) cabecalhos['If-None-Match'] = etag;
        const resp = await fetch('/api/session_history', { __area: area, headers: cabecalhos });
        if (area && window.__axioAreaAtiva && window.__axioAreaAtiva() !== area) return;
        if (resp.status === 304) {
            state.sessionHistoryLoaded = true;
            await fetchCheckpointState(area);
            return;
        }
        const data = await resp.json();
        guardarEtagDoHistorico(area, resp.headers.get('ETag'));
        state.sessionHistoryList = (data.sessions || []).map(s => Object.assign({ __area: area }, s));
        state.sessionDetailCache = {};
        state.sessionIndiceEtag = '';
        state.porSubirLido = false;
        state.sessionHistoryLoaded = true;
        await fetchCheckpointState(area);
    }
    async function fetchCheckpointState(area) {
        try {
            const resp = await fetch('/api/checkpoint_state', { __area: area });
            const data = await resp.json();
            state.currentCheckpointId = data.checkpoint_id || null;
            state.checkpointRestoredAt = data.checkpoint_restored_at || 0;
            state.restoreEvents = (data.restores || []).filter(ev => ev && ev.ts && ev.checkpoint_id);
        } catch (e) {
            console.error('Erro ao carregar estado do checkpoint:', e);
        }
    }
    async function saveCheckpointState() {
        try {
            await fetch('/api/checkpoint_state', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                __area: window.__axioAreaAtiva ? window.__axioAreaAtiva() : undefined,
                body: JSON.stringify({ checkpoint_id: state.currentCheckpointId, checkpoint_restored_at: state.checkpointRestoredAt, restores: state.restoreEvents })
            });
        } catch (e) {
            console.error('Erro ao salvar estado do checkpoint:', e);
        }
    }
    function serializeGroup(g) {
        const label = (g.files && g.files.length)
            ? g.files.map(f => f.name).join(', ')
            : (g.titleSpan ? g.titleSpan.textContent.replace(/^\s*\[[^\]]*\]\s*/, '').trim() : '');
        return {
            id: g.id,
            turnId: g.turnId || '',
            timestamp: g.timestamp,
            title: label,
            name: g.name || '',
            aiResponse: g.aiResponse || '',
            salvo: !!g.salvo,
            commit: g.commit || (state.commitsDosTurnos || {})[g.id] || '',
            commit_nome: g.commitNome || g.commit_nome || '',
            duration: g.duration || 0,
            tools: g.tools || [],
            thoughts: g.thoughts || [],
            questions: g.questions || [],
            files: (g.files || []).map(f => ({
                name: f.name,
                deleted: !!f.deleted,
                diffs: (f.diffElements || []).map(el => el._data || null).filter(Boolean)
            }))
        };
    }
    function serializeGroupLeve(g) {
        return {
            id: g.id,
            turnId: g.turnId || '',
            timestamp: g.timestamp || '',
            name: g.name || '',
            displayName: g.displayName || '',
            commit: g.commit || '',
            commit_nome: g.commitNome || g.commit_nome || '',
            duration: g.duration || 0,
            nFerramentas: (g.tools || []).length || g.nFerramentas || 0,
            sessao: g.__session || (g.__saved && g.__saved.__session) || '',
            arquivos: (g.files || []).map(f => ({ name: f.name, deleted: !!f.deleted }))
        };
    }
    async function saveCurrentTurnSession(area) {
        if (!state.currentTurnLogs.length) return {};
        const payload = {
            summary: state.currentTurnSummary || '',
            logs: state.currentTurnLogs.map(serializeGroup)
        };
        try {
            const resp = await fetch('/api/session_log/save', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                __area: area || (window.__axioAreaAtiva ? window.__axioAreaAtiva() : undefined),
                body: JSON.stringify(payload)
            });
            const dados = await resp.json();
            if (dados && dados.filename) state.sessionLogArquivo = dados.filename;
            if (state.sessionLogArquivo) {
                state.currentTurnLogs.forEach(g => { g.__session = state.sessionLogArquivo; });
            }
            _autosaveIntervalo = _intervaloDoAutosave(dados && dados.bytes);
            return dados || {};
        } catch (e) {
            console.error('Erro ao salvar log da sessão:', e);
            return {};
        }
    }


const AUTOSAVE_MS = 8000;
let _autosaveTimer = null;
let _autosaveUltimo = 0;
let _autosaveArmado = false;
let _autosaveIntervalo = AUTOSAVE_MS;

function agendarAutosaveDoTurno() {
    if (!state.isGenerating) return;
    const agora = Date.now();
    if (!_autosaveArmado) {
        _autosaveArmado = true;
        _autosaveUltimo = agora;
        saveCurrentTurnSession();
        return;
    }
    const faltam = _autosaveUltimo + _autosaveIntervalo - agora;
    if (faltam <= 0) {
        _autosaveUltimo = agora;
        saveCurrentTurnSession();
        return;
    }
    if (_autosaveTimer) return;
    _autosaveTimer = setTimeout(() => {
        _autosaveTimer = null;
        _autosaveUltimo = Date.now();
        if (state.isGenerating) saveCurrentTurnSession();
    }, faltam);
}

function _intervaloDoAutosave(bytes) {
    if (!bytes) return _autosaveIntervalo;
    if (bytes > 10000000) return 180000;
    if (bytes > 2000000) return 45000;
    return AUTOSAVE_MS;
}

function pararAutosaveDoTurno() {
    if (_autosaveTimer) {
        clearTimeout(_autosaveTimer);
        _autosaveTimer = null;
    }
    _autosaveArmado = false;
    _autosaveUltimo = 0;
}

export {
    fetchSessionHistoryData,
    saveCheckpointState,
    saveCurrentTurnSession,
    agendarAutosaveDoTurno,
    pararAutosaveDoTurno,
    serializeGroup,
    serializeGroupLeve
};
