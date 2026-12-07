"""Audit provisional DPCQ synopsis packets against their selected evidence.

This checks structural and authority-lane integrity. It cannot prove that prose
claims follow from excerpts; those still require a source-level human audit.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BATCH_DIR = ROOT / ".agnes" / "work" / "dpcq_rollup_batches"
OUT = ROOT / ".agnes" / "work" / "dpcq_rollup_audit_2026-10-19.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    packets = [
        json.loads(line)
        for path in sorted(BATCH_DIR.glob("batch_??.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    all_ids = [fact["id"] for packet in packets for fact in packet["facts"]]
    report = {
        "status": "PROVISIONAL_AUDIT_ONLY",
        "source_packets": len(packets),
        "selected_facts": len(all_ids),
        "duplicate_fact_ids": [id_ for id_, n in Counter(all_ids).items() if n > 1],
        "fact_lanes": dict(Counter(fact["lane"] for p in packets for fact in p["facts"])),
        "batch_audits": [],
        "manual_source_checks": [
            {
                "packet": "SEMANTIC_FACT_PACKET_DPCQ_CH001_005_2026-10-16.json",
                "finding": "The batch-01 candidate says Xiao Yan issues a severance declaration and Three-Year Agreement. Neither event occurs in its six selected evidence excerpts. The candidate may be true in the full novel, but this packet does not ground those claims.",
                "disposition": "Do not promote this candidate as evidence-grounded without linking additional verified source lines.",
            },
            {
                "packet": "SEMANTIC_FACT_PACKET_DPCQ_OUTER_651_660_2026-10-17.json",
                "finding": "The batch-04 candidate says Yao Lao awakens. Its selected OU660 excerpt ends with the ring vibrating and a soul ripple sounding against the cauldron; it does not establish awakening.",
                "disposition": "Limit the claim to the observed soul ripple or link a later verified source line.",
            },
        ],
    }
    required_scene = {
        "event_id", "work", "unit_range", "chapter_headings", "scene_function",
        "synopsis", "participants", "beats", "outcome", "evidence_fact_ids",
        "authority_lane", "confidence",
    }
    for path in sorted(BATCH_DIR.glob("batch_??_rollup.json")):
        rollup = load_json(path)
        batch_no = path.name.split("_")[1]
        inputs = [
            json.loads(line)
            for line in (BATCH_DIR / f"batch_{batch_no}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        nodes = rollup.get("event_nodes", [])
        batch = {
            "file": path.name,
            "input_packets": len(inputs),
            "nodes": len(nodes),
            "packet_order_matches": len(nodes) == len(inputs) and all(
                n.get("source_packet") == p.get("packet") for n, p in zip(nodes, inputs)
            ),
            "missing_scene_fields": Counter(),
            "missing_evidence_links": [],
            "mixed_lane_nodes_labeled_primary": [],
            "unit_range_mismatches": [],
            "claim_level_evidence_links_present": 0,
        }
        for i, (node, packet) in enumerate(zip(nodes, inputs)):
            for field in required_scene - node.keys():
                batch["missing_scene_fields"][field] += 1
            packet_ids = {fact["id"] for fact in packet["facts"]}
            missing = sorted(set(node.get("evidence_fact_ids", [])) - packet_ids)
            if missing:
                batch["missing_evidence_links"].append({"node": i, "ids": missing})
            lanes = {fact["lane"] for fact in packet["facts"]}
            if len(lanes) > 1 and node.get("authority_lane") == "PRIMARY_SOURCE_CANON":
                batch["mixed_lane_nodes_labeled_primary"].append(i)
            if isinstance(packet.get("range"), list) and node.get("unit_range") != packet["range"]:
                batch["unit_range_mismatches"].append(i)
            if node.get("beat_evidence") or node.get("claim_evidence"):
                batch["claim_level_evidence_links_present"] += 1
        batch["missing_scene_fields"] = dict(batch["missing_scene_fields"])
        report["batch_audits"].append(batch)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
