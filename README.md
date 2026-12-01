# Mel

Assistente virtual para Windows em português do Brasil.

O repositório contém o núcleo conversacional, ferramentas, voz local e avatar.
Consulte `PLANO.md` e `AGENTES.md` para o estado das demais partes do projeto.

## Agente com avatar

No Windows, configure `ANTHROPIC_API_KEY` e inicie a conversa com:

```powershell
python -m src.main --chat
```

Esse modo abre a janela animada da Mel junto com o agente. Se o TTS local
(`pyttsx3`) estiver disponível, as respostas são sintetizadas e reproduzidas;
sem ele, o agente continua respondendo por texto e o avatar permanece em espera.
