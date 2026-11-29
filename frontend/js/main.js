submitBtn.addEventListener("click", handleSubmit);
submitTextBtn.addEventListener("click", handleTextSubmit);

urlInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") handleSubmit();
});

modeUrlBtn.addEventListener("click", showUrlMode);
modeTextBtn.addEventListener("click", showTextMode);

const POLL_INTERVAL_MS = 2000;

// --- chat with video ---
chatSendBtn.addEventListener("click", handleChatSend);
chatQuestionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") handleChatSend();
});

let activeChatUrl = null; // the real URL backing the currently-shown chat session, or null
let indexToken = 0;       // bumped per index attempt; lets stale polls detect they've been superseded

const INDEX_STATUS_MESSAGES = {
  fetching_transcript: "Fetching transcript...",
  embedding: "Generating embeddings...",
  indexing: "Indexing video...",
}

// SPEC — startIndexingFor(url)
// - Resets the chat UI for a new video: resetChatThread(), disableChatInput(),
//   hideChatIndexStatus(), showChatSection(), and sets activeChatUrl = url.
// - Bumps indexToken and captures its own copy (const myToken = ++indexToken)
//   so a slower, stale index attempt from a *previous* video can't clobber
//   a newer one's UI state if it resolves later (pass myToken into
//   pollUntilIndexed, which must check it before every DOM update).
// - Calls startIndex(url) to get a job_id, then awaits
//   pollUntilIndexed(jobId, myToken). Must catch its own errors internally
//   -- this runs "fire and forget" from handleSubmit/loadExample, so an
//   indexing failure must NOT interrupt or reject the summarize flow.

let activeChatSource = null;
let exampleTranscript = null;

async function startIndexingFor(source) {
  resetChatThread();
  disableChatInput();
  hideChatIndexStatus();
  showChatSection();

  const myToken = ++indexToken;

  let jobId;
  try {
    if (source.url) {
      activeChatSource = { url: source.url };
      jobId = await startIndex(source.url);
    }
    else {
      const res = await startIndexText(source.transcript)
      activeChatSource = { doc_id: res.doc_id };
      jobId = res.job_id;
    }
    const res = await pollUntilIndexed(jobId, myToken);
  } 
  catch(err) {
    showError(err.message);
  }
}

// SPEC — pollUntilIndexed(jobId, myToken)
// - Same setInterval-wrapped-in-Promise shape as pollUntilDone() above,
//   polling pollIndexJob(jobId) every POLL_INTERVAL_MS.
// - Before applying ANY UI update on a tick, check `myToken === indexToken`;
//   if it no longer matches, clearInterval and resolve without touching the
//   DOM (a newer video's indexing has superseded this one).
// - On each tick, map job.status to a showChatIndexing(...) message:
//     "fetching_transcript" -> "Fetching transcript..."
//     "embedding"           -> "Generating embeddings..."
//     "indexing"            -> "Indexing video..."
// - On "done": clearInterval, hideChatIndexStatus(), enableChatInput(), resolve.
// - On "failed": clearInterval, hideChatIndexStatus(),
//   showError(job.error || "Couldn't index this video for chat."),
//   leave chat input disabled, resolve.
async function pollUntilIndexed(jobId, myToken) {
  return new Promise((resolve, reject) => {
    let id = setInterval(async () => {
      if (myToken !== indexToken) {
        clearInterval(id);
        resolve();
        return;
      }
      try {
        const job = await pollIndexJob(jobId);
        if (job.status === "done") {
          clearInterval(id);
          enableChatInput();
          hideChatIndexStatus();
          resolve();
        }
        else if (job.status === "failed") {
          clearInterval(id);
          hideChatIndexStatus();
          showError(job.error || "Couldn't index this video for chat");
          resolve()
        }
        else {
          showChatIndexing(INDEX_STATUS_MESSAGES[job.status]);
        }
      } catch(error) {
        clearInterval(id);
        reject(error);
      }
    }, POLL_INTERVAL_MS)
  })
}

// SPEC — handleChatSend()
// - Reads chatQuestionInput.value.trim(). If empty, showError(...) and return.
// - If activeChatUrl is null or chatQuestionInput.disabled, showError(
//   "This video isn't indexed for chat yet.") and return.
// - clearError(). Show the question immediately (appendUserMessage, with a
//   thinking indicator) and clear the input; disable chatSendBtn while
//   awaiting.
// - On success, appendAnswer(turn, answer, citations, activeChatUrl).
//   On failure, remove the turn, put the question back in the input so it
//   can be retried, and showError(err.message).
async function handleChatSend() {
  if (activeChatSource == null || chatQuestionInput.disabled) {
    showError("This video isn't indexed for chat yet.");
    return;
  }
  if (chatSendBtn.disabled) return;
  const question = chatQuestionInput.value.trim();
  if (question === "") {
    showError("No Question Provided");
    return;
  }
  clearError();
  chatSendBtn.disabled = true;
  chatQuestionInput.value = "";
  const turn = appendUserMessage(question);
  const chatSource = activeChatSource;

  try {
    const {answer, citations} = await askQuestion(chatSource, question);
    appendAnswer(turn, answer, citations, chatSource.url ?? null);
  }
  catch(err) {
    removeTurn(turn);
    chatQuestionInput.value = question;
    showError(err.message)
  }
  chatSendBtn.disabled = false;
  chatQuestionInput.focus()
}

