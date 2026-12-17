# Second prior-art search for the owner-ready claims

Run by the lead at about 04:45 on 2026-12-05. These records are not part of the ledger.

G4 is a single Codex search, and its results vary from run to run. SV-0032 and SV-0040 each picked up a blocking item on a later run that the first run missed. Before the owner reviews the four claims that had passed G0 to G8, each one got a second, independent search from the other provider. The Claude G4 lane used the same prompt and sandbox (`pipeline/agents/run_gate.py <copy> G4 --lane b --agent claude`). It ran on a scratch copy of the candidate holding only its G0 and G1 records, so it started without the first search's leads.

| Claim | Queries | Blocking upstream matches | Same mistake in other code (cite only) |
| --- | --- | --- | --- |
| SV-0001 | 35 | 0 | 0 |
| SV-0006 | 39 | 0 | 2 |
| SV-0022 | 39 | 0 | 0 |
| SV-0034 | 37 | 0 | 3 |
| SV-0043 | 36 | 0 | 0 |
| SV-0044 | 41 | 0 | 0 |
| SV-0061 | 38 | 0 | 2 |
| SV-0052 | 39 | 0 | 2 |
| SV-0067 | 30 | 0 | 0 |
| SV-0068 | 25 | 0 | 0 |

Both searches agree for all four. The three claims that reached G8 later (SV-0043, SV-0044, SV-0061) got the same second search at about 05:25, and it also found no blocking match. SV-0061's two same-mechanism items are the overflow in randint's PMF (scipy#19759, fixed by #21353), which changed other code. SV-0052 (v3) was searched at about 05:50 and also has no blocking match. Its two same-mechanism items are pandas#34315 and its fix #37207, which made `closed` work for fixed unweighted windows in `FixedWindowIndexer` and did not touch `Window._apply`, the weighted path the reproducer runs. SV-0067 (bradford moments) was searched at about 06:20 and has no blocking or same-mechanism match; its related items include scipy#6216 and #6239, which fixed bradford's `cdf` and `ppf` for small c. Making the second search a required G4 lane would need a ledger rule for combining two G4 lanes, and every G4 record would have to be rerun (MORNING.md, decision 8).

SV-0068 (exponweib sf/isf) reached G8 at 11:56 and got the same second search at about 12:10: 25 queries, no blocking match, nine related items (the 2023 PR that introduced `_sf`/`_isf`, #18269, among them). SV-0069 has none: it was withdrawn at G0 as a duplicate of SV-0006.
