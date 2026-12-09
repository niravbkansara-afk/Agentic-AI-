# Day 5 Notes: Advanced RAG and Multi-Level Retrieval

These are my notes from Day 5 of the Agentic AI training. The topic was how to improve a basic RAG pipeline and how to prove that the improvement really worked.

## Where basic RAG breaks

Basic RAG uses one chunk size and one vector search, and it has three weak spots:
- Missed retrieval: the right chunk exists but is not in the top-k, often because the question uses exact terms, codes or IDs that embeddings blur.
- Broken context: a chunk cuts an idea in half or loses its surroundings.
- Noisy prompts: irrelevant chunks distract the model and invite guesses.

The fixes are hybrid search for missed retrieval, smarter chunks with parent context for broken context, and reranking for noisy prompts.

## The upgraded pipeline

Before search, we index smarter: parse documents while keeping headings and tables, chunk them into small chunks linked to their parent sections, tag each chunk with metadata such as source, date, type and access level, and build both a vector index and a keyword index.

At query time: rewrite the question (clean it up or split a multi-part question), search with keyword and vector search plus metadata filters, rerank to keep the best 3 to 5 of about 50 candidates, expand each small chunk to its parent section, and generate the answer with citations. We do not need every box; we pick the ones that fix the failures we actually saw.

## Smarter chunking

Recursive chunking splits on paragraphs, then sentences, then words, and is an easy upgrade over fixed-size chunks. Structure-based chunking follows headings, tables and code blocks, which suits manuals and policies. Semantic chunking embeds each sentence and cuts where the similarity between neighbouring sentences drops, which means the topic has changed. Small-to-big chunking, also called parent-document retrieval, searches small chunks because they match precisely and then sends the larger parent section to the LLM because it keeps the full context.

Chunk size is a hyperparameter, a setting we tune by testing. We should try 256, 512 and 1024 tokens on our own test questions and change one thing at a time.

## Hybrid search and BM25

Keyword search and vector search are each strong where the other is weak. Keyword search matches exact words, so it is good at IDs, product codes, names and error codes such as ERR-4031 or Form 16, but weak at synonyms. Vector search matches meaning, so it is good at paraphrases such as "leave days" and "annual holidays", but it can blur exact rare terms.

BM25, short for Best Match 25, is the classic keyword-ranking formula. A chunk scores higher when the question's words appear in it often (with diminishing returns), when those words are rare across all chunks (so "the" counts almost nothing while a rare code counts a lot), and without a bonus for simply being long.

Hybrid search runs both searches and fuses the two ranked lists into one list.

## Reciprocal Rank Fusion

Reciprocal Rank Fusion, or RRF, combines ranked lists using only each document's rank, not its score, because BM25 scores and cosine scores are on different scales. Each document gets the sum of 1 divided by (60 + its rank) over every list that found it. The constant 60 stops the very top ranks from dominating.

In the slide example, the keyword list was A, C, B and the vector list was B, A, D. Doc A scored 1/61 + 1/62 = 0.0325, doc B scored 1/63 + 1/61 = 0.0323, doc C scored 1/62 = 0.0161 and doc D scored 1/63 = 0.0159. A document ranked high in both lists wins.

## Reranking

Embedding search uses a bi-encoder: the question and the chunk are embedded separately and then compared, which is very fast because chunk vectors are computed ahead of time. A reranker uses a cross-encoder: it reads the question and the chunk together and outputs one relevance score, which is more accurate but slower because it must run once for every question and chunk pair. The rule is "fetch wide, keep narrow": retrieve about 50 candidates with fast search, rerank them, and send only the top 3 to 5 to the LLM. Qdrant and Weaviate support hybrid search, and LangChain and LlamaIndex have ready-made hybrid retrievers and rerankers.

## Multi-level retrieval and routing

Multi-level retrieval narrows down from coarse to fine instead of searching one flat pile of chunks. Level 1 picks the right documents by matching the question to document summaries or metadata. Level 2 picks the relevant sections inside them. Level 3 picks the exact chunks and returns their parents. It works like a library: the right shelf, then the right book, then the right page.

Query routing uses an LLM router that reads the question and picks the source: the vector index for document questions, SQL for numbers in a database, or web search for fresh facts. Corrective RAG grades the retrieved chunks and retries with a rewritten query or another source if they are poor. Agentic RAG lets an agent plan its own searches, using retrieval as one of its tools.

## Proving an improvement

We use the same three checks as Day 4, but as before versus after. Retrieval: is the answer chunk in the top-k more often than before, measured by the hit rate? Faithfulness: is every claim still supported by the retrieved chunks? Relevance: does the answer address the question better than the baseline?

The method is to run the same test questions on both pipelines, change one thing at a time, and record a before and after table. If we change three things at once, we cannot tell which one helped.

The Day 5 assignment is worth 10 points: 4 for a clear retrieval improvement over the basic system, 3 for a fair evaluation backed by examples, and 3 for clean code that can be re-run.
