"""One Claude API call per draft. It receives chart facts, answers and the note, never the name or birth details."""
from __future__ import annotations

import json
import time

from ..acharya import agent

_pause = time.sleep  # tests replace this


def draft(prompt: str) -> dict:
    last = "The AI draft could not be made"
    for i in range(3):
        try:
            r = agent.client().messages.create(model=agent.settings.model, max_tokens=8000, messages=[{"role": "user", "content": prompt}])
        except Exception as e:  # network, rate limit, server error: try again, then give up cleanly
            last = f"The AI service could not be reached ({type(e).__name__})"
            _pause(1.5 * (i + 1))
            continue
        t = "".join(getattr(b, "text", "") for b in r.content if getattr(b, "type", "") == "text")
        try:
            o = json.loads(t[t.index("{"): t.rindex("}") + 1])
        except ValueError:
            last = "The AI draft was not readable"
            continue
        secs = [{"title": str(s.get("title") or "")[:200], "text": str(s.get("text") or "")[:4000],
                 "basis": [str(x) for x in s.get("basis") or [] if isinstance(s.get("basis"), list)]}
                for s in (o.get("sections") if isinstance(o.get("sections"), list) else [])[:6] if isinstance(s, dict)]
        if not secs:
            last = "The AI draft was empty"
            continue
        return {"sections": secs, "for_astrologer": str(o.get("for_astrologer") or ""),
                "flags": [str(x) for x in o.get("flags") or []] if isinstance(o.get("flags"), list) else []}
    raise RuntimeError(last)
