# Workflow graph (generated from the code)

Made by `python draw_graph.py` from the compiled LangGraph. Solid arrows always happen; dotted arrows are decisions, labelled with the decision's name.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	classify(classify)
	small_talk(small_talk)
	search(search)
	grade(grade)
	rewrite_query(rewrite_query)
	generate(generate)
	check_answer(check_answer)
	finish(finish)
	not_covered(not_covered)
	escalate(escalate)
	__end__([<p>__end__</p>]):::last
	__start__ --> classify;
	check_answer -. &nbsp;failed&nbsp; .-> escalate;
	check_answer -. &nbsp;passed&nbsp; .-> finish;
	check_answer -. &nbsp;regenerate&nbsp; .-> generate;
	check_answer -. &nbsp;not_in_notes&nbsp; .-> not_covered;
	classify -. &nbsp;study&nbsp; .-> search;
	classify -. &nbsp;greeting&nbsp; .-> small_talk;
	generate -. &nbsp;ok&nbsp; .-> check_answer;
	generate -. &nbsp;failed&nbsp; .-> escalate;
	grade -. &nbsp;relevant&nbsp; .-> generate;
	grade -. &nbsp;give_up&nbsp; .-> not_covered;
	grade -. &nbsp;retry_search&nbsp; .-> rewrite_query;
	rewrite_query --> search;
	search -. &nbsp;search_failed&nbsp; .-> escalate;
	search -. &nbsp;found&nbsp; .-> grade;
	escalate --> __end__;
	finish --> __end__;
	not_covered --> __end__;
	small_talk --> __end__;
	generate -. &nbsp;retry&nbsp; .-> generate;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```
