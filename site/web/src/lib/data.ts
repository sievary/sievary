// Build-time data: W2's validated ledger (src/data/ledger.json, from `pnpm data`) plus the
// candidate files it points at. Nothing here re-derives a status; the ledger is the authority.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { load as loadYaml } from "js-yaml";
import ledger from "../data/ledger.json";

export const REPO = path.resolve(process.cwd(), "../..");

export const GATES = [
  { code: "G0", name: "Intake", by: "script", question: "Is it a concrete correctness claim with a runnable reproducer?" },
  { code: "G1", name: "Reproduce", by: "script", question: "Does it reproduce at the pinned commit and on current main?" },
  { code: "G2", name: "Blind reference", by: "two models", question: "Do two reviewers who never see the claimed answer derive it anyway?" },
  { code: "G3", name: "Contract", by: "two models", question: "Do the docs promise this behavior, after a refuter argues they don't?" },
  { code: "G4", name: "Prior art", by: "model + web", question: "Is it new upstream and still present on main?" },
  { code: "G5", name: "Severity", by: "model", question: "Would a maintainer want this report?" },
  { code: "G6", name: "Patch", by: "script + model", question: "Does the test fail before the fix and pass after, and does every change belong to the claim?" },
  { code: "G7", name: "Report", by: "model + lint", question: "Is the report under 250 words with every section?" },
  { code: "G8", name: "Cold replay", by: "other model", question: "Can a stranger reproduce it from the report alone?" },
  { code: "G9", name: "Owner", by: "a person", question: "Has the owner approved this report and its evidence?" },
] as const;

export type GateCode = (typeof GATES)[number]["code"];
export type Verdict = "pass" | "fail" | "inconclusive" | "pending" | "stale";

export const STATUS_LABEL: Record<string, string> = {
  intake: "Intake",
  in_review: "In review",
  needs_work: "Unresolved",
  rejected: "Rejected",
  awaiting_owner: "Owner review",
  sieved: "Owner approved",
  forwarded: "Forwarded",
  resolved: "Resolved",
};

type LedgerEvidence = {
  file: string; gate: GateCode; lane: string | null; attempt: number; current_attempt: boolean;
  fresh: boolean; verdict: Verdict; summary: string; run_at: string; record_sha256: string; file_sha256: string;
};
type LedgerCandidate = {
  id: string; directory: string; title: string; project: string; api: string; status: string; summary: string;
  calibration: boolean; owner_review_required: boolean; metadata_sha256: string; errors: string[];
  gates: Record<GateCode, { records: number; status: Verdict; summary: string | null }>;
  evidence: LedgerEvidence[];
};
type CalibrationDecisionCounts = { decided: number; rejected: number; undecided: number };
type CalibrationResults = {
  cases: Record<string, {
    known_outcome: string; source: string; status: string;
    pinned_differs: boolean | null; main_differs: boolean | null;
    gates: Record<"G1" | "G2" | "G3", string>;
  }>;
  summary: {
    historical_bugs: { total: number; both_revisions_verified: number; fixed_on_main: number };
    known_false: { total: number; G2: CalibrationDecisionCounts; G3: CalibrationDecisionCounts };
  };
};

export type EvidenceRecord = LedgerEvidence & {
  agent: { kind: string; id: string; model?: string };
  result: Record<string, unknown>;
  command?: string;
};

export type Candidate = LedgerCandidate & {
  slug: string;
  meta: any;
  candidateText: string;
  reproducer: string;
  fix: string | null;
  test: string | null;
  report: string | null;
  records: EvidenceRecord[];
  /** first gate in order that has not passed: where the grain rests in the sieve */
  restsAt: number;
  restVerdict: Verdict;
};

function read(file: string): string | null {
  try {
    return fs.readFileSync(file, "utf8");
  } catch {
    return null;
  }
}

