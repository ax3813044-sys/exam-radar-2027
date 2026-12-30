"""Conservative official-notice watcher for Exam Radar.
Extracts date-like text near admission keywords from official pages and linked notices.
Candidates are evidence for review, never automatic confirmation of application status.
"""
import hashlib, json, re, urllib.parse, urllib.request, io
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SOURCES = {
    "JEE Main 2027": "https://jeemain.nta.nic.in/",
    "JEE Advanced 2027": "https://jeeadv.ac.in/",
    "IISER IAT 2027": "https://iiseradmission.in/",
    "NEST 2027": "https://www.nestexam.in/",
    "BITSAT 2027": "https://www.bitsadmission.com/",
    "CUET-UG 2027": "https://cuet.nta.nic.in/",
    "VITEEE 2027": "https://viteee.vit.ac.in/",
    "MET 2027": "https://www.manipal.edu/",
    "COMEDK UGET 2027": "https://www.comedk.org/",
    "IIIT Hyderabad UGEE 2027": "https://ugadmissions.iiit.ac.in/",
}
KEYWORDS = re.compile(r"application|registration|apply online|last date|extended|exam date|entrance test|admission|information bulletin|brochure|schedule|important dates|counselling|hall ticket|admit card|result", re.I)
DATE_PATTERNS = [
    re.compile(r"\b(?:0?[1-9]|[12]\d|3[01])\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*,?\s*20\d{2}\b", re.I),
    re.compile(r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(?:0?[1-9]|[12]\d|3[01])\s*,?\s*20\d{2}\b", re.I),
    re.compile(r"\b(?:0?[1-9]|[12]\d|3[01])[-/.](?:0?[1-9]|1[0-2])[-/.]20\d{2}\b"),
]
MAX_BYTES, MAX_LINKS = 2_500_000, 5
HEADERS = {"User-Agent": "ExamRadar2027-OfficialNoticeWatcher/1.0"}

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.links=[]; self.hidden=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript"): self.hidden=True
        if tag=="a" and a.get("href"): self.links.append(a["href"])
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript"): self.hidden=False
    def handle_data(self, data):
        if not self.hidden and data.strip(): self.parts.append(" ".join(data.split()))

def fetch(url):
    req=urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=18) as r:
        return r.geturl(), r.headers.get_content_type(), r.read(MAX_BYTES+1)[:MAX_BYTES]

def page_text(url, kind, data):
    if "pdf" in kind or url.lower().split("?")[0].endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(data))
            return " ".join((p.extract_text() or "") for p in reader.pages[:25]), []
        except Exception: return "", []
    p=Parser()
    try: p.feed(data.decode("utf-8", errors="replace"))
    except Exception: pass
    return " ".join(p.parts), p.links

def notice_links(base, links):
    host=urllib.parse.urlparse(base).netloc; out=[]
    terms=("notice","notification","admission","bulletin","brochure","schedule","important-date","application","exam","pdf")
    for href in links:
        u=urllib.parse.urljoin(base,href).split("#")[0]; p=urllib.parse.urlparse(u)
        if p.scheme in ("http","https") and p.netloc==host and any(t in (p.path+" "+p.query).lower() for t in terms) and u not in out and u!=base:
            out.append(u)
    return out[:MAX_LINKS]

def extract_candidates(text, exam, url):
    text=re.sub(r"\s+"," ",text); found={}
    for match in KEYWORDS.finditer(text):
        snippet=text[max(0,match.start()-170):min(len(text),match.end()+260)].strip(" .;|")
        # Keep only dates explicitly mentioning the tracked admission year.
        # This prevents stale 2022-2026 archive pages from polluting the 2027 notice feed.
        dates=list(dict.fromkeys(d.group(0) for pat in DATE_PATTERNS for d in pat.finditer(snippet)))
        dates=[d for d in dates if re.search(r"\\b2027\\b", d)]
        if not dates: continue
        fp=hashlib.sha256((exam+url+snippet).encode()).hexdigest()[:16]
        found[fp]={"fingerprint":fp,"exam":exam,"dates_found":dates,"context":snippet[:420],"source_url":url,"review_status":"Needs human verification"}
    return list(found.values())[:12]

previous={}
try: previous=json.loads(Path("monitor.json").read_text(encoding="utf-8"))
except Exception: pass
old={x.get("fingerprint") for x in previous.get("candidates",[]) if isinstance(x,dict)}
results=[]; candidates={}
for exam, home in SOURCES.items():
    result={"exam":exam,"homepage":home,"reachable":False,"pages_checked":[],"error":None}
    try:
        final,kind,data=fetch(home); result["reachable"]=True; result["pages_checked"].append(final)
        text,links=page_text(final,kind,data)
        for item in extract_candidates(text,exam,final): candidates[item["fingerprint"]]=item
        for url in notice_links(final,links):
            try:
                u,k,d=fetch(url); t,_=page_text(u,k,d); result["pages_checked"].append(u)
                for item in extract_candidates(t,exam,u): candidates[item["fingerprint"]]=item
            except Exception: pass
    except Exception as exc: result["error"]=type(exc).__name__
    results.append(result)

items=list(candidates.values())
for item in items: item["new_since_previous_check"]=item["fingerprint"] not in old
reachable=sum(1 for x in results if x["reachable"])
new=sum(1 for x in items if x["new_since_previous_check"])
payload={
 "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
 "summary":f"{reachable}/{len(results)} official homepages reachable; {len(items)} date-bearing snippets found; {new} new since last scan. All candidates require human verification.",
 "reachable_count":reachable,"source_count":len(results),"new_candidate_count":new,
 "sources":results,"candidates":items[:100],
 "limitations":[
  "This watcher scans official homepages and up to five same-domain notice/admission links per exam.",
  "Date-like text is shown with source context and is not automatically confirmed.",
  "Image-only/scanned PDFs, JavaScript-only content, inaccessible pages and notices linked outside the homepage may be missed.",
  "Application status is never automatically changed to open or closed; verify the linked official notice before acting."
 ]
}
Path("monitor.json").write_text(json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(payload["summary"])
