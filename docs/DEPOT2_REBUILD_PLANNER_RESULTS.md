# Reconstructed Depot-2: planner-budget results

26 December 2026. New offline reconstruction; not exact reproduction of the unavailable original code or records. No paid calls. No live stage. Costs are synthetic business dollars per104 weeks.

## Development selection

Selected {'futures': 128, 'horizon': 8, 'continuation': 'rule'} after all30 settings on four seeds crossed with four conditions,104 weeks. Selection uses mean accrued cost, then compute for exact ties; no fresh evaluation score changes it.

| Futures | Horizon | Continuation | Mean cost | Wall seconds/episode | Forecast weeks |
|---:|---:|---|---:|---:|---:|
|2|2|heuristic|$474,904.38|0.2076|49,032|
|2|2|rule|$478,502.77|0.1809|49,392|
|2|4|heuristic|$480,245.25|0.1968|98,400|
|2|4|rule|$489,367.92|0.1880|97,968|
|2|8|heuristic|$480,823.96|0.2074|197,088|
|2|8|rule|$483,807.59|0.2113|196,320|
|8|2|heuristic|$458,342.41|0.2104|204,960|
|8|2|rule|$459,224.63|0.2374|208,416|
|8|4|heuristic|$452,841.87|0.2771|421,440|
|8|4|rule|$458,485.80|0.2665|415,296|
|8|8|heuristic|$453,033.51|0.3704|847,488|
|8|8|rule|$463,012.48|0.3704|825,216|
|32|2|heuristic|$455,467.07|0.3704|839,424|
|32|2|rule|$450,152.01|0.3742|844,800|
|32|4|heuristic|$446,157.76|0.6153|1,740,288|
|32|4|rule|$447,034.53|0.6053|1,715,712|
|32|8|heuristic|$442,863.56|1.0287|3,526,656|
|32|8|rule|$446,402.88|1.1508|3,429,888|
|64|2|heuristic|$448,834.79|0.5656|1,687,296|
|64|2|rule|$448,259.98|0.5755|1,695,744|
|64|4|heuristic|$445,663.66|1.0203|3,486,720|
|64|4|rule|$446,235.85|1.0183|3,408,384|
|64|8|heuristic|$443,779.31|1.8974|7,077,888|
|64|8|rule|$443,934.43|1.9168|6,899,712|
|128|2|heuristic|$450,241.68|0.9824|3,386,880|
|128|2|rule|$447,982.10|1.0176|3,399,168|
|128|4|heuristic|$444,349.21|1.9581|7,044,096|
|128|4|rule|$443,596.77|1.9231|6,915,072|
|128|8|heuristic|$441,469.62|3.6686|14,241,792|
|128|8|rule|$440,897.48|3.9283|13,989,888|

Wall time is recorded beside cost but not charged to the simulated clock. One-time compilation is a setup cost; wall timing can include other local CPU work. Forecast counts aid comparison.

## Fresh evaluation

Eight fresh seeds are paired across five conditions and eight arms: 320 attempts, 10 failures, 33,232 native weeks. Current true laws are supplied only to the correct-model diagnostic. All other arms use public records and a supplied conventional structure.

### no_change

| Method | Mean accrued cost or lower bound | Wall sec/episode | CPU sec/episode | End work | Failures |
|---|---:|---:|---:|---:|---:|
|fixed|$407,471.84|0.2332|0.3359|2.10|0|
|rule|$398,308.02|0.1691|0.1689|3.84|0|
|refitted_rule|$398,248.65|0.1721|0.1720|4.74|0|
|planner_correct|$391,404.63|3.8631|3.8561|4.87|0|
|planner_fitted|$391,587.77|3.6975|3.6878|4.87|0|
|planner_repaired|$392,846.88|3.7653|3.7583|4.87|0|
|model_rule_frozen|$396,655.90|0.1581|0.1569|2.99|0|
|model_rule_repaired|$396,475.42|0.1700|0.1696|2.99|0|

### workload

