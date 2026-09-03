from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.proxies import WebshareProxyConfig

from core.config import WEBSHARE_PROXY_PASSWORD, WEBSHARE_PROXY_USERNAME

# Without a proxy, YouTube blocks/rate-limits transcript requests from
# datacenter IPs (e.g. Render) -- routing through Webshare works around
# that. Falls back to no proxy (e.g. local dev) when credentials aren't set.
proxy_config = None
if WEBSHARE_PROXY_USERNAME and WEBSHARE_PROXY_PASSWORD:
  proxy_config = WebshareProxyConfig(
    proxy_username=WEBSHARE_PROXY_USERNAME,
    proxy_password=WEBSHARE_PROXY_PASSWORD,
  )

ytt_api = YouTubeTranscriptApi(proxy_config=proxy_config)


def extract_video_id(url):
  params = parse_qs(urlparse(url).query)
  if "v" not in params:
    raise ValueError("Could not find a video ID in the URL.")
  return params["v"][0]


def fetch_transcript(url):
  video_id = extract_video_id(url)
  transcript = ytt_api.fetch(video_id)
  return " ".join(chunk.text for chunk in transcript)


def fetch_transcript_chunks(url, window_seconds=45):
  video_id = extract_video_id(url)
  transcript = ytt_api.fetch(video_id)
  snippets = []
  current_group = []
  snippet_time = 0

  for chunk in transcript:
    snippet_time += chunk.duration
    current_group.append(chunk)
    if snippet_time > window_seconds:
      snippets.append({
        "text": " ".join(s.text for s in current_group),
        "start": current_group[0].start,
        "end": current_group[-1].start + current_group[-1].duration
      })
      current_group = []
      snippet_time = 0

  if current_group:
    snippets.append({
      "text": " ".join(s.text for s in current_group),
      "start": current_group[0].start,
      "end": current_group[-1].start + current_group[-1].duration
    })
  return snippets
