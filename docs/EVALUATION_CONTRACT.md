# Evaluation and promotion contract
This is a proposed acceptance design. Numbers must come from actual runs; no score is prefilled.

## Separate three questions
1. Did SONAR capture/interpret evidence correctly?
2. Did it make a correct, sufficiently supported diagnosis in the given evidence scope?
3. Did memory/program/model changes improve held-out performance without privacy or task regressions?

A model's falling training loss answers none of these by itself.

## Ground-truth labels
Each incident receives a reviewed `answerability` label (answerable / partly_answerable / unanswerable), permissible causal granularity, known/possible causes, evidence needed, first observable divergence and prohibited conclusions. Keep synthetic generator truth distinct from human-adjudicated real incidents. A historical call can stay unresolved forever while new capture/replay functionality is successfully implemented.

For a repeated question, do not encode a single provider label if the available evidence only localizes a path. Multi-cause and “unknown” are legitimate targets. Label a candidate code defect separately from its relevance to the historical incident.

## Split hygiene
Split whole incident lineages and derived variants together. Use held-out repositories/configurations where the sample size permits. Group synthetic variants by generator/template/fault family to prevent near-duplicate train/test examples. Keep human speaker grouping where permitted and relevant. Freeze test data before optimization and exclude it from retrieval, program selection, prompt examples and training. Keep split IDs private from model input.

Mask target-bearing filenames, run names, error annotations, hidden labels and synthetic fault flags. Random seeds alone do not guarantee independence. Record overlaps and uncertainty rather than claiming a scan proves no leakage.

## Metrics with explicit denominators
- **Answerable coverage:** answerable cases receiving a non-abstained cause / all answerable cases.
- **Claim precision:** correct claimed causes / all claimed causes at the permitted granularity. Report count and uncertainty; include incorrect over-specific provider attributions as errors.
- **Cause recall:** correctly claimed gold causes / all eligible gold causes. Define multi-cause matching before evaluation.
- **Unsupported certainty:** confirmed claims lacking the required evidence / all confirmed claims.
- **Unanswerable abstention:** correct abstentions / all unanswerable cases. Also report unnecessary abstention on answerable cases.
- **Boundary accuracy:** correct first observable divergence / cases where a reviewed boundary exists.
- **Evidence validity:** supported citations with correct artifact/range/revision / all citations. Separately count fabricated/missing references.
- **Capture completeness:** retained expected bytes/events per boundary, plus unknown intervals; missing denominators stay unknown.
- **Transcript scores:** WER/CER against reviewed references, with normalizer/language; include short-answer semantic errors such as negation/numbers rather than relying on one aggregate.
- **Operational measurements:** hook/diagnostic latency, event-loop lag, CPU/RSS, disk, error/crash rate and plugin startup, with hardware and load.

Where numerical confidence is output, evaluate calibration on an appropriate held-out set. With insufficient calibration data, use evidence-based bands and explicit uncertainty instead of fake percentages. Use suitable uncertainty intervals and paired comparisons when enough independent cases exist; tiny samples are illustrative.

## Baselines and ablations
Compare deterministic rules only; rules + approved memory retrieval; candidate program/ranker; and actual supported MIND candidate. Run without memory as an ablation. Keep optional independent ASR identical across comparisons unless ASR itself is the experiment. Record changed variables and costs.

## Promotion gates
Pre-register thresholds using the project's actual requirements before scoring a candidate. Zero tolerance in the release test suite for unauthorized data egress, host mutation, cross-call mixing, fabricated evidence and bypassed training gates. Passing those finite tests is not a guarantee no defect exists.

Require non-regression on known critical diagnostic cases, healthy/ambiguous controls, earlier MIND/CREW tasks when shared weights change, and resource budgets. A better aggregate score cannot hide a critical regression. Training candidates stay inactive until explicit reviewed promotion. Record baseline/candidate/code/data/program hashes and a tested rollback route.

## Results file
Every run includes timestamp, environment, dependency versions, actual commands and exit codes, dataset/split IDs, sample counts/class balance, per-case outcomes, aggregate metrics with denominators, failures, unresolved issues and actual engine. Label mock/synthetic/external-replay/live-call scopes. Leave unavailable metrics null with reasons.
