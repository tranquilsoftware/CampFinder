// Local dev server. In production Netlify runs the same handlers via netlify/functions/.
import { createServer } from "node:http";
import { handleSearch } from "./routes/search.ts";
import { handleListProxy } from "./routes/list-proxy.ts";

const PORT = Number(process.env.PORT ?? 8787);
const routes: Record<string, (req: Request) => Promise<Response>> = {
  "/api/search": handleSearch,
  "/api/list-proxy": handleListProxy,
};

createServer(async (req, res) => {
  try {
    const handler = routes[new URL(req.url ?? "/", "http://localhost").pathname];
    if (!handler) {
      res.writeHead(404).end();
      return;
    }
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk);
    const hasBody = req.method !== "GET" && req.method !== "HEAD";
    const response = await handler(
      new Request(`http://localhost${req.url}`, {
        method: req.method,
        body: hasBody ? Buffer.concat(chunks) : undefined,
      }),
    );
    res.writeHead(response.status, Object.fromEntries(response.headers)).end(await response.text());
  } catch (err) {
    console.error(err);
    res.writeHead(500).end();
  }
}).listen(PORT, () => console.log(`campfinder backend on http://localhost:${PORT}`));
