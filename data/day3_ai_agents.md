# Day 3 Notes: AI Agents

These are my notes from Day 3 of the Agentic AI training, where I built a simple AI agent with the Groq API that decides by itself when to use a tool.

## What is an AI agent?

An AI agent is an LLM that can decide what to do next, use tools, look at the results and keep going until the task is finished. A normal chatbot answers once. An agent works in a loop: it can take several steps before it gives the final answer.

A simple way to remember it: a chatbot is like someone who answers from memory, while an agent is like an assistant who can also pick up a calculator or make a phone call when needed, and then report back.

## The agent loop

My Day 3 agent follows this loop:
1. Send the user's question and the tool descriptions to the model.
2. If the model replies with a tool call, run that tool in my code.
3. Add the tool result to the conversation with the role "tool".
4. Send the updated conversation back to the model.
5. Repeat until the model gives a normal text answer instead of a tool call.

This pattern is often called Reason and Act (ReAct): the model reasons about what to do, acts by calling a tool, observes the result, and repeats.

## The tools in my Day 3 agent

My agent had two tools:
- A calculator tool, which does exact maths. LLMs can make mistakes with arithmetic, so the agent uses the calculator for any calculation.
- An exchange rate tool, which converts an amount from one currency to another, for example from US dollars to Indian rupees.

For a question like "How many rupees is 250 dollars, plus 18 percent GST?", the agent can first use the exchange rate tool, then use the calculator tool, and then write the final answer. For a simple greeting it uses no tool at all.

## Safety limit: maximum steps

An agent loop needs a maximum number of steps, for example 5. Without a limit, a confused model could keep calling tools forever, which wastes tokens, hits rate limits and never returns an answer. When the limit is reached, the agent stops and tells the user it could not finish.

## Handling tool errors

Tools can fail, for example if the currency code is wrong or the exchange rate service is down. In my agent, tool errors are caught and returned to the model as a message such as "Error: unknown currency". The model can then explain the problem to the user or try again, instead of the whole app crashing.

## Agent vs chatbot vs RAG

- A chatbot answers from what the model already knows.
- An agent can take actions by calling tools in a loop.
- RAG (Retrieval-Augmented Generation), which is the Day 4 topic, gives the model the right pieces of my own documents before it answers, so it can answer questions about information it was never trained on.

All three use the same basic building block: sending messages with roles to an LLM API and handling the response.

## Things I learned while building the agent

- Clear tool descriptions matter more than clever code, because the model chooses tools only from their descriptions.
- Every extra step in the loop is another API call, so agents use more tokens than a simple chatbot.
- Printing each step (which tool was called, with which arguments, and what came back) makes the agent much easier to debug and to explain.
