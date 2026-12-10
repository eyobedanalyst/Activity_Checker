import re
import io
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Internet Activity Evaluator", page_icon="🌐", layout="wide")

# ----------------------------------------------------------------------------
# MARKING CRITERIA  (each task = 1 mark, split equally across its criteria)
# Each criterion: (description, [keywords/regex patterns - any one match = met])
# ----------------------------------------------------------------------------
IPV4 = r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
IPV6 = r"\b[0-9a-f]{1,4}(?::[0-9a-f]{0,4}){2,}\b"

TASKS = {
    1: {
        "title": "Website and browser investigation",
        "criteria": [
            ("Names the browser used (Chrome, Firefox, Edge...)",
             [r"chrome", r"firefox", r"edge", r"safari", r"brave", r"opera"]),
            ("Records both websites visited (Google and Wikipedia)",
             [r"google(?:.|\n)*wikipedia|wikipedia(?:.|\n)*google"]),
            ("Explains what happened after pressing Enter (request/DNS/server/response/page loads)",
             [r"request", r"dns", r"server", r"response", r"loaded|loads|loading", r"connect"]),
            ("Explains why a browser is called a client (requests services/data from a server)",
             [r"client(?:.|\n){0,150}(?:request|server|ask)", r"(?:request|ask)(?:.|\n){0,150}client"]),
        ],
    },
    2: {
        "title": "IP address and DNS investigation",
        "criteria": [
            ("Explains what DNS does (translates domain names to IP addresses)",
             [r"(?:translat|convert|resolv|map|match|look\s?up)(?:.|\n){0,100}(?:ip|domain)",
              r"domain name system"]),
            ("Records an actual IP address from nslookup (IPv4 or IPv6)",
             [IPV4, IPV6]),
            ("Explains why domain names are used instead of IP addresses (easy to remember)",
             [r"remember", r"memoris|memoriz|memorable", r"easier|easy", r"human", r"user[- ]friendly"]),
            ("Compares/records the nslookup result for wikipedia.org",
             [r"wikipedia(?:.|\n){0,300}(?:ip|\d{1,3}\.\d{1,3}|address)",
              r"compar"]),
        ],
    },
    3: {
        "title": "Network communication investigation",
        "criteria": [
            ("States whether replies were received (or that ping was blocked)",
             [r"repl(?:y|ies)", r"received", r"0%\s*loss", r"blocked", r"packets"]),
            ("Explains the time value (milliseconds / round-trip time / latency)",
             [r"\bms\b", r"millisecond", r"round[- ]trip", r"latency", r"response time", r"how long"]),
            ("Explains what may happen if a computer cannot reach a website",
             [r"time[ds]?\s?out", r"unreachable", r"not (?:load|open|display|reach)",
              r"cannot (?:access|reach|open|load)|can'?t (?:access|reach|open|load)",
              r"error", r"offline", r"no (?:internet|connection)", r"fail"]),
            ("Repeats the test for wikipedia.org",
             [r"ping\s+wikipedia|wikipedia(?:.|\n){0,200}(?:ping|ms|repl)"]),
        ],
    },
    4: {
        "title": "Web server and HTTP/HTTPS investigation",
        "criteria": [
            ("States HTTP = HyperText Transfer Protocol",
             [r"hyper\s?text transfer protocol"]),
            ("States HTTPS = HyperText Transfer Protocol Secure",
             [r"hyper\s?text transfer protocol\s+secure", r"http\s*secure"]),
            ("Explains the purpose of a web server (stores/hosts/delivers web pages)",
             [r"(?:store|host|serv(?:e|es|ing)|deliver|send|respond)(?:.|\n){0,80}(?:web ?pages?|websites?|files|content|requests?)"]),
            ("Explains why HTTPS is safer (encryption, SSL/TLS, padlock, prevents interception)",
             [r"encrypt", r"ssl", r"tls", r"padlock|lock icon", r"intercept", r"hackers?|eavesdrop", r"scrambl"]),
            ("Explains the difference between HTTP and HTTPS",
             [r"(?:http\s+(?:is\s+)?(?:not|doesn)|unsecure|insecure|not secure|unencrypted|plain ?text)",
              r"difference"]),
        ],
    },
    5: {
        "title": "Firewall investigation",
        "criteria": [
            ("Defines a firewall (security system that filters/monitors traffic)",
             [r"firewall(?:.|\n){0,100}(?:filter|monitor|control|block|barrier|security|protect)"]),
            ("Explains how it protects a network (rules, blocks unauthorised/incoming traffic)",
             [r"rules?", r"unauthori[sz]ed", r"incoming", r"outgoing", r"block", r"allow"]),
            ("Explains what could happen without a firewall (malware, hacking, data theft)",
             [r"malware", r"virus", r"hack", r"attack", r"stolen|steal|theft", r"vulnerab", r"exposed", r"unauthori[sz]ed access"]),
            ("Records observation of the firewall status/settings (and that settings were not changed)",
             [r"status", r"\bon\b|enabled|turned on", r"not change|did not change|didn'?t change|without changing", r"observ"]),
        ],
    },
}

