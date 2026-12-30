import { state } from './state.js';
import * as dom from './dom.js';
import { showAlert, showConfirm } from './ui.js';
import { surgirTexto, trocarVista } from './troca_suave.js';
import { contar } from './texto.js';
import { carregarCofre, ligarEventosCofre, precarregarCofre } from './cofre.js';
import { carregarMcp, precarregarMcp } from './mcp.js';
import { carregarUsoDados, precarregarUsoDados } from './uso_dados.js';
import { carregarConectores, precarregarConectores } from './conectores.js';
import { carregarCatalogoSkills, precarregarCatalogoSkills } from './skills_catalogo.js';
import { lerDoCache, pedirEmCache, precarregar } from './precarga.js';
import { AUTOR_DA_CASA, LOGO_DA_CASA, seloDeItem } from './selo.js';
import {
    SVG_CADEADO,
    SVG_CADEADO_ABERTO,
    SVG_OLHO,
    SVG_OLHO_RISCADO,
    svgDaEnergia,
    svgDaLixeira,
    svgDoLapis,
    svgDoSalvar,
} from './icones.js';
import { formatMessage } from './markdown.js';
import { abaAtiva, criarFiltro } from './filtro_lista.js';

const { btnRevealKeys, inputDeepseekKey, inputGeminiKey, inputTavilyKey } = dom;
const inputNanoKey = document.getElementById('input-nano-key');
const inputVideoKey = document.getElementById('input-video-key');


    export function openSettingsModal() {
        if (!dom.settingsModal) return;
        dom.settingsModal.classList.remove('opacity-0', 'pointer-events-none');
        dom.settingsModal.classList.add('opacity-100', 'pointer-events-auto');
        if (dom.settingsModalContent) {
            dom.settingsModalContent.classList.remove('scale-95');
            dom.settingsModalContent.classList.add('scale-100');
        }
        loadSettingsData();
        const ativa = document.querySelector('[data-settings-tab].active');
        const aba = ativa ? ativa.dataset.settingsTab : 'apis';
        if (btnRevealKeys) btnRevealKeys.classList.toggle('hidden', aba !== 'apis');
        if (aba === 'cofre') carregarCofre();
        if (aba === 'conectores') carregarConectores(true);
    }
    export function closeSettingsModal() {
        if (!dom.settingsModal) return;
        dom.settingsModal.classList.remove('opacity-100', 'pointer-events-auto');
        dom.settingsModal.classList.add('opacity-0', 'pointer-events-none');
        if (dom.settingsModalContent) {
            dom.settingsModalContent.classList.remove('scale-100');
            dom.settingsModalContent.classList.add('scale-95');
        }
    }
    let _aCarregarSettings = null;
    let _cacheSettings = null;
    let _cacheCreditos = null;

    export function loadSettingsData() {
        _aCarregarSettings = _lerSettingsDoServidor();
        return _aCarregarSettings;
    }

    function _preencherCampo(campo, valor) {
        if (!campo || campo === document.activeElement) return;
        campo.value = valor;
    }

    function _aplicarSettings(dados) {
        const ds = dados.deepseek || {};
        const gem = dados.gemini || {};
        const tv = dados.tavily || {};
        const busca = dados.busca || {};
        const vd = dados.videos || {};
        _preencherCampo(dom.inputDeepseekKey, ds.api_key || '');
        state.settingsDeepseekEnabled = !!ds.enabled;
        state.settingsVertexMode = gem.mode === 'vertex';
        state.settingsStudioApiKey = gem.studio_api_key || '';
        state.settingsVertexJsonName = gem.vertex_json_name || '';
        state.settingsVertexJsonData = gem.vertex_json || null;
        state.settingsGeminiEnabled = !!gem.enabled || !!(gem.studio_api_key || '').trim() || !!gem.vertex_json;
        _preencherCampo(dom.inputGeminiKey, state.settingsStudioApiKey || '');
        _preencherCampo(dom.inputVertexKey, state.settingsVertexJsonName || '');
        _preencherCampo(dom.inputTavilyKey, tv.api_key || '');
        _preencherCampo(inputNanoKey, state.settingsStudioApiKey || '');
        _preencherCampo(inputVideoKey, vd.api_key || '');
        atualizarCardGemini();
        aplicarEstadoToggleVertex(state.settingsVertexMode);
        aplicarEstadoToggleDeepseek(state.settingsDeepseekEnabled);
        aplicarEstadoToggleGemini(state.settingsGeminiEnabled);
        aplicarProvedorDeBusca(busca.provedor || 'auto');
        aplicarImagensPremium(!!(dados.imagens || {}).premium);
        aplicarVideosAtivo(!!vd.ativo);
        aplicarGpuLocal(((dados.gpu || {}).local) !== false);
        atualizarBotaoLimparVertex();
        _pintarOlhinhoDasChaves();
        atualizarTipoInputs();
        state.settingsCarregado = true;
    }

    async function _lerSettingsDoServidor() {
        if (_cacheSettings) _aplicarSettings(_cacheSettings.dados);
        try {
            const resp = await fetch('/api/settings');
            if (!resp.ok) {
                state.settingsCarregado = false;
                return false;
            }
            const dados = await resp.json();
            const assinatura = JSON.stringify(dados);
            if (!_cacheSettings || assinatura !== _cacheSettings.assinatura) {
                _cacheSettings = { dados, assinatura };
                _aplicarSettings(dados);
            }
            state.settingsCarregado = true;
            _pintarCreditos();
            return true;
        } catch (e) {
            state.settingsCarregado = false;
            console.log('settings: servidor indisponivel', e);
            return false;
        }
    }

    async function _pintarCreditos() {
        const lista = document.getElementById('creditos-lista');
        if (!lista) return;
        if (_cacheCreditos) _pintarDadosDeCredito(_cacheCreditos.dados, lista);
        try {
            const resp = await fetch('/api/creditos');
            const dados = await resp.json();
            if (!dados || !dados.ok) return;
            const assinatura = JSON.stringify(dados);
            if (_cacheCreditos && assinatura === _cacheCreditos.assinatura) return;
            _cacheCreditos = { dados, assinatura };
            _pintarDadosDeCredito(dados, lista);
        } catch (e) {
            console.log('settings: creditos indisponiveis', e);
        }
    }

    function _pintarDadosDeCredito(dados, lista) {
        if (!dados || !dados.ok) return;
        _pintarSaldoDeCreditos(dados.saldo);
        _montarListaDeGastos(dados.lista || [], lista);
    }

    export function precarregarSettings() {
        return Promise.all([
            fetch('/api/settings').then((resp) => resp.json()).then((dados) => {
                _cacheSettings = { dados, assinatura: JSON.stringify(dados) };
            }),
            fetch('/api/creditos').then((resp) => resp.json()).then((dados) => {
                if (dados && dados.ok) _cacheCreditos = { dados, assinatura: JSON.stringify(dados) };
            }),
        ]).catch(() => {});
    }

    function _pintarSaldoDeCreditos(saldo) {
        const alvo = document.getElementById('creditos-saldo');
        if (!alvo) return;
        const caixa = document.getElementById('creditos-global');
        alvo.classList.remove('alto', 'medio', 'baixo');
        alvo.removeAttribute('href');
        alvo.removeAttribute('target');
        alvo.removeAttribute('rel');
        if (caixa) caixa.classList.remove('visivel');
        if (!saldo || !saldo.ok) {
            alvo.textContent = '';
            alvo.title = (saldo && saldo.erro) || 'Sem chave da API para medir o saldo';
            return;
        }
        const valor = Number(saldo.saldo) || 0;
        const moeda = String(saldo.moeda || 'USD');
        const simbolo = moeda === 'USD' ? '$' : (moeda === 'EUR' ? '€' : '');
        if (caixa) caixa.classList.add('visivel');
        if (valor <= 0) {
            alvo.textContent = 'Recarregar';
            alvo.href = 'https://platform.deepseek.com/top_up';
            alvo.target = '_blank';
            alvo.rel = 'noopener';
            alvo.title = 'Sem saldo na API. Abre o painel da DeepSeek para comprar créditos.';
            alvo.classList.add('baixo');
            return;
        }
        alvo.textContent = simbolo ? `${simbolo}${valor.toFixed(2)}` : `${valor.toFixed(2)} ${moeda}`;
        alvo.title = `Saldo global · lido ${saldo.lido_em || ''}`;
        alvo.classList.toggle('alto', valor > 1);
        alvo.classList.toggle('medio', valor > 0.15 && valor <= 1);
        alvo.classList.toggle('baixo', valor <= 0.15);
    }

    const SVG_PASTA = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/></svg>';

    // Um projeto que gastou $0,003 aparecia como "$0.00" - indistinguivel de um
    // contador zerado. Abaixo de um centavo mostram-se quatro casas.
    function _formatarValorDeCredito(valor) {
        const numero = Number(valor) || 0;
        return numero > 0 && numero < 0.01 ? numero.toFixed(4) : numero.toFixed(2);
    }

    function _montarListaDeGastos(linhas, alvo) {
        alvo.innerHTML = '';
        if (!linhas.length) {
            const vazio = document.createElement('div');
            vazio.className = 'creditos-vazio';
            vazio.textContent = 'Nenhum gasto registado ainda.';
            alvo.appendChild(vazio);
            return;
        }
        linhas.forEach((linha) => {
            const item = document.createElement('div');
            item.className = 'creditos-linha';

            const nome = document.createElement('span');
            nome.className = 'creditos-nome';
            nome.textContent = `\\${linha.nome}`;
            nome.title = `${linha.caminho || linha.chave}\n${linha.entrada} tokens de entrada, ${linha.saida} de saída\natualizado ${linha.atualizado}`;

            const valor = document.createElement('span');
            valor.className = 'creditos-valor';
            valor.textContent = `$${_formatarValorDeCredito(linha.valor)}`;

            const apagar = document.createElement('button');
            apagar.type = 'button';
            apagar.className = 'creditos-lixeira';
            apagar.title = 'Apagar só esta linha do contador';
            apagar.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9 7V5h6v2"/><path d="M6 7l1 13h10l1-13"/></svg>';
            apagar.addEventListener('click', () => _pedirApagarLinha(linha));

            const pasta = document.createElement('span');
            pasta.className = 'creditos-pasta';
            pasta.innerHTML = SVG_PASTA;

            item.append(pasta, nome, valor, apagar);
            alvo.appendChild(item);
        });
        requestAnimationFrame(_ajustarColunasDosCreditos);
        _ligarResizeDosCreditos();
    }

    function _ajustarColunasDosCreditos() {
        const lista = document.getElementById('creditos-lista');
        if (!lista) return;
        const item = lista.firstElementChild;
        const painel = lista.closest('.settings-painel');
        if (!item || !painel) return;
        const caixa = painel.getBoundingClientRect();
        const passo = item.getBoundingClientRect().height + 2;
        if (caixa.height < 40 || passo <= 0) return;
        const rodape = parseFloat(getComputedStyle(painel).paddingBottom) || 0;
        const util = Math.max(0, caixa.height - rodape);
        const linhas = Math.max(1, Math.min(15, Math.floor(util / passo)));
        lista.style.setProperty('--creditos-linhas', String(linhas));
        _larguraUnicaDasColunas(lista);
    }

    function _larguraUnicaDasColunas(lista) {
        lista.style.removeProperty('--creditos-coluna');
        lista.style.removeProperty('--creditos-nome');
        void lista.offsetHeight;
        if (lista.getBoundingClientRect().width <= 0) return;
        const partes = ['.creditos-pasta', '.creditos-valor', '.creditos-lixeira'];
        let maiorFixo = 0;
        let maiorNome = 0;
        for (const linha of lista.children) {
            const nome = linha.querySelector('.creditos-nome');
            if (!nome) continue;
            const estilo = getComputedStyle(linha);
            const espaco = (parseFloat(estilo.columnGap) || 0) * Math.max(0, linha.children.length - 1);
            const fixas = partes.reduce((soma, classe) => {
                const el = linha.querySelector(classe);
                return soma + (el ? el.getBoundingClientRect().width : 0);
            }, espaco + (parseFloat(estilo.paddingLeft) || 0) + (parseFloat(estilo.paddingRight) || 0));
            maiorFixo = Math.max(maiorFixo, fixas);
            maiorNome = Math.max(maiorNome, nome.getBoundingClientRect().width);
        }
        if (maiorNome <= 0) return;
        lista.style.setProperty('--creditos-nome', `${Math.ceil(maiorNome)}px`);
        lista.style.setProperty('--creditos-coluna', `${Math.ceil(maiorFixo + maiorNome) + 2}px`);
    }

    let _resizeDosCreditos = false;
    function _ligarResizeDosCreditos() {
        if (_resizeDosCreditos) return;
        _resizeDosCreditos = true;
        let relogio = 0;
        window.addEventListener('resize', () => {
            clearTimeout(relogio);
            relogio = setTimeout(_ajustarColunasDosCreditos, 120);
        });
    }

    function _pedirApagarLinha(linha) {
        const texto = `Apagar o contador de \\${linha.nome} ($${_formatarValorDeCredito(linha.valor)})? A pasta e os arquivos não são tocados.`;
        showConfirm(texto, 'Apagar', () => _apagarLinhaDeCredito(linha));
    }

    async function _apagarLinhaDeCredito(linha) {
        try {
            const resp = await fetch('/api/creditos/apagar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ projeto: linha.chave }),
            });
            const dados = await resp.json();
            if (!dados || !dados.ok) {
                showAlert((dados && dados.erro) || 'Não consegui apagar a linha.');
                return;
            }
            const lista = document.getElementById('creditos-lista');
            if (lista) _montarListaDeGastos(dados.lista || [], lista);
            _cacheCreditos = null;
        } catch (e) {
            showAlert('A ligação ao servidor falhou.');
        }
    }

    export function atualizarCardGemini() {
        if (dom.infoGemini) {
            const inner = dom.infoGemini.querySelector('.settings-info-text-inner');
            const conteudo = GEMINI_INFO_STUDIO + GEMINI_INFO_VERTEX;
            if (inner) inner.innerHTML = conteudo;
            else dom.infoGemini.innerHTML = conteudo;
        }
    }
    export function aplicarEstadoToggleVertex(ativo) {
        state.settingsVertexMode = !!ativo;
        atualizarCardGemini();
        document.querySelectorAll('#modelo-provedor .busca-pill').forEach((botao) => {
            const aceso = (botao.dataset.modelo === 'vertex') === state.settingsVertexMode;
            botao.classList.toggle('on', aceso);
            botao.setAttribute('aria-checked', aceso ? 'true' : 'false');
        });
        if (dom.studioField) {
            dom.studioField.classList.toggle('active', !state.settingsVertexMode);
        }
        if (dom.vertexField) {
            dom.vertexField.classList.toggle('active', state.settingsVertexMode);
        }
        atualizarBloqueioGemini();
    }
    const CAMPOS_DA_CHAVE = ['deepseek', 'tavily', 'nano', 'video'];

    function mostrarCampoDaChave(qual) {
        const ativo = CAMPOS_DA_CHAVE.includes(qual) ? qual : 'deepseek';
        CAMPOS_DA_CHAVE.forEach((nome) => {
            const campo = document.getElementById(nome + '-field');
            if (campo) campo.classList.toggle('active', nome === ativo);
        });
        document.querySelectorAll('.settings-servico').forEach((botao) => {
            const aceso = botao.dataset.campo === ativo;
            botao.classList.toggle('selecionado', aceso);
            botao.setAttribute('aria-pressed', aceso ? 'true' : 'false');
        });
        if (dom.labelDeepseek) {
            dom.labelDeepseek.setAttribute('for', 'input-' + ativo + '-key');
        }
        if (ativo === 'deepseek') limparErroDeepseek();
        limparErroServico();
    }
    export function aplicarEstadoToggleDeepseek(ativo) {
        state.settingsDeepseekEnabled = !!ativo;
        if (dom.btnDeepseekToggle) {
            dom.btnDeepseekToggle.classList.toggle('on', state.settingsDeepseekEnabled);
            dom.btnDeepseekToggle.setAttribute('aria-checked', state.settingsDeepseekEnabled ? 'true' : 'false');
            dom.btnDeepseekToggle.title = state.settingsDeepseekEnabled ? 'Desativar' : 'Ativar';
        }
        if (dom.inputDeepseekKey) dom.inputDeepseekKey.readOnly = state.settingsDeepseekEnabled;
    }
    export function aplicarServico(nome, ativo) {
        const botao = document.getElementById('btn-servico-' + nome);
        if (!botao) return;
        botao.classList.toggle('on', !!ativo);
        const energia = botao.querySelector('.settings-servico-energia');
        if (energia) energia.setAttribute('aria-checked', ativo ? 'true' : 'false');
    }

    export function aplicarProvedorDeBusca(valor) {
        state.settingsBuscaProvedor = valor === 'deepseek' ? 'deepseek' : 'auto';
        aplicarServico('busca', state.settingsBuscaProvedor === 'auto');
    }
    export function aplicarEstadoToggleGemini(ativo) {
        state.settingsGeminiEnabled = !!ativo;
        if (dom.btnGeminiToggle) {
            dom.btnGeminiToggle.classList.toggle('on', state.settingsGeminiEnabled);
            dom.btnGeminiToggle.setAttribute('aria-checked', state.settingsGeminiEnabled ? 'true' : 'false');
            dom.btnGeminiToggle.title = state.settingsGeminiEnabled ? 'Desativar' : 'Ativar';
        }
        document.querySelectorAll('#modelo-provedor .busca-pill').forEach((botao) => {
            botao.classList.toggle('locked', state.settingsGeminiEnabled);
        });
        atualizarBloqueioGemini();
        atualizarBotaoLimparVertex();
    }
    export function aplicarImagensPremium(ativo) {
        state.settingsImagensPremium = !!ativo;
        aplicarServico('imagem', state.settingsImagensPremium);
    }

    export function aplicarVideosAtivo(ativo) {
        state.settingsVideosAtivo = !!ativo;
        aplicarServico('video', state.settingsVideosAtivo);
    }

    export function aplicarGpuLocal(ativo) {
        state.settingsGpuLocal = !!ativo;
        aplicarServico('gpu', state.settingsGpuLocal);
    }

    export function atualizarBotaoLimparVertex() {
        if (dom.btnVertexClear) {
            const temArquivo = !!state.settingsVertexJsonData;
            const bloqueado = state.settingsGeminiEnabled;
            dom.btnVertexClear.classList.toggle('show', temArquivo && !bloqueado);
        }
    }
    export async function salvarConfiguracoes(opcoes = {}) {
        if (!state.settingsCarregado) {
            await (_aCarregarSettings || loadSettingsData());
            if (!state.settingsCarregado) {
                showAlert('Nao consegui ler as configuracoes do servidor. Nada foi gravado, para as chaves nao serem apagadas.');
                return false;
            }
        }
        const deepseekKey = normalizarChaveDeepseek(dom.inputDeepseekKey ? dom.inputDeepseekKey.value : '');
        state.settingsStudioApiKey = dom.inputGeminiKey ? dom.inputGeminiKey.value.trim() : '';
        if (opcoes.validarVertex !== false && state.settingsVertexMode && !state.settingsVertexJsonData) {
            if (opcoes.alertar !== false) {
                showAlert('Selecione o ficheiro JSON da conta de serviço do Vertex AI antes de salvar.');
            }
            return false;
        }
        const geminiPayload = {
            mode: state.settingsVertexMode ? 'vertex' : 'studio',
            studio_api_key: state.settingsStudioApiKey,
            vertex_json_name: state.settingsVertexJsonName,
            vertex_json: state.settingsVertexJsonData,
            enabled: state.settingsGeminiEnabled
        };
        const tavilyKey = dom.inputTavilyKey ? dom.inputTavilyKey.value.trim() : '';
        const payload = {
            deepseek: { api_key: deepseekKey, enabled: state.settingsDeepseekEnabled },
            gemini: geminiPayload,
            tavily: { api_key: tavilyKey, enabled: !!tavilyKey },
            busca: { provedor: state.settingsBuscaProvedor },
            imagens: { premium: !!state.settingsImagensPremium },
            videos: { ativo: !!state.settingsVideosAtivo, api_key: inputVideoKey ? inputVideoKey.value.trim() : '' }
        };
        try {
            const resp = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const resultado = await resp.json();
            if (resp.ok && resultado.ok) {
                return true;
            }
            if (opcoes.alertar !== false) {
                showAlert('Erro ao salvar: ' + ((resultado && resultado.error) || 'resposta inválida'));
            }
            return false;
        } catch (err) {
            if (opcoes.alertar !== false) {
                showAlert('Erro ao salvar configurações: ' + err.message);
            }
            return false;
        }
    }
    
    const GEMINI_INFO_STUDIO = 'Para obter a chave API do Gemini, acesse o <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">AI Studio</a>, insira os dados de faturamento, gere a chave, insira no campo abaixo e ative o botão. <em>O Gemini já usa grounding nativo. Não é necessário criar API para navegação web.</em>';
    const GEMINI_INFO_VERTEX = '<div class="settings-info-sep"></div><strong class="settings-info-titulo">Vertex</strong>Para obter a chave API Vertex do Gemini, acesse o <a href="https://console.cloud.google.com" target="_blank" rel="noopener">Google Cloud Console</a>. Crie uma <a href="https://console.cloud.google.com/iam-admin/serviceaccounts" target="_blank" rel="noopener">conta de serviço</a>, ative a API buscando por <a href="https://console.cloud.google.com/apis/library" target="_blank" rel="noopener">Vertex AI API</a>. No painel lateral, acesse IAM e administrador → Contas de serviço → Criar conta de serviço → No papel busque por Usuário do Vertex AI → Gere o arquivo JSON → Selecione o arquivo → Ative o botão. Após o pagamento inicial você receberá $300 de crédito gratuitamente.';
    
    export function atualizarBloqueioGemini() {
        if (dom.inputGeminiKey) {
            dom.inputGeminiKey.readOnly = state.settingsGeminiEnabled;
            dom.inputGeminiKey.classList.toggle('locked', state.settingsGeminiEnabled);
        }
        if (dom.inputVertexKey) {
            dom.inputVertexKey.classList.toggle('locked', state.settingsGeminiEnabled);
        }
    }
    function atualizarTipoInputs() {
        const revelar = state.settingsRevealKeys;
        const campos = [inputDeepseekKey, inputTavilyKey, inputGeminiKey, inputNanoKey, inputVideoKey];
        campos.forEach((campo) => {
            if (campo) campo.type = revelar ? 'text' : 'password';
        });
    }
    function _pintarOlhinhoDasChaves() {
        if (!btnRevealKeys) return;
        btnRevealKeys.classList.toggle('on', state.settingsRevealKeys);
        btnRevealKeys.setAttribute('aria-pressed', state.settingsRevealKeys ? 'true' : 'false');
        btnRevealKeys.title = state.settingsRevealKeys ? 'Ocultar chaves' : 'Mostrar chaves';
        btnRevealKeys.innerHTML = state.settingsRevealKeys ? SVG_OLHO_RISCADO : SVG_OLHO;
    }
    export function aplicarEstadoReveal(ativo) {
        state.settingsRevealKeys = !!ativo;
        localStorage.setItem('axio-reveal-keys', state.settingsRevealKeys ? '1' : '0');
        _pintarOlhinhoDasChaves();
        const inputs = [inputDeepseekKey, inputTavilyKey, inputGeminiKey, inputNanoKey, inputVideoKey];
        const elegiveis = inputs.filter(Boolean);
        const ghosts = [];
        elegiveis.forEach((inp) => {
            if (!inp.value) return;
            const wrap = inp.parentElement;
            if (!wrap || !wrap.classList.contains('settings-input-wrap')) return;
            const ghost = document.createElement('div');
            ghost.className = 'settings-input-ghost';
            ghost.textContent = inp.type === 'password' ? '•'.repeat(inp.value.length) : inp.value;
            wrap.appendChild(ghost);
            ghosts.push(ghost);
        });
        atualizarTipoInputs();
        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                ghosts.forEach((ghost) => ghost.classList.add('ghost-fade-out'));
                setTimeout(() => {
                    ghosts.forEach((ghost) => ghost.remove());
                }, 300);
            });
        });
    }
    export function mostrarErroDeepseek() {
        if (dom.inputDeepseekKey) dom.inputDeepseekKey.classList.add('error');
        if (dom.deepseekError) dom.deepseekError.classList.remove('hidden');
    }
    export function limparErroDeepseek() {
        if (dom.inputDeepseekKey) dom.inputDeepseekKey.classList.remove('error');
        if (dom.deepseekError) dom.deepseekError.classList.add('hidden');
    }
    export function mostrarErroGemini() {
        if (state.settingsVertexMode && dom.inputVertexKey) dom.inputVertexKey.classList.add('error');
        if (!state.settingsVertexMode && dom.inputGeminiKey) dom.inputGeminiKey.classList.add('error');
        if (dom.geminiError) dom.geminiError.classList.remove('hidden');
    }
    export function limparErroGemini() {
        if (dom.inputVertexKey) dom.inputVertexKey.classList.remove('error');
        if (dom.inputGeminiKey) dom.inputGeminiKey.classList.remove('error');
        if (dom.geminiError) dom.geminiError.classList.add('hidden');
    }
    export function validarChaveDeepseek(v) {
        const chave = (v || '').trim();
        if (!chave) return false;
        if (chave.startsWith('sk-')) return chave.length >= 20;
        return /^[0-9a-f]{32}$/i.test(chave);
    }
    export function normalizarChaveDeepseek(v) {
        const chave = (v || '').trim();
        if (chave && !chave.startsWith('sk-') && /^[0-9a-f]{32}$/i.test(chave)) {
            return 'sk-' + chave;
        }
        return chave;
    }

    export function validarChaveStudio(v) {
        return !!v && (v.startsWith('AQ.') || v.startsWith('AIza')) && v.length >= 20;
    }



