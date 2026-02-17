import { httpRouter } from "convex/server";
import { httpAction } from "./_generated/server";
import { api } from "./_generated/api";

const http = httpRouter();

http.route({
  path: "/add",
  method: "POST",
  handler: httpAction(async (ctx, request) => {
    const body = await request.json();
    const { url } = body;

    if (!url) {
      return new Response(JSON.stringify({ error: "url required" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    // Try to fetch the page title
    let title = url;
    try {
      const res = await fetch(url, { redirect: "follow" });
      const html = await res.text();
      const match = html.match(/<title[^>]*>([^<]+)<\/title>/i);
      if (match) title = match[1].trim();
    } catch {}

    await ctx.runMutation(api.links.insert, {
      link: url,
      title,
      ogdate: new Date().toISOString(),
    });

    return new Response(JSON.stringify({ ok: true, title }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }),
});

export default http;
