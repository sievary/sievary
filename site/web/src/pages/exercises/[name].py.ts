import type { APIRoute } from "astro";
import { exerciseNames, readGuide } from "../../lib/guides";

export function getStaticPaths() {
  return exerciseNames.map((name) => ({ params: { name }, props: { filename: `${name}.py` } }));
}

export const GET: APIRoute = ({ props }) => {
  const filename = props.filename;
  return new Response(readGuide(`targets/${filename}`), {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Content-Disposition": `attachment; filename="${filename}"`,
    },
  });
};
