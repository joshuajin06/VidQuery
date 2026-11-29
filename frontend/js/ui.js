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
  renderMarkdown(summaryOutput, text);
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

function parseTimestamp(stamp) {
  return stamp.split(":").reduce((total, part) => total * 60 + Number(part), 0);
}

function timestampUrl(videoUrl, seconds) {
  try {
    const url = new URL(/^https?:\/\//i.test(videoUrl) ? videoUrl : `https://${videoUrl}`);
    url.searchParams.set("t", `${seconds}s`);
    return url.href;
  } catch {
    return videoUrl;
  }
}

// --- markdown rendering ---
// renderMarkdown(container, text, linkTimestamp?)
// - Renders a small, safe subset of Markdown (paragraphs, # headings, - and
//   1. lists, **bold**, *italic*, `code`) by building DOM nodes -- never
//   innerHTML, since the text comes from the LLM and must not be parsed as
//   markup.
// - linkTimestamp(stamp), if given, turns each [MM:SS] citation into an
//   element (a link to that moment); otherwise citations stay plain text.
const INLINE_PATTERN =
  /\*\*(.+?)\*\*|__(.+?)__|\*(?!\s)(.+?)\*|`([^`]+)`|\[(\d{1,3}:\d{2}(?::\d{2})?(?:\s*[,;–-]\s*\d{1,3}:\d{2}(?::\d{2})?)*)\]/g;
const TIMESTAMP_PATTERN = /\d{1,3}:\d{2}(?::\d{2})?/g;

function appendInline(parent, text, linkTimestamp) {
  let last = 0;
  for (const match of text.matchAll(INLINE_PATTERN)) {
    appendPlainText(parent, text.slice(last, match.index));
    last = match.index + match[0].length;

    const [, bold, boldAlt, italic, code, stamps] = match;
    if (bold || boldAlt) {
      const strong = document.createElement("strong");
      appendInline(strong, bold || boldAlt, linkTimestamp);
      parent.appendChild(strong);
    } else if (italic) {
      const em = document.createElement("em");
      appendInline(em, italic, linkTimestamp);
      parent.appendChild(em);
    } else if (code) {
      const codeEl = document.createElement("code");
      codeEl.textContent = code;
      parent.appendChild(codeEl);
    } else if (stamps && linkTimestamp) {
      for (const stamp of stamps.match(TIMESTAMP_PATTERN)) {
        parent.appendChild(linkTimestamp(stamp));
      }
    } else {
      appendPlainText(parent, match[0]);
    }
  }
  appendPlainText(parent, text.slice(last));
}

function appendPlainText(parent, text) {
  // Drop any stray, unpaired ** the model leaves behind.
  if (text) parent.appendChild(document.createTextNode(text.replace(/\*\*/g, "")));
}

function renderMarkdown(container, text, linkTimestamp) {
  container.replaceChildren();
  let paragraph = [];
  let list = null;

  const flushParagraph = () => {
    if (paragraph.length === 0) return;
    const p = document.createElement("p");
    appendInline(p, paragraph.join(" "), linkTimestamp);
    container.appendChild(p);
    paragraph = [];
  };

  for (const rawLine of text.replace(/\r\n/g, "\n").split("\n")) {
    const line = rawLine.trim();
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);

    if (!line || /^([-*_])\1{2,}$/.test(line)) {
      flushParagraph();
      list = null;
    } else if (heading) {
      flushParagraph();
      list = null;
      const h = document.createElement("h3");
      appendInline(h, heading[1], linkTimestamp);
      container.appendChild(h);
    } else if (bullet || numbered) {
      flushParagraph();
      const tag = bullet ? "UL" : "OL";
      if (!list || list.tagName !== tag) {
        list = document.createElement(tag);
        container.appendChild(list);
      }
      const li = document.createElement("li");
      appendInline(li, (bullet || numbered)[1], linkTimestamp);
      list.appendChild(li);
    } else {
      list = null;
      paragraph.push(line);
    }
  }
  flushParagraph();
}

// appendUserMessage(question) -> the new turn element
// - adds the user's question bubble right away, plus a "thinking" indicator
//   that appendAnswer() later replaces.
function appendUserMessage(question) {
  const turn = document.createElement("div");
  turn.className = "chat-turn";

  const userBubble = document.createElement("div");
  userBubble.className = "chat-user";
  userBubble.textContent = question;
  turn.appendChild(userBubble);

  const thinking = document.createElement("div");
  thinking.className = "chat-thinking";
  for (let i = 0; i < 3; i++) thinking.appendChild(document.createElement("span"));
  turn.appendChild(thinking);

  chatThread.appendChild(turn);
  chatThread.scrollTop = chatThread.scrollHeight;
  return turn;
}

// appendAnswer(turn, answer, citations, videoUrl)
// - replaces the turn's thinking indicator with the rendered answer, linking
//   each inline [MM:SS] citation to that moment in the video (hovering shows
//   the transcript excerpt). If the model cited nothing inline, falls back to
//   a row of source links under the answer.
function appendAnswer(turn, answer, citations, videoUrl) {
  turn.querySelector(".chat-thinking")?.remove();
  citations = citations || [];

  if (!videoUrl) {
    const answerEl = document.createElement("div");
    answerEl.className = "chat-answer";
    renderMarkdown(answerEl, answer);
    turn.appendChild(answerEl);
    chatThread.scrollTop = chatThread.scrollHeight;
    return;
  }

  let linked = 0;
  const linkTimestamp = (stamp) => {
    const seconds = parseTimestamp(stamp);
    const link = document.createElement("a");
    link.className = "citation-link";
    link.href = timestampUrl(videoUrl, seconds);
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = stamp;
    const source = citations.find((c) => Math.floor(c.start) === seconds);
    if (source) link.title = source.text;
    linked++;
    return link;
  };

  const answerEl = document.createElement("div");
  answerEl.className = "chat-answer";
  renderMarkdown(answerEl, answer, linkTimestamp);

  if (linked === 0 && citations.length > 0) {
    const sources = document.createElement("div");
    sources.className = "chat-sources";
    sources.appendChild(document.createTextNode("Sources "));
    citations.forEach((c) => sources.appendChild(linkTimestamp(formatTimestamp(c.start))));
    answerEl.appendChild(sources);
  }

  turn.appendChild(answerEl);
  chatThread.scrollTop = chatThread.scrollHeight;
}

function removeTurn(turn) {
  turn.remove();
}
