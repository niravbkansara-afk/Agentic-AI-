"""
Day 2 Assignment (Groq). Run in VS Code:  python day2_groq.py
"""
# %% [markdown]
# # Day 2 Assignment (Groq version)
# **Three prompts, one tool call, one comparison**
#
# What you will learn, step by step:
# 1. **Step 1:** Connect to the AI model
# 2. **Step 2:** Write prompts for 3 tasks (Summarise, Classify, Extract), each as a **basic** and a **structured** prompt
# 3. **Step 3:** Compare the outputs side by side
# 4. **Step 4:** Tool calling, where the model asks to use our Python function
#
# Model used: `llama-3.3-70b-versatile`

# %% [markdown]
# ## Step 1: Connect to Groq
# Your key is stored in a file called `.env`, so it never appears in your code.

# %%
import os, json
import pandas as pd
from dotenv import load_dotenv
from groq import Groq

load_dotenv()                                        # reads GROQ_API_KEY from the .env file
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-120b"

# %%
# ask() sends a prompt and returns the answer as text.
# system = the ROLE and behaviour. user = the actual request.
def ask(prompt, system=None):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = client.chat.completions.create(model=MODEL, messages=messages, temperature=0)
    return response.choices[0].message.content

print(ask("Say hello in 5 words."))   # if you see a reply, the connection works

# %% [markdown]
# ## Step 2: Prompts
# A **basic prompt** gives only the task, for example "Summarise this."
# A **structured prompt** has 4 parts:
#
# | Part | Meaning |
# |---|---|
# | **Role** | Who the AI should act as |
# | **Task** | What exactly to do |
# | **Rules** | Limits, so the AI doesn't guess |
# | **Format** | The exact shape of the answer |

# %%
# ---------- TASK 1: SUMMARISE ----------
review = """
I ordered a mixer grinder last week. Delivery came one day late and the box was a little damaged,
but the product works perfectly. It is powerful, grinds idli batter smoothly and is not too noisy.
The only problem is the lid is a bit tight to open. Customer care was polite when I called about
the delay. Overall I am happy and would buy from this brand again.
"""

basic_1 = "Summarise this review: " + review

system_1 = "You are a product analyst who writes short review summaries for a busy manager."   # ROLE
structured_1 = f"""Summarise the customer review below.

Rules:
- Use only information from the review. Do not add anything.
- Keep it short.

Give the answer in exactly this format:
Overall feeling: <Positive / Negative / Mixed>
Good points: <max 3 bullet points>
Problems: <max 3 bullet points>
One-line summary: <max 20 words>

Review:
{review}
"""

# %%
# ---------- TASK 2: CLASSIFY ----------
tickets = [
    "I was charged twice for my order. Please refund one payment!",
    "My parcel is 5 days late and nobody is replying to my emails.",
    "How do I change my delivery address?",
]

basic_2 = "Classify this ticket: {ticket}"

system_2 = "You are a customer support assistant who sorts tickets for the support team."     # ROLE
structured_2 = """Classify the support ticket below.

Rules:
- category must be ONE of: Billing, Delivery, Account, Other
- priority must be ONE of: High, Medium, Low
  (High = customer lost money, Medium = order problem, Low = simple question)

Reply with ONLY this JSON and nothing else:
{{"category": "...", "priority": "...", "reason": "short reason"}}

Ticket: {ticket}
"""

# %%
# ---------- TASK 3: EXTRACT ----------
email = """
Hello, please find our invoice INV-2045 dated 25 November 2026 from Sri Balaji Traders.
Items: 20 boxes of A4 paper at Rs 250 each, and 5 printer cartridges at Rs 900 each.
Total amount: Rs 9,500. Please pay within 15 days.
"""

basic_3 = "Extract the details from this email: " + email

system_3 = "You are a data-entry assistant who turns invoices into clean data for an accounts team."  # ROLE
structured_3 = f"""Extract the invoice details from the email below.

Rules:
- Use only information in the email. If something is missing, write null.
- Date must be in YYYY-MM-DD format.
- Numbers must be plain numbers (no "Rs", no commas).

Reply with ONLY this JSON and nothing else:
{{
  "invoice_number": "...",
  "vendor": "...",
  "date": "YYYY-MM-DD",
  "items": [{{"name": "...", "quantity": 0, "price_each": 0}}],
  "total": 0,
  "payment_days": 0
}}

Email:
{email}
"""

# %% [markdown]
# ## Step 3: Run both prompts and compare
# `is_valid_json()` checks whether a program can read the answer.
# This is the main proof that the structured prompt is better for Tasks 2 and 3.

# %%
def is_valid_json(text):
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        json.loads(text)
        return True
    except Exception:
        return False

results = []

