"""
Loop principal conversacional da Mel com tool use da API Anthropic.

Carrega a personalidade de src/nucleo/personagem.md.
Usa ANTHROPIC_API_KEY apenas via variável de ambiente.
Emite eventos no barramento: pensando, falando, feliz, confusa.
Delega execução de ferramentas para src/ferramentas/interface.py.
"""
import os
import json
import time
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass

# Importa o barramento de eventos
from .barramento import (
    BarramentoEventos,
    EstadoAvatar,
    TipoEvento,
    EventoEstado,
    EventoFala,
    EventoAcao,
    obter_barramento,
)

# Importa controle de estado do avatar (arquivo temp compartilhado)
try:
    from src.avatar.boca import definir_estado_avatar
except ImportError:
    try:
        from avatar.boca import definir_estado_avatar
    except ImportError:
        def definir_estado_avatar(estado: str) -> bool:
            return False

try:
    from src.avatar.processo import iniciar_janela
except ImportError:
    from avatar.processo import iniciar_janela

# Tenta importar a interface de ferramentas (registra ações via acoes)
try:
    import src.ferramentas.acoes  # noqa: F401 — registra @registrar_ferramenta
    from src.ferramentas.interface import executar_ferramenta, listar_ferramentas
    FERRAMENTAS_DISPONIVEIS = True
except ImportError:
    try:
        import ferramentas.acoes  # noqa: F401
        from ferramentas.interface import executar_ferramenta, listar_ferramentas
        FERRAMENTAS_DISPONIVEIS = True
    except ImportError:
        FERRAMENTAS_DISPONIVEIS = False
        def executar_ferramenta(nome: str, **kwargs) -> Dict[str, Any]:
            return {"erro": "Interface de ferramentas não disponível"}
        def listar_ferramentas() -> List[str]:
            return []


@dataclass
class Mensagem:
    """Representa uma mensagem na conversa."""
    role: str  # "user" | "assistant" | "system"
    content: Union[str, List[Dict[str, Any]]]


@dataclass
class RespostaAPI:
    """Resposta processada da API Anthropic."""
    texto: str
    tool_calls: List[Dict[str, Any]]
    stop_reason: str


