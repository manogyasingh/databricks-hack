const BASE = "/api";

async function request(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res;
}

async function json(path, opts = {}) {
  const res = await request(path, opts);
  return res.json();
}

export async function uploadPdf(file) {
  const form = new FormData();
  form.append("file", file);
  return json("/upload", { method: "POST", body: form });
}

export async function analyzePdf(submissionId) {
  return json("/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ submission_id: submissionId }),
  });
}

export async function generatePdf(submissionId, fields, voiceMode, language) {
  const res = await request("/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      submission_id: submissionId,
      fields,
      voice_mode: voiceMode,
      language,
    }),
  });
  return res.blob();
}

export async function textToSpeech(text, language, speaker) {
  const res = await request("/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, language, speaker }),
  });
  return res.arrayBuffer();
}

export async function speechToText(audioBlob, language) {
  const form = new FormData();
  form.append("file", audioBlob, "recording.wav");
  form.append("language", language);
  return json("/stt", { method: "POST", body: form });
}

export async function cleanValue(rawText, fieldLabel) {
  return json("/clean-value", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ raw_text: rawText, field_label: fieldLabel }),
  });
}

export async function getTtsPrompt(fieldLabel, language) {
  return json(`/tts/prompt?field_label=${encodeURIComponent(fieldLabel)}&language=${encodeURIComponent(language)}`);
}

export async function getVoiceConfig() {
  return json("/voice/config");
}

export async function getConfig() {
  return json("/config");
}

export async function getAnalyticsStats() {
  return json("/analytics/stats");
}

export async function getLanguageBreakdown() {
  return json("/analytics/languages");
}

export async function getDailySubmissions() {
  return json("/analytics/daily");
}

export async function getRecentSubmissions(limit = 10) {
  return json(`/analytics/recent?limit=${limit}`);
}

export async function getUserInfo() {
  return json("/analytics/user");
}
