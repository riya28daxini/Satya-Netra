const API_BASE = "http://127.0.0.1:8001";

async function request(path, options = {}) {
  try {
    const res  = await fetch(`${API_BASE}${path}`, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || data.message || `HTTP ${res.status}`);
    }
    return data;
  } catch (err) {
    if (err instanceof TypeError) {
      throw new Error(
        `Cannot reach backend. Make sure it is running: uvicorn app.api:app --reload --port 8001`
      );
    }
    throw err;
  }
}

export async function uploadData(mnregaFile, pmKisanFile, pdsFile, deathFile, configFile) {
  const fd = new FormData();
  fd.append("mnrega_file",        mnregaFile);
  fd.append("pm_kisan_file",      pmKisanFile);
  fd.append("pds_file",           pdsFile);
  fd.append("death_records_file", deathFile);
  if (configFile) fd.append("config_json", configFile);
  return request("/upload-data", { method: "POST", body: fd });
}

export async function runDetection() {
  return request("/run-detection", { method: "POST" });
}

export async function getFraudResults() {
  return request("/fraud-results");
}

export async function getAnomalySummary() {
  return request("/anomaly-summary");
}

export async function getUploadStatus() {
  return request("/upload-status");
}

export async function checkHealth() {
  return request("/health");
}

export async function getBeneficiary(id) {
  return request(`/beneficiary/${encodeURIComponent(id)}`);
}