export function mostrarAbaSettings(nome) {
    document.querySelectorAll('[data-settings-tab]').forEach((botao) => {
        botao.classList.toggle('active', botao.dataset.settingsTab === nome);
    });
    const paineis = document.querySelectorAll('[data-settings-panel]');
    let escolhido = null;
    paineis.forEach((painel) => {
        if (painel.dataset.settingsPanel === nome) escolhido = painel;
    });
    trocarVista(paineis, escolhido);
    if (dom.btnCofreRevelar) dom.btnCofreRevelar.classList.toggle('hidden', nome !== 'cofre');
    if (btnRevealKeys) btnRevealKeys.classList.toggle('hidden', nome !== 'apis');
    if (nome === 'cofre') carregarCofre();
    if (nome === 'skills') carregarSkills();
    if (nome === 'mcp') carregarMcp();
    if (nome === 'conectores') carregarConectores(true);
    if (nome === 'dados') carregarUsoDados();
    if (nome === 'apis') {
        requestAnimationFrame(_ajustarColunasDosCreditos);
        setTimeout(_ajustarColunasDosCreditos, 260);
    }
}

function linhaDeSkill(skill, escolhida) {
    const linha = document.createElement('div');
    linha.className = 'skills-linha' + (skill.ligada ? '' : ' desligada') + (escolhida ? ' escolhida' : '');
    linha.dataset.skill = skill.nome;

    const texto = document.createElement('div');
    texto.className = 'skills-texto';

    const nome = document.createElement('div');
    nome.className = 'skills-nome';
    nome.textContent = skill.nome;
    texto.appendChild(nome);

    const descricao = document.createElement('div');
    descricao.className = 'skills-descricao';
    descricao.textContent = skill.descricao || '(sem descrição)';
    texto.appendChild(descricao);

    const meta = document.createElement('div');
    meta.className = 'skills-meta';
    const partes = [`${skill.kb} KB`];
    if ((skill.autor || '').trim()) partes.push(skill.autor.trim());
    if ((skill.projeto || '').trim()) partes.push(skill.projeto.trim());
    if (skill.extras && skill.extras.length) partes.push(skill.extras.join(', '));
    meta.textContent = partes.join(' | ');
    texto.appendChild(meta);

    const daCasa = (skill.autor || '').trim().toLowerCase() === AUTOR_DA_CASA.toLowerCase();
    linha.appendChild(seloDeItem(skill.nome, daCasa ? LOGO_DA_CASA : '', daCasa));
    linha.appendChild(texto);

    const acoes = document.createElement('div');
    acoes.className = 'skills-acoes';

    const energia = document.createElement('button');
    energia.type = 'button';
    energia.className = 'skills-acao';
    energia.dataset.acao = 'alternar';
    energia.title = skill.ligada ? 'Desligar esta skill' : 'Ligar esta skill';
    energia.setAttribute('aria-pressed', skill.ligada ? 'true' : 'false');
    energia.innerHTML = svgDaEnergia();

    const lapis = document.createElement('button');
    lapis.type = 'button';
    lapis.className = 'skills-acao';
    lapis.dataset.acao = 'editar';
    lapis.title = 'Editar o texto da skill';
    lapis.innerHTML = svgDoLapis();

    const remover = document.createElement('button');
    remover.type = 'button';
    remover.className = 'skills-acao skills-remover';
    remover.dataset.acao = 'remover';
    remover.title = 'Remover a skill';
    remover.innerHTML = svgDaLixeira();

    acoes.append(energia, lapis, remover);

    linha.appendChild(acoes);
    return linha;
}

