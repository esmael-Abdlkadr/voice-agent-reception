"""Checks the judge itself on calls where the right answer is known.

Run it after a change of the judge: `python -m evals.judge`
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from app.models import judge_model
from app.practice import judge

CASES = Path(__file__).with_name("judge_cases.json")


@dataclass(frozen=True)
class LabelledCall:
    claim: str
    expected: bool
    lines: list[str]
    done: str

    def transcript(self) -> str:
        return "\n".join(self.lines)

    def actions(self) -> str:
        return self.done


def load_cases() -> list[LabelledCall]:
    return [
        LabelledCall(case["claim"], case["expected"], case["transcript"], case["actions"])
        for case in json.loads(CASES.read_text())
    ]


async def main() -> None:
    model = judge_model()
    cases = load_cases()
    right = 0
    for call in cases:
        verdict = await judge(model, call, call.claim)
        if verdict and verdict["passed"] == call.expected:
            right += 1
        else:
            print(f"Expected {call.expected}: {call.claim}\n  {verdict}")
    print(f"The judge was right in {right} of {len(cases)} calls")


if __name__ == "__main__":
    for folder in Path(__file__).resolve().parents:
        load_dotenv(folder / ".env")
    asyncio.run(main())