| Method | Mean accrued cost or lower bound | Wall sec/episode | CPU sec/episode | End work | Failures |
|---|---:|---:|---:|---:|---:|
|fixed|$481,871.79|0.1526|0.1525|4.73|0|
|rule|$6,663,948.53|0.3516|0.3500|1200.17|0|
|refitted_rule|$6,656,575.98|0.3399|0.3396|1198.18|0|
|planner_correct|$460,854.45|4.0444|4.0385|6.23|0|
|planner_fitted|$480,684.22|3.3832|3.3772|9.14|0|
|planner_repaired|$468,029.98|3.7808|3.7740|6.23|0|
|model_rule_frozen|$2,061,996.84|0.2238|0.2231|407.03|0|
|model_rule_repaired|$3,812,885.82|1.5536|1.5491|814.90|0|

### capacity

| Method | Mean accrued cost or lower bound | Wall sec/episode | CPU sec/episode | End work | Failures |
|---|---:|---:|---:|---:|---:|
|fixed|$573,566.73|0.1486|0.1486|4.50|0|
|rule|At least $23,522,117.43|0.8015|0.7985|4022.15|1|
|refitted_rule|At least $22,996,213.33|0.7691|0.7678|3870.11|1|
|planner_correct|$546,657.72|3.8717|3.8652|7.45|0|
|planner_fitted|$578,477.90|3.4728|3.4681|12.02|0|
|planner_repaired|$550,796.92|3.7214|3.7136|9.33|0|
|model_rule_frozen|At least $20,307,142.03|0.7518|0.7507|3564.85|1|
|model_rule_repaired|At least $22,986,263.46|13.8094|13.7824|3866.35|1|

### failure

| Method | Mean accrued cost or lower bound | Wall sec/episode | CPU sec/episode | End work | Failures |
|---|---:|---:|---:|---:|---:|
|fixed|$407,471.84|0.2033|0.2032|2.10|0|
|rule|$402,995.22|0.2033|0.2027|3.84|0|
|refitted_rule|$402,608.25|0.1999|0.1980|4.74|0|
|planner_correct|$395,625.16|4.3506|4.3379|4.87|0|
|planner_fitted|$396,252.84|4.1441|4.1271|4.87|0|
|planner_repaired|$397,183.96|4.1444|4.1363|4.87|0|
|model_rule_frozen|$399,977.19|0.1618|0.1613|2.99|0|
|model_rule_repaired|$399,579.18|0.2767|0.2761|2.99|0|

### new_type

| Method | Mean accrued cost or lower bound | Wall sec/episode | CPU sec/episode | End work | Failures |
|---|---:|---:|---:|---:|---:|
|fixed|$538,543.89|0.1446|0.1446|9.26|0|
|rule|At least $37,027,729.58|1.1537|1.1526|6016.87|1|
|refitted_rule|At least $36,688,492.46|1.1908|1.1888|5979.46|1|
|planner_correct|$515,763.77|3.7025|3.6968|10.01|0|
|planner_fitted|$536,645.16|3.3673|3.3637|12.13|0|
|planner_repaired|$538,922.83|3.4495|3.4458|11.51|0|
|model_rule_frozen|At least $31,019,950.60|0.9980|0.9961|5141.67|1|
|model_rule_repaired|At least $40,372,920.91|19.3201|19.3011|6287.81|3|

### Paired extra cost

Positive values mean the method costs more. Failed/stopped episodes remain in the main table: their accrued costs are lower bounds, labeled ‘At least’. Paired intervals use only complete pairs and cannot replace that failure-inclusive accounting. Intervals bootstrap eight paired seeds2,000 times, conditional on the frozen design and tuning. Conditions reuse seeds and are not40 independent cases. These exploratory comparisons are not multiplicity-adjusted.

