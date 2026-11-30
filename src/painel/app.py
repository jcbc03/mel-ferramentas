"""
Painel de acompanhamento em tempo real da Mel.

Le logs/acoes.jsonl com polling de 1 segundo e exibe:
- Acao atual com horario de inicio
- Historico com status
- Saida ao vivo dos comandos
- Estado atual da Mel
- Custo estimado das chamadas a API
- Botao de pausa geral
"""
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, render_template_string, request

BASE_DIR = Path(__file__).parent.parent.parent
LOG_FILE = BASE_DIR / "logs" / "acoes.jsonl"

app = Flask(__name__)

estado_painel = {
    "pausado": False,
    "ultima_posicao_log": 0,
    "custo_estimado_usd": 0.0,
    "estado_atual_mel": "idle",
    "ultima_atualizacao": None,
}

CUSTO_POR_ACAO = {
    "abrir_app": 0.0001,
    "executar_comando": 0.0002,
    "capturar_tela": 0.0005,
    "ler_arquivo": 0.0001,
    "escrever_arquivo": 0.0002,
    "apagar_arquivo": 0.0001,
}

STATUS_INFO = {
    "ok": {"label": "Sucesso", "cor": "#22c55e", "icone": "✓"},
    "erro": {"label": "Erro", "cor": "#ef4444", "icone": "✗"},
    "confirmacao": {"label": "Aguardando Confirmacao", "cor": "#f59e0b", "icone": "⏳"},
    "em_andamento": {"label": "Em Andamento", "cor": "#3b82f6", "icone": "⟳"},
}

ESTADOS_MEL = {
    "idle": {"label": "Ocioso", "cor": "#64748b", "icone": "😌"},
    "ouvindo": {"label": "Ouvindo", "cor": "#3b82f6", "icone": "👂"},
    "pensando": {"label": "Pensando", "cor": "#8b5cf6", "icone": "🤔"},
    "falando": {"label": "Falando", "cor": "#ec4899", "icone": "💬"},
    "feliz": {"label": "Feliz", "cor": "#22c55e", "icone": "😊"},
    "confusa": {"label": "Confusa", "cor": "#f59e0b", "icone": "😕"},
    "alerta": {"label": "Alerta", "cor": "#ef4444", "icone": "⚠️"},
    "dormindo": {"label": "Dormindo", "cor": "#64748b", "icone": "😴"},
}

def ler_logs_acoes(limite: int = 100) -> List[Dict[str, Any]]:
    if not LOG_FILE.exists():
        return []
    acoes = []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            linhas = f.readlines()
            for linha in linhas[-limite:]:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    acao = json.loads(linha)
                    acoes.append(acao)
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass
    return acoes

def calcular_custo_estimado(acoes: List[Dict[str, Any]]) -> float:
    custo = 0.0
    for acao in acoes:
        nome = acao.get("acao", "")
        custo += CUSTO_POR_ACAO.get(nome, 0.0001)
    return custo

