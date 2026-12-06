# Day 2 Assignment: Three prompts, one tool call, one comparison

**Author:** Nirav Kansara
**API:** Groq (`openai/gpt-oss-120b`) · **Language:** Python

## What this project does
1. **Prompt engineering:** 3 tasks (Summarise, Classify, Extract), each written as a **basic** prompt and a **structured** prompt
2. **Side-by-side comparison** of the outputs (saved in `comparison_groq.csv`)
3. **Tool calling:** the model decides to call a Python function (`get_order_status`), the code runs it, and the model answers with the result

## Files
| File | What it is |
|---|---|
| `day2_groq.py` | Main code (prompts + comparison + tool calling) |
| `comparison_groq.csv` | Side-by-side output of basic vs structured prompts |
| `output.txt` | Full terminal output from running the code |
| `requirements.txt` | Libraries needed |

## How to run
```
pip install -r requirements.txt
```
Create a `.env` file with your key (this file is not uploaded, for security):
```
GROQ_API_KEY=your_key_here
```
Then run:
```
python day2_groq.py
```

## Results (short version)
**Task 2 (Classify): basic vs structured**

| Ticket | Basic prompt | Structured prompt |
|---|---|---|
| Charged twice | "Billing – Duplicate Charge / Refund Request" | `{"category": "Billing", "priority": "High"}` |
| Parcel 5 days late | "Shipping / Delivery – Late Parcel" | `{"category": "Delivery", "priority": "Medium"}` |

The basic answers use a different style each time and have no priority. The structured answers always use the same fields and allowed labels.

**Tool calling**
```
USER:     Where is my order ORD-102?
MODEL:    wants get_order_status({'order_id': 'ORD-102'})
FUNCTION: {'status': 'Out for delivery', 'date': '2026-12-03'}
ANSWER:   Your order ORD-102 is out for delivery and should arrive today.
```
For "Write a thank-you message", the model decided by itself that no tool was needed.

## Explanation
**Why the structured prompt wins**
A basic prompt is like telling a new staff member "make a sales report". They do it in their own way. A structured prompt is like saying "make a report with 3 columns: Product, Quantity, Amount". It gives the AI a **role**, clear **rules** and a fixed **format**, so the answers are clear, the same every time, and a program can read them.

**How the tool flow works**
The AI doesn't know our order data and can't run code, so we give it a tool description.
1. The user asks a question, and the AI decides it needs the tool.
2. The AI returns the function name and arguments.
3. The Python code runs the function and gets the result.
4. The result is sent back, and the AI writes the final answer.

The AI only *asks*. The Python code does the real work.

## What I learned
- The model name is just a setting. When `llama-3.3-70b-versatile` was not available, changing one line fixed it.
- A structured prompt is only as good as its rules. Ticket 3 ("change delivery address") was labelled Delivery/Medium because the prompt didn't define what each category means, so the fix is clearer rules.