# Part 2 report content - FEEDBACK ONLY (marking scheme is the 5 tasks above)
PART2 = [
    ("IPv4 vs IPv6 difference", [r"ipv4(?:.|\n)*ipv6|ipv6(?:.|\n)*ipv4"]),
    ("TCP explained", [r"\btcp\b"]),
    ("SMTP explained", [r"\bsmtp\b"]),
    ("FTP explained", [r"\bftp\b"]),
    ("Packets travelling through routers and switches", [r"packet(?:.|\n)*(?:router|switch)|(?:router|switch)(?:.|\n)*packet"]),
    ("Firewalls / SSL-TLS / VPN explained", [r"vpn(?:.|\n)*(?:ssl|tls)|(?:ssl|tls)(?:.|\n)*vpn"]),
    ("Role of client and web server", [r"client(?:.|\n)*server|server(?:.|\n)*client"]),
]

# ----------------------------------------------------------------------------
# AI-USE DETECTION (heuristic)
# ----------------------------------------------------------------------------
AI_STRONG = [
    "as an ai", "language model", "chatgpt", "gpt-4", "gpt4", "openai", "copilot",
    "gemini", "claude", "bard", "i hope this helps", "i cannot", "i can't browse",
    "i don't have access", "i do not have access", "here is a", "here's a",
    "certainly!", "sure!", "great question", "as of my last", "knowledge cutoff",
    "generated by", "ai-generated", "artificial intelligence tool",
]
AI_SOFT = [
    "delve", "tapestry", "furthermore", "moreover", "in conclusion", "it is important to note",
    "it's important to note", "plays a crucial role", "plays a pivotal role", "ever-evolving",
    "seamless", "robust", "leverage", "paramount", "multifaceted", "underscore",
    "in today's digital age", "digital landscape", "foster", "pivotal", "comprehensive overview",
    "in summary", "ensuring that", "essentially", "crucial", "intricate", "testament",
    "navigate the", "realm of", "cornerstone", "bolster", "safeguard",
]


def detect_ai(text: str):
    low = text.lower()
    evidence = []
    strong_hits = [p for p in AI_STRONG if p in low]
    soft_hits = [p for p in AI_SOFT if p in low]
    md_lines = len(re.findall(r"(?m)^\s*(?:#{1,6}\s|\*\*|---+\s*$|\d+\.\s\*\*)", text))
    bold = len(re.findall(r"\*\*[^*]+\*\*", text))
    em_dashes = text.count("—")
    emoji_bullets = len(re.findall(r"[✅❌🔒🌐🔥🚀💡📌]", text))

    if strong_hits:
        evidence.append(f"Direct AI-related phrases found: {', '.join(strong_hits)}")
    if len(soft_hits) >= 4:
        evidence.append(f"Many AI-typical words/phrases ({len(soft_hits)}): {', '.join(soft_hits[:10])}")
    if md_lines + bold >= 4:
        evidence.append(f"Chatbot-style Markdown formatting (headings/bold) used {md_lines + bold} times")
    if em_dashes >= 4:
        evidence.append(f"Frequent em dashes ({em_dashes}) typical of AI text")
    if emoji_bullets >= 3:
        evidence.append("Chatbot-style emoji bullets/symbols")

    flagged = bool(strong_hits) or len(evidence) >= 2 or len(soft_hits) >= 6
    if not evidence and len(soft_hits) >= 6:
        evidence.append(f"AI-typical vocabulary: {', '.join(soft_hits[:10])}")
    return flagged, evidence


# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def split_tasks(text: str):
    """Split text by 'Task N' headings. Falls back to the whole text."""
    matches = list(re.finditer(r"(?im)^\s*(?:#+\s*)?(?:\*\*)?task\s*([1-5])\b", text))
    sections = {}
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        n = int(m.group(1))
        sections[n] = sections.get(n, "") + text[start:end]
    return sections


def matches_any(patterns, text):
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)


