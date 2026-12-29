// Воркер значка MataGram. Нужна база D1 с привязкой DB и таблица:
// CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY);
export default {
  async fetch(request, env) {
    if (new URL(request.url).pathname !== "/badges") return new Response("Not found", { status: 404 });

    if (request.method === "GET") {
      const { results } = await env.DB.prepare("SELECT id FROM users").all();
      return Response.json(results.map((row) => row.id), {
        headers: { "Cache-Control": "public, max-age=300" },
      });
    }

    if (request.method === "POST") {
      const body = await request.json().catch(() => null);
      if (!body || !Number.isSafeInteger(body.id) || body.id <= 0 || typeof body.on !== "boolean") {
        return new Response("Bad request", { status: 400 });
      }
      const sql = body.on ? "INSERT OR IGNORE INTO users (id) VALUES (?)" : "DELETE FROM users WHERE id = ?";
      await env.DB.prepare(sql).bind(body.id).run();
      return new Response("ok");
    }

    return new Response("Method not allowed", { status: 405 });
  },
};
