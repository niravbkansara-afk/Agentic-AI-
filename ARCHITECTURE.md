# Architecture

## Request → Model → Response flow

```mermaid
flowchart LR
    U([👤 User]) -->|1. types a question| UI["🖥️ UI<br/>Streamlit · app.py"]
    UI -->|2. question + chat history| BE["⚙️ Backend<br/>llm_client.ask_llm()"]
    BE -->|3. build prompt| P["📝 Prompt<br/>system prompt<br/>+ last 10 messages<br/>+ new question"]
    P -->|4. HTTPS POST + API key from .env| API["☁️ Groq LLM API<br/>/chat/completions"]
    API -->|5. runs model| M["🧠 LLM<br/>openai/gpt-oss-20b"]
    M -->|6. JSON: answer + token usage| RH["🔍 Response handling<br/>extract text · read usage · catch errors"]
    RH -->|7. LLMResult| UI
    UI -->|8. show answer + token counts<br/>save to session history| U
```

## Sequence view

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit UI (app.py)
    participant BE as Backend (llm_client.py)
    participant API as Groq API
    User->>UI: Types question
    UI->>BE: ask_llm(history, question)
    BE->>BE: build_messages() → system + history + question
    BE->>API: chat.completions.create(model, messages)
    API-->>BE: choices[0].message.content + usage
    BE->>BE: Wrap in LLMResult (or error)
    BE-->>UI: LLMResult
    UI->>UI: Save to session_state, update token totals
    UI-->>User: Show answer + tokens
```

## Components

| Hop | Component | File | Responsibility |
|---|---|---|---|
| UI | Streamlit chat page | `app.py` | Takes input, shows messages, keeps history in `st.session_state`, shows token usage |
| Backend | `ask_llm()` | `llm_client.py` | Single entry point between UI and the API |
| Prompt | `build_messages()` | `llm_client.py` | Adds system prompt + trimmed history + new question |
| LLM API | Groq `chat.completions` | external | Runs the model, returns answer + token usage |
| Response handling | inside `ask_llm()` | `llm_client.py` | Extracts text and token counts, converts any error into a friendly message |
| Config | `.env` (from `.env.example`) | local only | Holds the API key and model name, never committed |