const corpoDaSkill = {};

async function dadosDaSkill(nome) {
    const resp = await fetch(`/api/skills/ver?nome=${encodeURIComponent(nome)}`);
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao ler a skill');
    return dados;
}

function marcarEdicao(nome) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    const editando = !!nome;
    corpo.dataset.editando = editando ? nome : '';
    corpo.querySelectorAll('.skills-linha').forEach((linha) => {
        const botao = linha.querySelector('[data-acao="editar"], [data-acao="guardar"]');
        if (!botao) return;
        const desta = editando && linha.dataset.skill === nome;
        botao.dataset.acao = desta ? 'guardar' : 'editar';
        botao.title = desta ? 'Salvar as alterações' : 'Editar o texto da skill';
        botao.innerHTML = desta ? svgDoSalvar() : svgDoLapis();
    });
}

async function entrarEmEdicao(nome) {
    const previa = document.getElementById('skills-previa');
    const corpo = document.getElementById('skills-corpo');
    if (!previa || !corpo) return;
    corpo.dataset.selecionada = nome;
    corpo.querySelectorAll('.skills-linha').forEach((linha) => {
        linha.classList.toggle('escolhida', linha.dataset.skill === nome);
    });
    mensagemNaPrevia('A carregar...');
    let dados = corpoDaSkill[nome];
    if (!dados) {
        try {
            dados = await dadosDaSkill(nome);
            corpoDaSkill[nome] = dados;
        } catch (e) {
            mensagemNaPrevia(`Não consegui abrir esta skill: ${e.message}`);
            return;
        }
    }
    if (corpo.dataset.selecionada !== nome) return;
    previa.innerHTML = '';
    const area = document.createElement('textarea');
    area.className = 'skills-editor';
    area.spellcheck = false;
    area.value = dados.corpo || '';
    previa.appendChild(area);
    area.focus();
    marcarEdicao(nome);
}

