# Agent: finding the table in the report

In the first experiment, every claim came together with its table, which I had found in the report and copied by hand. A reporting team does not have this table ready, so in this part I wanted to see if the model can also find the table by itself, and how much this changes the results. For this, the model only gets the claim, the context note and the name of the report, and it has to search the PDF for the right table.

## How the agent works

The agent is gpt-6-luna with three tools. The first is `search_pages`, which searches the pages of the PDF with keywords and gives back the 5 best pages. The second is `read_page`, which gives the full text of one page, and the last is `submit_answer`, where the model gives the label, the pages it used, the table rows it used and a short reason. The model decides by itself which tool to call and what to search for, and it can make up to 10 calls for each claim. After 10 calls, it has to give an answer with what it has.

The prompt has the same 3 labels and 13 rules as mode A, and a short part that explains the tools. After a small pilot on 5 claims, I added two lines to it. The first says that a sentence in the report that repeats the claim is not evidence, because in the pilot the agent checked one claim against its own sentence. The second says that page numbers are PDF page numbers, because the agent sometimes used the number printed on the page. I used the OpenAI Responses API here, because the Chat Completions API does not allow tools together with reasoning for this model, and I wanted the model settings to stay the same as in mode A. I ran the agent three times on the 49 real claims, and I did not use the synthetic items in this part. The code is in `scripts/agent_tools.py` and `scripts/07_agent.py`, and the results are in `results/agent/` and `results/agent_summary.md`.

## Right pages

To know if the agent found the table, I first needed a list of right pages for every claim, which are the PDF pages with a table that has the rows the claim needs. `scripts/06_gold_pages_review.py` made a first list, which I checked by hand, and after that two separate reviews found pages that I had missed, such as the summary tables in the PostNL report and a table on page 18 of Ahold Delhaize. The final list is in `data/gold_pages.csv`. While making this list, a few things came up:

- The page numbers in `gold_set.csv` are the numbers printed on the page, and these are not always the same as the PDF page. In PostNL and Prosus the PDF page is 2 higher, and in Ahold Delhaize it is 76 lower, because this PDF only has the sustainability part of the annual report.
- Reports often print the same table more than once, for example in a key figures table and again in an annex, so most claims have more than one right page.
- One claim, aholddelhaize_02, needs two pages, the target on page 21 and the result on page 29, so it only counts as found when both pages were read.
- A chart with the right numbers (ASML page 158) and a table with only part of the needed rows (Prosus page 7) are marked as acceptable. They do not count as right pages, but they also do not count as wrong.

The agent also found a table that I had missed. Page 174 of the Heineken report has the same percentages as heineken_02 and heineken_03, so I added it to the right pages.

## Results

The table shows the mean of the three runs.

| System | Correct |
|---|---|
| Agent, finds the table itself | 93.2% (46, 46 and 45 of 49) |
| Mode A, gets the right table, same 49 claims | 93.9% (47, 45 and 46 of 49) |
| Always CONSISTENT | 67.3% |

When I search one time with the text of the claim, a right page is in the top 5 for only 63.3% of the claims, because the search often finds the page where the claim is written and not the page with the table. The agent read a right page for 93.9% of the claims, since it searches more than once and often with words that look like the rows of a table. For 91.2% of the claims, the agent read a right or acceptable page and also gave the right label. For 2.0% it gave the right label without reading such a page, and all of these are CANNOT_VERIFY claims. On average the agent made 4.4 tool calls per claim, and one run of 49 claims cost about $0.10.

The two systems are close on average, but they do not make the same mistakes. akzonobel_03 and signify_01 were wrong in mode A but never for the agent, while aholddelhaize_02, akzonobel_01, asml_01 and kpn_04 were wrong for the agent but never in mode A. This is why I would not say that the agent and mode A behave the same, only that their accuracy is similar.

## Wrong answers

All 10 wrong answers out of 147 are CANNOT_VERIFY on a claim that is CONSISTENT. In other words, the agent never said that a claim matches or does not match the table when this was not true, and its mistakes all come from being too careful. This also means that CANNOT_VERIFY is less reliable than its 100% recall suggests, because it was right in only 27 of the 37 times the agent used it (73% precision). The 10 errors fall into two groups.

The first group is when the agent did not read the page it needed (5 errors):

- aholddelhaize_02 (runs 1 and 3): the target page 21 came up in the search, but the agent did not open it, and without the target it could not check "we achieved our target".
- akzonobel_01 (run 2): page 46 was the first result in three searches, but the agent read other pages and reached the limit of 10 calls.
- asml_01 and asml_02 (run 3): page 175 never came into the top 5. One reason is the way I split the text into words, where "ktCO2e" on the page becomes `ktco`, while the agent searched for "kt CO2e", which becomes `kt` and `co`.

The second group is when the agent read the right table but did not follow a rule (5 errors):

- postnl_05 (all 3 runs): the claim says the share was 33% in 2025, "which is on target". The agent found 28% and 33% but answered CANNOT_VERIFY because the target is not in the table. Rule 11 says that a remark that a target was met is only checked when the target value is given, so this part should have been ignored. Mode A made the same mistake in 2 of 3 runs, so I think the rule is not written clearly enough.
- kpn_04 (runs 1 and 2): the claim says "we reduced consumption by ~4 GWh despite rising data-driven energy demand". The agent found the drop of 4.6 GWh, but it said the table does not show the rising demand, even though rule 12 says that parts with "despite" are not checked.

There are also two answers with the right label but the wrong reason. In run 1, aholddelhaize_04 was INCONSISTENT because of a number from another table, and the agent also said that 2.48% is within 0.1 of 2.6%, which is not true. In run 2, asml_01 was CONSISTENT based on the chart on page 158 and the text on page 163. The prompt does not say if charts count as evidence, and in run 3 the agent did not accept the same chart and answered CANNOT_VERIFY.

## Stability

5 claims got a different label between the runs. If a person only checks these 5 claims, which is 10% of all claims, 1 error is left in each run, and this is postnl_05 every time.

## Labels that depend on what the checker can see

aholddelhaize_05 says that emissions from refrigerant leakage were 1,070 kt in 2025 (2024: 1,199 kt). With the table in `gold_set.csv`, which only has Scope 1 and 2, this claim cannot be checked, so its gold label is CANNOT_VERIFY. However, page 18 of the report has the share of refrigerants in total emissions (1.7% and 1.9%) and the total itself (62.84 and 64.00 Mt), which gives 1,068 kt and 1.87%. So with the whole report the claim can be checked, and it is consistent. I kept the gold label, and `results/agent_summary_alt.md` shows the results when this claim is counted as CONSISTENT, which are 91.2% for the agent and 91.8% for mode A. The agent answered CANNOT_VERIFY in all three runs.

## What I did not change

I did not change the prompt or the tools after the full runs, because then the results would be tuned on the same 49 claims that they are measured on. There are still a few changes that I would make next and then test on new claims. The first is to say in rule 11 that a remark about a met target without a target value should be ignored, and should not lead to CANNOT_VERIFY. The second is to say whether charts count as evidence. Also, the search should split letters and numbers, so that "ktCO2e" becomes "kt" and "co2e", and the agent could be told to open pages that look like target tables when a claim is about a target.
