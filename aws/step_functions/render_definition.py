"""Render the workflow with the deployed Lambda ARN."""
import argparse
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lambda-arn", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    text = Path(__file__).with_name("lake_pipeline.asl.json").read_text(encoding="utf-8")
    definition = json.loads(text.replace("${VALIDATOR_LAMBDA_ARN}", a.lambda_arn))
    Path(a.output).write_text(json.dumps(definition, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
