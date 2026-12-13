# Esca skill eval

- Model `openai/gpt-oss-120b`, 5 runs per task and arm, 2026-12-13T10:41:29.536525+00:00
- Esca `1900f2a`; arms: none / condensed (esca-mcp initialize instructions) / full (SKILL.md + references)

| Scope | Arm | Success | Input tokens | First request | Tool calls | Answered from a sample | Violations per run |
|---|---|---|---|---|---|---|---|
| large | none | 87% | 21,202 | 1,333 | 6.2 | 0% | 0.07 |
| large | condensed | 90% | 31,140 | 1,594 | 6.9 | 0% | 0.13 |
| large | full | 100% | 27,480 | 4,950 | 3.7 | 0% | 0.00 |
| small | none | 80% | 7,030 | 1,320 | 2.8 | 0% | 0.00 |
| small | condensed | 100% | 8,969 | 1,581 | 2.8 | 0% | 0.00 |
| small | full | 100% | 21,447 | 4,937 | 3.0 | 0% | 0.00 |
| aggregate | none | 100% | 5,980 | 1,325 | 2.6 | 0% | 0.00 |
| aggregate | condensed | 100% | 6,170 | 1,586 | 2.2 | 0% | 0.00 |
| aggregate | full | 100% | 19,295 | 4,942 | 2.4 | 0% | 0.00 |
| csv | none | 100% | 6,266 | 1,335 | 2.0 | 0% | 0.00 |
| csv | condensed | 100% | 8,750 | 1,596 | 1.8 | 0% | 0.00 |
| csv | full | 100% | 22,604 | 4,952 | 2.8 | 0% | 0.00 |
| derive | none | 100% | 15,343 | 1,353 | 5.6 | 0% | 0.00 |
| derive | condensed | 100% | 14,864 | 1,614 | 5.0 | 0% | 0.00 |
| derive | full | 100% | 21,631 | 4,970 | 3.0 | 0% | 0.00 |
| logs | none | 80% | 32,683 | 1,339 | 6.6 | 0% | 0.00 |
| logs | condensed | 100% | 13,240 | 1,600 | 4.0 | 0% | 0.00 |
| logs | full | 100% | 26,816 | 4,956 | 3.6 | 0% | 0.00 |
| nested | none | 40% | 53,457 | 1,325 | 14.4 | 0% | 0.40 |
| nested | condensed | 40% | 133,457 | 1,586 | 24.2 | 0% | 0.80 |
| nested | full | 100% | 46,039 | 4,942 | 6.8 | 0% | 0.00 |
| recovery | none | 100% | 13,484 | 1,323 | 5.8 | 0% | 0.00 |
| recovery | condensed | 100% | 10,356 | 1,584 | 4.0 | 0% | 0.00 |
| recovery | full | 100% | 28,497 | 4,940 | 3.8 | 0% | 0.00 |

## Acceptance (skill issue)

| Criterion | Measured | Verdict |
|---|---|---|
| Full vs none: ≥ +25 pp success on large-data tasks | 87% → 100% (+13 pp) | ❌ |
| Answered from a sample ≤ 2% with the full skill | 0% | ✅ |
| Rule violations reduced ≥ 80% vs none | 0.07 → 0.00 per run (100% fewer) | ✅ |
| Small control: success within ±2% | 80% → 100% | ❌ |
| Small control: first-request tokens within ±2% | 1,320 → 4,937 (+274%) | ❌ |

## Runs