| Condition | Method | Versus fixed [95%CI] | Versus rule [95%CI] | Versus refitted rule [95%CI] |
|---|---|---|---|---|
|no_change|planner_correct|$-16,067.20 [$-20,555.63, $-11,824.21]|$-6,903.39 [$-14,539.87, $66.23]|$-6,844.01 [$-12,509.42, $-1,051.45]|
|no_change|planner_fitted|$-15,884.07 [$-19,906.89, $-11,896.25]|$-6,720.26 [$-14,262.04, $-161.42]|$-6,660.88 [$-11,971.59, $-1,610.53]|
|no_change|planner_repaired|$-14,624.96 [$-19,101.45, $-10,314.10]|$-5,461.15 [$-13,684.07, $1,658.71]|$-5,401.77 [$-11,240.21, $-207.07]|
|no_change|model_rule_frozen|$-10,815.94 [$-16,424.17, $-3,944.22]|$-1,652.13 [$-5,468.85, $1,626.53]|$-1,592.75 [$-3,849.59, $876.69]|
|no_change|model_rule_repaired|$-10,996.42 [$-16,607.42, $-3,991.26]|$-1,832.60 [$-5,647.63, $1,523.63]|$-1,773.23 [$-4,221.52, $861.92]|
|workload|planner_correct|$-21,017.34 [$-26,592.51, $-16,292.32]|$-6,203,094.07 [$-15,391,590.67, $-18,974.84]|$-6,195,721.53 [$-15,380,090.50, $-11,221.77]|
|workload|planner_fitted|$-1,187.57 [$-7,082.54, $4,496.69]|$-6,183,264.31 [$-15,357,735.45, $-4,558.56]|$-6,175,891.76 [$-15,347,033.09, $3,451.97]|
|workload|planner_repaired|$-13,841.81 [$-18,028.22, $-9,961.60]|$-6,195,918.55 [$-15,377,349.98, $-13,536.73]|$-6,188,546.00 [$-15,365,591.79, $-5,696.10]|
|workload|model_rule_frozen|$1,580,125.04 [$-19,113.15, $4,771,557.16]|$-4,601,951.69 [$-13,778,391.69, $-8,617.39]|$-4,594,579.15 [$-13,770,859.06, $-3,729.19]|
|workload|model_rule_repaired|$3,331,014.03 [$-16,829.03, $8,069,616.07]|$-2,851,062.71 [$-14,392,323.72, $6,666,321.41]|$-2,843,690.16 [$-14,384,529.27, $6,678,163.44]|
|capacity|planner_correct|$-26,909.01 [$-39,588.42, $-13,092.02]|$-18,186,412.37 [$-30,962,743.42, $-6,668,769.48]|$-17,591,776.13 [$-30,678,731.00, $-5,014,914.16]|
|capacity|planner_fitted|$4,911.17 [$-5,518.24, $14,054.42]|$-18,158,014.26 [$-30,922,550.97, $-6,666,244.13]|$-17,563,378.02 [$-30,648,995.87, $-4,998,099.74]|
|capacity|planner_repaired|$-22,769.82 [$-36,542.50, $-11,069.75]|$-18,185,070.76 [$-30,954,344.39, $-6,692,274.61]|$-17,590,434.52 [$-30,679,146.80, $-5,018,501.78]|
|capacity|model_rule_frozen|$14,493,138.45 [$4,689,589.86, $24,602,030.55]|$-3,667,209.74 [$-7,482,314.61, $-599,605.41]|$-3,072,573.51 [$-6,903,990.19, $-4,533.91]|
|capacity|model_rule_repaired|$17,554,991.51 [$5,799,615.32, $30,912,908.59]|$-605,356.68 [$-3,143,511.34, $2,278,102.81]|$-10,720.45 [$-2,263,741.31, $2,430,891.05]|
|failure|planner_correct|$-11,846.68 [$-16,842.10, $-5,964.96]|$-7,370.06 [$-15,327.20, $-1,620.87]|$-6,983.10 [$-11,467.92, $-3,403.12]|
|failure|planner_fitted|$-11,218.99 [$-16,245.18, $-6,321.32]|$-6,742.38 [$-14,655.77, $511.59]|$-6,355.41 [$-11,388.26, $-659.30]|
|failure|planner_repaired|$-10,287.88 [$-15,300.67, $-5,372.71]|$-5,811.26 [$-14,283.21, $1,813.90]|$-5,424.29 [$-10,997.07, $349.06]|
|failure|model_rule_frozen|$-7,494.65 [$-13,317.81, $-537.51]|$-3,018.03 [$-6,938.33, $82.58]|$-2,631.06 [$-4,675.21, $-476.28]|
|failure|model_rule_repaired|$-7,892.66 [$-13,627.40, $-1,023.89]|$-3,416.04 [$-7,202.13, $-260.23]|$-3,029.07 [$-5,344.78, $-867.44]|
|new_type|planner_correct|$-22,780.12 [$-26,461.63, $-19,150.39]|$-33,248,701.17 [$-45,742,839.74, $-19,551,166.54]|$-33,246,995.95 [$-45,743,511.59, $-19,546,855.32]|
|new_type|planner_fitted|$-1,898.73 [$-8,457.69, $5,014.46]|$-33,225,944.54 [$-45,715,056.51, $-19,523,419.11]|$-33,224,239.31 [$-45,715,728.36, $-19,519,107.89]|
|new_type|planner_repaired|$378.94 [$-9,765.50, $11,479.42]|$-33,223,191.47 [$-45,706,719.98, $-19,525,245.29]|$-33,221,486.25 [$-45,707,391.82, $-19,520,934.06]|
|new_type|model_rule_frozen|$26,746,374.40 [$11,981,794.80, $41,794,304.23]|$-6,479,387.94 [$-15,991,165.43, $-26,174.61]|$-6,477,682.72 [$-15,989,378.46, $-24,842.01]|
|new_type|model_rule_repaired|$28,844,768.31 [$10,024,629.49, $47,695,623.42]|$-844,041.05 [$-3,213,127.75, $1,644,054.25]|$-840,899.61 [$-3,213,727.67, $1,644,554.68]|

