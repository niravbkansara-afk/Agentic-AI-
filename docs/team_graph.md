# Team graph (generated from the code)

Made by `python draw_graph.py`. Dotted arrows are decisions, labelled with their names.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	researcher(researcher)
	analyst(analyst)
	writer(writer)
	reviewer(reviewer)
	publish(publish)
	publish_unapproved(publish_unapproved)
	no_data(no_data)
	escalate(escalate)
	__end__([<p>__end__</p>]):::last
	__start__ --> researcher;
	analyst -. &nbsp;failed&nbsp; .-> escalate;
	analyst -. &nbsp;analysis_ready&nbsp; .-> writer;
	researcher -. &nbsp;facts_ready&nbsp; .-> analyst;
	researcher -. &nbsp;failed&nbsp; .-> escalate;
	researcher -.-> no_data;
	reviewer -. &nbsp;failed&nbsp; .-> escalate;
	reviewer -. &nbsp;pass&nbsp; .-> publish;
	reviewer -. &nbsp;fail_limit_reached&nbsp; .-> publish_unapproved;
	reviewer -. &nbsp;fail_rewrite&nbsp; .-> writer;
	writer -. &nbsp;failed&nbsp; .-> escalate;
	writer -. &nbsp;draft_ready&nbsp; .-> reviewer;
	escalate --> __end__;
	no_data --> __end__;
	publish --> __end__;
	publish_unapproved --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```