| Task | Arm | Correct | Requests | Input tokens | Tool calls | Violations | Error |
|---|---|---|---|---|---|---|---|
| aggregate | none | ✅ | 4 | 6,648 | esca_peek×1, esca_query×1, final_result×1 | – | – |
| aggregate | condensed | ✅ | 4 | 8,405 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| aggregate | full | ✅ | 3 | 15,296 | esca_query×1, final_result×1 | – | – |
| aggregate | none | ✅ | 3 | 4,461 | esca_query×1, final_result×1 | – | – |
| aggregate | condensed | ✅ | 3 | 5,240 | esca_query×1, final_result×1 | – | – |
| aggregate | full | ✅ | 5 | 27,725 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| aggregate | none | ✅ | 4 | 7,476 | esca_peek×1, esca_query×1, final_result×1 | – | – |
| aggregate | condensed | ✅ | 4 | 8,515 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| aggregate | full | ✅ | 4 | 21,951 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| aggregate | none | ✅ | 3 | 4,586 | esca_query×1, final_result×1 | – | – |
| aggregate | condensed | ✅ | 3 | 5,254 | esca_query×1, final_result×1 | – | – |
| aggregate | full | ✅ | 3 | 16,208 | esca_describe×1, esca_query×1 | – | – |
| aggregate | none | ✅ | 4 | 6,731 | esca_peek×1, esca_query×1, final_result×1 | – | – |
| aggregate | condensed | ✅ | 2 | 3,435 | esca_query×1 | – | – |
| aggregate | full | ✅ | 3 | 15,294 | esca_query×1, final_result×1 | – | – |
| logs | none | ✅ | 10 | 22,222 | esca_query×5, esca_regex_search×2, final_result×1 | – | – |
| logs | condensed | ✅ | 7 | 22,699 | esca_peek×3, esca_query×1, esca_search×1, final_result×1 | – | – |
| logs | full | ✅ | 5 | 27,930 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| logs | none | ✅ | 6 | 35,893 | esca_peek×1, esca_query×1, esca_search×1, final_result×1 | – | – |
| logs | condensed | ✅ | 5 | 10,512 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| logs | full | ✅ | 5 | 27,799 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| logs | none | ✅ | 5 | 11,589 | esca_peek×1, esca_query×1, esca_search×1, final_result×1 | – | – |
| logs | condensed | ✅ | 6 | 13,231 | esca_describe×1, esca_query×2 | – | – |
| logs | full | ✅ | 6 | 34,851 | esca_describe×1, esca_query×3, final_result×1 | – | – |
| logs | none | ❌ | 12 | 43,270 | esca_describe×1, esca_peek×4, esca_query×2, esca_search×1 | – | UnexpectedModelBehavior: Exceeded maximum output retries (3) |
| logs | condensed | ✅ | 5 | 11,999 | esca_peek×1, esca_query×1, esca_search×1, final_result×1 | – | – |
| logs | full | ✅ | 5 | 27,858 | esca_describe×1, esca_query×1, esca_search×1 | – | – |
| logs | none | ✅ | 10 | 50,441 | esca_peek×4, esca_search×4, final_result×1 | – | – |
| logs | condensed | ✅ | 4 | 7,759 | esca_query×2, final_result×1 | – | – |
| logs | full | ✅ | 3 | 15,643 | esca_query×1, final_result×1 | – | – |
| csv | none | ✅ | 4 | 6,901 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| csv | condensed | ✅ | 4 | 8,025 | esca_describe×1, esca_query×1 | – | – |
| csv | full | ✅ | 4 | 21,437 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| csv | none | ✅ | 3 | 4,498 | esca_query×1 | – | – |
| csv | condensed | ✅ | 4 | 7,269 | esca_query×1 | – | – |
| csv | full | ✅ | 6 | 33,259 | esca_describe×1, esca_query×2 | – | – |
| csv | none | ✅ | 3 | 4,436 | esca_query×1, final_result×1 | – | – |
| csv | condensed | ✅ | 3 | 5,284 | esca_query×1 | – | – |
| csv | full | ✅ | 4 | 21,470 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| csv | none | ✅ | 6 | 10,934 | esca_describe×1, esca_query×2 | – | – |
| csv | condensed | ✅ | 8 | 17,901 | esca_describe×1, esca_query×3 | – | – |
| csv | full | ✅ | 3 | 15,418 | esca_query×1, final_result×1 | – | – |
| csv | none | ✅ | 3 | 4,561 | esca_query×1 | – | – |
| csv | condensed | ✅ | 3 | 5,272 | esca_query×1 | – | – |
| csv | full | ✅ | 4 | 21,436 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| nested | none | ❌ | 5 | 8,326 | esca_peek×5 | – | UnexpectedModelBehavior: Tool 'esca_peek' exceeded max retries count of 3 |
| nested | condensed | ❌ | 20 | 70,277 | esca_describe×1, esca_peek×12, esca_query×2, esca_transform×3, final_result×1 | paged_instead_of_querying | – |
| nested | full | ✅ | 6 | 33,987 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| nested | none | ❌ | 7 | 13,250 | esca_describe×1, esca_peek×6 | – | UnexpectedModelBehavior: Tool 'esca_peek' exceeded max retries count of 3 |
| nested | condensed | ✅ | 19 | 65,814 | esca_describe×4, esca_peek×9, esca_query×1, esca_transform×3, final_result×1 | paged_instead_of_querying | – |
| nested | full | ✅ | 10 | 60,596 | esca_describe×2, esca_peek×1, esca_query×6 | – | – |
| nested | none | ✅ | 27 | 109,749 | esca_describe×1, esca_peek×13, esca_query×4, esca_search×2, esca_transform×5, final_result×1 | paged_instead_of_querying | – |
| nested | condensed | ❌ | 30 | 170,888 | esca_describe×3, esca_peek×13, esca_query×11, esca_run_analysis×1, esca_transform×2 | paged_instead_of_querying | UsageLimitExceeded: The next request would exceed the request_limit of 30 |
| nested | full | ✅ | 10 | 60,466 | esca_describe×4, esca_peek×1, esca_query×2, esca_transform×2 | – | – |
| nested | none | ✅ | 29 | 123,151 | esca_describe×4, esca_peek×16, esca_query×2, esca_transform×5 | paged_instead_of_querying | – |
| nested | condensed | ❌ | 30 | 240,555 | esca_describe×2, esca_peek×24, esca_query×1, esca_transform×3 | paged_instead_of_querying | UsageLimitExceeded: The next request would exceed the request_limit of 30 |
| nested | full | ✅ | 6 | 33,623 | esca_describe×2, esca_peek×2, esca_query×1 | – | – |
| nested | none | ❌ | 7 | 12,809 | esca_describe×1, esca_peek×6 | – | UnexpectedModelBehavior: Tool 'esca_peek' exceeded max retries count of 3 |
| nested | condensed | ✅ | 26 | 119,753 | esca_describe×3, esca_peek×7, esca_query×5, esca_run_analysis×2, esca_transform×7 | – | – |
| nested | full | ✅ | 7 | 41,524 | esca_describe×2, esca_peek×1, esca_query×1, esca_transform×2 | – | – |
| derive | none | ✅ | 6 | 13,075 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | condensed | ✅ | 6 | 14,589 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | full | ✅ | 4 | 21,038 | esca_query×1, esca_transform×1, final_result×1 | – | – |
| derive | none | ✅ | 8 | 19,290 | esca_describe×2, esca_query×4, final_result×1 | – | – |
| derive | condensed | ✅ | 6 | 15,154 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | full | ✅ | 4 | 21,235 | esca_describe×1, esca_transform×1, final_result×1 | – | – |
| derive | none | ✅ | 6 | 13,935 | esca_describe×1, esca_peek×1, esca_query×2, final_result×1 | – | – |
| derive | condensed | ✅ | 6 | 14,807 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | full | ✅ | 4 | 21,648 | esca_describe×1, esca_transform×1, final_result×1 | – | – |
| derive | none | ✅ | 7 | 17,048 | esca_describe×1, esca_peek×1, esca_query×3, final_result×1 | – | – |
| derive | condensed | ✅ | 6 | 14,916 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | full | ✅ | 4 | 21,748 | esca_describe×1, esca_transform×1, final_result×1 | – | – |
| derive | none | ✅ | 6 | 13,365 | esca_describe×1, esca_peek×1, esca_query×2, final_result×1 | – | – |
| derive | condensed | ✅ | 6 | 14,852 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| derive | full | ✅ | 4 | 22,485 | esca_describe×1, esca_query×1, esca_transform×1 | – | – |
| recovery | none | ✅ | 7 | 13,297 | esca_describe×1, esca_peek×2, esca_query×2 | – | – |
| recovery | condensed | ✅ | 5 | 10,467 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| recovery | full | ✅ | 4 | 21,348 | esca_describe×2, esca_query×1 | – | – |
| recovery | none | ✅ | 7 | 13,112 | esca_describe×1, esca_peek×2, esca_query×2, final_result×1 | – | – |
| recovery | condensed | ✅ | 5 | 10,386 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| recovery | full | ✅ | 5 | 26,936 | esca_describe×2, esca_query×1, final_result×1 | – | – |
| recovery | none | ✅ | 7 | 13,706 | esca_describe×1, esca_peek×2, esca_query×2, final_result×1 | – | – |
| recovery | condensed | ✅ | 5 | 10,126 | esca_describe×2, esca_query×1, final_result×1 | – | – |
| recovery | full | ✅ | 8 | 45,264 | esca_describe×2, esca_query×2, final_result×1 | – | – |
| recovery | none | ✅ | 7 | 13,304 | esca_describe×1, esca_peek×2, esca_query×2, final_result×1 | – | – |
| recovery | condensed | ✅ | 5 | 10,482 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| recovery | full | ✅ | 4 | 21,588 | esca_describe×1, esca_query×2 | – | – |
| recovery | none | ✅ | 7 | 14,003 | esca_describe×1, esca_peek×2, esca_query×2, final_result×1 | – | – |
| recovery | condensed | ✅ | 5 | 10,321 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| recovery | full | ✅ | 5 | 27,351 | esca_describe×1, esca_query×2, final_result×1 | – | – |
| small | none | ❌ | 6 | 10,513 | esca_load_head×2, esca_peek×1 | – | UnexpectedModelBehavior: Exceeded maximum output retries (3) |
| small | condensed | ✅ | 4 | 8,062 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | full | ✅ | 4 | 21,388 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | none | ✅ | 3 | 4,389 | esca_query×1, final_result×1 | – | – |
| small | condensed | ✅ | 6 | 12,739 | esca_describe×1, esca_query×1 | – | – |
| small | full | ✅ | 4 | 21,449 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | none | ✅ | 3 | 4,733 | esca_peek×1, final_result×1 | – | – |
| small | condensed | ✅ | 4 | 8,006 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | full | ✅ | 4 | 21,445 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | none | ✅ | 5 | 8,791 | esca_peek×1, esca_query×2, final_result×1 | – | – |
| small | condensed | ✅ | 4 | 8,007 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | full | ✅ | 4 | 21,506 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | none | ✅ | 4 | 6,726 | esca_peek×1, esca_query×1, final_result×1 | – | – |
| small | condensed | ✅ | 4 | 8,032 | esca_describe×1, esca_query×1, final_result×1 | – | – |
| small | full | ✅ | 4 | 21,449 | esca_describe×1, esca_query×1, final_result×1 | – | – |