function candidateFile(dir: string, relative: string, { optional = false, sha256 }: { optional?: boolean; sha256?: string } = {}) {
  const parts = relative.split("/");
  if (parts.some((part) => part === "" || part === "." || part === ".." || part.includes("\\"))) {
    throw new Error(`Candidate files must be checkout-relative: ${relative}`);
  }
  let filename = dir;
  for (const part of parts) {
    filename = path.join(filename, part);
    const stat = fs.lstatSync(filename, { throwIfNoEntry: false });
    if (!stat && optional) return null;
    if (!stat || stat.isSymbolicLink()) throw new Error(`Missing or linked candidate input: ${relative}`);
  }
  if (!fs.statSync(filename).isFile()) throw new Error(`Expected a regular candidate file: ${relative}`);
  const data = fs.readFileSync(filename);
  if (sha256 && createHash("sha256").update(data).digest("hex") !== sha256) {
    throw new Error(`Candidate input changed after ledger generation: ${relative}`);
  }
  return data.toString("utf8");
}

function load(): Candidate[] {
  return (ledger.candidates as LedgerCandidate[]).map((c) => {
    if (!/^SV-[0-9]{4}$/.test(c.id) || !/^SV-[0-9]{4}-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(c.directory) || !c.directory.startsWith(`${c.id}-`)) {
      throw new Error(`Invalid directory in the candidate ledger: ${c.directory}`);
    }
    const dir = path.join(REPO, "candidates", c.directory);
    if (fs.lstatSync(dir).isSymbolicLink()) throw new Error(`Unexpected linked candidate directory: ${c.directory}`);
    const candidateText = candidateFile(dir, "candidate.yaml", { sha256: c.metadata_sha256 })!;
    const meta = loadYaml(candidateText) as any;
    if (meta.security !== false) throw new Error(`Candidate ${c.id} is outside this preview's scope`);
    const records = c.evidence.map((e) => {
      if (!/^G[0-9]-[1-9][0-9]*(?:-[a-z][a-z0-9_]{0,31})?\.json$/.test(e.file)) {
        throw new Error(`Invalid receipt name in the candidate ledger: ${e.file}`);
      }
      const full = JSON.parse(candidateFile(dir, `evidence/${e.file}`, { sha256: e.file_sha256 })!);
      return { ...e, agent: full.agent, result: full.result ?? {}, command: full.command } as EvidenceRecord;
    });
    const gateOrder = GATES.map((g) => g.code);
    // A claim rests on the gate that failed it; otherwise on the first gate it has not passed.
    let restsAt = gateOrder.findIndex((g) => c.gates[g]?.status === "fail");
    if (restsAt === -1) restsAt = gateOrder.findIndex((g) => c.gates[g]?.status !== "pass");
    if (restsAt === -1) restsAt = GATES.length; // through every gate: the pan
    return {
      ...c,
      status: c.owner_review_required && c.status === "in_review" ? "awaiting_owner" : c.status,
      slug: c.id.toLowerCase(),
      meta,
      candidateText,
      reproducer: candidateFile(dir, meta.reproducer.path, { optional: true }) ?? "",
      fix: meta.patch?.fix ? candidateFile(dir, meta.patch.fix, { optional: true }) : null,
      test: meta.patch?.test ? candidateFile(dir, meta.patch.test, { optional: true }) : null,
      report: candidateFile(dir, "report.md", { optional: true }),
      records,
      restsAt,
      restVerdict: restsAt < GATES.length ? c.gates[gateOrder[restsAt]].status : "pass",
    };
  });
}

export const candidates = load();
export const calibration: CalibrationResults | null = ledger.calibration;
export const projects = JSON.parse(read(path.join(REPO, "targets", "projects.json")) ?? "{}") as Record<string, { repo: string; policy_url?: string; opt_out: boolean }>;

export function counts() {
  const submissions = candidates.filter((c) => !c.calibration);
  const by = (s: string) => submissions.filter((c) => c.status === s).length;
  return {
    total: submissions.length,
    calibration: candidates.filter((c) => c.calibration).length,
    inReview: by("in_review") + by("intake") + by("needs_work"),
    rejected: by("rejected"),
    owner: by("awaiting_owner"),
    approved: by("sieved"),
    forwarded: by("forwarded") + by("resolved"),
  };
}

/** Deterministic small integer stream from a string (for grain shapes and positions). */
export function seeded(key: string) {
  let s = 0;
  for (const ch of key) s = (s * 31 + ch.charCodeAt(0)) % 2147483647;
  s = s || 1;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

export const short = (sha: string, n = 10) => sha.slice(0, n);
