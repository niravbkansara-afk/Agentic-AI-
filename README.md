# 💬 Simple LLM Chatbot (Groq + Streamlit)

A basic LLM application: a chat web page built with **Streamlit** that sends your questions to an LLM through the **Groq API** and shows the answer along with the **token usage** for each call.

- 📐 Architecture diagram: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- 📝 Step-by-step explanation, design choices and token usage: [docs/EXPLANATION.md](docs/EXPLANATION.md)

## How it works (short version)

```mermaid
flowchart LR
    U([User]) --> UI[Streamlit UI] --> BE[Backend: build prompt] --> API[Groq LLM API] --> RH[Response handling] --> UI --> U
```

## Project structure

```
.
├── app.py              # UI — Streamlit chat page
├── llm_client.py       # Backend — prompt building, API call, response handling
├── requirements.txt    # Python packages
├── .env.example        # Template for your API key (copy to .env)
├── .gitignore          # Keeps .env and junk out of Git
└── docs/
    ├── ARCHITECTURE.md
    └── EXPLANATION.md
```

## Setup

**1. Get a free Groq API key**
Sign up at [console.groq.com](https://console.groq.com) → **API Keys** → **Create API Key**. Copy it.

**2. Clone the repo**
```bash
git clone https://github.com/<your-username>/groq-chatbot.git
cd groq-chatbot
```

**3. Create a virtual environment and install packages**
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

**4. Add your API key**
```bash
# Windows:
copy .env.example .env
# Mac/Linux:
cp .env.example .env
```
Open `.env` and replace `your_groq_api_key_here` with your real key.

**5. Run the app**
```bash
streamlit run app.py
```
Your browser opens at `http://localhost:8501`. Ask a question!

## Tech stack

| Layer | Tool |
|---|---|
| UI | Streamlit |
| Backend | Python 3.10+ |
| LLM API | Groq (`openai/gpt-oss-20b`) |
| Config | python-dotenv |

## Security note

Your real API key lives only in `.env`, which is listed in `.gitignore` and **never committed**. Only `.env.example` (with a placeholder) is in the repo.