async function guardarEdicao(nome) {
    const area = document.querySelector('#skills-previa .skills-editor');
    if (!area) return;
    const dados = corpoDaSkill[nome] || {};
    const resp = await fetch('/api/skills/editar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, descricao: dados.descricao || '', corpo: area.value }),
    });
    const resposta = await resp.json();
    if (!resposta.ok) throw new Error(resposta.error || 'falha ao salvar');
    corpoDaSkill[nome] = { ...dados, corpo: area.value };
    marcarEdicao('');
    await carregarSkills();
}

function mensagemNaPrevia(texto) {
    const previa = document.getElementById('skills-previa');
    if (!previa) return;
    previa.dataset.mostrando = '';
    previa.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'skills-previa-vazio';
    aviso.textContent = texto;
    previa.appendChild(aviso);
}

function pintarPrevia(previa, nome, corpo) {
    previa.dataset.mostrando = nome;
    previa.innerHTML = formatMessage(corpo || '', true);
    surgirTexto(previa);
}

async function selecionarSkill(nome, forcar) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo || !nome) return;
    const emEdicao = corpo.dataset.editando;
    if (emEdicao && emEdicao !== nome) {
        const area = document.querySelector('#skills-previa .skills-editor');
        const original = corpoDaSkill[emEdicao];
        if (area && original && area.value !== original.corpo) {
            if (!confirm('Descartar as alterações que não foram salvas?')) return;
        }
    }
    const previa = document.getElementById('skills-previa');
    if (!previa) return;
    if (!forcar && !emEdicao && previa.dataset.mostrando === nome) return;
    corpo.dataset.selecionada = nome;
    corpo.querySelectorAll('.skills-linha').forEach((linha) => {
        linha.classList.toggle('escolhida', linha.dataset.skill === nome);
    });
    marcarEdicao('');
    const guardada = corpoDaSkill[nome];
    if (guardada) {
        pintarPrevia(previa, nome, guardada.corpo);
        return;
    }
    if (!previa.textContent.trim()) mensagemNaPrevia('A carregar...');
    try {
        const dados = await dadosDaSkill(nome);
        corpoDaSkill[nome] = dados;
        if (corpo.dataset.selecionada !== nome) return;
        pintarPrevia(previa, nome, dados.corpo);
    } catch (e) {
        mensagemNaPrevia(`Não consegui abrir esta skill: ${e.message}`);
    }
}

