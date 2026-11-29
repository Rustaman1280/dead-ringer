import { useEffect, useState } from "react";

type Health = { status: string; version: string; mode: string };

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then(setHealth)
      .catch(() => setError(true));
  }, []);

  return (
    <main className="graveyard">
      <header>
        <h1>Dead Ringer</h1>
        <p className="tagline">Proof, not translation. Dead code rises only when it behaves the same.</p>
      </header>

      <section aria-labelledby="plots" className="plots">
        <h2 id="plots">The graveyard is quiet</h2>
        <p>No corpses have been exhumed yet.</p>
      </section>

      <footer role="status" aria-live="polite">
        {health && (
          <span>
            Crypt keeper awake · v{health.version} · {health.mode} mode
          </span>
        )}
        {error && <span className="warn">The crypt keeper does not answer (API offline).</span>}
        {!health && !error && <span>Listening for the crypt keeper…</span>}
      </footer>
    </main>
  );
}
