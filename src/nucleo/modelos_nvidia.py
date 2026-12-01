"""
Configuração de modelos NVIDIA (NIM/NGC) via API OpenAI-compatível.

Modelos recomendados por tarefa:
- Chat/Conversação: Nemotron 3 Ultra / Llama 3.1 Nemotron 70B
- Tool Use/Function Calling: Nemotron 3 Ultra (suporta function calling)
- Raciocínio/Planejamento: Nemotron 3 Ultra
- Código: Nemotron 3 Ultra / CodeLlama 70B
- Classificação/Intenção: Modelo menor (Mistral NeMo 12B)
- Embeddings: NV-Embed-QA
"""
import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional


class ModeloNVIDIA(str, Enum):
    """Modelos NVIDIA disponíveis via NIM/API (atualizados conforme API integrate.api.nvidia.com)."""

    # Modelos principais (chat + tool use + raciocínio)
    NEMOTRON_3_ULTRA = "nvidia/nemotron-3-ultra-550b-a55b"          # Topo de linha - raciocínio complexo
    NEMOTRON_3_NANO = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning" # Médio - multimodal + raciocínio
    NEMOTRON_3_5_LIGHTNING = "nvidia/nemotron-3.5-lightning-30b-a3b"  # Rápido - chat geral

    # Modelos de código
    NEMOTRON_3_5_BOLT = "nvidia/nemotron-3.5-bolt-e4b"               # Código/raciocínio

    # Modelos parceiros (via NVIDIA)
    MISTRAL_LARGE = "mistralai/mistral-large-4-1t-a52b"              # Chat geral forte
    GEMMA_3_12B = "google/gemma-3-12b-it"                            # Leve, rápido

    # Embeddings
    NV_EMBED_QA = "nvidia/nv-embedqa-mistral-7b-v2"                  # QA embeddings
    NV_EMBED_V2 = "nvidia/nemotron-3.5-embed-8b"                     # Embeddings v2
    ARCTIC_EMBED = "snowflake/arctic-embed-l"                        # Embeddings grande


@dataclass
class ConfigModelo:
    """Configuração de um modelo para uma tarefa específica."""
    modelo: ModeloNVIDIA
    max_tokens: int
    temperatura: float
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    suporta_tool_use: bool = True
    descricao: str = ""


# Configuração padrão por tarefa
CONFIG_POR_TAREFA: Dict[str, ConfigModelo] = {
    # Conversa principal da Mel (personalidade, tool use, decisão)
    "chat_principal": ConfigModelo(
        modelo=ModeloNVIDIA.NEMOTRON_3_ULTRA,
        max_tokens=4096,
        temperatura=0.7,
        top_p=0.9,
        suporta_tool_use=True,
        descricao="Chat principal da Mel - personalidade + tool use + decisões"
    ),

    # Classificação de intenção (rápido, determinístico)
    "classificacao_intencao": ConfigModelo(
        modelo=ModeloNVIDIA.GEMMA_3_12B,
        max_tokens=512,
        temperatura=0.1,
        top_p=0.5,
        suporta_tool_use=False,
        descricao="Classificação rápida de intenção do usuário"
    ),

    # Extração de parâmetros para ferramentas
    "extracao_parametros": ConfigModelo(
        modelo=ModeloNVIDIA.GEMMA_3_12B,
        max_tokens=1024,
        temperatura=0.2,
        top_p=0.7,
        suporta_tool_use=False,
        descricao="Extração estruturada de parâmetros para ferramentas"
    ),

    # Resumo de contexto/histórico
    "resumo_contexto": ConfigModelo(
        modelo=ModeloNVIDIA.GEMMA_3_12B,
        max_tokens=1024,
        temperatura=0.3,
        top_p=0.8,
        suporta_tool_use=False,
        descricao="Resumo de conversa longa para contexto"
    ),

    # Geração de código/comandos
    "geracao_codigo": ConfigModelo(
        modelo=ModeloNVIDIA.NEMOTRON_3_5_BOLT,
        max_tokens=2048,
        temperatura=0.2,
        top_p=0.9,
        suporta_tool_use=False,
        descricao="Geração de comandos/scripts Python/PowerShell"
    ),

    # Análise de segurança/confirmação
    "analise_seguranca": ConfigModelo(
        modelo=ModeloNVIDIA.NEMOTRON_3_ULTRA,
        max_tokens=1024,
        temperatura=0.1,
        top_p=0.5,
        suporta_tool_use=False,
        descricao="Análise de risco para ações destrutivas"
    ),

    # Embeddings para RAG/memória
    "embeddings": ConfigModelo(
        modelo=ModeloNVIDIA.NV_EMBED_QA,
        max_tokens=512,
        temperatura=0.0,
        suporta_tool_use=False,
        descricao="Embeddings para busca semântica/memória"
    ),
}


# Configuração da API NVIDIA
class ConfigAPI_NVIDIA:
    """Configuração central da API NVIDIA."""

    # Base URL - NVIDIA NIM (local) ou NGC (cloud)
    # Para NIM local: "http://localhost:8000/v1"
    # Para NGC Cloud: "https://integrate.api.nvidia.com/v1"
    BASE_URL: str = os.environ.get(
        "NVIDIA_API_BASE",
        "https://integrate.api.nvidia.com/v1"
    )

    # API Key (NGC Personal Key ou NIM local)
    API_KEY: str = os.environ.get("NVIDIA_API_KEY", "")

    # Headers extras
    EXTRA_HEADERS: Dict[str, str] = {
        "HTTP-Referer": "https://github.com/jcbc03/mel-ferramentas",
        "X-Title": "Mel Assistente Virtual",
    }

    # Timeout
    TIMEOUT_SEGUNDOS: int = 60

    # Retry
    MAX_RETRIES: int = 3

    @classmethod
    def validar(cls) -> bool:
        """Valida se configuração está pronta."""
        return bool(cls.API_KEY and cls.BASE_URL)


def obter_config_tarefa(tarefa: str) -> ConfigModelo:
    """Obtém configuração do modelo para uma tarefa."""
    return CONFIG_POR_TAREFA.get(tarefa, CONFIG_POR_TAREFA["chat_principal"])


def listar_modelos_disponiveis() -> Dict[str, ConfigModelo]:
    """Lista todos os modelos configurados."""
    return CONFIG_POR_TAREFA.copy()