function pintarCadeado(travada) {
    const botao = document.getElementById('btn-skills-cadeado');
    if (!botao) return;
    botao.classList.remove('hidden');
    botao.classList.toggle('aceso', travada);
    botao.setAttribute('aria-pressed', travada ? 'true' : 'false');
    botao.title = travada
        ? 'Cadeado fechado: as skills ficam como estão. Clique para me dar autonomia.'
        : 'Cadeado aberto: eu posso criar, desligar e remover skills sozinho. Clique para travar.';
    botao.innerHTML = travada ? SVG_CADEADO : SVG_CADEADO_ABERTO;
}

const filtroDeSkills = criarFiltro({
    chave: 'axio.skills.soLigadas',
    idBotao: 'btn-skills-todas',
    idLista: 'skills-corpo',
    seletorItem: '.skills-linha',
    classeOculta: 'desligada',
    tituloLigado: 'Mostrar todas as skills',
    tituloDesligado: 'Mostrar apenas as skills ligadas',
});

function marcarUltimaSemFio() {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    corpo.querySelectorAll('.sem-fio').forEach((linha) => linha.classList.remove('sem-fio'));
    const visiveis = [...corpo.querySelectorAll('.skills-linha')].filter((linha) => !linha.classList.contains('filtrada'));
    const ultima = visiveis[visiveis.length - 1];
    if (ultima) ultima.classList.add('sem-fio');
}

