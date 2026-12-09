# Day 2 Notes: Prompt Engineering and Tool Calling

These are my notes from Day 2 of the Agentic AI training. The topic was how to write better prompts, and how to let an LLM use tools through tool calling (also called function calling).

## What is prompt engineering?

Prompt engineering means writing the instructions to an LLM carefully so that it gives the answer I actually want. The model only knows what is in the prompt, so a vague prompt gives a vague answer and a clear prompt gives a clear answer.

A good prompt usually has four parts:
- Role: who the model should act as, for example "You are a customer support assistant".
- Task: exactly what it should do.
- Context: the background information it needs.
- Output format: how the answer should look, for example "answer in 3 bullet points" or "reply in JSON".

## Zero-shot, one-shot and few-shot prompting

- Zero-shot prompting: I give only the instruction, with no examples. Example: "Classify this review as positive or negative."
- One-shot prompting: I give one example of the input and the expected output before the real question.
- Few-shot prompting: I give two or more examples. The model copies the pattern of the examples. Few-shot prompting is useful when I need a fixed format or a specific style, because showing is often clearer than explaining.

## Chain-of-thought prompting

Chain-of-thought prompting means asking the model to think step by step before giving the final answer. It helps with maths, logic and multi-step problems, because the model works through the steps instead of jumping to an answer. Some newer models, called reasoning models, do this thinking internally. The model openai/gpt-oss-20b is a reasoning model, and its hidden thinking also counts as completion tokens.

## Structured output

Sometimes my code needs to read the model's answer automatically. In that case I ask the model to reply in a fixed format such as JSON, and I describe the exact fields I need. Structured output makes the answer easy for a program to use, for example to save it in a table.

## What is tool calling?

An LLM on its own can only produce text. It cannot check today's exchange rate, search a database or do perfectly accurate maths. Tool calling solves this. I describe some tools (Python functions) to the model, and the model can ask my code to run one of them when it needs to.

Important: the model never runs the tool itself. The model only replies with the name of the tool and the arguments it wants. My code runs the actual Python function and sends the result back to the model.

## How a tool is described to the model

Each tool is described with:
- a name, for example get_exchange_rate
- a description that explains when to use it
- the parameters it needs, written as a JSON schema, for example from_currency and to_currency

The description is very important, because the model decides which tool to use only by reading the descriptions.

## The tool calling flow, step by step

1. My app sends the user's question to the model, together with the list of tool descriptions.
2. The model decides whether a tool is needed. If yes, it replies with a tool call (tool name plus arguments) instead of a normal answer.
3. My code reads the tool call, runs the matching Python function, and gets the result.
4. My code sends the result back to the model as a message with the role "tool".
5. The model uses the tool result to write the final answer for the user.

So tool calling needs at least two calls to the model: one to decide on the tool, and one to write the final answer with the result.

## Why tool calling matters

Tool calling turns an LLM from something that only talks into something that can take actions and use live, accurate data. It is the main building block of AI agents, which I studied on Day 3.
