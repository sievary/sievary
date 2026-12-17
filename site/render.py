"""Render a read-only view of the Sievary ledger."""

from collections import Counter
from html import escape
import json
from pathlib import Path
from string import Template
from urllib.parse import urlsplit


PAGE = Template((Path(__file__).parent / "templates" / "page.html").read_text())
GATES = (
    ("G0", "Intake", "Is this a concrete scientific correctness claim with usable inputs?"),
    ("G1", "Reproduction", "Does the discrepancy reproduce at the pinned revision and current main?"),
    ("G2", "Blind reference", "Do independent reviewers derive the expected result from the API contract?"),
    ("G3", "Contract", "Does the result violate supported behavior after a reviewer tries to refute the claim?"),
    ("G4", "Prior art", "Is the finding new and still present?"),
    ("G5", "Impact", "Who is affected, how often and how severely?"),
    ("G6", "Patch", "Does the regression test fail before the fix and pass after it, with related tests passing?"),
    ("G7", "Report", "Does the draft give maintainers the issue, impact, reproduction and scoped fix?"),
    ("G8", "Cold replay", "Can a fresh reviewer replay the result and fix from the draft alone?"),
    ("G9", "Owner review", "Has the owner approved this exact evidence and report?"),
)
STATES = {
    "unverified": "Status unavailable",
    "pending": "Not run",
    "intake": "Intake",
    "pass": "Pass",
    "fail": "Fail",
    "inconclusive": "Inconclusive",
    "stale": "Stale",
    "in-review": "In review",
    "needs-work": "Needs work",
    "rejected": "Rejected",
    "blocked": "Blocked",
    "awaiting-owner": "Owner review",
    "owner-approved": "Owner-approved",
    "forwarded": "Forwarded",
    "resolved": "Resolved",
}


def h(value):
    return escape(str(value), quote=True)