function aplicarFiltro() {
    filtroDeSkills.aplicar();
    marcarUltimaSemFio();
}

export async function carregarSkills() {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    if (abaAtiva('data-skills-aba', 'buscar') === 'buscar') carregarCatalogoSkills().catch(() => {});
    const guardado = lerDoCache('/api/skills');
    if (guardado) {
        const escolhida = _mostrarSkills(guardado);
        if (escolhida) selecionarSkill(escolhida).catch(() => {});
    }
    try {
        const dados = await pedirEmCache('/api/skills');
        if (!dados.ok) throw new Error(dados.error || 'falha ao ler as skills');
        const escolhida = _mostrarSkills(dados);
        if (escolhida) await selecionarSkill(escolhida);
    } catch (e) {
        if (corpo.childElementCount) return;
        corpo.innerHTML = '';
        const erro = document.createElement('div');
        erro.className = 'skills-vazio';
        erro.textContent = `Não consegui ler as skills: ${e.message}`;
        corpo.appendChild(erro);
    }
}

function _mostrarSkills(dados) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return '';
    _cabecalhoDasSkills(dados);
    const assinatura = JSON.stringify(dados);
    if (assinatura === _desenhoDasSkills && corpo.childElementCount) {
        aplicarFiltro();
        return corpo.dataset.selecionada || _escolhidaDasSkills(dados.skills || []);
    }
    _desenhoDasSkills = assinatura;
    return _pintarSkills(dados);
}