def obter_acao_atual(acoes: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for acao in reversed(acoes):
        if acao.get("status") == "em_andamento":
            return acao
    if acoes:
        return acoes[-1]
    return None

def formatar_tempo(inicio_iso: str) -> str:
    try:
        inicio = datetime.fromisoformat(inicio_iso.replace("Z", "+00:00"))
        agora = datetime.now()
        diff = agora - inicio.replace(tzinfo=None)
        segundos = int(diff.total_seconds())
        if segundos < 60:
            return f"{segundos}s"
        elif segundos < 3600:
            return f"{segundos // 60}m {segundos % 60}s"
        else:
            return f"{segundos // 3600}h {(segundos % 3600) // 60}m"
    except Exception:
        return "—"

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Painel da Mel - Acompanhamento em Tempo Real</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; padding: 20px; }
        .container { max-width: 1400px; margin: 0 auto; }
        header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #1e293b; }
        header h1 { font-size: 1.5rem; font-weight: 600; color: #f8fafc; }
        .status-badge { display: inline-flex; align-items: center; gap: 8px; padding: 8px 16px; border-radius: 9999px; font-size: 0.875rem; font-weight: 500; }
        .status-badge.pausado { background: #fef3c7; color: #92400e; }
        .status-badge.ativo { background: #dcfce7; color: #166534; }
        .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        @media (max-width: 1024px) { .grid { grid-template-columns: 1fr; } }
        .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; }
        .card h2 { font-size: 1rem; font-weight: 600; margin-bottom: 16px; color: #f1f5f9; display: flex; align-items: center; gap: 8px; }
        .card h2::before { content: ''; width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
        .acao-atual { grid-column: 1 / -1; }
        .acao-info { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }
        .info-item { background: #0f172a; padding: 16px; border-radius: 8px; border: 1px solid #334155; }
        .info-label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: #94a3b8; margin-bottom: 4px; }
        .info-value { font-size: 1.125rem; font-weight: 500; font-family: 'Monaco', 'Consolas', monospace; }
        .info-value.status { display: inline-flex; align-items: center; gap: 8px; }
        .tempo-decorrido { color: #fbbf24; }
        .estado-mel { display: flex; align-items: center; justify-content: space-between; padding: 16px; background: #0f172a; border-radius: 8px; border: 1px solid #334155; }
        .estado-icone { font-size: 3rem; }
        .estado-detalhes { text-align: right; }
        .estado-nome { font-size: 1.25rem; font-weight: 600; }
        .estado-desc { font-size: 0.875rem; color: #94a3b8; }
        .custo-card { display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
        .custo-valor { font-size: 3rem; font-weight: 700; color: #22c55e; font-family: 'Monaco', monospace; }
        .custo-label { color: #94a3b8; margin-top: 8px; }
        .historico-lista { max-height: 400px; overflow-y: auto; }
        .historico-item { display: grid; grid-template-columns: 140px 1fr 100px 80px; gap: 12px; align-items: center; padding: 12px; border-bottom: 1px solid #334155; font-size: 0.875rem; }
        .historico-item:last-child { border-bottom: none; }
        .historico-item.em_andamento { background: rgba(59, 130, 246, 0.1); }
        .hist-tempo { color: #94a3b8; font-family: 'Monaco', monospace; font-size: 0.75rem; white-space: nowrap; }
        .hist-acao { font-weight: 500; }
        .hist-status { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 9999px; font-size: 0.7rem; font-weight: 600; text-transform: uppercase; }
        .hist-duracao { color: #94a3b8; font-family: 'Monaco', monospace; font-size: 0.75rem; text-align: right; }
        .saida-live { font-family: 'Monaco', 'Consolas', monospace; font-size: 0.8rem; line-height: 1.6; max-height: 400px; overflow-y: auto; background: #0f172a; padding: 16px; border-radius: 8px; border: 1px solid #334155; white-space: pre-wrap; word-break: break-word; }
        .saida-linha { margin-bottom: 4px; }
        .saida-stdout { color: #86efac; }
        .saida-stderr { color: #fca5a5; }
        .saida-info { color: #93c5fd; }
        .saida-vazio { color: #64748b; text-align: center; padding: 40px; }
        .pausa-card { grid-column: 1 / -1; }
        .btn-pausa { display: inline-flex; align-items: center; justify-content: center; gap: 10px; padding: 16px 32px; font-size: 1.125rem; font-weight: 600; border: none; border-radius: 12px; cursor: pointer; transition: all 0.2s; min-width: 280px; }
        .btn-pausa.ativo { background: #22c55e; color: white; }
        .btn-pausa.ativo:hover { background: #16a34a; }
        .btn-pausa.pausado { background: #ef4444; color: white; }
        .btn-pausa.pausado:hover { background: #dc2626; }
        .btn-pausa:disabled { opacity: 0.6; cursor: not-allowed; }
        .atualizado-em { font-size: 0.75rem; color: #64748b; text-align: right; margin-top: 16px; }
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-track { background: #0f172a; }
        ::-webkit-scrollbar-thumb { background: #334155; border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: #475569; }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Painel da Mel</h1>
            <div class="status-badge ativo" id="badge-status">Ativo</div>
        </header>
        <div class="grid">
            <section class="card acao-atual">
                <h2 style="color: #3b82f6;">Acao Atual</h2>
                <div class="acao-info" id="acao-atual">
                    <div class="info-item"><div class="info-label">Acao</div><div class="info-value" id="atual-nome">—</div></div>
                    <div class="info-item"><div class="info-label">Inicio</div><div class="info-value" id="atual-inicio">—</div></div>
                    <div class="info-item"><div class="info-label">Tempo Decorrido</div><div class="info-value tempo-decorrido" id="atual-tempo">—</div></div>
                    <div class="info-item"><div class="info-label">Status</div><div class="info-value status" id="atual-status"><span>—</span></div></div>
                </div>
            </section>
            <section class="card">
                <h2 style="color: #ec4899;">Estado da Mel</h2>
                <div class="estado-mel" id="estado-mel">
                    <div class="estado-icone" id="estado-icone">😌</div>
                    <div class="estado-detalhes">
                        <div class="estado-nome" id="estado-nome">Ocioso</div>
                        <div class="estado-desc" id="estado-desc">Aguardando interacao...</div>
                    </div>
                </div>
            </section>
            <section class="card custo-card">
                <h2 style="color: #22c55e;">Custo Estimado</h2>
                <div class="custo-valor" id="custo-valor">$0.0000</div>
                <div class="custo-label">USD (aproximado)</div>
            </section>
            <section class="card" style="grid-column: 1 / -1;">
                <h2 style="color: #fbbf24;">Historico de Acoes</h2>
                <div class="historico-lista" id="historico-lista"><div class="saida-vazio">Carregando...</div></div>
            </section>
            <section class="card" style="grid-column: 1 / -1;">
                <h2 style="color: #8b5cf6;">Saida ao Vivo</h2>
                <div class="saida-live" id="saida-live"><div class="saida-vazio">Aguardando execucao de comandos...</div></div>
            </section>
            <section class="card pausa-card">
                <h2 style="color: #ef4444;">Pausa Geral</h2>
                <button class="btn-pausa ativo" id="btn-pausa" onclick="alternarPausa()"><span id="pausa-icone">⏸️</span><span id="pausa-texto">Pausar Monitoramento</span></button>
                <p style="margin-top: 12px; font-size: 0.875rem; color: #94a3b8;">A pausa interrompe a leitura de novos logs mas <strong>nao apaga dados</strong>. O painel mantem o ultimo estado conhecido.</p>
            </section>
        </div>
        <div class="atualizado-em">Ultima atualizacao: <span id="ultima-atualizacao">—</span></div>
    </div>
    <script>
        let pausado = false;
        function formatarHora(iso) { try { const d = new Date(iso); return d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' }); } catch { return '—'; } }
        function formatarDuracao(ms) { if (!ms) return '—'; if (ms < 1000) return ms + 'ms'; const s = Math.floor(ms / 1000); if (s < 60) return s + 's'; const m = Math.floor(s / 60); return m + 'm ' + (s % 60) + 's'; }
        function atualizarBadge(pausado) { const badge = document.getElementById('badge-status'); const btn = document.getElementById('btn-pausa'); const icone = document.getElementById('pausa-icone'); const texto = document.getElementById('pausa-texto'); if (pausado) { badge.textContent = 'Pausado'; badge.className = 'status-badge pausado'; btn.className = 'btn-pausa pausado'; icone.textContent = '▶️'; texto.textContent = 'Retomar Monitoramento'; } else { badge.textContent = 'Ativo'; badge.className = 'status-badge ativo'; btn.className = 'btn-pausa ativo'; icone.textContent = '⏸️'; texto.textContent = 'Pausar Monitoramento'; } }
        async function alternarPausa() { pausado = !pausado; atualizarBadge(pausado); try { await fetch('/api/pausar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pausado }) }); } catch (e) { console.error('Erro ao alternar pausa:', e); } }
        async function atualizarPainel() { if (pausado) return; try { const resp = await fetch('/api/dados'); if (!resp.ok) throw new Error('Falha na requisicao'); const dados = await resp.json(); if (dados.acao_atual) { const a = dados.acao_atual; document.getElementById('atual-nome').textContent = a.acao || '—'; document.getElementById('atual-inicio').textContent = formatarHora(a.timestamp); document.getElementById('atual-tempo').textContent = a.tempo_decorrido || '—'; const statusEl = document.getElementById('atual-status'); const statusInfo = STATUS_MAP[a.status] || { label: a.status, cor: '#64748b', icone: '?' }; statusEl.innerHTML = '<span style="color:' + statusInfo.cor + '">' + statusInfo.icone + '</span> ' + statusInfo.label; } else { document.getElementById('atual-nome').textContent = '—'; document.getElementById('atual-inicio').textContent = '—'; document.getElementById('atual-tempo').textContent = '—'; document.getElementById('atual-status').innerHTML = '<span>—</span>'; } const estado = dados.estado_mel || 'idle'; const estadoInfo = ESTADOS_MAP[estado] || { label: estado, cor: '#64748b', icone: '😌' }; document.getElementById('estado-icone').textContent = estadoInfo.icone; document.getElementById('estado-nome').textContent = estadoInfo.label; document.getElementById('estado-desc').textContent = 'Estado atual: ' + estadoInfo.label.toLowerCase(); document.getElementById('estado-mel').style.borderColor = estadoInfo.cor; document.getElementById('custo-valor').textContent = '$' + dados.custo_estimado.toFixed(4); const histEl = document.getElementById('historico-lista'); if (dados.historico && dados.historico.length > 0) { histEl.innerHTML = dados.historico.map(h => { const statusInfo = STATUS_MAP[h.status] || { label: h.status, cor: '#64748b', icone: '?' }; const classeExtra = h.status === 'em_andamento' ? ' em_andamento' : ''; return '<div class="historico-item' + classeExtra + '">' + '<span class="hist-tempo">' + formatarHora(h.timestamp) + '</span>' + '<span class="hist-acao">' + h.acao + '</span>' + '<span class="hist-status" style="background:' + statusInfo.cor + '22; color:' + statusInfo.cor + '; border:1px solid ' + statusInfo.cor + ';">' + statusInfo.icone + ' ' + statusInfo.label + '</span>' + '<span class="hist-duracao">' + formatarDuracao(h.duracao_ms) + '</span>' + '</div>'; }).join(''); } else { histEl.innerHTML = '<div class="saida-vazio">Nenhuma acao registrada ainda.</div>'; } const saidaEl = document.getElementById('saida-live'); if (dados.saida_live && dados.saida_live.length > 0) { saidaEl.innerHTML = dados.saida_live.map(s => { const classe = s.tipo === 'stdout' ? 'saida-stdout' : (s.tipo === 'stderr' ? 'saida-stderr' : 'saida-info'); return '<div class="saida-linha ' + classe + '">' + s.texto + '</div>'; }).join(''); saidaEl.scrollTop = saidaEl.scrollHeight; } else { saidaEl.innerHTML = '<div class="saida-vazio">Aguardando execucao de comandos...</div>'; } document.getElementById('ultima-atualizacao').textContent = new Date().toLocaleTimeString('pt-BR'); } catch (e) { console.error('Erro ao atualizar painel:', e); } }
        const STATUS_MAP = { ok: { label: 'Sucesso', cor: '#22c55e', icone: '✓' }, erro: { label: 'Erro', cor: '#ef4444', icone: '✗' }, confirmacao: { label: 'Aguardando Confirmacao', cor: '#f59e0b', icone: '⏳' }, em_andamento: { label: 'Em Andamento', cor: '#3b82f6', icone: '⟳' } };
        const ESTADOS_MAP = { idle: { label: 'Ocioso', cor: '#64748b', icone: '😌' }, ouvindo: { label: 'Ouvindo', cor: '#3b82f6', icone: '👂' }, pensando: { label: 'Pensando', cor: '#8b5cf6', icone: '🤔' }, falando: { label: 'Falando', cor: '#ec4899', icone: '💬' }, feliz: { label: 'Feliz', cor: '#22c55e', icone: '😊' }, confusa: { label: 'Confusa', cor: '#f59e0b', icone: '😕' }, alerta: { label: 'Alerta', cor: '#ef4444', icone: '⚠️' }, dormindo: { label: 'Dormindo', cor: '#64748b', icone: '😴' } };
        atualizarBadge(false); atualizarPainel(); setInterval(atualizarPainel, 1000);
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/dados")
def api_dados():
    acoes = ler_logs_acoes(limite=200)
    estado_painel["custo_estimado_usd"] = calcular_custo_estimado(acoes)
    acao_atual = obter_acao_atual(acoes)
    acao_atual_formatada = None
    if acao_atual:
        tempo_decorrido = formatar_tempo(acao_atual.get("timestamp", ""))
        acao_atual_formatada = { "acao": acao_atual.get("acao", ""), "timestamp": acao_atual.get("timestamp", ""), "status": acao_atual.get("status", ""), "tempo_decorrido": tempo_decorrido, "detalhe": acao_atual.get("parametros", {}) }
    historico = []
    for acao in acoes[-50:]:
        historico.append({ "acao": acao.get("acao", ""), "timestamp": acao.get("timestamp", ""), "status": acao.get("status", ""), "duracao_ms": acao.get("duracao_ms") })
    saida_live = []
    for acao in reversed(acoes[-20:]):
        if acao.get("acao") == "executar_comando":
            resultado = acao.get("resultado", {})
            stdout = resultado.get("stdout", "")
            stderr = resultado.get("stderr", "")
            if stdout:
                for linha in stdout.strip().split("\n"):
                    if linha.strip(): saida_live.append({"tipo": "stdout", "texto": "[" + formatarHora(acao.get("timestamp", "")) + "] " + linha})
            if stderr:
                for linha in stderr.strip().split("\n"):
                    if linha.strip(): saida_live.append({"tipo": "stderr", "texto": "[" + formatarHora(acao.get("timestamp", "")) + "] " + linha})
        elif acao.get("status") == "erro" and acao.get("erro"):
            saida_live.append({"tipo": "stderr", "texto": "[" + formatarHora(acao.get("timestamp", "")) + "] ERRO em " + acao.get("acao") + ": " + acao.get("erro")})
        elif acao.get("status") == "confirmacao":
            saida_live.append({"tipo": "info", "texto": "[" + formatarHora(acao.get("timestamp", "")) + "] Aguardando confirmacao para " + acao.get("acao")})
    saida_live = saida_live[-50:]
    return jsonify({ "acao_atual": acao_atual_formatada, "historico": historico, "estado_mel": estado_painel["estado_atual_mel"], "custo_estimado": estado_painel["custo_estimado_usd"], "saida_live": saida_live, "pausado": estado_painel["pausado"], "ultima_atualizacao": datetime.now().isoformat() })

@app.route("/api/pausar", methods=["POST"])
def api_pausar():
    data = request.get_json() or {}
    pausado = data.get("pausado", False)
    estado_painel["pausado"] = pausado
    return jsonify({"pausado": pausado, "ok": True})

@app.route("/api/estado_mel", methods=["POST"])
def api_estado_mel():
    data = request.get_json() or {}
    estado = data.get("estado", "idle")
    if estado in ESTADOS_MEL:
        estado_painel["estado_atual_mel"] = estado
    return jsonify({"ok": True, "estado": estado_painel["estado_atual_mel"]})

def formatarHora(iso: str) -> str:
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return d.strftime("%H:%M:%S")
    except Exception:
        return "—"

def monitorar_logs():
    global estado_painel
    while True:
        time.sleep(1)

if __name__ == "__main__":
    print("Iniciando Painel da Mel...")
    print("Log file: " + str(LOG_FILE))
    print("Acesse: http://localhost:5001")
    print("Pressione Ctrl+C para parar")
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    monitor_thread = threading.Thread(target=monitorar_logs, daemon=True)
    monitor_thread.start()
    app.run(host="0.0.0.0", port=5001, debug=False, threaded=True)