def evaluate(text: str):
    sections = split_tasks(text)
    results = []
    for n, task in TASKS.items():
        section = sections.get(n)
        note = ""
        if section is None:
            section = text
            note = "No 'Task %d' heading found, so the whole file was searched." % n
        met, missed = [], []
        for desc, pats in task["criteria"]:
            (met if matches_any(pats, section) else missed).append(desc)
        total = len(task["criteria"])
        raw = len(met) / total
        mark = round(raw * 4) / 4  # nearest 0.25
        results.append({"n": n, "title": task["title"], "mark": mark,
                        "met": met, "missed": missed, "note": note,
                        "words": len(section.split())})
    part2 = [(name, matches_any(p, text)) for name, p in PART2]
    return results, part2


def decode(raw: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
st.title("🌐 Grade 11 Web Design & Development")
st.subheader("Practical Activity: How the Internet Works — Auto Evaluator")

with st.expander("📋 Marking rules", expanded=False):
    st.markdown(
        """
- Total: **5 marks** (5 tasks × 1 mark).
- Each task's mark depends on how many required points are covered in the text answers.
- **Screenshots / images** (nslookup, ping, etc.) and the Word/ZIP submission are **not evaluated**
  here. They must be **marked by the teacher**.
- If AI-related content is detected, **2 marks are deducted** from the total (minimum 0).
- Tip for students: label each section with a heading such as `Task 1`, `Task 2` ... `Task 5`.
        """
    )

col1, col2 = st.columns([1, 2])
with col1:
    group = st.text_input("Group name / Student name (optional)")
with col2:
    files = st.file_uploader("Upload work as .txt file(s)", type=["txt"], accept_multiple_files=True)

if files:
    summary = []
    for f in files:
        text = decode(f.read())
        st.markdown("---")
        st.header(f"📄 {f.name}" + (f"  —  {group}" if group and len(files) == 1 else ""))

        if len(text.split()) < 30:
            st.error("The file is almost empty. Nothing to evaluate. Please upload the full answers.")
            summary.append({"File": f.name, "Task marks /5": 0, "AI deduction": 0, "Final /5": 0,
                            "AI flagged": "No", "Note": "File too short"})
            continue

        results, part2 = evaluate(text)
        raw_total = sum(r["mark"] for r in results)
        flagged, evidence = detect_ai(text)
        deduction = 2 if flagged else 0
        final = max(0, raw_total - deduction)

        c1, c2, c3 = st.columns(3)
        c1.metric("Marks before deduction", f"{raw_total:.2f} / 5")
        c2.metric("AI deduction", f"-{deduction}")
        c3.metric("Final mark (text part)", f"{final:.2f} / 5")

        if flagged:
            st.error("⚠️ AI-related content detected: 2 marks deducted.")
            for e in evidence:
                st.write(f"- {e}")
            st.caption("This is a heuristic check, not proof. The teacher should review before confirming.")
        else:
            st.success("✅ No AI-related content detected.")

        st.subheader("Evaluation per task (with reasons)")
        for r in results:
            icon = "🟢" if r["mark"] == 1 else ("🟡" if r["mark"] > 0 else "🔴")
            with st.expander(f"{icon} Task {r['n']}: {r['title']}  —  {r['mark']:.2f} / 1", expanded=True):
                if r["note"]:
                    st.caption(r["note"])
                for m in r["met"]:
                    st.write(f"✅ {m}")
                for m in r["missed"]:
                    st.write(f"❌ Missing: {m}")
                reason = (f"Reason: {len(r['met'])} of {len(r['met']) + len(r['missed'])} required points "
                          f"were found, so the mark is {r['mark']:.2f}/1.")
                st.info(reason)

        st.subheader("🖼️ Screenshots (teacher to mark)")
        st.warning("The activity requires screenshots of the nslookup and ping results and a Word/ZIP "
                   "submission. Images are not evaluated by this app, so the teacher must check them "
                   "manually and confirm they are not copied from another group.")

        st.subheader("Part 2 report content check (feedback only, not added to the 5 marks)")
        for name, ok in part2:
            st.write(("✅ " if ok else "❌ ") + name)

        summary.append({
            "File": f.name,
            "Group/Student": group,
            "Task 1": results[0]["mark"], "Task 2": results[1]["mark"],
            "Task 3": results[2]["mark"], "Task 4": results[3]["mark"], "Task 5": results[4]["mark"],
            "Task marks /5": raw_total,
            "AI flagged": "Yes" if flagged else "No",
            "AI deduction": deduction,
            "Final /5": final,
            "Screenshots": "Teacher to mark",
            "AI evidence": " | ".join(evidence),
        })

    if summary:
        st.markdown("---")
        st.header("📊 Summary")
        df = pd.DataFrame(summary)
        st.dataframe(df, use_container_width=True)
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        st.download_button("⬇️ Download results (CSV)", buf.getvalue(),
                           file_name="evaluation_results.csv", mime="text/csv")
else:
    st.info("Upload one or more .txt files to start the evaluation.")