def url(value):
    if not isinstance(value, str) or any(ord(char) <= 32 for char in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme in {"https", "http"} and parsed.hostname and parsed.username is None:
            return h(value)
    except ValueError:
        pass
    return None


def external(label, address):
    address = url(address)
    return f'<a href="{address}">{h(label)}</a>' if address else h(label)


def page(title, body, active, *, base="", filter_ledger=False):
    nav = []
    for label, name in (("Candidates", "index"), ("Process", "process"), ("Contribute", "contribute")):
        current = ' aria-current="page"' if active == name else ""
        nav.append(f'<a href="{base}{name}.html"{current}>{label}</a>')
    return PAGE.substitute(
        title=h(title), body=body, base=base, nav="\n".join(nav),
        script=f'<script src="{base}assets/ledger.js" defer></script>' if filter_ledger else "",
    )


def status(state):
    return f'<span class="status" data-state="{h(state)}">{h(STATES.get(state, state))}</span>'


def review_status(entry):
    state = entry["state"]
    blocker = {"rejected": "fail", "needs-work": "inconclusive"}.get(state)
    for gate, name, _ in GATES[:-1]:
        if blocker and entry["gates"][gate]["state"] == blocker:
            return f'{status(state)}<small>{gate} · {name}</small>'
    return status(state)


def intro(title, paragraph):
    return f'<header class="detail-head"><div class="frame"><h1>{h(title)}</h1><p>{h(paragraph)}</p></div></header>'


def table(entries):
    if not entries:
        return '''<div class="empty"><h3>No candidates in this build</h3>
        <p>Add a candidate record to the checkout and rebuild to see it here.</p>
        <a href="contribute.html">Read the contributor guide</a></div>'''
    rows = []
    for entry in entries:
        id_ = entry["id"]
        target = entry["target"]
        state = entry["state"]
        note = "Calibration case" if entry["calibration"] else ""
        query = h(" ".join((id_, entry["title"], target["project"], target["api"], note)))
        rows.append(f'''<tr data-candidate="{query}" data-state="{h(state)}">
          <td><small class="mono">{h(id_)}</small><a class="row-title" href="candidates/{h(id_.lower())}.html">{h(entry["title"])}</a>
          <small>{h(target["api"])}{" · " + note if note else ""}</small></td>
          <td>{h(target["project"])}</td><td>{sum(gate["state"] == "pass" for gate in entry["gates"].values())} / {len(GATES)}</td>
          <td>{review_status(entry)}</td></tr>''')
    states = sorted({entry["state"] for entry in entries}, key=lambda state: STATES.get(state, state))
    options = "".join(f'<option value="{h(state)}">{h(STATES.get(state, state))}</option>' for state in states)
    return f'''<form class="filters" id="ledger-filters" role="search" aria-label="Filter candidates" hidden>
      <label>Search<input type="search" name="query" placeholder="Candidate ID, title or API"></label>
      <label>Status<select name="state"><option value="">All statuses</option>{options}</select></label>
      <output id="match-count" aria-live="polite"></output></form>
      <table class="ledger">
        <caption class="visually-hidden">Sievary candidate ledger</caption>
        <thead><tr><th scope="col">Candidate</th><th scope="col">Project</th><th scope="col">Gates passed</th><th scope="col">Status</th></tr></thead>
        <tbody>{"".join(rows)}</tbody>
      </table>
      <p id="no-matches" class="notice" hidden>No candidates match these filters.</p>'''


def overview(entries, *, warning=""):
    live = [entry for entry in entries if not entry["calibration"]]
    counts = Counter(entry["state"] for entry in live)
    stats = (("Candidates", len(live)), ("Blocked or rejected", counts["blocked"] + counts["rejected"]),
             ("Awaiting owner", counts["awaiting-owner"]), ("Owner-approved", counts["owner-approved"]))
    tallies = "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in stats)
    warning = f'<div class="notice"><p>{h(warning)}</p></div>' if warning else ""
    return page("Candidate ledger", f'''
      <section class="hero" aria-labelledby="ledger-title">
        <div class="frame hero-grid">
          <div><h1 id="ledger-title">Reviewing scientific<br>software bugs</h1>
          <p>Contribute a correctness claim or verify someone else’s. Follow the evidence from reproduction to owner review.</p></div>
          <aside class="hero-aside"><strong>Before anything goes upstream</strong>
          <p>Independent reviewers check the expected result. The owner reviews the evidence, regression test and focused patch.</p>
          <a href="process.html">See the review process</a></aside>
        </div>
      </section>
      <div class="ledger-bar"><dl class="frame tallies" aria-label="Candidate counts, excluding calibration cases">{tallies}</dl></div>
      <section class="frame section" aria-labelledby="candidates-title">
        <div class="section-head"><h2 id="candidates-title">Candidate ledger</h2><p>Calibration cases are excluded from the counts above.</p></div>
        {warning}{table(entries)}
      </section>''', "index", filter_ledger=bool(entries))


def definitions(items):
    return "".join(f"<dt>{h(label)}</dt><dd>{value}</dd>" for label, value in items if value)


def pre(data):
    return f'<pre><code>{h(data)}</code></pre>'


def without_transcript(value):
    if isinstance(value, dict):
        return {key: without_transcript(item) for key, item in value.items() if key not in {"stdout", "stderr"}}
    if isinstance(value, list):
        return [without_transcript(item) for item in value]
    return value


def receipt(item):
    record = item["record"]
    agent = record.get("agent", {})
    actor = " · ".join(agent[key] for key in ("kind", "id", "model") if agent.get(key))
    label = f'Attempt {record["attempt"]}'
    if record.get("lane"):
        label += f' · {record["lane"]}'
    meta = definitions((
        ("Reviewer", h(actor)), ("Run time", h(record.get("run_at", ""))),
        ("Evidence freshness", h(item["freshness"]) if item.get("freshness") is not None else ""),
        ("Recorded verdict", status(record["verdict"])), ("Record SHA-256", h(item["record_sha256"])),
    ))
    command = pre(record["command"]) if record.get("command") else ""
    fields = without_transcript(record)
    return f'''<details class="receipt"><summary>{h(label)}</summary>
      <p>{h(record.get("summary", ""))}</p><dl>{meta}</dl>{command}
      <details><summary>View recorded fields</summary>{pre(json.dumps(fields, indent=2, ensure_ascii=False))}</details>
    </details>'''


def gate_list(gates=None):
    rows = []
    for key, name, description in GATES:
        gate = {} if gates is None else gates.get(key, {"state": "pending"})
        label = status(gate["state"]) if gate else ""
        if gate.get("reason"):
            reason = f'<p>{h(gate["reason"])}</p>'
        else:
            reason = ""
        rows.append(f'''<li id="{key.lower()}"><div class="gate-row"><span class="mono">{key}</span>
          <div><strong>{name}</strong><p>{description}</p>{reason}</div>{label}</div>
          {"".join(receipt(record) for record in gate.get("records", []))}</li>''')
    return f'<ol class="gates">{"".join(rows)}</ol>'


def detail(entry):
    candidate = entry["id"]
    title = entry["title"]
    target = entry["target"]
    claim = entry["claim"]
    note = ""
    if entry["calibration"]:
        calibration = entry["calibration"]
        result = calibration["known_outcome"].replace("_", " ")
        source_link = external("View source", calibration.get("source"))
        note = f'<p class="notice">Calibration case. Known outcome is {h(result)}. {source_link}</p>'
    contract = "".join(f'<li>{h(item["quote"])} {external("Source", item["url"])}</li>' for item in claim.get("contract", []))
    facts = definitions((
        ("Observed", h(claim.get("observed", ""))), ("Expected", h(claim.get("expected", ""))),
        ("Reference derivation", h(claim.get("derivation", ""))),
        ("Supported inputs", h(claim.get("supported_input", ""))),
        ("Documented contract", f"<ul>{contract}</ul>" if contract else ""),
    ))
    source = definitions((
        ("Project", external(target["project"], target.get("repo"))),
        ("Public API", f'<code>{h(target["api"])}</code>'),
        ("Pinned commit", f'<code>{h(target.get("pinned_commit", ""))}</code>'),
        ("Severity", severity(entry["gates"]["G5"])),
    ))
    report = ''
    if entry.get("report"):
        report = f'<section><h2>Draft report</h2><details class="report"><summary>Read the draft</summary>{pre(entry["report"])}</details></section>'
    patch_details = "".join(
        f'<details class="report"><summary>{h(label)}</summary>{pre(patch)}</details>'
        for label, patch in entry["patches"] if patch
    )
    patches = f'<section><h2>Proposed changes</h2>{patch_details}</section>' if patch_details else ""
    return page(title, f'''<header class="detail-head"><div class="frame">
      <a class="back" href="../index.html">Back to candidate ledger</a>
      <h1>{h(title)}</h1><div class="meta-line"><code>{h(candidate)}</code>{status(entry["state"])}
      <a href="#gate-evidence">Jump to gate evidence</a></div></div></header>
      <div class="frame section detail-grid">
        <div>{note}<section><h2>Candidate claim</h2><p>{h(claim.get("summary", ""))}</p><dl class="facts">{facts}</dl></section>
        <section id="gate-evidence"><h2>Gate evidence</h2>{gate_list(entry["gates"])}</section>{patches}{report}</div>
        <aside class="source-card" aria-labelledby="source-title"><h3 id="source-title">Source</h3><dl>{source}</dl></aside>
      </div>''', "", base="../")


def severity(gate):
    if gate["state"] not in {"pass", "fail"}:
        return ""
    current = [item for item in gate["records"] if item["freshness"] == "Current attempt"]
    if len(current) == 1:
        value = current[0]["record"].get("result", {}).get("severity")
        if value in ("S1", "S2", "S3", "S4"):
            return f'<a href="#g5">{value} · Impact review</a>'
    return ""


def calibration_table(entries):
    true_cases, negative_cases = [], []
    for entry in entries:
        if not entry["calibration"]:
            continue
        if entry["calibration"]["known_outcome"] == "real_bug":
            true_cases.append(entry)
        else:
            negative_cases.append(entry)

    def outcomes(cases, gate):
        states = Counter(entry["gates"][gate]["state"] for entry in cases)
        n = states["pass"] + states["fail"]
        text = f'{states["fail"]} / {n}' if n else 'No verdicts'
        if states["inconclusive"]:
            text += f'<small>{states["inconclusive"]} inconclusive</small>'
        return text

    if not true_cases and not negative_cases:
        return '<section><h2>Calibration</h2><p>No known-outcome cases in this build.</p></section>'
    rows = "".join(
        f'<tr><td>{gate} · {name}</td><td>{outcomes(true_cases, gate)}</td>'
        f'<td>{outcomes(negative_cases, gate)}</td></tr>' for gate, name, _ in GATES
    )
    return f'''<section><h2>Calibration</h2>
      <p>For each gate, counts show current failures out of conclusive verdicts on known-outcome cases.
      Historical fixes can correctly fail current-main reproduction.</p>
      <table class="calibration-table"><caption class="visually-hidden">Calibration outcomes by gate</caption>
      <thead><tr><th scope="col">Gate</th><th scope="col">Known bug</th><th scope="col">Known negative</th></tr></thead>
      <tbody>{rows}</tbody></table></section>'''


def process(documents, entries):
    return page("Review process", intro("Review process", "Each gate answers one question and records the evidence behind its verdict.") + f'''
      <div class="frame section"><div class="document">
      <div class="notice"><p>Passing the technical gates sends a candidate to the owner for a final decision.</p></div>
      {gate_list()}{calibration_table(entries)}{sources(documents)}</div></div>''', "process")


def contribute(routes):
    def resources(names):
        links = "".join(f'<li><a href="{h(routes[name])}">{h(label)}</a></li>' for name, label in names if name in routes)
        return f'<ul class="resource-links">{links}</ul>' if links else ""

    submit = resources((("targets/README.md", "Choose a starter task"),
                        (".github/ISSUE_TEMPLATE/candidate.yml", "Open the intake form")))
    review = resources((("docs/agents.md", "Check the reviewer roles"),
                        (".github/pull_request_template.md", "Open the review handoff")))
    guide = resources((("docs/contributing.md", "Read the full contributor guide"),))
    return page("Contribute", intro("Contribute", "Pick a scientific API to check or take an independent review assignment.") + f'''
      <div class="frame section"><div class="document">
       <section><h2>Submit a candidate</h2><p>Claim one API question. Pin the project revision and provide a short reproducer,
       the observed and expected outputs, and the documentation that defines the behavior. Show how you derived the expected result.</p>{submit}</section>
       <section><h2>Review a candidate</h2><p>Ask the coordinator for a gate assignment. If the assignment is blind, open only the material they send you.
       Record a command, the evidence and any uncertainty. A well-supported refutation resolves a review.</p>{review}</section>
       {guide}</div></div>''', "contribute")


def sources(documents):
    if not documents:
        return ""
    links = "".join(f'<li><a href="{h(path)}">{h(label)}</a></li>' for path, label in documents)
    return f'<section><h2>Project documents</h2><ul>{links}</ul></section>'
