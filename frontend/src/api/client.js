class ApiClientError extends Error {
  constructor(status, body) {
    super(body?.message || `Request failed (${status})`)
    this.name = "ApiClientError"
    this.status = status
    this.code = body?.error || "request_failed"
  }
}

async function request(path) {
  const response = await fetch(path)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiClientError(response.status, body)
  }
  return body
}

export function getHealth() {
  return request("/api/health")
}

export function listRuns() {
  return request("/api/runs")
}

export function getRun(runId) {
  return request(`/api/runs/${encodeURIComponent(runId)}`)
}

export function getCase(runId, ordinal) {
  return request(`/api/runs/${encodeURIComponent(runId)}/cases/${ordinal}`)
}

export { ApiClientError }
