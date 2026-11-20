# Agent results (gpt-6-luna, setup d63222c40fe1, runs 1,2,3)

Labels changed for this view: {'aholddelhaize_05': 'CONSISTENT'}

## Labels

| System | run 1 | run 2 | run 3 | mean |
|---|---|---|---|---|
| Agent, finds the table itself | 45/49 | 45/49 | 44/49 | 91.2% |
| Mode A, given the right table (same 49 claims) | 46/49 | 44/49 | 45/49 | 91.8% |
| Always CONSISTENT | 34/49 | | | 69.4% |

Per gold label (all runs together):

| Label | recall | precision |
|---|---|---|
| CONSISTENT | 89/102 (87.3%) | 89/89 (100.0%) |
| INCONSISTENT | 21/21 (100.0%) | 21/21 (100.0%) |
| CANNOT_VERIFY | 24/24 (100.0%) | 24/37 (64.9%) |

Wrong at least once for the agent but never in mode A: aholddelhaize_02, akzonobel_01, asml_01, kpn_04
Wrong at least once in mode A but never for the agent: akzonobel_03, signify_01

## Finding the table

Baseline (06): one search with the claim text puts a right page in the top 5 for 31/49 claims (63.3%). A claim that needs two pages (written 21+29) counts only if both are read.

| Measure | run 1 | run 2 | run 3 | mean |
|---|---|---|---|---|
| Read a right page | 47/49 | 45/49 | 46/49 | 93.9% |
| Read a right or acceptable page | 47/49 | 46/49 | 47/49 | 95.2% |
| Cited a right or acceptable page it had read | 47/49 | 46/49 | 46/49 | 94.6% |
| Right label and read a right or acceptable page | 44/49 | 43/49 | 44/49 | 89.1% |
| Right label without reading a right or acceptable page | 1/49 | 2/49 | 0/49 | 2.0% |

## Effort and cost

- Tool calls per claim: mean 4.4, min 2, max 10
- How the agent stopped: {'answer': 137, 'forced_after_limit': 10}
- Tokens: 2727693 in, 84368 out, cost $0.315 for 3 runs ($0.105 per run)

## Stability

- Label changed between runs: 5 claims (aholddelhaize_02, kpn_04, akzonobel_01, asml_01, asml_02)
- Wrong in every run: 2 (aholddelhaize_05, postnl_05)
- If a person checks the 5 claims whose label changed (10.2% of all), errors left per run: [2, 2, 2]

## Wrong answers

| run | claim | gold | pred | stop | read right page | read right or acceptable | pages read |
|---|---|---|---|---|---|---|---|
| 1 | aholddelhaize_02 | CONSISTENT | CANNOT_VERIFY | answer | False | False | 29;22;17 |
| 1 | aholddelhaize_05 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | True | True | 29;30 |
| 1 | postnl_05 | CONSISTENT | CANNOT_VERIFY | answer | True | True | 199;40;197 |
| 1 | kpn_04 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | True | True | 88;93;99;98;97;96 |
| 2 | aholddelhaize_05 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | True | True | 29;18 |
| 2 | postnl_05 | CONSISTENT | CANNOT_VERIFY | answer | True | True | 40;199;193 |
| 2 | kpn_04 | CONSISTENT | CANNOT_VERIFY | answer | True | True | 88;96;97 |
| 2 | akzonobel_01 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | False | False | 37;74;73;72;44;45 |
| 3 | aholddelhaize_02 | CONSISTENT | CANNOT_VERIFY | answer | False | False | 29;17;22 |
| 3 | aholddelhaize_05 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | True | True | 29 |
| 3 | postnl_05 | CONSISTENT | CANNOT_VERIFY | answer | True | True | 199;40;35;197 |
| 3 | asml_01 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | False | True | 178;160;158 |
| 3 | asml_02 | CONSISTENT | CANNOT_VERIFY | forced_after_limit | False | False | 178;160;163;179;180 |
