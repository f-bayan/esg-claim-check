# Agent pilot

Two small pilot runs on 5 claims (postnl_02, prosus_04, kpn_02, asml_01, aholddelhaize_02). They are not used in the results.

- `gpt-6-luna_run0.jsonl` is the first version of the agent. It showed that the agent can check a claim against the sentence that repeats it (asml_01) and that it sometimes gives printed page numbers instead of PDF page numbers. After this run, the prompt, the tools and the loop were changed.
- `gpt-6-luna_d63222c40fe1_run0.jsonl` is the final setup, run once on the same 5 claims before the full runs.
