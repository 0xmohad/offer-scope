# OfferScope

OfferScope is an experimental GenLayer Intelligent Contract for checking whether a short public offer headline is consistent with the terms supplied by its submitter. It helps reviewers spot potentially missing material conditions. It is not a legal opinion, an advertising certification, or proof that an offer is genuine.

## How it works

1. A submitter records a headline and its terms. The record starts as `PENDING`.
2. Only the submitter can request an assessment. The leader compares the supplied text using an LLM and proposes three classifications and an exact quotation from the terms.
3. Each validator independently repeats the assessment. The three classifications must match the leader's classifications. The quoted text must be an exact substring of the submitted terms, but validators do not need to choose the same quote.
4. Once the nondeterministic block returns, deterministic rules map the classifications to `ALIGNED`, `REVIEW_NEEDED`, or `INCONCLUSIVE`. A contradiction, omitted material condition, or overbroad scope takes priority as `REVIEW_NEEDED`. Otherwise any uncertainty yields `INCONCLUSIVE`.
5. After assessment, the submitter can create a new version with a changed headline and the same terms. Versions link to their parent and child, and the original record remains readable. There can be up to three revisions in a chain.

The contract rejects malformed model output or a quotation not present in the supplied terms. On unsuccessful consensus the assessment should not be committed. That behavior still needs verification on the target network.

## Interface

- `submit(headline, terms)`: Create a record and return its ID.
- `assess(record_id)`: Assess a pending record. Submitter only.
- `revise(record_id, headline)`: Create a linked version after assessment. Submitter only.
- `get_record(record_id)`: Return the JSON record.
- `get_count()`: Return the number of records.

Headlines must contain 10 to 500 characters after trimming. Terms must contain 20 to 4,000 characters after trimming.

## Limitations and safety

- All submitted text and results may be public and durable. Do not submit personal information, confidential documents, or secrets. LLM processing may involve external services depending on the network.
- The contract checks supplied text, not the real offer, source authenticity, legal compliance, or whether omitted external terms exist. A quote proves only that the substring occurs in the supplied terms, not that the interpretation is correct.
- Model outputs and validator agreement can be wrong or influenced by malicious instructions in the supplied text. Prompt instructions are not a security boundary. Human review is necessary for all outcomes, including `ALIGNED`.
- Submitters control their own inputs and assessments. A result is not an independent endorsement of the submitter or a reliable seal for consumers.
- Strict agreement on three classifications can result in no consensus when validators disagree. There is no on-chain dispute process. Revisions cannot change the terms; submit a separate record if terms change.
- Anyone can create records. No anti-spam, deletion, expiry, economic mechanism, or audit is implemented. This is not production-ready.

## Local checks

The contract was checked locally with `genvm-linter` 0.11.0 using a cached GenVM v0.2.16 bundle. Syntax compilation, lint, and type checking passed. Ten Python fake-SDK tests and ten Direct Mode tests passed. The Direct Mode tests used `genlayer-test` 0.29.2, a cached v0.2.16 SDK bundle, and mocked LLM responses. One test invokes the captured validator with matching and conflicting mocked answers. These tests do not execute real network consensus, real models, or Studio deployment. The Direct Mode tests explicitly request SDK v0.2.16. Downloading that SDK failed in this environment, so a compatible cached bundle was used. A fresh environment may need its own compatible cache or working SDK download. Python 3.13 was used for these checks.

Install the test dependencies before running the commands below:

```sh
python -m pip install genvm-linter==0.11.0 genlayer-test==0.29.2 pytest
```

```sh
python -m py_compile contracts/offer_scope.py
genvm-lint check contracts/offer_scope.py
genvm-lint typecheck contracts/offer_scope.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests/test_simulated.py -q
python -m pytest tests/test_offer_scope.py -q
```

## Studio test evidence

An experimental deployment was made to GenLayer Studio at [`0xcE28f6E442CCdfC893884dBE8e9518a2151C65F8`](https://explorer-studio.genlayer.com/address/0xcE28f6E442CCdfC893884dBE8e9518a2151C65F8). The initial submitted headline promised free delivery on every order, while its terms restricted free delivery to orders over fifty euros. The [assessment transaction](https://explorer-studio.genlayer.com/tx/0xb67f4c2d77c766471c01877d9d130e5daf1d563a430e0b5673cff24929e26027) was finalized with consensus accepted and returned `REVIEW_NEEDED`.

The submitter [created a revision](https://explorer-studio.genlayer.com/tx/0x055d52c3c31ecc915384e9980d08bb4efb985a9396fe203069eb2dc685bc2783) with the headline "Free delivery on orders over fifty euros" and unchanged terms. The [revised assessment](https://explorer-studio.genlayer.com/tx/0x911f58acc4bee566678cfe8528b690cb56d35d7da4035f0aa4314b6e8a150005) was finalized with consensus accepted and returned `ALIGNED`.

These are two observed examples, not proof of general accuracy or security. The first assessment classified `material_condition` as `DISCLOSED` despite the headline omitting the threshold. Other fields caused `REVIEW_NEEDED`. This illustrates that individual model classifications can be questionable even when the final status looks reasonable. No independent security audit has been performed.
