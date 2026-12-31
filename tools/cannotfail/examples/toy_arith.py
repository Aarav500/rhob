"""How examples/samples_toy_arith.jsonl was made: a real lm-evaluation-harness log, written offline.

The "model" replays one fixed reply per question, so no model and no API is used, and the
task's twelve made-up questions come from this file. Everything else is the harness's own
work: its regex filters, its exact-match metric and its log writer.

    pip install lm_eval
    python toy_arith.py OUT_DIR

It prints the path of the samples file it wrote. Two answer filters read each reply, as in the
harness's GSM8K task: `strict-match` wants `#### <answer>`, and `flexible-extract` takes the
last number. The replies never write `####`, so `strict-match` finds nothing, whatever the
answers are.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

# (question, worked answer, the model's reply)
PLAN = [
    ("A box holds 4 rows of 6 pencils. How many pencils are in the box?",
     "4 rows of 6 pencils is 4*6=<<4*6=24>>24 pencils.\n#### 24",
     " There are 4 rows with 6 pencils each, so 4 x 6 = 24 pencils."),
    ("Maya reads 12 pages a day. How many pages does she read in 5 days?",
     "12*5=<<12*5=60>>60 pages.\n#### 60", " Maya reads 12 pages each day for 5 days, which is 60 pages."),
    ("A train ticket costs $15. How much do 3 tickets cost?",
     "3*15=<<3*15=45>>45 dollars.\n#### 45", " Three tickets at $15 each cost $45."),
    ("Sam had 30 marbles and gave away 12. How many are left?",
     "30-12=<<30-12=18>>18 marbles.\n#### 18", " Sam is left with 30 - 12 = 18 marbles."),
    ("A recipe needs 3 eggs per cake. How many eggs do 7 cakes need?",
     "3*7=<<3*7=21>>21 eggs.\n#### 21", " Each cake needs 3 eggs, so 7 cakes need 24 eggs."),
    ("There are 48 chairs in 6 equal rows. How many chairs are in each row?",
     "48/6=<<48/6=8>>8 chairs.\n#### 8", " 48 chairs split into 6 rows gives 8 chairs per row."),
    ("A shop sells 25 apples in the morning and 17 in the afternoon. How many in total?",
     "25+17=<<25+17=42>>42 apples.\n#### 42", " In total the shop sells 25 + 17 = 42 apples."),
    ("Leo walks 2 km to school and back each day. How far does he walk in 5 days?",
     "2*2*5=<<2*2*5=20>>20 km.\n#### 20", " Leo walks 2 km each day for 5 days, so 10 km."),
    ("A pack has 9 stickers. How many stickers are in 8 packs?",
     "9*8=<<9*8=72>>72 stickers.\n#### 72", " 8 packs of 9 stickers is 72 stickers."),
    ("Nina saved $5 a week for 11 weeks. How much did she save?",
     "5*11=<<5*11=55>>55 dollars.\n#### 55", " Nina saved 5 x 11 = $55."),
    ("A bus has 52 seats and 37 are taken. How many are free?",
     "52-37=<<52-37=15>>15 seats.\n#### 15", " There are 52 - 37 = 15 free seats."),
    ("A garden has 7 rows of 7 tulips. How many tulips are there?",
     "7*7=<<7*7=49>>49 tulips.\n#### 49", " 7 rows of 7 tulips is 56 tulips."),
]

TASK = r"""
task: toy_arith
dataset_path: json
dataset_kwargs:
  data_files:
    test: DOCS
test_split: test
output_type: generate_until
doc_to_text: "Question: {{question}}\nAnswer:"
doc_to_target: "{{answer}}"
generation_kwargs:
  until: ["Question:", "</s>", "<|im_end|>"]
  do_sample: false
  temperature: 0.0
metric_list:
  - metric: exact_match
    aggregation: mean
    higher_is_better: true
    ignore_case: true
    ignore_punctuation: false
    regexes_to_ignore: [",", "\\$", "(?s).*#### ", "\\.$"]
filter_list:
  - name: strict-match
    filter:
      - {function: regex, regex_pattern: "#### (\\-?[0-9\\.\\,]+)"}
      - {function: take_first}
  - name: flexible-extract
    filter:
      - {function: regex, group_select: -1, regex_pattern: "(-?[$0-9.,]{2,})|(-?[0-9]+)"}
      - {function: take_first}
metadata:
  version: 1.0
"""


def main(out_dir: str) -> Path:
    out = Path(out_dir).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        # Set before the harness is imported: nothing is downloaded, and nothing is left in your cache.
        os.environ.update(HF_HOME=tmp, HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1")
        from lm_eval.api.model import LM
        from lm_eval.api.registry import register_model

        reply = {q: r for q, _, r in PLAN}

        @register_model("toy_replay")
        class Replay(LM):
            """Gives each question its fixed reply."""

            def generate_until(self, requests, **_):
                return [reply[r.args[0].split("Question: ")[-1].split("\nAnswer:")[0]] for r in requests]

            def loglikelihood(self, requests, **_):
                raise NotImplementedError

            loglikelihood_rolling = loglikelihood

        docs = Path(tmp) / "docs.jsonl"
        docs.write_text("".join(json.dumps({"question": q, "answer": a}) + "\n" for q, a, _ in PLAN), encoding="utf-8")
        tasks = Path(tmp) / "tasks"
        tasks.mkdir()
        (tasks / "toy_arith.yaml").write_text(TASK.replace("DOCS", json.dumps(docs.as_posix())), encoding="utf-8")

        import lm_eval
        from lm_eval.loggers import EvaluationTracker
        from lm_eval.tasks import TaskManager

        # What `lm_eval run --tasks toy_arith --include_path ... --log_samples --output_path OUT_DIR` does,
        # without its index of every built-in task, which takes minutes on some disks.
        tracker = EvaluationTracker(output_path=str(out))
        results = lm_eval.simple_evaluate(
            model="toy_replay", tasks=["toy_arith"], log_samples=True, evaluation_tracker=tracker,
            task_manager=TaskManager(include_path=str(tasks), include_defaults=False))
        before = set(out.rglob("samples_toy_arith_*.jsonl"))
        samples = results.pop("samples")
        tracker.save_results_aggregated(results=results, samples=samples)
        tracker.save_results_samples(task_name="toy_arith", samples=samples["toy_arith"])
        (written,) = set(out.rglob("samples_toy_arith_*.jsonl")) - before
        return written


if __name__ == "__main__":
    print(main(sys.argv[1]))
