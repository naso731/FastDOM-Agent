import urllib.request
import time
import json
import re
from html.parser import HTMLParser

class FastAgentMapper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ignore_tags = {'script', 'style', 'svg', 'noscript'}
        self.current_ignore = 0
        self.interactive = []
        self.text_blocks = []
        self.active_tag = None
        self.active_attrs = {}
        self.active_text = []
        self.noise_pattern = re.compile(
            r'^(\d+\s+(minute|hour|day)s?\s+ago|\d+\s+comments?|hide|past|discuss|login|more)$',
            re.I
        )

    def handle_starttag(self, tag, attrs):
        if tag in self.ignore_tags:
            self.current_ignore += 1
            return
        if self.current_ignore > 0:
            return

        attr_dict = dict(attrs)
        if tag in {'input', 'textarea', 'select'}:
            self.interactive.append({
                "id": len(self.interactive) + 1,
                "type": tag,
                "name": attr_dict.get("name") or attr_dict.get("placeholder") or "input_field"
            })
        elif tag in {'a', 'button'} and self.active_tag is None:
            self.active_tag = tag
            self.active_attrs = attr_dict
            self.active_text = []

    def handle_endtag(self, tag):
        if tag in self.ignore_tags and self.current_ignore > 0:
            self.current_ignore -= 1
            return
        if self.current_ignore > 0:
            return

        if tag == self.active_tag:
            label = " ".join("".join(self.active_text).split())
            if label and len(label) >= 2 and not self.noise_pattern.match(label):
                item = {
                    "id": len(self.interactive) + 1,
                    "type": self.active_tag,
                    "label": label[:65]
                }
                if self.active_tag == 'a' and self.active_attrs.get("href"):
                    item["href"] = self.active_attrs["href"]
                self.interactive.append(item)
            self.active_tag = None
            self.active_attrs = {}
            self.active_text = []

    def handle_data(self, data):
        if self.current_ignore > 0:
            return
        clean = " ".join(data.split())
        if not clean:
            return
        if self.active_tag in {'a', 'button'}:
            self.active_text.append(clean)
        elif len(clean) > 25:
            self.text_blocks.append(clean[:140])

url = "https://news.ycombinator.com"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
raw_html = urllib.request.urlopen(req).read().decode('utf-8', errors='ignore')

start = time.perf_counter()
mapper = FastAgentMapper()
mapper.feed(raw_html)
result = {
    "url": url,
    "total_actions": len(mapper.interactive),
    "actions": mapper.interactive[:15],
    "key_content": mapper.text_blocks[:8]
}
elapsed_ms = (time.perf_counter() - start) * 1000

raw_size = len(raw_html)
clean_size = len(json.dumps(result))
reduction = round((1 - clean_size / raw_size) * 100, 1)

print(json.dumps(result, indent=2))
print("\n" + "="*48)
print(f"⚡ Parse Speed  : {elapsed_ms:.2f} ms")
print(f"📉 Size Reduced : {raw_size:,} chars -> {clean_size:,} chars ({reduction}% smaller!)")
print("="*48)