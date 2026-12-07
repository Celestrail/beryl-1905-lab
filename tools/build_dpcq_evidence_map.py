"""Build an evidence-linked DPCQ map without promoting draft synopses.

Each beat is copied from one selected packet fact and retains its own lane and
fact ID. This is an intermediate source map, not a completed narrative synopsis.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BATCH_DIR = ROOT / ".agnes" / "work" / "dpcq_rollup_batches"
ORIGINAL_DIR = Path(r"G:\My Drive\Web Novel Resources\__FANWIKI_CANON_SORTING__\runs\2026-10-15")
OUT = ROOT / ".agnes" / "work" / "DPCQ_EVIDENCE_LINKED_MAP_2026-10-19.json"


def packet_range(packet: dict) -> list[int] | None:
    value = packet.get("range")
    if isinstance(value, list) and len(value) == 2:
        return value
    name = packet["packet"]
    match = re.search(r"_OUTER_(\d+)(?:_(\d+))?_", name)
    if match:
        return [int(match.group(1)), int(match.group(2) or match.group(1))]
    return None


def chapter_range(packet: dict) -> list[int] | None:
    match = re.search(r"_CH(\d+)_(\d+)_", packet["packet"])
    return [int(match.group(1)), int(match.group(2))] if match else None


def main() -> None:
    sources = sorted(BATCH_DIR.glob("batch_??.jsonl"))
    assert len(sources) == 4, f"Expected four input batches; found {len(sources)}"
    events = []
    all_ids = []
    source_hashes = {}
    original_packet_hashes = {}
    for source in sources:
        raw = source.read_bytes()
        source_hashes[source.name] = hashlib.sha256(raw).hexdigest()
        for line in raw.decode("utf-8").splitlines():
            if not line.strip():
                continue
            packet = json.loads(line)
            facts = packet["facts"]
            original_path = ORIGINAL_DIR / packet["packet"]
            original_bytes = original_path.read_bytes()
            original_packet_hashes[packet["packet"]] = hashlib.sha256(original_bytes).hexdigest()
            original = json.loads(original_bytes.decode("utf-8-sig"))
            original_facts = {fact["fact_id"]: fact for fact in original["facts"]}
            beats = []
            for fact in facts:
                fact_id = fact["id"]
                original_fact = original_facts[fact_id]
                assert fact["statement"].strip() == original_fact["statement"].strip(), fact_id
                assert fact["lane"] == original_fact["lane"], fact_id
                all_ids.append(fact_id)
                beats.append({
                    "text": fact["statement"].strip(),
                    "evidence_fact_ids": [fact_id],
                    "authority_lane": fact["lane"],
                    "entity": fact.get("entity"),
                    "category": fact.get("category"),
                    "source_locator": original_fact.get("locator") or fact_id,
                    "source_path": original_fact.get("source_path") or original.get("source_path"),
                    "verification": original_fact.get("verification"),
                    "source_canon_relation": original_fact.get("source_canon_relation"),
                })
            lanes = sorted({beat["authority_lane"] for beat in beats})
            events.append({
                "event_id": "EVT-DPCQ-PACKET-" + packet["packet"].removesuffix(".json"),
                "work": "DPCQ",
                "source_packet": packet["packet"],
                "source_batch": source.name,
                "source_scope": packet.get("scope"),
                "unit_range": packet_range(packet),
                "chapter_range": chapter_range(packet),
                "chapter_headings": [packet["heading"]] if packet.get("heading") else [],
                "scene_function": "mixed",
                "synopsis": None,
                "synopsis_status": "AWAITING_CLAIM_LEVEL_SOURCE_AUDIT",
                "participants": list(dict.fromkeys(f.get("entity") for f in facts if f.get("entity"))),
                "beats": beats,
                "outcome": None,
                "evidence_fact_ids": [f["id"] for f in facts],
                "authority_lane": lanes[0] if len(lanes) == 1 else "MIXED",
                "confidence": "source_excerpt_only",
            })
    events.sort(key=lambda event: (event["chapter_range"] or event["unit_range"] or [10**9])[0])
    duplicates = [key for key, count in Counter(all_ids).items() if count > 1]
    assert not duplicates, f"Duplicate fact IDs: {duplicates[:5]}"
    assert len(events) == 155, f"Expected 155 packets; found {len(events)}"
    assert len(all_ids) == 5306, f"Expected 5306 facts; found {len(all_ids)}"
    result = {
        "schema_version": "DPCQ_SYNOPSIS_MAP_v1",
        "status": "EVIDENCE_LINKED_INTERMEDIATE_NOT_FINAL_SYNOPSIS",
        "method": "One beat per selected source fact; wording copied from packet statement; no inferred causal, state, or plot claims.",
        "input_sha256": source_hashes,
        "original_packet_sha256": original_packet_hashes,
        "source_packet_count": len(events),
        "source_fact_count": len(all_ids),
        "event_nodes": events,
        "audit": {
            "duplicate_fact_ids": duplicates,
            "unlinked_beats": sum(not beat["evidence_fact_ids"] for event in events for beat in event["beats"]),
            "lane_counts": dict(Counter(beat["authority_lane"] for event in events for beat in event["beats"])),
            "mixed_lane_events": sum(event["authority_lane"] == "MIXED" for event in events),
            "pending_synopsis_audits": len(events),
        },
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT), **result["audit"], "events": len(events), "facts": len(all_ids)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
