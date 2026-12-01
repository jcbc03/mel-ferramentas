"""
Loop principal conversacional da Mel com tool use via API NVIDIA (OpenAI-compatível).

Carrega a personalidade de src/nucleo/personagem.md.
Usa NVIDIA_API_KEY via variável de ambiente.
Modelos configurados em src/nucleo/modelos_nvidia.py por tarefa.
Emite eventos no barramento: pensando, falando, feliz, confusa.
Delega execução de ferramentas para src/ferramentas/interface.py.

Conexões explícitas no grafo de conhecimento (todas EXTRACTED via imports/chamadas diretas):
- BarramentoEventos --emitir_estado/emitir_fala/emitir_acao--> (linhas 20-28, 113, 436, 481, 530, 531, 534)
- EstadoAvatar --estado do avatar--> (linha 22, 547-549)
- EventoEstado/EventoFala/EventoAcao --eventos emitidos--> (linhas 24-26, 436, 530, 531)
- definir_estado_avatar (avatar.boca) --sincroniza avatar visual--> (linhas 41-44, 113, 545-549)
- iniciar_janela (avatar.processo) --abre janela Tkinter--> (linhas 47-50, 110)
- executar_ferramenta / listar_ferramentas (ferramentas.interface) --tool use loop--> (linhas 53-62, 186-191, 440)
- TTSBackend / sintetizar_fala (voz.tts) --síntese de voz--> (linhas 31-33, 554-565)
- sintetizar_fala --usa TTSBackend.PYTTSX3--> (linha 564)
- inicializar_pyttsx3 --inicializa TTS--> (linhas 31, 559)
- NVIDIA API (OpenAI client) --chat completion + tool use--> (linhas 119-138, 379-425)
- personagem.md --system prompt--> (linhas 153-182)
- Ferramentas registradas via @registrar_ferramenta (abrir_app, executar_comando, capturar_tela, ler_arquivo, escrever_arquivo, apagar_arquivo) (linhas 186-290)

Conexões de ferramentas (registradas via @registrar_ferramenta em src/ferramentas/acoes/):
- AbrirApp --abre aplicativo-->
- ExecutarComando --executa comando allowlist-->
- CapturarTela --captura screenshot-->
- LerArquivo --lê arquivo-->
- EscreverArquivo --escreve arquivo-->
- ApagarArquivo --apaga arquivo-->

Conexões de ferramentas (schema OpenAI para function calling - linhas 184-290):
- AbrirApp, ExecutarComando, CapturarTela, LerArquivo, EscreverArquivo, ApagarArquivo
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

# Importa configuração de modelos NVIDIA
from .modelos_nvidia import (
    ModeloNVIDIA,
    ConfigModelo,
    ConfigAPI_NVIDIA,
    obter_config_tarefa,
    CONFIG_POR_TAREFA,
)

# Importa controle de estado do avatar (arquivo temp compartilhado)
try:
    from src.avatar.boca import definir_estado_avatar
except ImportError:
    def definir_estado_avatar(estado: str) -> bool:
        return False

try:
    from src.avatar.processo import iniciar_janela
except ImportError:
    def iniciar_janela() -> None:
        return None

# Tenta importar a interface de ferramentas (registra ações via acoes)
try:
    import src.ferramentas.acoes  # noqa: F401 — registra @registrar_ferramenta
    from src.ferramentas.interface import executar_ferramenta, listar_ferramentas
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
    """Resposta processada da API NVIDIA."""
    texto: str
    tool_calls: List[Dict[str, Any]]
    stop_reason: str


class LoopConversacional:
    """
    Loop principal de conversação com a API NVIDIA (OpenAI-compatível).

    Responsabilidades:
    - Carregar system prompt de personagem.md
    - Gerenciar histórico de conversa
    - Chamar API NVIDIA com function calling
    - Usar modelos específicos por tarefa (chat, classificação, segurança, etc.)
    - Processar tool calls e delegar para Ferramentas
    - Emitir eventos no barramento
    """

    def __init__(
        self,
        barramento: Optional[BarramentoEventos] = None,
        modelo_principal: str = ModeloNVIDIA.NEMOTRON_3_ULTRA,
        max_tokens: int = 4096,
        temperatura: float = 0.7,
        avatar_automatico: bool = True,
    ):
        self.barramento = barramento or obter_barramento()
        self.modelo_principal = modelo_principal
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
        """Inicializa o cliente OpenAI (compatível NVIDIA) lazy-loading."""
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError:
                raise RuntimeError(
                    "Biblioteca 'openai' não instalada. Execute: pip install openai"
                )

            if not ConfigAPI_NVIDIA.validar():
                raise ValueError(
                    "NVIDIA_API_KEY não configurada. "
                    "Defina NVIDIA_API_KEY nas variáveis de ambiente. "
                    "Opcional: NVIDIA_API_BASE para endpoint customizado (ex: NIM local)."
                )

            self._client = OpenAI(
                api_key=ConfigAPI_NVIDIA.API_KEY,
                base_url=ConfigAPI_NVIDIA.BASE_URL,
                default_headers=ConfigAPI_NVIDIA.EXTRA_HEADERS,
                timeout=ConfigAPI_NVIDIA.TIMEOUT_SEGUNDOS,
                max_retries=ConfigAPI_NVIDIA.MAX_RETRIES,
            )
        return self._client

    def _sanitizar_texto(self, texto: str) -> str:
        """Remove emojis e caracteres não suportados pelo console Windows (cp1252)."""
        if not texto:
            return ""
        # Remove emojis e caracteres fora do BMP (Basic Multilingual Plane)
        import re
        # Remove caracteres Unicode > U+FFFF (emojis, etc.)
        texto = re.sub(r'[\U00010000-\U0010ffff]', '', texto)
        # Remove caracteres de controle exceto \n, \r, \t
        texto = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', texto)
        return texto.strip()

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
        """Obtém o schema das ferramentas disponíveis para a API (formato OpenAI)."""
        if FERRAMENTAS_DISPONIVEIS:
            # Importa as classes de ferramentas registradas
            try:
                from src.ferramentas.interface import FERRAMENTAS_DISPONIVEIS as FERRAMENTAS_REGISTRADAS
            except ImportError:
                from ferramentas.interface import FERRAMENTAS_DISPONIVEIS as FERRAMENTAS_REGISTRADAS

            tools_openai = []
            for nome, cls in FERRAMENTAS_REGISTRADAS.items():
                # Gera schema JSON a partir da classe de parâmetros
                # Tenta obter a classe de parâmetros correspondente
                params_schema = self._extrair_schema_parametros(cls)

                tools_openai.append({
                    "type": "function",
                    "function": {
                        "name": cls.get_nome(),
                        "description": cls.get_descricao(),
                        "parameters": params_schema,
                    }
                })
            return tools_openai

        # Schema padrão conforme CONTRATOS.md (formato OpenAI) - fallback
        return [
            {
                "type": "function",
                "function": {
                    "name": "abrir_app",
                    "description": "Abre um aplicativo pelo nome",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "nome": {"type": "string", "description": "Nome do aplicativo"}
                        },
                        "required": ["nome"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "executar_comando",
                    "description": "Executa um comando da allowlist",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "cmd": {"type": "string", "description": "Comando a executar"}
                        },
                        "required": ["cmd"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "capturar_tela",
                    "description": "Captura a tela e retorna o caminho da imagem",
                    "parameters": {"type": "object", "properties": {}}
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "ler_arquivo",
                    "description": "Lê o conteúdo de um arquivo",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "caminho": {"type": "string", "description": "Caminho do arquivo"}
                        },
                        "required": ["caminho"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "escrever_arquivo",
                    "description": "Escreve conteúdo em um arquivo",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "caminho": {"type": "string", "description": "Caminho do arquivo"},
                            "conteudo": {"type": "string", "description": "Conteúdo a escrever"}
                        },
                        "required": ["caminho", "conteudo"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "apagar_arquivo",
                    "description": "Apaga um arquivo",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "caminho": {"type": "string", "description": "Caminho do arquivo"}
                        },
                        "required": ["caminho"]
                    }
                }
            },
        ]

    def _extrair_schema_parametros(self, cls_ferramenta) -> Dict[str, Any]:
        """Extrai schema JSON dos parâmetros de uma ferramenta."""
        # Mapeia nome da ferramenta para sua classe de parâmetros
        mapa_params = {
            "abrir_app": "ParametrosAbrirApp",
            "executar_comando": "ParametrosExecutarComando",
            "capturar_tela": "ParametrosCapturarTela",
            "ler_arquivo": "ParametrosLerArquivo",
            "escrever_arquivo": "ParametrosEscreverArquivo",
            "apagar_arquivo": "ParametrosApagarArquivo",
        }

        nome = cls_ferramenta.get_nome()
        params_class_name = mapa_params.get(nome)

        if not params_class_name:
            # Fallback genérico
            return {"type": "object", "properties": {}}

        # Importa a classe de parâmetros
        try:
            from src.ferramentas.interface import __dict__ as interface_dict
        except ImportError:
            from ferramentas.interface import __dict__ as interface_dict

        params_cls = interface_dict.get(params_class_name)
        if not params_cls:
            return {"type": "object", "properties": {}}

        # Extrai campos do dataclass
        import dataclasses
        props = {}
        required = []

        for field in dataclasses.fields(params_cls):
            field_type = field.type
            field_name = field.name

            # Converte tipo Python para JSON schema
            if hasattr(field_type, '__origin__'):
                # Generic types (Optional, List, etc.)
                from typing import get_origin, get_args
                origin = get_origin(field_type)
                args = get_args(field_type)

                if origin is list or origin == list:
                    props[field_name] = {"type": "array", "items": {"type": "string"}}
                elif origin is dict:
                    props[field_name] = {"type": "object"}
                elif args and type(None) in args:
                    # Optional[T] -> nullable
                    non_none = [a for a in args if a is not type(None)]
                    if non_none:
                        inner_type = non_none[0]
                        if inner_type == str:
                            props[field_name] = {"type": "string"}
                        elif inner_type == int:
                            props[field_name] = {"type": "integer"}
                        elif inner_type == bool:
                            props[field_name] = {"type": "boolean"}
                        else:
                            props[field_name] = {"type": "string"}
                    else:
                        props[field_name] = {"type": "string"}
                else:
                    props[field_name] = {"type": "string"}
            elif field_type == str:
                props[field_name] = {"type": "string"}
            elif field_type == int:
                props[field_name] = {"type": "integer"}
            elif field_type == bool:
                props[field_name] = {"type": "boolean"}
            elif field_type == float:
                props[field_name] = {"type": "number"}
            else:
                props[field_name] = {"type": "string"}

            # Verifica se é obrigatório (sem default)
            if field.default == dataclasses.MISSING and field.default_factory == dataclasses.MISSING:
                required.append(field_name)

        return {
            "type": "object",
            "properties": props,
            "required": required
        }

    def _chamar_api(
        self,
        mensagens: List[Dict[str, Any]],
        tarefa: str = "chat_principal",
        tools: Optional[List[Dict]] = None
    ) -> RespostaAPI:
        """Chama a API NVIDIA com function calling."""
        client = self._obter_client()
        system_prompt = self._carregar_system_prompt()
        config = obter_config_tarefa(tarefa)

        # Prepara mensagens com system prompt
        mensagens_com_system = [{"role": "system", "content": system_prompt}] + mensagens

        response = client.chat.completions.create(
            model=config.modelo.value,
            max_tokens=config.max_tokens,
            temperature=config.temperatura,
            top_p=config.top_p,
            frequency_penalty=config.frequency_penalty,
            presence_penalty=config.presence_penalty,
            messages=mensagens_com_system,
            tools=tools if (tools and config.suporta_tool_use) else None,
            tool_choice="auto" if (tools and config.suporta_tool_use) else None,
        )

        # Processa resposta (formato OpenAI)
        texto = ""
        tool_calls = []

        choice = response.choices[0]
        if choice.message.content:
            texto = self._sanitizar_texto(choice.message.content)

        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                tool_calls.append({
                    "id": tc.id,
                    "name": tc.function.name,
                    "input": json.loads(tc.function.arguments) if tc.function.arguments else {}
                })

        return RespostaAPI(
            texto=texto,
            tool_calls=tool_calls,
            stop_reason=choice.finish_reason or "stop"
        )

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

    def processar_mensagem(self, mensagem_usuario: str) -> str:
        """
        Processa uma mensagem do usuário e retorna a resposta da Mel.

        Fluxo:
        1. Emite 'pensando'
        2. Adiciona mensagem ao histórico
        3. Chama API NVIDIA (modelo principal com tool use)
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
            # Loop de tool use (máximo 5 iterações)
            max_iteracoes = 5
            resposta_final = ""
            tools = self._obter_tools_schema()

            for _ in range(max_iteracoes):
                resposta = self._chamar_api(mensagens_api, "chat_principal", tools)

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