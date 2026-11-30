"""Check every candidate model before spending money: one tiny structured-output request each.

  python -m eval.check_models                 # all models in eval/models.json
  python -m eval.check_models --list          # model ids your keys can use, per provider (to fill models.json)
  python -m eval.check_models --models claude-haiku-5-5 gpt-small

For each model it reports whether the id is set, the provider key is present, the id exists for your
account, a ~50-token request returns JSON matching a simple schema, and the provider accepts every
real stage schema (providers differ in which JSON-schema features they allow). Cost is about a cent per
model. Keys are read from .env and never printed.
"""
from __future__ import annotations

import argparse
import sys

from eval.run_selection import load_models
from fmclean.fm import schemas
from fmclean.fm.client import KEY_VARS, ModelSpec, has_credentials, list_models, load_env, make_client

PING_SYSTEM = "You are a connectivity check. Reply only with the requested JSON."
PING_USER = 'Return {"ok": true, "echo": "pong"}.'
PING_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["ok", "echo"],
               "properties": {"ok": {"type": "boolean"}, "echo": {"type": "string"}}}
STAGE_SCHEMAS = {"semantic_profile": schemas.SEMANTIC_PROFILE, "issues": schemas.ISSUES,
                 "issue_judgements": schemas.JUDGED_ISSUES,
                 "recommendation": schemas.RECOMMENDATION, "category_proposal": schemas.CATEGORY_PROPOSAL,
                 "category_mapping": schemas.CATEGORY_MAPPING, "explanation": schemas.EXPLANATION}


def check(spec: ModelSpec, known_ids: list[str] | None = None, stage_schemas: bool = True) -> dict:
    """One model's readiness. known_ids: ids the provider reports for this account (None = unknown).
    stage_schemas: also send every real stage schema (catches schema features a provider rejects)."""
    row = {"name": spec.name, "provider": spec.provider, "model": spec.model, "ok": False, "note": ""}
    if spec.model == "TODO":
        row["note"] = "model id not set in eval/models.json"
        return row
    if not has_credentials(spec.provider):
        row["note"] = f"no API key ({' or '.join(KEY_VARS.get(spec.provider, []))} in .env)"
        return row
    if known_ids is not None and spec.model not in known_ids:
        row["note"] = "id not in your account's model list (check spelling); "
    client = make_client(spec, use_cache=False)
    res = client.complete_json(PING_SYSTEM, PING_USER, PING_SCHEMA, schema_name="ping", stage="check")
    costs = [res.cost(spec)]
    row.update(latency_s=res.latency_s, input_tokens=res.input_tokens, output_tokens=res.output_tokens,
               schema_valid=res.schema_valid)
    if res.error:
        row["note"] += res.error[:200]
    elif not res.schema_valid:
        row["note"] += f"answered, but not in the required JSON format: {res.raw_text[:120]!r}"
    else:
        rejected = []
        # the stage schemas test the provider's API; the offline demo model has none
        for name, sch in (STAGE_SCHEMAS.items() if stage_schemas and spec.provider != "fake" else []):
            r = client.complete_json(PING_SYSTEM, "Return a minimal valid example.", sch, schema_name=name,
                                     stage="check")
            costs.append(r.cost(spec))
            if r.error:
                rejected.append(f"{name}: {r.error[:160]}")
        if rejected:
            row["note"] += "stage schema rejected: " + " | ".join(rejected)
        else:
            row["ok"] = True
            if spec.price_in is None or spec.price_out is None:
                row["note"] += "works; prices not set in eval/models.json (cost can't be computed)"
    row["cost_usd"] = sum(costs) if all(c is not None for c in costs) else None
    return row


def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--list", action="store_true", help="list model ids available to your keys, then exit")
    ap.add_argument("--quick", action="store_true", help="only the ping, not every stage schema")
    args = ap.parse_args()
    specs = load_models(args.models)

    providers = sorted({s.provider for s in specs} | ({"anthropic", "openai", "gemini", "ollama"} if args.list else set()))
    known: dict[str, list[str] | None] = {}
    for p in providers:
        if p != "ollama" and not has_credentials(p):
            known[p] = None
            continue
        try:
            known[p] = list_models(p)
        except Exception as e:  # no network, Ollama not running, key without list permission
            known[p] = None
            if args.list:
                print(f"{p}: could not list models ({type(e).__name__}: {str(e)[:120]})")
    if args.list:
        for p, ids in known.items():
            if ids is not None:
                print(f"\n{p} ({len(ids)} models):\n  " + "\n  ".join(ids))
            elif p != "ollama" and not has_credentials(p):
                print(f"\n{p}: no API key in .env")
        return

    rows = [check(s, known.get(s.provider), stage_schemas=not args.quick) for s in specs]
    print(f"\n{'model':<20} {'provider':<10} {'status':<8} {'latency':>8} {'cost':>10}  note")
    for r in rows:
        cost = r.get("cost_usd")
        print(f"{r['name']:<20} {r['provider']:<10} {'OK' if r['ok'] else 'FAIL':<8} "
              f"{(str(r.get('latency_s', '')) + 's') if r.get('latency_s') is not None else '':>8} "
              f"{'' if cost is None else f'${cost:.5f}':>10}  {r['note']}")
    ready = [r["name"] for r in rows if r["ok"]]
    print(f"\nReady: {', '.join(ready) or 'none'}")
    sys.exit(0 if ready and all(r["ok"] for r in rows if r["model"] != "TODO") else 1)


if __name__ == "__main__":
    main()