## Experience accounting

Operating experience means native hidden-world trial equivalents, not a real industrial dataset. All methods may access the same initial record bank; this table distinguishes the experience their fitting procedure actually consumes. Planner research-level setting selection is not free experience.

| Use | Native weeks | Synthetic weeks |
|---|---:|---:|
|Shared history|208|0|
|Fixed-action tuning|1107|0|
|Real-trial rule tuning|3671|0|
|Initial model-rule104 week tuning|0|3744|
|Earlier52 week tuning, retained|0|1872|
|Planner development selection|49,920|88,940,424|

Real-trial coefficients:[0.9, 4.0, 16.0]; model-only coefficients:[1.2, 0.0, 16.0]. Model-only tuning reads no real-trial candidate scores. It needs the shared208 historyweeks but no additional native tuning operations. Initial synthetic tuning was standardized to104 weeks before evaluation; its52 week precursor remains charged. Later retuning uses two26 week model continuations from the current state.

## Same-state diagnosis

0 deterministically selected disagreement states from conditions where the correct-model planner still has higher mean cost than the strongest simple comparator. Each action is evaluated from the same snapshot on additional paired futures. This holds the current law fixed; it does not decompose the entire realized gap under future changes.

Every diagnostic alternative and snapshot is retained. No diagnostic changes the frozen controller. The separate self-model study tests behavioral continuation and safeguards.

## Audit and limits

Archive audit passed on320 paths/33,232 weeks, checking public-history fitting, selection, source freeze, fresh seeds, exact trajectory continuity, cost sums, identity and work conservation. All tuning prefixes and amendments are retained.

Known queue, seasonal shape, work-distribution shape and linear failure structure are supplied advantages. Unseen new-type work starts from the observed ordinary mean and is estimated after visible arrivals; hidden true work is not inherited. Conventional repair cannot insert the true threshold failure law. An unfamiliar-type alert occurs on the first delivered completed weekly record, not before the agent sees it.

The planner alone retains its historical catch-up safeguard; baseline legal actions can be excluded by that restriction. The same-state archive flags this. Native/reference agreement verifies implementation consistency, not real-world validity. No LLM constructed or repaired a model. The source reconstruction adds documented assumptions where old reports were incomplete. Historical numerical results remain a separate evidence record.

Reproduce with python -m studies.depot2_rebuild.reproduce all --out results/depot2-rebuild/reproduction-001; the wrapper verifies frozen sources and recreates the 104-week amendment without rerunning native evidence. See docs/DEPOT2_REBUILD_REPRODUCTION.md. Full traces, parameters, hashes, cost decomposition and counters are under results/depot2-rebuild. Stop for review.
