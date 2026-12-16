"""Evaluate the constrained local selector using fixed synthetic flags only."""
import argparse
import json
from time import perf_counter

from .local_inference import GUIDANCE, LocalLlamaProvider, allowed_choices
from .provider_router import ProviderUnavailable

CASES = (
    {'topic': 'general', 'medicine_list': False, 'reviewed_report': False, 'prior_turns': 0, 'source_count': 0},
    {'topic': 'visit_prep', 'medicine_list': False, 'reviewed_report': True, 'prior_turns': 2, 'source_count': 1},
    {'topic': 'medication_questions', 'medicine_list': True, 'reviewed_report': False, 'prior_turns': 1, 'source_count': 0},
)


def evaluate(port):
    provider = LocalLlamaProvider(port)
    results = []
    for case in CASES:
        start = perf_counter()
        try:
            response = provider.respond_with_context(case)
            allowed = allowed_choices(case)
            valid = any(response.endswith(GUIDANCE[choice]) for choice in allowed)
        except ProviderUnavailable:
            valid = False
        results.append({'topic': case['topic'], 'valid': valid,
                        'elapsed_ms': round((perf_counter() - start) * 1000)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--confirm-trusted-local', action='store_true', required=True,
                        help='Confirm this port belongs to a trusted local inference server')
    args = parser.parse_args()
    try:
        results = evaluate(args.port)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(results, indent=2))
    raise SystemExit(0 if all(r['valid'] for r in results) else 1)


if __name__ == '__main__':
    main()
