"""Look at every client and peer image or video once and save what it shows, so no request pays for it again."""
import base64
import json
import sys

import data
from llm import Gemini
from tools import CREATIVES

PROMPT = """Describe each advertising file for a reviewer who must decide what viewers saw. Files are labelled before they appear.
Report only what is visible or audible. Quote on-screen text exactly. Do not judge quality or guess at performance.
For a video, list every scene in order with start and end in seconds from the start of the file, and transcribe any speech.
For an image, return one scene with start and end 0. Give exact colours, object counts, people, products and visible text."""
SCHEMA = {"type": "array", "items": {"type": "object", "required": ["file", "description", "scenes"], "properties": {
    "file": {"type": "string"}, "description": {"type": "string"},
    "scenes": {"type": "array", "items": {"type": "object", "required": ["from_s", "to_s", "shows", "text"], "properties": {
        "from_s": {"type": "number"}, "to_s": {"type": "number"}, "shows": {"type": "string"},
        "text": {"type": "string"}, "speech": {"type": "string"}}}}}}}
MAX_FILES, MAX_BYTES = 8, 10_000_000


def media_files():
    ads = {}
    for r in data.requests().values():
        ads |= data.evidence(r)["ads"]
    for r in {r["campaign_id"]: r for r in data.requests().values()}.values():
        for s in data.peers(r | {"as_of": "9999-12-31"}):
            ads |= s["ads"]
    return sorted({p for a in ads.values() for p in a["media_paths"]})


def batches(files):
    """Group files under the request size limit. Keeping a folder together lets the model contrast variants."""
    group, size = [], 0
    for f in files:
        n = (data.DATASET / f).stat().st_size
        if group and (len(group) == MAX_FILES or size + n > MAX_BYTES):
            yield group
            group, size = [], 0
        group.append(f)
        size += n
    if group:
        yield group


def describe(client, files):
    parts = [{"text": PROMPT}]
    for f in files:
        kind = "video/mp4" if f.endswith(".mp4") else "image/jpeg"
        parts += [{"text": f"File: {f}"}, {"inlineData": {
            "mimeType": kind, "data": base64.b64encode((data.DATASET / f).read_bytes()).decode()}}]
    reply = client.generate({"contents": [{"role": "user", "parts": parts}], "generationConfig": {
        "responseMimeType": "application/json", "responseSchema": SCHEMA}})
    found = json.loads("".join(p.get("text", "") for p in reply["parts"] if not p.get("thought")))
    return {x["file"]: {k: x[k] for k in ("description", "scenes")} for x in found if x["file"] in files}


def main(offline=False):
    notes = json.loads(CREATIVES.read_text(encoding="utf-8")) if CREATIVES.exists() else {}
    client = Gemini("gemini-3.8-flash", offline)
    for group in batches([f for f in media_files() if f not in notes]):
        found = describe(client, group)
        if missed := sorted(set(group) - set(found)):
            print("not described:", *missed)
        notes |= found
        CREATIVES.write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(notes)} files described, {client.remaining()} calls left today")


if __name__ == "__main__":
    main("--offline" in sys.argv)
