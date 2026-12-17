// Observable Plot rendered to static SVG at build time (no chart JS ships to the browser).
import * as Plot from "@observablehq/plot";
import { parseHTML } from "linkedom";

export function render(options: Plot.PlotOptions): string {
  const { document } = parseHTML("<!doctype html><html><body></body></html>");
  const node = Plot.plot({ ...options, document } as Plot.PlotOptions);
  for (const tick of node.querySelectorAll('[font-variant="tabular-nums"]')) {
    tick.removeAttribute("font-variant");
    tick.setAttribute("style", "font-variant-numeric: tabular-nums");
  }
  return node.outerHTML;
}

export { Plot };
