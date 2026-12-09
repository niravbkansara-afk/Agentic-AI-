# Day 4 Notes: RAG Fundamentals and Core Architecture

These are my notes from Day 4 of the Agentic AI training. The topic was RAG (Retrieval-Augmented Generation): finding the right pieces of our own documents and making the LLM answer only from them.

## Why models need our documents

An LLM has three gaps that RAG fixes:
- Knowledge cutoff: it knows nothing after its training date. RAG lets it read today's documents.
- Private data: it never saw our policies, manuals or tickets. RAG searches our own files.
- Hallucination: it fills gaps with plausible guesses. RAG grounds the answer in sources.

A simple way to remember it: a normal LLM call is a closed-book exam, and RAG is an open-book exam where the student first finds the right pages.

## Why not paste every document into the prompt

There are three reasons. The context window is limited. Every token costs money and time. And models get worse at finding a fact that is buried in a very long prompt. RAG sends only the few most relevant chunks. The model itself never changes in RAG: there is no retraining. Changing the model's weights is called fine-tuning, which is a different technique.

## The two phases of RAG

Phase 1 is indexing, done once ahead of time and again whenever the documents change: load the documents, chunk them, embed each chunk, and store the vectors in a vector database.

Phase 2 is querying, done every time a user asks: embed the question with the same embedding model, retrieve the top-k closest chunks (usually k = 3 to 5), augment the prompt with those chunks, and let the LLM generate the answer.

## Chunking

Chunking means splitting documents into small passages. One vector for a whole 200-page PDF blurs all its meanings together, so we cut it into chunks. Chunking decides most of the RAG quality.

The four basic chunking strategies are fixed size (cut every N characters or tokens), sentence or paragraph (cut at natural boundaries), recursive (try paragraphs, then sentences, then words, until chunks fit, which is the default in LangChain and LlamaIndex), and by structure (follow headings, sections, tables and code blocks).

Chunks that are too big bring noise and waste tokens. Chunks that are too small lose context, like a sentence saying "this is not allowed" without saying what "this" is. A good start is a few hundred tokens with 10 to 20 percent overlap.

Overlap means neighbouring chunks share some text, so a sentence cut at the edge still appears whole in one chunk. In the trainer's Chroma demo, chunks were 800 characters long and a new chunk started every 700 characters, so each pair of chunks shared 100 characters, which is 12.5 percent overlap.

## Embeddings and cosine similarity

An embedding model turns text into a vector, a list of hundreds or thousands of numbers. Texts with similar meaning get vectors that point in similar directions, even when they share no words. "How many leave days do I get?" lands close to "Leave policy: 18 days a year".

Cosine similarity measures how closely two vectors point the same way. It is the dot product divided by the product of the two vector lengths. A score near 1 means the same meaning, near 0 means unrelated. For normalised vectors, cosine similarity is just the dot product. In the slide example, the leave-policy chunk scored 0.89 and was retrieved, while the office-hours chunk scored 0.12 and was skipped.

Embedding models are separate from chat models. Options include the OpenAI and Gemini embedding APIs and free sentence-transformers models. The golden rule: documents and questions must be embedded with the same embedding model, because vectors from different models cannot be compared.

## Vector databases

A vector database stores each chunk's vector, its original text and its metadata such as source file, page and date. Its job is nearest-neighbour search: given the question vector, return the closest chunk vectors in milliseconds. Large databases use approximate nearest-neighbour indexes such as HNSW so they do not compare the question against every vector.

The four vector databases from the slides: Chroma is local, free and runs inside a Python app, the easiest start. Pinecone is a managed cloud service with no servers to run. Qdrant is open source, fast, with strong metadata filtering. Weaviate is open source with built-in hybrid keyword and vector search.

Metadata lets the app cite sources and filter results, for example only HR documents.

## The grounded prompt

The RAG prompt has three parts: rules, the retrieved context with each chunk labelled by its source, and the question. Three rules do most of the work: answer using only the context, say "I don't know" if the answer is not there, and cite the source of every fact.

## When RAG goes wrong

The first question for any bad answer is: retrieval problem or generation problem? Print the retrieved chunks. If the right chunk is missing, it is a retrieval problem. If the chunk was there but the answer ignored it, it is a generation problem. Most RAG problems are retrieval problems.

Five common failures: wrong chunks retrieved (fix with better chunking, a larger top-k or hybrid search), chunks cut mid-idea (fix with overlap or splitting by headings), the model ignoring the context (fix with a stricter "only from context" rule), nothing relevant found (fix with the "I don't know" rule and a similarity threshold), and an outdated index (re-index when documents change).

## Measuring RAG quality

There are three quality checks. Retrieval: did the chunk with the answer come back in the top-k? This is measured as the hit rate, the number of test questions where the answer chunk came back divided by all test questions. Faithfulness: is every claim in the answer supported by the retrieved chunks? Relevance: does the answer actually address the question?

We should write 5 to 10 test questions with known answers, including at least one question that is not in the documents, and run them after every change. The Ragas library automates these checks, which we will see on Day 9.
