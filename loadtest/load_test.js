// Load test for the incident API (k6). Each virtual user runs the real
// workflow: create an incident, add evidence, record a decision, read the
// detail / deadline status / timeline, then file once.
//
//   BASE_URL=https://... API_KEY=... k6 run load_test.js
//
// Test data is prefixed "loadtest-" so it is easy to identify. The test never
// calls /reset. It aborts on its own if more than 30% of requests fail.
import http from "k6/http";
import { check, group } from "k6";
import { Trend, Counter } from "k6/metrics";

const BASE = __ENV.BASE_URL;
const KEY = __ENV.API_KEY;
const RUN = __ENV.RUN_ID || `${Date.now()}`;

const stepLatency = {
  create_incident: new Trend("t_create_incident", true),
  add_evidence: new Trend("t_add_evidence", true),
  record_decision: new Trend("t_record_decision", true),
  get_detail: new Trend("t_get_detail", true),
  deadline_status: new Trend("t_deadline_status", true),
  timeline: new Trend("t_timeline", true),
  file: new Trend("t_file", true),
};
const serverErrors = new Counter("server_errors_5xx");

export const options = {
  scenarios: {
    ramp: {
      executor: "ramping-vus",
      startVUs: 1,
      stages: [
        { duration: "1m", target: 5 },
        { duration: "1m", target: 10 },
        { duration: "1m30s", target: 25 },
        { duration: "1m30s", target: 50 },
        { duration: "1m30s", target: 100 },
        { duration: "30s", target: 0 },
      ],
      gracefulRampDown: "20s",
    },
  },
  thresholds: {
    // REQ-15: 95% of requests within 1 s (reported, not enforced)
    http_req_duration: ["p(95)<1000"],
    // safety stop: abort if the service is clearly failing
    http_req_failed: [{ threshold: "rate<0.30", abortOnFail: true, delayAbortEval: "30s" }],
  },
  summaryTrendStats: ["avg", "min", "med", "p(90)", "p(95)", "p(99)", "max"],
};

const headers = { "Content-Type": "application/json", "X-API-Key": KEY };

function track(res, step, expected) {
  stepLatency[step].add(res.timings.duration);
  if (res.status >= 500) serverErrors.add(1, { step });
  check(res, { [`${step} -> ${expected}`]: (r) => r.status === expected });
  return res;
}

export default function () {
  const tag = `loadtest-${RUN}-${__VU}-${__ITER}`;
  const now = new Date();
  const discovered = new Date(now.getTime() - 3 * 86400000).toISOString();
  const determined = new Date(now.getTime() - 86400000).toISOString();

  let incidentId, evidenceId;
  group("workflow", () => {
    const inc = track(http.post(`${BASE}/incidents`, JSON.stringify({
      title: tag, description: "k6 load test incident", discoveredAt: discovered,
      reporterName: "loadtest",
    }), { headers, tags: { step: "create_incident" } }), "create_incident", 201);
    if (inc.status !== 201) return;
    incidentId = inc.json("incidentId");

    const ev = track(http.post(`${BASE}/incidents/${incidentId}/evidence`, JSON.stringify({
      category: "TECHNICAL", summary: "loadtest evidence", source: "k6", collectedAt: discovered,
    }), { headers, tags: { step: "add_evidence" } }), "add_evidence", 201);
    if (ev.status !== 201) return;
    evidenceId = ev.json("evidenceId");

    const dec = track(http.post(`${BASE}/incidents/${incidentId}/decisions`, JSON.stringify({
      decision: "MATERIAL", determinedAt: determined, decidedBy: "loadtest",
      rationale: "k6 load test", evidenceIds: [evidenceId],
    }), { headers, tags: { step: "record_decision" } }), "record_decision", 201);
    if (dec.status !== 201) return;

    track(http.get(`${BASE}/incidents/${incidentId}`, { headers, tags: { step: "get_detail" } }), "get_detail", 200);
    track(http.get(`${BASE}/incidents/${incidentId}/deadline-status`, { headers, tags: { step: "deadline_status" } }), "deadline_status", 200);
    track(http.get(`${BASE}/incidents/${incidentId}/timeline`, { headers, tags: { step: "timeline" } }), "timeline", 200);
    track(http.post(`${BASE}/incidents/${incidentId}/filing`, JSON.stringify({
      filedAt: now.toISOString(), accessionNumber: `0000000000-26-${String(__VU).padStart(3, "0")}${__ITER}`,
    }), { headers, tags: { step: "file" } }), "file", 201);
  });
}
