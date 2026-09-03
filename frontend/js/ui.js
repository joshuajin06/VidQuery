const urlInput = document.getElementById("url-input");
const submitBtn = document.getElementById("submit-btn");
const errorMsg = document.getElementById("error-msg");
const resultSection = document.getElementById("result-section");
const summaryOutput = document.getElementById("summary-output");
const loading = document.getElementById("loading");
const progressMsg = document.getElementById("show-progress");

// --- paste-URL vs paste-transcript mode toggle ---
const modeUrlBtn = document.getElementById("mode-url-btn");
const modeTextBtn = document.getElementById("mode-text-btn");
const urlInputGroup = document.getElementById("url-input-group");
const textInputGroup = document.getElementById("text-input-group");
const transcriptInput = document.getElementById("transcript-input");
const submitTextBtn = document.getElementById("submit-text-btn");

function showUrlMode() {
  modeUrlBtn.classList.add("active");
  modeTextBtn.classList.remove("active");
  urlInputGroup.classList.remove("hidden");
  textInputGroup.classList.add("hidden");
}

function showTextMode() {
  modeTextBtn.classList.add("active");
  modeUrlBtn.classList.remove("active");
  textInputGroup.classList.remove("hidden");
  urlInputGroup.classList.add("hidden");
}

// --- examples dropdown ---
const examplesToggle = document.getElementById("examples-toggle");
const examplesMenu = document.getElementById("examples-menu");

function toggleExamplesMenu() {
  examplesMenu.classList.toggle("hidden");
}

function closeExamplesMenu() {
  examplesMenu.classList.add("hidden");
}

function showLoading() {
  loading.classList.remove("hidden");
  resultSection.classList.add("hidden");
  errorMsg.classList.add("hidden");
  submitBtn.disabled = true;
  progressMsg.textContent = "Fetching and summarizing...";
}

function hideLoading() {
  loading.classList.add("hidden");
  submitBtn.disabled = false;
}

function showSummary(text) {
  summaryOutput.textContent = text;
  resultSection.classList.remove("hidden");
}

function showProgress(text) {
  progressMsg.textContent = text;
}

function showError(message) {
  errorMsg.textContent = message;
  errorMsg.classList.remove("hidden");
}

function clearError() {
  errorMsg.textContent = "";
  errorMsg.classList.add("hidden");
}

// --- chat with video ---
const chatSection = document.getElementById("chat-section");
const chatIndexStatus = document.getElementById("chat-index-status");
const chatIndexStatusText = document.getElementById("chat-index-status-text");
const chatThread = document.getElementById("chat-thread");
const chatQuestionInput = document.getElementById("chat-question-input");
const chatSendBtn = document.getElementById("chat-send-btn");

function showChatSection() {
  chatSection.classList.remove("hidden");
}

function hideChatSection() {
  chatSection.classList.add("hidden");
}

function resetChatThread() {
  chatThread.innerHTML = "";
}

function showChatIndexing(text) {
  chatIndexStatus.classList.remove("hidden");
  chatIndexStatusText.textContent = text;
}

function hideChatIndexStatus() {
  chatIndexStatus.classList.add("hidden");
}

function enableChatInput() {
  chatQuestionInput.disabled = false;
  chatSendBtn.disabled = false;
}

function disableChatInput() {
  chatQuestionInput.disabled = true;
  chatSendBtn.disabled = true;
}

function formatTimestamp(seconds) {
  const total = Math.floor(seconds);
  const minutes = Math.floor(total / 60);
  const secs = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

// appendChatTurn(question, answer, citations, videoUrl)
// - builds one Q&A turn (user bubble + answer bubble + source chips) and
//   appends it to the thread. Uses textContent throughout, never
//   innerHTML, since `answer` and citation `text` come from the LLM/
//   transcript and must never be interpreted as markup.
function appendChatTurn(question, answer, citations, videoUrl) {
  const turn = document.createElement("div");
  turn.className = "chat-turn";

  const userBubble = document.createElement("div");
  userBubble.className = "chat-bubble chat-bubble-user";
  userBubble.textContent = question;
  turn.appendChild(userBubble);

  const answerBubble = document.createElement("div");
  answerBubble.className = "chat-bubble chat-bubble-answer";
  answerBubble.textContent = answer;

  if (citations && citations.length > 0) {
    const sources = document.createElement("div");
    sources.className = "chat-sources";

    const label = document.createElement("span");
    label.className = "chat-sources-label";
    label.textContent = "Sources";
    sources.appendChild(label);

    const list = document.createElement("div");
    list.className = "chat-sources-list";

    citations.forEach((citation) => {
      const chip = document.createElement("a");
      chip.className = "citation-chip";
      chip.href = `${videoUrl}&t=${Math.round(citation.start)}s`;
      chip.target = "_blank";
      chip.rel = "noopener";

      const time = document.createElement("span");
      time.className = "citation-time";
      time.textContent = formatTimestamp(citation.start);

      const snippet = document.createElement("span");
      snippet.className = "citation-snippet";
      snippet.textContent = citation.text;

      chip.appendChild(time);
      chip.appendChild(snippet);
      list.appendChild(chip);
    });

    sources.appendChild(list);
    answerBubble.appendChild(sources);
  }

  turn.appendChild(answerBubble);
  chatThread.appendChild(turn);
  turn.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
