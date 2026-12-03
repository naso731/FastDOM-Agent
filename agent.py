import sys
import re
import json
import time
import urllib.request
from urllib.parse import urljoin
from html.parser import HTMLParser

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class FastDOMParser(HTMLParser):
    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.skip_tags = {"script", "style", "svg", "noscript", "head", "table"}
        self.skip_depth = 0
        self.current_link = None
        self.current_text = []
        self.in_paragraph = False
        self.actions = []
        self.key_content = []
        self.seen_labels = set()

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return

        attrs_dict = dict(attrs)
        if tag == "a" and "href" in attrs_dict:
            href = attrs_dict["href"].strip()
            if href and not href.startswith(("#", "javascript:", "mailto:")):
                self.current_link = urljoin(self.base_url, href)
                self.current_text = []
        elif tag == "p":
            self.in_paragraph = True
            self.current_text = []

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        cleaned = re.sub(r"\s+", " ", data).strip()
        if cleaned and (self.current_link is not None or self.in_paragraph):
            self.current_text.append(cleaned)

    def handle_endtag(self, tag):
        if tag in self.skip_tags and self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return

        if tag == "a" and self.current_link is not None:
            label = " ".join(self.current_text).strip()
            if (
                len(label) >= 3
                and not re.match(r"^\[.*\]$", label)
                and label.lower() not in self.seen_labels
                and len(self.actions) < 500
            ):
                self.seen_labels.add(label.lower())
                self.actions.append({
                    "id": len(self.actions) + 1,
                    "type": "click",
                    "label": label[:70],
                    "url": self.current_link,
                })
            self.current_link = None
            self.current_text = []

        elif tag == "p" and self.in_paragraph:
            para = " ".join(self.current_text).strip()
            para = re.sub(r"\[\d+\]", "", para)
            para = re.sub(r"\s+([,.;:])", r"\1", para)
            para = re.sub(r"^[\s,;:.-]+", "", para)
            if len(para) > 120 and len(self.key_content) < 2:
                self.key_content.append(para[:175] + "...")
            self.in_paragraph = False
            self.current_text = []


class FastDOMAgent:
    def __init__(self):
        self.headers = {
            "User-Agent": "FastDOM-Agent/2.0 (https://github.com/naso731/FastDOM-Agent)"
        }

    def fetch_and_parse(self, url):
        req = urllib.request.Request(url, headers=self.headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw_html = resp.read().decode("utf-8", errors="ignore")

        t0 = time.perf_counter()
        parser = FastDOMParser(url)
        parser.feed(raw_html)
        output = {
            "url": url,
            "interactive_actions": parser.actions,
            "key_content": parser.key_content,
        }
        clean_json = json.dumps(output, ensure_ascii=False)
        parse_ms = (time.perf_counter() - t0) * 1000

        raw_len = len(raw_html)
        clean_len = len(clean_json)
        return {
            "data": output,
            "raw_chars": raw_len,
            "clean_chars": clean_len,
            "raw_tokens": raw_len // 4,
            "clean_tokens": clean_len // 4,
            "reduction_pct": (1 - (clean_len / raw_len)) * 100,
            "parse_ms": parse_ms,
        }

    def decide_next_action(self, actions, goal_keyword):
        goal_lower = goal_keyword.lower()
        for act in actions:
            if act["label"].lower() == goal_lower:
                return act
        for act in actions:
            if goal_lower in act["label"].lower():
                return act
        return actions[0] if actions else None

    def run_mission(self, start_url, goal_keyword):
        print(f"🤖 FASTDOM-AGENT v2.0 | GOAL: '{goal_keyword}'")
        s1 = self.fetch_and_parse(start_url)
        print(f"[1] Start Page : {start_url.replace('https://', '')}")
        print(f"⚡ Speed: {s1['parse_ms']:.2f} ms | 📉 Size: {s1['raw_chars']:,} -> {s1['clean_chars']:,} chars ({s1['reduction_pct']:.1f}% saved)")
        print(f"💰 Tokens Saved: {s1['raw_tokens']:,} -> {s1['clean_tokens']:,} tokens")

        chosen = self.decide_next_action(s1["data"]["interactive_actions"], goal_keyword)
        if not chosen:
            print("❌ Target action not found.")
            return

        print(f"🧠 Decision    : Click Action #{chosen['id']} -> \"{chosen['label']}\"")
        s2 = self.fetch_and_parse(chosen["url"])
        print(f"[2] Target Page: {chosen['url'].replace('https://', '')}")
        print(f"⚡ Speed: {s2['parse_ms']:.2f} ms | 📉 Size: {s2['raw_chars']:,} -> {s2['clean_chars']:,} chars ({s2['reduction_pct']:.1f}% saved)")
        if s2["data"]["key_content"]:
            print(f"📄 Extracted   : {s2['data']['key_content'][0]}")


if __name__ == "__main__":
    agent = FastDOMAgent()
    agent.run_mission(
        start_url="https://en.wikipedia.org/wiki/Computer_science",
        goal_keyword="Artificial intelligence",
    )