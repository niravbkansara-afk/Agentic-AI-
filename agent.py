# ============ 1. IMPORTS ============
import os
import json
import sys
from dotenv import load_dotenv
from groq import Groq
from tools import calculator, get_exchange_rate

# ============ 2. CONNECT TO GROQ ============
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-120b"

# ============ 3. THE RULEBOOK (system prompt) ============
SYSTEM = """You are a helpful assistant with two tools.
Rules:
1. Use the calculator for ANY arithmetic (add, subtract, multiply, divide, %, GST). Never do maths in your head.
2. Use get_exchange_rate ONLY for currency conversion questions.
3. If no tool is needed (greetings, general knowledge, jokes, explanations), answer directly without any tool.
4. If a tool returns an error, explain the problem politely to the user. Do not invent numbers.
5. Keep the final answer short and clear."""

# ============ 4. THE TOOL MENU (what the LLM reads) ============
tools = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": (
                "Calculates exact maths. Use it for ANY arithmetic: "
                "add, subtract, multiply, divide, percentages, GST. "
                "Example: 18% GST on 2450 -> '2450 * 1.18'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "A maths expression using only numbers and + - * / ( ). Example: '2450 * 1.18'",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_exchange_rate",
            "description": (
                "Gets the exchange rate between two currencies. "
                "Use it ONLY for currency conversion questions. "
                "Supported: INR, USD, EUR, GBP, AED. "
                "Returns how much 1 unit of from_currency is worth in to_currency."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "from_currency": {
                        "type": "string",
                        "description": "Currency code to convert from, e.g. 'INR'",
                    },
                    "to_currency": {
                        "type": "string",
                        "description": "Currency code to convert to, e.g. 'USD'",
                    },
                },
                "required": ["from_currency", "to_currency"],
            },
        },
    },
]

# ============ 5. THE PHONEBOOK (name -> real function) ============
TOOL_FUNCTIONS = {
    "calculator": calculator,
    "get_exchange_rate": get_exchange_rate,
}

# ============ 6. SAFE TOOL RUNNER (handles tool errors) ============
def run_tool(name, arguments_text):
    # Check 1: does this tool exist in our phonebook?
    if name not in TOOL_FUNCTIONS:
        return {"error": f"Unknown tool: {name}"}

    # Check 2: the LLM sends inputs as TEXT -> turn it into a dictionary
    try:
        args = json.loads(arguments_text)
    except json.JSONDecodeError:
        return {"error": "The tool inputs were not valid."}

    # Check 3: run the tool, but never let it crash the program
    try:
        return TOOL_FUNCTIONS[name](**args)
    except Exception as e:
        return {"error": f"The tool failed: {e}"}


# ============ 7. THE AGENT LOOP ============
def run_agent(question, max_steps=5):
    print("\n" + "=" * 60)
    print("USER QUESTION:", question)
    print("=" * 60)

    # Start the diary: rulebook + question
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]

    for step in range(1, max_steps + 1):          # GUARDRAIL: step limit
        print(f"\n--- Step {step} of {max_steps} ---")

        # THINK: send the whole diary + menu to the LLM
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
        except Exception as e:
            print("ERROR  : Could not talk to Groq:", e)
            return "Stopped: LLM error."

        msg = response.choices[0].message

        # CASE A: no tool needed -> final answer -> CLEAN STOP
        if not msg.tool_calls:
            print("THINK  : No tool needed. I can answer now.")
            print("ANSWER :", msg.content)
            return msg.content

        # CASE B: LLM wants tool(s) -> write its request in the diary
        tool_requests = []
        for call in msg.tool_calls:
            tool_requests.append({
                "id": call.id,
                "type": "function",
                "function": {
                    "name": call.function.name,
                    "arguments": call.function.arguments,
                },
            })
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": tool_requests,
        })

        # ACT + OBSERVE for each tool the LLM asked for
        for call in msg.tool_calls:
            name = call.function.name
            print(f"THINK  : I need the '{name}' tool.")
            print(f"ACT    : {name}({call.function.arguments})")

            result = run_tool(name, call.function.arguments)
            print("OBSERVE:", result)

            # Write the result in the diary so the LLM can read it next step
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            })

    # If we get here, the loop ran out of steps
    print(f"\nSTOPPED: reached the step limit ({max_steps}).")
    return "Stopped: too many steps."

# ============ 8. RUN ============
if __name__ == "__main__":
    if len(sys.argv) > 1:
        # You typed a question: python agent.py "your question"
        question = " ".join(sys.argv[1:])
        run_agent(question)
    else:
        # No question typed: run all demo questions
        run_agent("What is 245 * 18?")
        run_agent("Convert 1000 INR to USD")
        run_agent("What is 18% GST on 2450 rupees, and how much is the total in US dollars?")
        run_agent("Tell me a joke")
        run_agent("What is an AI agent? Answer in one line.")
        run_agent("What is 100 divided by 0?")
        run_agent("Convert 500 INR to JPY")
        run_agent("What is 18% GST on 2450 rupees, in US dollars?", max_steps=1)
