import fs from "node:fs";
import path from "node:path";
import { createMarkdownProcessor } from "@astrojs/markdown-remark";
import { parseHTML } from "linkedom";
import { REPO } from "./data";
import { shikiThemes } from "./shiki";

export const guides = [
  { source: "docs/review-queue.md", slug: "review-queue", title: "Review of the 43 held submissions" },
  { source: "targets/README.md", slug: "starter-tasks", title: "Starter tasks and project policies" },
  { source: "targets/counts-exercises.md", slug: "counting-exercises", title: "Counting exercises" },
  { source: "targets/sparse-sum-exercise.md", slug: "sparse-array-sums", title: "Sparse-array sum exercise" },
  { source: "targets/projects.json", slug: "target-registry", title: "Target registry" },
  { source: "AGENTS.md", slug: "coordination", title: "Working rules and coordination" },
  { source: "pipeline/README.md", slug: "review-cli", title: "Review CLI guide" },
  { source: "schema/candidate.schema.json", slug: "candidate-schema", title: "Candidate schema" },
  { source: ".github/ISSUE_TEMPLATE/candidate.yml", slug: "intake-form", title: "Candidate intake form" },
  { source: ".github/pull_request_template.md", slug: "review-handoff", title: "Review handoff template" },
  { source: ".github/workflows/intake.yml.disabled", slug: "intake-workflow", title: "Inactive intake workflow" },
] as const;

export const exerciseNames = ["histogram-count-check", "value-counts-check", "sparse-sum-check", "table-ratio-check", "component-check", "contraction-check"] as const;

const routes = new Map<string, string>(guides.map((guide) => [guide.source, `/guides/${guide.slug}/`]));
for (const name of exerciseNames) routes.set(`targets/${name}.py`, `/exercises/${name}.py`);
routes.set("docs/contributing.md", "/contribute/");
for (const source of ["process-standard.md", "severity.md", "report-template.md"]) {
  routes.set(`docs/${source}`, "/process/");
}

const md = await createMarkdownProcessor({
  remarkRehype: { allowDangerousHtml: false },
  shikiConfig: { themes: shikiThemes, defaultColor: false },
});

export function readGuide(source: string) {
  return fs.readFileSync(path.join(REPO, source), "utf8");
}

export async function renderGuide(source: string, base: string) {
  const content = readGuide(source).replace(/^# .*\n/, "");
  const html = (await md.render(content)).code;
  const { document } = parseHTML(`<html><body>${html}</body></html>`);
  for (const anchor of document.querySelectorAll("a[href]")) {
    const href = anchor.getAttribute("href") ?? "";
    if (href.startsWith("#") || /^https?:\/\//i.test(href)) continue;
    const parsed = href.match(/^([^#?]*)(#[^?]*)?$/);
    const sourcePath = parsed?.[1];
    const fragment = parsed?.[2] ?? "";
    const route = sourcePath && routes.get(path.posix.normalize(path.posix.join(path.posix.dirname(source), sourcePath)));
    if (route) {
      anchor.setAttribute("href", `${base}${route}${fragment}`);
      if (route.startsWith("/exercises/")) anchor.setAttribute("download", path.posix.basename(route));
    } else anchor.removeAttribute("href");
  }
  return document.body.innerHTML;
}