function _pintarSkills(dados) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return '';
    const skills = dados.skills || [];
    filtroDeSkills.pintar();
    corpo.innerHTML = '';
    if (!skills.length) {
        const vazio = document.createElement('div');
        vazio.className = 'skills-vazio';
        vazio.textContent = 'Nenhuma skill ainda. A pasta é data/skills (global, serve em qualquer projeto) - cada skill é uma pasta com um SKILL.md.';
        corpo.appendChild(vazio);
        mensagemNaPrevia('');
        return '';
    }
    const escolhida = _escolhidaDasSkills(skills);
    skills.forEach((skill) => corpo.appendChild(linhaDeSkill(skill, skill.nome === escolhida)));
    aplicarFiltro();
    return escolhida;
}

function _escolhidaDasSkills(skills) {
    const corpo = document.getElementById('skills-corpo');
    const candidatas = filtroDeSkills.estaLigado() && skills.some((s) => s.ligada)
        ? skills.filter((s) => s.ligada)
        : skills;
    const atual = corpo ? corpo.dataset.selecionada : '';
    if (candidatas.some((s) => s.nome === atual)) return atual;
    return candidatas[0] ? candidatas[0].nome : '';
}

function _cabecalhoDasSkills(dados) {
    const contagem = document.getElementById('skills-contagem');
    const skills = dados.skills || [];
    const ligadas = skills.filter((s) => s.ligada).length;
    const naBusca = abaAtiva('data-skills-aba', 'buscar') === 'buscar';
    if (contagem && !naBusca) contagem.textContent = skills.length ? `${ligadas} de ${contar(skills.length, 'ligada', 'ligadas')}` : '';
    const botaoFiltro = document.getElementById('btn-skills-todas');
    if (botaoFiltro) botaoFiltro.classList.toggle('hidden', !skills.length);
    pintarCadeado(!!dados.travada);
}

export function precarregarSkills() {
    return pedirEmCache('/api/skills');
}

let _desenhoDasSkills = '';

async function alternarSkill(nome, ligada) {
    const resp = await fetch('/api/skills/alternar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, ligada }),
    });
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao alternar');
    if (dados.nota) showAlert('Skill ligada. ' + dados.nota);
    await carregarSkills();
}


async function alternarCadeado() {
    const botao = document.getElementById('btn-skills-cadeado');
    const travadaAgora = !!botao && botao.getAttribute('aria-pressed') === 'true';
    const resp = await fetch('/api/skills/cadeado', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ travada: !travadaAgora }),
    });
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao alternar o cadeado');
    pintarCadeado(!!dados.travada);
}

function removerSkill(nome) {
    showConfirm(`Remover a skill "${nome}"? A pasta dela é apagada.`, 'Remover', async () => {
        try {
            const resp = await fetch('/api/skills/remover', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nome }),
            });
            const dados = await resp.json();
            if (!dados.ok) throw new Error(dados.error || 'falha ao remover');
            document.dispatchEvent(new CustomEvent('axio-skills-mudaram'));
        } catch (e) {
            showAlert(e.message);
        }
    });
}

const skillsCorpo = document.getElementById('skills-corpo');
if (skillsCorpo) {
    skillsCorpo.addEventListener('click', async (evento) => {
        const linha = evento.target.closest('.skills-linha');
        const botao = evento.target.closest('.skills-acao');
        if (botao) {
            if (!linha) return;
            const nome = linha.dataset.skill;
            try {
                if (botao.dataset.acao === 'alternar') {
                    const estavaLigada = !linha.classList.contains('desligada');
                    await alternarSkill(nome, !estavaLigada);
                } else if (botao.dataset.acao === 'remover') {
                    await removerSkill(nome);
                } else if (botao.dataset.acao === 'editar') {
                    await entrarEmEdicao(nome);
                } else if (botao.dataset.acao === 'guardar') {
                    await guardarEdicao(nome);
                }
            } catch (e) {
                showAlert(e.message);
            }
            return;
        }
        if (linha) selecionarSkill(linha.dataset.skill);
    });
}

const btnSkillsTodas = document.getElementById('btn-skills-todas');
if (btnSkillsTodas) {
    btnSkillsTodas.addEventListener('click', () => {
        filtroDeSkills.alternar();
        aplicarFiltro();
        const corpo = document.getElementById('skills-corpo');
        const visivel = corpo && corpo.querySelector('.skills-linha:not(.filtrada)');
        if (visivel && corpo.dataset.selecionada !== visivel.dataset.skill) {
            selecionarSkill(visivel.dataset.skill);
        }
    });
}

document.addEventListener('axio-skills-mudaram', () => {
    carregarSkills();
});

