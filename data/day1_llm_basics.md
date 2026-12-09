# Day 1 Notes: LLM Basics and Calling an LLM API

These are my notes from Day 1 of the Agentic AI training, where I built a simple chatbot that calls an LLM through the Groq API and shows the answer in a Streamlit web page.

## What is an LLM?

An LLM (Large Language Model) is an AI model trained on a very large amount of text. It works by predicting the next token again and again until the answer is complete. It does not look things up on the internet by itself. It answers from patterns it learned during training, which is why it can sometimes sound confident and still be wrong. This is called hallucination.

In my Day 1 project I did not run the model on my laptop. The model runs on Groq's servers, and my app talks to it through an API.

## What is an API?

An API (Application Programming Interface) is a doorway that lets one program talk to another program over the internet. My app sends a request with my question, and Groq sends back a response with the answer.

A simple way to remember it: it is like ordering from a supplier. I send an order in the correct format, the supplier delivers the goods, and they also send a bill. With an LLM API, the order is the prompt, the delivery is the answer, and the bill is counted in tokens.

## API keys and the .env file

An API key is a secret code that proves the request is coming from my account. Groq keys start with "gsk_". Anyone who has my key can use my account, so the key must never be written inside the code and never be uploaded to GitHub.

I stored the key in a file called .env, which stays only on my laptop. The code reads the key from .env using the python-dotenv library. The .env file is listed in .gitignore, so Git never uploads it. I also committed a file called .env.example with a fake placeholder value, so anyone who downloads the project knows which keys they need to fill in.

## Tokens

The model does not read words. It reads small pieces of text called tokens. One token is roughly three quarters of an English word, so 100 words is about 130 tokens.

There are two kinds of tokens in every request:
- Prompt tokens (input): everything my app sends, including the system prompt, the chat history and the new question.
- Completion tokens (output): everything the model writes back.

API limits and API costs are both measured in tokens.

In my Day 1 test I asked three related questions in one chat. The prompt tokens grew from 114 to 188 to 246, and the whole session used 931 tokens in total (548 prompt tokens and 383 completion tokens). The prompt grew because the earlier questions and answers were sent again with every new question.

## Message roles

Every message sent to the chat API has a role that tells the model who is speaking:
- system: instructions from the app builder that set the model's behaviour, for example "be helpful, answer clearly, and say so if you are not sure". The user never sees it.
- user: the questions typed by the person using the app.
- assistant: the model's own earlier answers.

The system message always comes first. The roles let the model rebuild the conversation and understand who said what.

## The API is stateless

The LLM API is stateless. This means it does not remember anything between requests. Every request is treated as completely new, like meeting a stranger each time.

To make the chatbot "remember" the conversation, my app stores the chat history and sends the recent messages again with every request. In my Day 1 app I kept only the last 10 messages, because sending the whole history every time makes the prompt tokens (and the cost) keep growing.

## Temperature and max tokens

Temperature controls how random or creative the answers are. A low temperature such as 0 or 0.2 gives focused, predictable answers. A high temperature such as 1.0 gives more varied and creative answers. In my Day 1 chatbot I used a temperature of 0.7 as a balance.

Max tokens sets the maximum length of the answer. I used max_tokens = 1024 so the model could not write an extremely long reply.

## Errors I learned about

- 401 Unauthorized: the API key is wrong or missing.
- 404 Not Found: the model name does not exist for my account. I got this error when I first used the model llama-3.3-70b-versatile. I fixed it by changing one line in my .env file to the model openai/gpt-oss-20b, without changing any code.
- 429 Too Many Requests: I have hit a rate limit and must wait before sending more requests.

In my app, every API call is inside try/except, so the app shows a clear error message instead of crashing.

## Rate limits on Groq's free tier

Groq's free tier is free but has limits. For the model openai/gpt-oss-20b the limits I saw were 30 requests per minute, 1,000 requests per day, 8,000 tokens per minute and 200,000 tokens per day. When a limit is reached the API returns a 429 error, and the per-minute limits reset within a minute.
