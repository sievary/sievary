// Turn a gate's result object into a few readable facts. Only fields named here are shown; transcripts,
// local paths and raw tool output stay in the JSON record, which every row links to.
import type { EvidenceRecord } from "./data";

export type Fact = { label: string; value: string; code?: boolean; href?: string };

const yes = (v: unknown) => (v === true ? "yes" : v === false ? "no" : "unknown");
const covers: Record<string, string> = { yes: "its fix covers this claim. ", no: "its fix does not cover this claim. ", no_fix: "no fix written yet. ", unknown: "unclear whether its fix covers this claim. " };
const clip = (s: unknown, n = 320) => {
  const t = String(s ?? "").trim();
  return t.length > n ? t.slice(0, n - 1).trimEnd() + "…" : t;
};

export function facts(r: EvidenceRecord): Fact[] {
  const x = r.result as Record<string, any>;
  if (!x || x.error) return x?.error ? [{ label: "Error", value: clip(x.error) }] : [];
  switch (r.gate) {
    case "G1":
      return (["pinned", "main"] as const).flatMap((k) =>
        x[k]?.commit ? [{ label: k === "pinned" ? "Pinned commit" : "Main at replay", value: `${String(x[k].commit).slice(0, 10)}: bug ${x[k].bug_present ? "present" : "absent"}`, code: false }] : [],
      );
    case "G2":
      return [
        { label: "Derived value", value: clip(x.derived_expected, 200), code: true },
        { label: "Method", value: clip(x.method, 260) },
        ...(x.confidence ? [{ label: "Confidence", value: x.confidence }] : []),
      ];
    case "G3":
      return [
        ...(x.argument_type ? [{ label: "Refuter's best case", value: `${String(x.argument_type).replaceAll("_", " ")}, ${x.strength}${x.concede ? ", conceded" : ""}` }] : []),
        { label: "Strongest counterargument", value: clip(x.strongest_counterargument, 420) },
      ];
    case "G4":
      return [
        { label: "Searches", value: `${(x.queries ?? []).length} queries; fixed on main: ${yes(x.fixed_on_main === true ? true : x.fixed_on_main === false ? false : undefined)}` },
        ...((x.matches ?? []) as any[]).slice(0, 6).map((m) => ({ label: `Match, ${String(m.relation).replaceAll("_", " ")}`, value: clip((covers[m.fix_covers_claim] ?? "") + m.note, 260), href: m.url })),
      ];
    case "G5":
      return [
        { label: "Severity", value: `${x.severity ?? "?"}${x.total != null ? `, ${x.total} of 12` : ""}` },
        ...(x.scores ? [{ label: "Scores", value: Object.entries(x.scores).map(([k, v]) => `${k} ${v}`).join(", ") }] : []),
        ...(x.latest_release ? [{ label: "Latest release", value: x.latest_release.checked ? `${x.latest_release.project} ${x.latest_release.version}: ${x.latest_release.bug_present ? "has the bug" : "gives the correct result"}` : "not checked" }] : []),
      ];
    case "G6": {
      if (r.lane === "review") {
        const hunks = (x.hunks ?? []) as any[];
        return [
          { label: "Patch scope", value: `${hunks.filter((h) => h.needed).length} of ${hunks.length} changes needed for the claim` },
          ...(x.min_versions_why ? [{ label: "Minimum supported versions", value: `${x.min_versions_ok === true ? "compatible" : x.min_versions_ok === false ? "not compatible" : "not established"}. ${clip(x.min_versions_why, 200)}` }] : []),
          ...((x.unrelated_changes ?? []) as string[]).slice(0, 4).map((u) => ({ label: "Unrelated change", value: clip(u, 220) })),
          ...((x.left_unfixed ?? []) as string[]).slice(0, 4).map((u) => ({ label: "Still wrong after the patch", value: clip(u, 220) })),
        ];
      }
      const s = x.diff_stats ?? {};
      const fl = s.fix ? s.fix.added + s.fix.removed : null;
      const tl = s.test ? s.test.added + s.test.removed : null;
      return [
        { label: "Regression test", value: `fails before the fix: ${yes(x.test_fails_before)}; passes after: ${yes(x.test_passes_after)}` },
        ...(fl != null ? [{ label: "Patch size", value: `${fl} changed lines in the fix, ${tl} in the test` }] : []),
        ...(x.neighbor_tests?.new_failures ? [{ label: "Neighbouring tests", value: x.neighbor_tests.new_failures.length ? `new failures: ${x.neighbor_tests.new_failures.join(", ")}` : "no new failures" }] : []),
      ];
    }
    case "G7":
      return [
        { label: "Prose", value: `${x.word_count ?? "?"} words` },
        ...((x.lint ?? []) as any[]).filter((l) => !l.ok).map((l) => ({ label: `Lint: ${l.rule}`, value: clip(l.detail, 160) })),
      ];
    case "G8":
      return [
        { label: "Replay", value: `reproduced: ${yes(x.reproduced)}; patch verified: ${yes(x.patch_verified)}; self-contained: ${yes(x.report_self_contained)}` },
        ...((x.confusions ?? []) as string[]).slice(0, 4).map((t) => ({ label: "Confusion", value: clip(t, 200) })),
      ];
    case "G9": {
      const asked: Record<string, string> = { understood_it: "understood from the report alone", would_want_as_maintainer: "would want it as a maintainer", patch_minimal: "patch minimal", evidence_complete: "evidence complete", ok_to_spend_maintainer_time: "worth a maintainer's time" };
      const no = Object.entries(x.checklist ?? {}).filter(([, v]) => v !== true).map(([k]) => asked[k] ?? k);
      return [
        { label: "Decision", value: String(x.decision ?? "unknown") },
        ...(no.length ? [{ label: "Answered no", value: no.join(", ") }] : []),
        ...(x.note ? [{ label: "Note", value: clip(x.note, 320) }] : []),
      ];
    }
    default:
      return [];
  }
}

export function who(r: EvidenceRecord): string {
  const a = r.agent ?? { kind: "unknown", id: "" };
  if (a.kind === "script") return "Script";
  if (a.kind === "human") return "Person";
  const fam = a.kind === "claude" ? "Claude" : a.kind === "codex" ? "Codex" : a.kind;
  return a.model ? `${fam} (${a.model})` : fam;
}

export const laneName = (lane: string | null) =>
  lane === null || lane === "script" ? "" : lane === "refuter" ? "Refuter" : lane === "review" ? "Scope review" : lane === "adjudication" ? "Adjudicator" : `Lane ${lane.toUpperCase()}`;

export const when = (iso: string) => iso?.replace("T", " ").replace(/:\d\dZ$/, " UTC") ?? "";
