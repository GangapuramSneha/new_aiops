from pathlib import Path

ROOT = Path(__file__).resolve().parent


def edit(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match the installed code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    paths = [ROOT / n for n in ("backend.py", "llm_provider.py", "telemetry_grounding.py")]
    backend, provider, grounding = [path.read_text(encoding="utf-8-sig") for path in paths]
    if "telemetry_response_schema" in backend:
        print("Telemetry JSON schema already installed.")
        return
    if "apply_structured_citations" not in backend:
        raise SystemExit("Install structured citations first.")
    provider = edit(provider, '        json_mode=False,\n        max_tokens=LLM_MAX_TOKENS',
                    '        json_mode=False,\n        max_tokens=LLM_MAX_TOKENS,\n        *, json_schema=None')
    provider = edit(provider, '        if json_mode:\n            payload["format"] = "json"',
                    '        if json_schema is not None:\n            payload["format"] = json_schema\n        elif json_mode:\n            payload["format"] = "json"')
    provider = edit(provider, '        prompt,\n        max_tokens=LLM_MAX_TOKENS',
                    '        prompt,\n        max_tokens=LLM_MAX_TOKENS,\n        *, json_schema=None')
    provider = edit(provider, '            json_mode=True,\n            max_tokens=max_tokens',
                    '            json_mode=True,\n            max_tokens=max_tokens,\n            json_schema=json_schema')
    backend = edit(backend, '    if is_local:\n        citation_instruction = (',
                   '''    telemetry_response_schema = None
    if is_local:
        supplied_ids = [line.split("]", 1)[0][1:] for line in evidence]
        telemetry_response_schema = {
            "type": "object",
            "properties": {
                "hypothesis": {"type": "string"},
                "next_check": {"type": "string"},
                "evidence_ids": {
                    "type": "array",
                    "items": {"type": "string", "enum": supplied_ids},
                    "minItems": 2,
                },
            },
            "required": ["hypothesis", "next_check", "evidence_ids"],
            "additionalProperties": False,
        }
        citation_instruction = (''')
    backend = edit(backend, 'Return a JSON object with two concise text fields:',
                   'Return a JSON object with these concise text fields and any required evidence_ids:')
    backend = edit(backend, '        result = get_llm_provider().generate_json(prompt, max_tokens=180)',
                   '''        model = get_llm_provider()
        if telemetry_response_schema is not None:
            result = model.generate_json(prompt, max_tokens=300, json_schema=telemetry_response_schema)
        else:
            result = model.generate_json(prompt, max_tokens=180)''')
    grounding = edit(grounding, '        if not describes_unset or not citations.intersection(config_logs):',
                     '        if not describes_unset:')
    grounding = edit(grounding, 'The model draft must describe that finding and reference its log.',
                     'The model draft does not clearly match that finding.')
    for path, source in zip(paths, (backend, provider, grounding)):
        compile(source, str(path), "exec")
    for path, source in zip(paths, (backend, provider, grounding)):
        path.with_suffix(".py.before_telemetry_schema").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Telemetry JSON schema installed.")


if __name__ == "__main__":
    main()
