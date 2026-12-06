# Day 3 – Agent That Decides When to Use a Tool

A simple AI agent built with **Python + Groq LLM**.
It reads the user's question and **decides by itself** whether to use a tool or answer directly.

## Tools

| Tool | What it does | Example |
|---|---|---|
| `calculator` | Exact maths (add, subtract, multiply, divide, GST) | `2450 * 1.18` → 2891.0 |
| `get_exchange_rate` | Currency rate between INR, USD, EUR, GBP, AED (example rates, not live) | INR → USD = 0.012 |

## How it works (Think → Act → Observe loop)

```
User question
     ↓
THINK   → LLM reads the question + tool menu + rules, then decides
     ↓
 Needs a tool?
   ├── NO  → ANSWER directly → STOP
   └── YES → ACT: run the tool in Python
                 ↓
            OBSERVE: send the tool result back to the LLM
                 ↓
            Loop again (max 5 steps)
```

1. **THINK** – The question, the system prompt (rules) and the tool menu are sent to the LLM. It decides: tool or no tool.
2. **ACT** – If it asks for a tool, Python looks the name up in `TOOL_FUNCTIONS` and runs the real function.
3. **OBSERVE** – The result is added to the conversation, and the LLM reads it in the next step.
4. The loop repeats until the LLM gives a final answer.

## How the agent decides
- **Tool descriptions** – each tool has a clear description of when to use it.
- **System prompt rules** – use the calculator for ANY arithmetic, the exchange tool ONLY for currency, and no tool for general questions.
- **`tool_choice="auto"`** – the LLM chooses by itself.

## Safety features
- **Step limit** – maximum 5 steps, so the agent can never loop forever. It stops cleanly with `"Stopped: too many steps."`
- **Tool error handling** – `run_tool()` checks for an unknown tool name, invalid inputs and tool crashes. Errors are returned as `{"error": ...}` instead of crashing, so the LLM can explain the problem politely.
- **Safe calculator** – only numbers and `+ - * / ( )` are allowed before `eval` runs.
- **API key** – stored in `.env`, which is excluded from GitHub by `.gitignore`.

## Project structure
```
tools.py          → the two tool functions (no AI)
agent.py          → Groq connection, rules, tool menu, agent loop
requirements.txt  → libraries needed
Screenshot/       → execution screenshots
```

## How to run
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Create a `.env` file:
```
GROQ_API_KEY=your_key_here
```
Run all demo questions:
```bash
python agent.py
```
Or ask one question:
```bash
python agent.py "What is 245 * 18?"
```

Model used: `YOUR_MODEL_NAME` (Groq)

## Execution screenshots

### Path 1 – Tool needed
**Calculator**
![Calculator](<Screenshot/Calculator.png>)

**Exchange rate**
![Exchange rate](<Screenshot/Exchange Rate.png>)

**Multi-step (two tools, one after another)**
![Multi-step](<Screenshot/Multistep.png>)

### Path 2 – No tool needed
**Joke**
![No tool joke](<Screenshot/No Tool joke.png>)

**General question**
![No tool question](<Screenshot/No Tool Question.png>)

### Tool error handling
**Divide by zero**
![Divide by zero](<Screenshot/Error Divide Zero.png>)

**Unknown currency**
![Unknown currency](<Screenshot/Error Unknown Currency.png>)

### Step limit (clean stop)
![Step limit](<Screenshot/steplimit.png>)