async function handleSubmit() {
  const url = urlInput.value.trim();

  const url_pattern = /^(?:https?:\/\/)?(?:www\.)?youtube\.com\/watch\?v=[A-Za-z\d\-_]{11}$/i;

  if (!url) {
    showError("Please enter a YouTube URL.");
    return;
  }

  if (!url_pattern.test(url)) {
    showError("Please enter a valid YouTube URL.");
    return;
  }

  clearError();
  showLoading();

  try {
    const jobId = await startSummarize(url);
    startIndexingFor({ url });
    await pollUntilDone(jobId);
  } catch (err) {
    showError(err.message);
    hideLoading();
  }
}


async function handleTextSubmit() {
  const transcript = transcriptInput.value.trim();

  if (!transcript) {
    showError("Please paste a transcript first.");
    return;
  }

  // A manually pasted transcript has no URL to key the vector store by,
  // so chat can't work for it -- hide any leftover chat session from a
  // previously loaded URL/example so it doesn't point at the wrong video.
  if (transcript !== exampleTranscript) {
    exampleTranscript = null;
    startIndexingFor({ transcript });
  }

  clearError();
  showLoading();
  progressMsg.textContent = "Summarizing...";

  try {
    const jobId = await startSummarizeText(transcript);
    await pollUntilDone(jobId);
  } catch (err) {
    showError(err.message);
    hideLoading();
  }
}


async function pollUntilDone(jobId) {
  return new Promise((resolve, reject) => {
    const id = setInterval(async () => {
      try {
        const job = await pollJob(jobId);

        if(job.status === "done") {
          clearInterval(id);
          hideLoading();
          showSummary(job.summary);
          resolve("Summary retrieved");
        }

        if(job.status === "failed") {
          clearInterval(id);
          hideLoading();
          showError(job.error);
          resolve("Summary retrieval failed");
        }

        if(job.status === "summarizing_chunk" && job.progress_total != null) {
          showProgress(`Summarizing part ${job.progress_current} of ${job.progress_total}`);
        }
      } catch(err) {
        clearInterval(id);
        reject(err);
      }
    }, POLL_INTERVAL_MS);
  })
}


// --- examples dropdown: load a cached real transcript, or download it ---

examplesToggle.addEventListener("click", (e) => {
  e.stopPropagation();
  toggleExamplesMenu();
});

document.addEventListener("click", (e) => {
  if (!examplesMenu.contains(e.target) && e.target !== examplesToggle) {
    closeExamplesMenu();
  }
});

function loadExample(example) {
  showTextMode();
  transcriptInput.value = example.transcript;
  exampleTranscript = example.transcript;
  clearError();
  closeExamplesMenu();
  transcriptInput.focus();
  // Examples carry a real sourceUrl even though they're loaded as pasted
  // text, so chat can still work for them -- start indexing immediately,
  // giving it maximum head start before the user even hits Summarize.
  startIndexingFor({ url: example.sourceUrl });
}

function renderExamplesMenu() {
  examplesMenu.innerHTML = "";

  EXAMPLE_TRANSCRIPTS.forEach((example) => {
    const item = document.createElement("div");
    item.className = "example-item";

    const info = document.createElement("div");
    info.className = "example-info";

    const title = document.createElement("span");
    title.className = "example-title";
    title.textContent = example.title;

    const meta = document.createElement("span");
    meta.className = "example-meta";
    meta.textContent = example.meta;

    info.appendChild(title);
    info.appendChild(meta);

    const actions = document.createElement("div");
    actions.className = "example-actions";

    const loadBtn = document.createElement("button");
    loadBtn.className = "example-load";
    loadBtn.type = "button";
    loadBtn.textContent = "Load";
    loadBtn.addEventListener("click", () => loadExample(example));

    const downloadLink = document.createElement("a");
    downloadLink.className = "example-download";
    downloadLink.textContent = ".txt";
    downloadLink.href = URL.createObjectURL(
      new Blob([example.transcript], { type: "text/plain" })
    );
    downloadLink.download = `${example.id}.txt`;

    actions.appendChild(loadBtn);
    actions.appendChild(downloadLink);

    item.appendChild(info);
    item.appendChild(actions);
    examplesMenu.appendChild(item);
  });
}

renderExamplesMenu();
