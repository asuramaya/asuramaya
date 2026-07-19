// asuramaya.com — the whole site. Static assets (public/) plus the Mayasabha
// pulse API, same origin, one deploy. Replaces GitHub Pages + the standalone
// pulse worker: no CORS needed once the API and the page it serves share an origin.
import { DurableObject } from 'cloudflare:workers';

// The Mayasabha pulse — how many souls are in the hall right now.
// One DO instance, one coordination atom (this site's live presence set),
// same reasoning as a single chat room: it's the correct shape here, not
// an anti-pattern, because there's exactly one hall.
export class MayasabhaPulse extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    ctx.blockConcurrencyWhile(async () => {
      this.ctx.storage.sql.exec(`
        CREATE TABLE IF NOT EXISTS presence (
          session_id TEXT PRIMARY KEY,
          last_seen INTEGER NOT NULL
        )
      `);
    });
  }

  // A heartbeat both records presence AND answers "how many," so the client
  // only needs one round trip per beat instead of two.
  async heartbeat(sessionId) {
    const now = Date.now();
    this.ctx.storage.sql.exec(
      `INSERT INTO presence (session_id, last_seen) VALUES (?, ?)
       ON CONFLICT(session_id) DO UPDATE SET last_seen = excluded.last_seen`,
      sessionId, now
    );
    return this.count();
  }

  count() {
    const cutoff = Date.now() - 45_000; // presence window: miss ~2 heartbeats and you're gone
    this.ctx.storage.sql.exec(`DELETE FROM presence WHERE last_seen < ?`, cutoff);
    const row = this.ctx.storage.sql.exec(`SELECT COUNT(*) AS n FROM presence`).one();
    return row.n;
  }
}

const NO_STORE = { 'Cache-Control': 'no-store', 'Content-Type': 'application/json' };

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const stub = env.PULSE.getByName('mayasabha');

    if (url.pathname === '/api/heartbeat' && request.method === 'POST') {
      const body = await request.json().catch(() => ({}));
      const sessionId = typeof body.sessionId === 'string' && body.sessionId
        ? body.sessionId.slice(0, 64)
        : crypto.randomUUID();
      const souls = await stub.heartbeat(sessionId);
      return Response.json({ souls }, { headers: NO_STORE });
    }

    if (url.pathname === '/api/count' && request.method === 'GET') {
      const souls = await stub.count();
      return Response.json({ souls }, { headers: NO_STORE });
    }

    // Everything else: the static site. html_handling is "none" (so
    // resume.html serves literally, matching every hardcoded link on the
    // site) — which also turns off the automatic "/" -> "/index.html" the
    // default mode gives you. Restore just that one mapping by hand so the
    // root behaves exactly like it did on GitHub Pages.
    if (url.pathname === '/') {
      url.pathname = '/index.html';
      return env.ASSETS.fetch(new Request(url, request));
    }
    return env.ASSETS.fetch(request);
  },
};
