// index.html opened directly (file://) or served from localhost -> talk to
// the local dev server; anything else (e.g. GitHub Pages) -> deployed Render
// backend. Keeps local testing from silently hitting production.
const API_BASE = (
  location.protocol === "file:" ||
  location.hostname === "localhost" ||
  location.hostname === "127.0.0.1"
)
  ? "http://localhost:8000"
  : "https://vidquery-qr6z.onrender.com";

// SPEC — startSummarize(url)
// - POSTs { url } to /summarize
// - resolves to the job_id string on success (status 202)
// - throws an Error with a useful message if the server rejects the URL
//   (422 from bad request shape, 400/404 would show up later via polling,
//   not here -- POST only ever creates the job, it can't fail on "bad video")
async function startSummarize(url) {
  // TODO: same fetch() shape as the old summarizeVideo() had, but:
  //   - read data.job_id instead of data.summary
  //   - return that job_id
  

  const response = await fetch(`${API_BASE}/summarize`, {
    method: "POST",
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify( { url } )
  });

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data.job_id
}

// startSummarizeText(transcript)
// - POSTs { transcript } to /summarize/text
// - resolves to the job_id string on success (status 202)
// - throws an Error with a useful message if the server rejects the transcript (422)
async function startSummarizeText(transcript) {
  const response = await fetch(`${API_BASE}/summarize/text`, {
    method: "POST",
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ transcript })
  });

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data.job_id
}

// SPEC — pollJob(jobId)
// - GETs /summarize/{jobId}
// - resolves to the parsed JSON body: { status, progress_current,
//   progress_total, summary, error }
// - throws an Error if the job_id is unknown (404) or the request fails
async function pollJob(jobId) {
  // TODO: fetch(`${API_BASE}/summarize/${jobId}`), parse JSON, throw on
  // !response.ok (same pattern as startSummarize), otherwise return the
  // parsed body as-is -- the caller decides what to do with each status.
  const response = await fetch(`${API_BASE}/summarize/${jobId}`);

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data
}

// startIndex(url)
// - POSTs { url } to /index
// - resolves to the job_id string on success (status 202)
async function startIndex(url) {
  const response = await fetch(`${API_BASE}/index`, {
    method: "POST",
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ url })
  });

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data.job_id
}

async function startIndexText(transcript) {
  const response = await fetch(`${API_BASE}/index/text`, {
    method: "POST",
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ transcript })
  });

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data;
}

// pollIndexJob(jobId)
// - GETs /index/{jobId}
// - resolves to the parsed JSON body: { status, progress_current,
//   progress_total, summary, error }
async function pollIndexJob(jobId) {
  const response = await fetch(`${API_BASE}/index/${jobId}`);

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data
}

// askQuestion(url, question)
// - POSTs { url, question } to /chat
// - resolves to the parsed JSON body: { answer, citations }
async function askQuestion(source, question) {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ ...source, question })
  });

  const data = await response.json();

  if(!response.ok) {
    throw new Error(data.detail || "something went wrong")
  }

  return data
}