class LoopConversacional:
    """
    Loop principal de conversação com a API Anthropic.
    
    Responsabilidades:
    - Carregar system prompt de personagem.md
    - Gerenciar histórico de conversa
    - Chamar API com tool use
    - Processar tool calls e delegar para Ferramentas
    - Emitir eventos no barramento
    """
    
    def __init__(
        self,
        barramento: Optional[BarramentoEventos] = None,
        modelo: str = "claude-3-5-sonnet-20241022",
        max_tokens: int = 4096,
        temperatura: float = 0.7,
        avatar_automatico: bool = True,
    ):
        self.barramento = barramento or obter_barramento()
        self.modelo = modelo
        self.max_tokens = max_tokens
        self.temperatura = temperatura
        self.historico: List[Mensagem] = []
        self._client = None
        self._inicializado = False
        self._tts_disponivel: Optional[bool] = None
        if avatar_automatico:
            iniciar_janela()

        # Registra callback para sincronizar estado do avatar (janela Tkinter)
        self.barramento.registrar_callback(TipoEvento.ESTADO, self._on_estado_avatar)
    
    def _obter_client(self):
        """Inicializa o cliente Anthropic lazy-loading."""
        if self._client is None:
            try:
                import anthropic
                api_key = os.environ.get("ANTHROPIC_API_KEY")
                if not api_key:
                    raise ValueError(
                        "ANTHROPIC_API_KEY não encontrada nas variáveis de ambiente. "
                        "Configure a variável antes de executar."
                    )
                self._client = anthropic.Anthropic(api_key=api_key)
            except ImportError:
                raise RuntimeError(
                    "Biblioteca 'anthropic' não instalada. Execute: pip install anthropic"
                )
        return self._client
    
    def _carregar_system_prompt(self) -> str:
        """Carrega o system prompt do arquivo personagem.md."""
        caminho = os.path.join(
            os.path.dirname(__file__), "personagem.md"
        )
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                conteudo = f.read()
            # Extrai o system prompt da seção final do arquivo
            if "## System Prompt para a API" in conteudo:
                partes = conteudo.split("## System Prompt para a API")
                if len(partes) > 1:
                    prompt = partes[1].strip()
                    # Remove blocos de código markdown
                    if prompt.startswith("```"):
                        linhas = prompt.split("\n")
                        prompt = "\n".join(linhas[1:-1])  # Remove ``` do início e fim
                    return prompt.strip()
            # Fallback: retorna o conteúdo completo se não encontrar a seção
            return conteudo
        except FileNotFoundError:
            # System prompt padrão caso o arquivo não exista
            return (
                "Você é a Mel, uma assistente pessoal carinhosa, curiosa e levemente irônica "
                "que vive na área de trabalho do usuário. Fala em português do Brasil, "
                "de forma direta e simpática, com frases curtas e humor leve. "
                "Controla o computador através de ferramentas. "
                "Se não souber algo ou se a ação for arriscada, diga isso com clareza. "
                "Nunca use ironia que magoe o usuário."
            )
    
    def _obter_tools_schema(self) -> List[Dict[str, Any]]:
        """Obtém o schema das ferramentas disponíveis para a API."""
        if FERRAMENTAS_DISPONIVEIS:
            return listar_ferramentas()
        # Schema padrão conforme CONTRATOS.md
        return [
            {
                "name": "abrir_app",
                "description": "Abre um aplicativo pelo nome",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "nome": {"type": "string", "description": "Nome do aplicativo"}
                    },
                    "required": ["nome"]
                }
            },
            {
                "name": "executar_comando",
                "description": "Executa um comando da allowlist",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "cmd": {"type": "string", "description": "Comando a executar"}
                    },
                    "required": ["cmd"]
                }
            },
            {
                "name": "capturar_tela",
                "description": "Captura a tela e retorna o caminho da imagem",
                "input_schema": {"type": "object", "properties": {}}
            },
            {
                "name": "ler_arquivo",
                "description": "Lê o conteúdo de um arquivo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "caminho": {"type": "string", "description": "Caminho do arquivo"}
                    },
                    "required": ["caminho"]
                }
            },
            {
                "name": "escrever_arquivo",
                "description": "Escreve conteúdo em um arquivo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "caminho": {"type": "string", "description": "Caminho do arquivo"},
                        "conteudo": {"type": "string", "description": "Conteúdo a escrever"}
                    },
                    "required": ["caminho", "conteudo"]
                }
            },
            {
                "name": "apagar_arquivo",
                "description": "Apaga um arquivo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "caminho": {"type": "string", "description": "Caminho do arquivo"}
                    },
                    "required": ["caminho"]
                }
            },
        ]
    
    def _processar_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Processa tool calls e delega para a interface de Ferramentas."""
        resultados = []
        for tool_call in tool_calls:
            nome = tool_call.get("name", "")
            args = tool_call.get("input", {})
            tool_id = tool_call.get("id", "")
            
            # Emite evento de ação em andamento
            self.barramento.emitir_acao(nome, "em_andamento", f"Executando {nome} com args: {args}")
            
            try:
                # Delega para a interface de Ferramentas
                resultado = executar_ferramenta(nome, **args)
                
                if "erro" in resultado:
                    self.barramento.emitir_acao(nome, "erro", resultado["erro"])
                    resultados.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": f"Erro: {resultado['erro']}",
                        "is_error": True
                    })
                else:
                    self.barramento.emitir_acao(nome, "ok", "Ferramenta executada com sucesso")
                    resultados.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": json.dumps(resultado, ensure_ascii=False),
                        "is_error": False
                    })
            except Exception as e:
                self.barramento.emitir_acao(nome, "erro", str(e))
                resultados.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": f"Erro ao executar {nome}: {str(e)}",
                    "is_error": True
                })
        return resultados
    
    def _chamar_api(self, mensagens: List[Dict[str, Any]]) -> RespostaAPI:
        """Chama a API Anthropic com tool use."""
        client = self._obter_client()
        system_prompt = self._carregar_system_prompt()
        tools = self._obter_tools_schema()
        
        response = client.messages.create(
            model=self.modelo,
            max_tokens=self.max_tokens,
            temperature=self.temperatura,
            system=system_prompt,
            messages=mensagens,
            tools=tools if tools else None,
        )
        
        # Processa resposta
        texto = ""
        tool_calls = []
        
        for content in response.content:
            if content.type == "text":
                texto += content.text
            elif content.type == "tool_use":
                tool_calls.append({
                    "id": content.id,
                    "name": content.name,
                    "input": content.input
                })
        
        return RespostaAPI(
            texto=texto,
            tool_calls=tool_calls,
            stop_reason=response.stop_reason
        )
    
    def processar_mensagem(self, mensagem_usuario: str) -> str:
        """
        Processa uma mensagem do usuário e retorna a resposta da Mel.
        
        Fluxo:
        1. Emite 'pensando'
        2. Adiciona mensagem ao histórico
        3. Chama API
        4. Se houver tool calls, executa e continua o loop
        5. Emite 'falando' com a resposta final
        6. Emite 'feliz' em sucesso ou 'confusa' em erro
        """
        # 1. Emite estado 'pensando'
        self.barramento.emitir_estado(EstadoAvatar.PENSANDO)
        
        # 2. Adiciona mensagem do usuário ao histórico
        self.historico.append(Mensagem(role="user", content=mensagem_usuario))
        
        # Prepara mensagens para API (apenas user/assistant)
        mensagens_api = [
            {"role": m.role, "content": m.content}
            for m in self.historico
            if m.role in ("user", "assistant")
        ]
        
        try:
            # Loop de tool use (máximo 5 iterações para evitar loops infinitos)
            max_iteracoes = 5
            resposta_final = ""
            
            for _ in range(max_iteracoes):
                resposta = self._chamar_api(mensagens_api)
                
                if resposta.texto:
                    resposta_final = resposta.texto
                    # Adiciona resposta do assistant ao histórico
                    self.historico.append(Mensagem(role="assistant", content=resposta.texto))
                    mensagens_api.append({"role": "assistant", "content": resposta.texto})
                
                if not resposta.tool_calls:
                    # Sem tool calls, resposta final
                    break
                
                # Processa tool calls
                tool_results = self._processar_tool_calls(resposta.tool_calls)
                
                # Adiciona resultados das tools ao histórico
                for tr in tool_results:
                    self.historico.append(Mensagem(role="user", content=[tr]))
                    mensagens_api.append({"role": "user", "content": [tr]})
            
            # Sintetiza a resposta para que o avatar acompanhe o áudio real.
            audio_path = ""
            if resposta_final.strip():
                try:
                    audio_path = self._sintetizar_resposta(resposta_final)
                except Exception:
                    # Falha opcional de voz não deve descartar a resposta textual.
                    pass

            # 5. Emite 'falando' com texto e WAV para os consumidores do barramento.
            self.barramento.emitir_estado(EstadoAvatar.FALANDO)
            self.barramento.emitir_fala(resposta_final, audio_path=audio_path)
            
            # 6. Emite 'feliz' em sucesso
            self.barramento.emitir_estado(EstadoAvatar.FELIZ)
            
            return resposta_final
            
        except Exception as e:
            # Emite 'confusa' em erro
            self.barramento.emitir_estado(EstadoAvatar.CONFUSA)
            erro_msg = f"Desculpe, ocorreu um erro: {str(e)}"
            self.barramento.emitir_fala(erro_msg)
            return erro_msg

    def _on_estado_avatar(self, evento: Any) -> None:
        """Callback: sincroniza estado do barramento com avatar visual (arquivo temp)."""
        estado = getattr(evento, "valor", None)
        if estado:
            definir_estado_avatar(estado)

    def _sintetizar_resposta(self, texto: str) -> str:
        """Gera o WAV da resposta; o TTS publica seu envelope RMS para o avatar."""
        try:
            from src.voz.tts import TTSBackend, inicializar_pyttsx3, sintetizar_fala
        except ImportError:
            from voz.tts import TTSBackend, inicializar_pyttsx3, sintetizar_fala

        if self._tts_disponivel is None:
            self._tts_disponivel = inicializar_pyttsx3()
        if not self._tts_disponivel:
            return ""

        arquivo = Path(tempfile.gettempdir()) / f"mel-fala-{uuid.uuid4().hex}.wav"
        resultado = sintetizar_fala(texto, str(arquivo), backend=TTSBackend.PYTTSX3)
        return resultado.audio_path

    def resetar_conversa(self) -> None:
        """Limpa o histórico de conversa."""
        self.historico.clear()
        self.barramento.emitir_estado(EstadoAvatar.IDLE)
    
    def obter_historico(self) -> List[Mensagem]:
        """Retorna cópia do histórico de conversa."""
        return list(self.historico)


def criar_loop(
    barramento: Optional[BarramentoEventos] = None,
    **kwargs
) -> LoopConversacional:
    """Factory function para criar instância do loop conversacional."""
    return LoopConversacional(barramento=barramento, **kwargs)
