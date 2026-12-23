"""Validate the physical record chain before committing a WP2 batch."""

import json
from collections import Counter


def audit(cur, batch, out):
    cur.execute(
        """SELECT filename,source_count,raw_count,staged_count,accepted_count,
                   rejected_count,quarantined_count FROM rx_file_balance
                   WHERE batch_id=:batch ORDER BY filename""",
        dict(batch=batch),
    )
    files = []
    totals = Counter()
    for filename, n, raw, stage, accepted, rejected, held in cur.fetchall():
        if not n == raw == stage == accepted + rejected + held:
            raise ValueError(f"Unbalanced file {filename}")
        counts = dict(
            source=n,
            raw=raw,
            staged=stage,
            accepted=accepted,
            rejected=rejected,
            quarantined=held,
        )
        files.append(dict(filename=filename, **counts))
        totals.update(counts)
    if not files:
        raise ValueError("No files registered")
    cur.execute(
        """SELECT dataset,outcome,reason,COUNT(*) FROM rx_outcome
                   WHERE batch_id=:batch AND outcome<>'ACCEPTED'
                   GROUP BY dataset,outcome,reason ORDER BY dataset,outcome,reason""",
        dict(batch=batch),
    )
    reasons = [
        dict(dataset=d, outcome=o, reason=r, count=n) for d, o, r, n in cur.fetchall()
    ]
    if sum(r["count"] for r in reasons) != totals["rejected"] + totals["quarantined"]:
        raise ValueError("Unbalanced exceptions")
    (out / "balance.json").write_text(json.dumps(files, indent=2))
    (out / "issues.json").write_text(json.dumps(reasons, indent=2))
    return dict(files=len(files), **totals)