def compare(task_name, basic_prompt, structured_prompt, system_prompt):
    basic_answer = ask(basic_prompt)                          # no role, no rules
    structured_answer = ask(structured_prompt, system_prompt) # role + rules + format
    print("=" * 70)
    print(task_name)
    print("-" * 30, "BASIC", "-" * 30)
    print(basic_answer)
    print("-" * 28, "STRUCTURED", "-" * 28)
    print(structured_answer)
    results.append({
        "Task": task_name,
        "Basic output": basic_answer,
        "Structured output": structured_answer,
        "Basic words": len(basic_answer.split()),
        "Structured words": len(structured_answer.split()),
        "Basic is JSON?": is_valid_json(basic_answer),
        "Structured is JSON?": is_valid_json(structured_answer),
    })

# %%
compare("Task 1 - Summarise", basic_1, structured_1, system_1)

# %%
for i, t in enumerate(tickets, start=1):
    compare(f"Task 2 - Classify ticket {i}", basic_2.format(ticket=t), structured_2.format(ticket=t), system_2)

# %%
compare("Task 3 - Extract", basic_3, structured_3, system_3)

# %%
# Side-by-side comparison table -> also saved as a CSV file you can open in Excel and submit
table = pd.DataFrame(results)
table.to_csv("comparison_groq.csv", index=False)
print("Saved comparison_groq.csv")
print(table[['Task', 'Basic words', 'Structured words', 'Basic is JSON?', 'Structured is JSON?']])

# %% [markdown]
# ## Step 4: Tool calling
# The AI **cannot run code** and **does not know our order data**.
# So we give it a "menu" with one Python function. The flow is:
#
# 1. We send the question and the menu to the model.
# 2. The model **decides**: answer directly, OR say "please call `get_order_status('ORD-102')`".
# 3. **Our code** runs the function.
# 4. We send the result back, and the model writes the final answer.

# %%
# A) The real Python function. A small dictionary acts as our "database".
ORDERS = {
    "ORD-101": {"item": "Mixer grinder", "status": "Delivered", "date": "2026-11-28"},
    "ORD-102": {"item": "A4 paper (20 boxes)", "status": "Out for delivery", "date": "2026-12-03"},
}

def get_order_status(order_id):
    order_id = order_id.strip().upper()
    if order_id in ORDERS:
        return {"order_id": order_id, **ORDERS[order_id]}
    return {"order_id": order_id, "error": "Order not found"}

available_functions = {"get_order_status": get_order_status}   # name -> real function

print(get_order_status("ord-102"))   # test the function alone first

# %%
# B) Describe the function to the model (the "menu card")
tools = [{
    "type": "function",
    "function": {
        "name": "get_order_status",
        "description": "Get the delivery status of a customer's order using its order ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID, for example ORD-102"}
            },
            "required": ["order_id"],
        },
    },
}]

# %%
# C) The tool loop
def run_with_tool(question):
    print("\n👤 USER:", question)
    messages = [
        {"role": "system", "content": "You are a support assistant. Use the tool to check orders. Never guess."},
        {"role": "user", "content": question},
    ]

    # CALL 1: the model decides whether it needs the tool
    response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, tool_choice="auto")
    reply = response.choices[0].message

    if not reply.tool_calls:
        print("🤖 Model decided: no tool needed")
        print("🤖 ANSWER:", reply.content)
        return

    # Save the model's tool request in the chat history
    messages.append({
        "role": "assistant",
        "content": reply.content or "",
        "tool_calls": [{"id": c.id, "type": "function",
                        "function": {"name": c.function.name, "arguments": c.function.arguments}}
                       for c in reply.tool_calls],
    })

    for call in reply.tool_calls:
        args = json.loads(call.function.arguments)   # Groq sends arguments as a JSON TEXT -> convert to dict
        print(f"🛠️  Model wants: {call.function.name}({args})")
        result = available_functions[call.function.name](**args)    # WE run the real function
        print("📦 Function result:", result)
        messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    # CALL 2: the model reads the result and writes the final answer
    final = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
    print("🤖 ANSWER:", final.choices[0].message.content)

# %%
# Test 1: needs the tool
run_with_tool("Where is my order ORD-102?")

# Test 2: needs the tool, but the order does not exist
run_with_tool("Please check order ORD-999")

# Test 3: does NOT need the tool. This shows the MODEL decides, not our code.
run_with_tool("Write a one-line thank-you message for fast delivery.")

# %% [markdown]
# ## Explanation
# **Why the structured prompt wins**
# - The **role** tells the AI whose point of view to take, which sets the right tone and focus.
# - **Rules** stop the AI from guessing. It uses only the given text, fixed categories and word limits.
# - A **fixed format** makes the answer the same shape every time. For Tasks 2 and 3 it is valid JSON, so a program can read it directly. The basic prompt gives free text that changes every run.
# - **Missing data** is handled clearly (`null`) instead of the AI making something up.
#
# **How the tool flow works**
# 1. We write a normal Python function and describe it to the model (name, description, parameters).
# 2. We send the question and the tool description. The model **decides** whether it needs the tool.
# 3. If it does, it returns the function name and arguments. **Our code** reads the arguments and runs the function.
# 4. We send the result back, and the model writes the final answer in plain language.
# 5. The model never runs code itself. It only asks, and our program stays in control.