document.addEventListener('axio-skills-aba', (evento) => {
    if (evento.detail === 'adicionadas') carregarSkills();
});

const btnSkillsCadeado = document.getElementById('btn-skills-cadeado');
if (btnSkillsCadeado) {
    btnSkillsCadeado.addEventListener('click', async () => {
        try {
            await alternarCadeado();
        } catch (e) {
            showAlert(e.message);
        }
    });
}

document.querySelectorAll('[data-settings-tab]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaSettings(botao.dataset.settingsTab));
});

async function gravarPreferencia(corpo, desfazer) {
    try {
        const resp = await fetch('/api/settings/parcial', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(corpo)
        });
        const resultado = await resp.json();
        if (!resp.ok || !resultado.ok) throw new Error((resultado && resultado.error) || 'resposta invalida');
    } catch (erro) {
        desfazer();
        showAlert('Nao consegui gravar a preferencia: ' + erro.message);
    }
}

function mostrarErroServico(nomeCampo, texto) {
    const input = document.querySelector('#' + nomeCampo + '-field input');
    if (input) input.classList.add('error');
    const alvo = document.getElementById('servico-erro');
    if (!alvo) {
        showAlert(texto);
        return;
    }
    alvo.textContent = texto;
    alvo.classList.remove('hidden');
}

function limparErroServico() {
    document.querySelectorAll('.settings-swap-field input.error').forEach((campo) => {
        campo.classList.remove('error');
    });
    const alvo = document.getElementById('servico-erro');
    if (!alvo) return;
    alvo.textContent = '';
    alvo.classList.add('hidden');
}

const SERVICOS = {
    busca: {
        campo: 'tavily',
        estah: () => state.settingsBuscaProvedor === 'auto',
        por: (ligado) => {
            state.settingsBuscaProvedor = ligado ? 'auto' : 'deepseek';
            aplicarServico('busca', ligado);
        },
        corpo: (ligado) => ({ busca: { provedor: ligado ? 'auto' : 'deepseek' } }),
        falta: () => {
            const chave = dom.inputTavilyKey ? dom.inputTavilyKey.value.trim() : '';
            return chave ? '' : 'Cole a chave do Tavily no campo acima antes de ligar a pesquisa.';
        }
    },
    imagem: {
        campo: 'nano',
        estah: () => state.settingsImagensPremium,
        por: (ligado) => aplicarImagensPremium(ligado),
        corpo: (ligado) => ({ imagens: { premium: ligado } }),
        falta: () => {
            const nano = inputNanoKey ? inputNanoKey.value.trim() : '';
            const studio = dom.inputGeminiKey ? dom.inputGeminiKey.value.trim() : '';
            if (nano || studio || state.settingsVertexJsonData) return '';
            return 'Cole a chave do Nano Banana no campo acima antes de ligar o gerador de imagens.';
        }
    },
    video: {
        campo: 'video',
        estah: () => state.settingsVideosAtivo,
        por: (ligado) => {
            state.settingsVideosAtivo = ligado;
            aplicarServico('video', ligado);
        },
        corpo: (ligado) => ({ videos: { ativo: ligado } }),
        falta: () => {
            const chave = inputVideoKey ? inputVideoKey.value.trim() : '';
            return chave ? '' : 'Cole a chave do fal.ai no campo acima antes de ligar o gerador de vídeo.';
        }
    },
    gpu: {
        campo: 'deepseek',
        estah: () => state.settingsGpuLocal,
        por: (ligado) => aplicarGpuLocal(ligado),
        corpo: (ligado) => ({ gpu: { local: ligado } }),
        falta: () => ''
    }
};

function campoDeChaveAberto() {
    const aberto = document.querySelector('#deepseek-field.active, #tavily-field.active, #nano-field.active, #video-field.active');
    return aberto ? aberto.id.replace('-field', '') : 'deepseek';
}

Object.entries(SERVICOS).forEach(([nome, servico]) => {
    const botao = document.getElementById('btn-servico-' + nome);
    if (!botao) return;
    const energia = botao.querySelector('.settings-servico-energia');
    botao.addEventListener('click', (evento) => {
        if (energia && energia.contains(evento.target)) return;
        limparErroServico();
        const voltar = campoDeChaveAberto() === servico.campo;
        mostrarCampoDaChave(voltar ? 'deepseek' : servico.campo);
    });
    if (!energia) return;
    const alternar = async (evento) => {
        evento.stopPropagation();
        const antes = servico.estah();
        if (!antes) {
            const falta = servico.falta();
            if (falta) {
                mostrarCampoDaChave(servico.campo);
                mostrarErroServico(servico.campo, falta);
                return;
            }
        }
        limparErroServico();
        const agora = !antes;
        servico.por(agora);
        await gravarPreferencia(servico.corpo(agora), () => servico.por(antes));
    };
    energia.addEventListener('click', alternar);
    energia.addEventListener('keydown', (evento) => {
        if (evento.key !== 'Enter' && evento.key !== ' ') return;
        evento.preventDefault();
        alternar(evento);
    });
});

function espelharChave(origem, destino) {
    if (!origem || !destino) return;
    origem.addEventListener('input', () => {
        if (destino.value !== origem.value) destino.value = origem.value;
    });
    destino.addEventListener('input', () => {
        if (origem.value !== destino.value) origem.value = destino.value;
    });
}

espelharChave(inputNanoKey, dom.inputGeminiKey);

[inputNanoKey, inputVideoKey].forEach((campo) => {
    if (!campo) return;
    campo.addEventListener('change', async () => {
        await salvarConfiguracoes({ alertar: false });
    });
});

[dom.inputTavilyKey, inputNanoKey, inputVideoKey].forEach((campo) => {
    if (!campo) return;
    campo.addEventListener('input', limparErroServico);
});

ligarEventosCofre();
_pintarOlhinhoDasChaves();
atualizarTipoInputs();

precarregar([precarregarSettings, precarregarCofre, precarregarSkills, precarregarCatalogoSkills, precarregarMcp, precarregarConectores, precarregarUsoDados]);