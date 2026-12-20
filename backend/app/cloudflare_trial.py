"""Run one synthetic selector request after confirming the account remains Free."""
import argparse
import json
from time import perf_counter

from .cloudflare_inference import CloudflareSelector, cloudflare_https
from .provider_router import ProviderUnavailable
from .windows_credentials import read_token


def run_trial(account_id):
    metrics = {}

    def measured_transport(path, headers, body):
        start = perf_counter()
        status, raw = cloudflare_https(path, headers, body)
        metrics["latency_ms"] = round((perf_counter() - start) * 1000)
        metrics["http_status"] = status
        if status == 200:
            usage = json.loads(raw).get("usage", {})
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                value = usage.get(key)
                if type(value) is int and value >= 0:
                    metrics[key] = value
        return status, raw

    provider = CloudflareSelector(account_id, read_token(), "@cf/google/gemma-4-26b-a4b-it",
                                  transport=measured_transport)
    response = provider.respond_with_context({"topic": "visit_prep", "medicine_list": False,
                                               "reviewed_report": False})
    metrics["approved_output"] = bool(response)
    if "prompt_tokens" in metrics and "completion_tokens" in metrics:
        # Published Gemma token prices and Workers AI Neuron price provide an estimate.
        dollars = (metrics["prompt_tokens"] * 0.10 + metrics["completion_tokens"] * 0.30) / 1_000_000
        metrics["estimated_neurons"] = round(dollars / 0.011 * 1000, 2)
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--confirm-free-no-billing", action="store_true", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run_trial(args.account_id), indent=2))
    except (OSError, ValueError, ProviderUnavailable):
        raise SystemExit("Synthetic trial failed. Check account eligibility and credential access.") from None


if __name__ == "__main__":
    main()
