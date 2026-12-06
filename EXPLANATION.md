# Explanation

## What happens at each step

1. **User input (UI).** The user types a question into the Streamlit chat box (`st.chat_input`). Streamlit reruns `app.py` with the new text.
2. **UI → Backend.** `app.py` doesn't talk to the API itself. It calls `ask_llm(history, question)` in `llm_client.py` and passes the chat history saved in `st.session_state`.
3. **Prompt construction.** An LLM has no memory between calls, so `build_messages()` puts together the whole conversation every time:
   - a **system prompt**, which sets the assistant's behaviour (helpful, concise, honest when unsure)
   - the **last 10 messages** of history, which gives context for follow-up questions
   - the **new user question**
4. **LLM API call.** The Groq Python SDK sends an HTTPS request to Groq's `/chat/completions` endpoint with the model name, the messages, `temperature=0.7` and `max_tokens=1024`. The API key is read from `.env` and is never written in the code.
5. **Model inference.** Groq runs the model (`openai/gpt-oss-20b` by default) and generates the answer token by token.
6. **Response handling.** The API returns JSON. The backend takes out:
   - the answer text from `choices[0].message.content`
   - token counts from `usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`)

   If anything fails (wrong key, no internet, rate limit), the error is caught and returned as a friendly message instead of crashing the app.
7. **Back to the UI.** The answer is displayed, the question and answer are added to the history, and the token counts are added to the sidebar totals.

## Design choices (and why)

| Choice | Why |
|---|---|
| **Groq API** | Free tier, very fast responses, OpenAI-style API, so the code would be almost the same for OpenAI |
| **Streamlit for the UI** | A working chat web page in about 60 lines of Python, with no HTML/JS needed |
| **UI and backend in separate files** | The UI only handles display. All LLM logic sits in one place, so the provider could be swapped without touching the UI |
| **API key in `.env`, `.env.example` committed** | Keeps secrets out of GitHub while showing others which variables they need |
| **History trimmed to the last 10 messages** | The whole history is re-sent on every call, so without a limit prompt tokens (and cost) keep growing |
| **`max_tokens=1024`** | Caps answer length and cost |
| **`temperature=0.7`** | Natural-sounding answers without being too random |
| **Errors returned, not raised** | The user always sees a clear message, and failed turns are not saved into the history |
| **Model name configurable via `.env`** | Models get deprecated, and a different one can be used without editing code |

## Token usage

Token counts come directly from the API's `usage` field and are shown under each answer and in the sidebar.

Real test session (model: `openai/gpt-oss-20b`), three related questions in one chat:

| # | Question | Prompt tokens | Completion tokens | Total |
|---|---|---|---|---|
| 1 | What is an API? Explain in 2 lines | 114 | 98 | 212 |
| 2 | Give me one real-life example of an API | 188 | 80 | 268 |
| 3 | How is it different from a website? | 246 | 205 | 451 |
| **Total** | | **548** | **383** | **931** |

**What the numbers show:**
- **Prompt tokens grow with every question (114 → 188 → 246).** The model has no memory, so the system prompt and all earlier questions and answers are sent again with each call. That's how question 3 understood that "it" meant an API. Memory costs input tokens, which is why the app keeps only the last 10 messages.
- **Even the first short question used 114 prompt tokens.** Most of that is the system prompt and message formatting, which are sent with every call.
- **Completion tokens depend on the answer, not the question.** Question 3 was short but asked for a comparison, so it produced the longest answer (205 tokens).
- **gpt-oss-20b is a reasoning model.** Its hidden "thinking" also counts as completion tokens, but only the final answer is saved into the chat history. That's why the prompt grew by only 74 tokens after a 98-token answer.
- **Cost:** this whole session used 931 tokens and was free on Groq's free tier. On a paid API, cost = input tokens × input price + output tokens × output price.

## Note on model choice

I first used `llama-3.3-70b-versatile`, but the API returned `404 model_not_found` for my account. Because the model name is kept in `.env` (not hard-coded), I switched to `openai/gpt-oss-20b` by changing one line, with no code changes. This showed why configuration belongs outside the code.