"""LLM access — one function. Uses Anthropic when ANTHROPIC_API_KEY is set and the
SDK is installed; otherwise returns a canned stub so the app runs with no key.
"""
import os

MODEL = "claude-sonnet-5"


def complete(system: str, prompt: str) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        try:
            import anthropic

            client = anthropic.Anthropic(api_key=key)
            msg = client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
            return "".join(b.text for b in msg.content if b.type == "text")
        except Exception as exc:  # missing SDK, bad key, network — fall back, never 500
            print(f"[llm] stub fallback: {exc}")
    return (
        "[stub LLM — real model not enabled] Canned response over the retrieved "
        f"context. Prompt preview: {prompt[:300].replace(chr(10), ' ')}"
    )
