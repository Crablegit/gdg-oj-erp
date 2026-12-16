"""Tìm đoạn liên quan trong tài liệu của trung tâm (erp/center/knowledge/*.md) để gửi kèm cho Gemini.

Each Markdown file is split at its ## and ### headings. Search is BM25 over words without Vietnamese
diacritics, so "vòng lặp" also matches "vong lap". It runs locally: no embedding API, no extra Gemini quota.
"""
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).with_name("knowledge")
# Very common words that would otherwise match every chunk.
STOPWORDS = {"con", "cac", "cua", "va", "la", "co", "cho", "trong", "mot", "nhung", "de", "khi", "voi", "duoc",
             "khong", "bai", "lop", "hoc", "can", "thi", "nay", "ve", "da", "se", "o", "tu", "nhu"}


def words(text):
    text = unicodedata.normalize("NFD", text.replace("Đ", "D").replace("đ", "d").lower())
    plain = "".join(char for char in text if not unicodedata.combining(char))
    return [word for word in re.findall(r"[a-z0-9+#]+", plain) if word not in STOPWORDS]


def _chunks_from(path):
    chunks, title, heading, lines = [], path.stem, [], []

    def close():
        text = " ".join(line.strip() for line in lines if line.strip())
        if text:
            chunks.append({"source": title, "heading": " › ".join(heading) or title, "text": text})

    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^(#{1,3})\s+(.*)", line)
        if match and len(match.group(1)) == 1:
            title = match.group(2).strip()
        elif match:
            close()
            lines = []
            level = len(match.group(1))
            heading = heading[:level - 2] + [match.group(2).strip()]
        else:
            lines.append(line)
    close()
    return chunks


@lru_cache(maxsize=4)
def _index(signature):
    chunks = [chunk for path in sorted(KNOWLEDGE_DIR.glob("*.md")) for chunk in _chunks_from(path)]
    # Headings count twice: they name the topic. The document title (e.g. the course name) counts once,
    # so a class name in the query favours that course's chunks.
    terms = [Counter(words(chunk["heading"]) * 2 + words(chunk["source"]) + words(chunk["text"])) for chunk in chunks]
    frequency = Counter(word for counts in terms for word in counts)
    average = sum(sum(counts.values()) for counts in terms) / len(terms) if terms else 0
    return chunks, terms, frequency, average


def search(query, limit=3, max_chars=1800):
    """The `limit` best chunks for `query`, cut to `max_chars` in total. Empty if nothing matches."""
    files = sorted(KNOWLEDGE_DIR.glob("*.md"))
    chunks, terms, frequency, average = _index(tuple((path.name, path.stat().st_mtime) for path in files))
    wanted = set(words(query))
    if not chunks or not wanted:
        return []
    scored = []
    for chunk, counts in zip(chunks, terms):
        length = sum(counts.values())
        score = 0.0
        for word in wanted & counts.keys():
            idf = math.log(1 + (len(chunks) - frequency[word] + 0.5) / (frequency[word] + 0.5))
            tf = counts[word]
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / average))
        if score > 0:
            scored.append((score, chunk))
    found, used = [], 0
    ranked = sorted(scored, key=lambda pair: -pair[0])
    best = ranked[0][0] if ranked else 0
    # Drop weak tail matches (e.g. "tham lam" also hitting "tham chiếu"): keep chunks near the best one.
    for _, chunk in [pair for pair in ranked if pair[0] >= 0.35 * best][:limit]:
        text = chunk["text"][:max(0, max_chars - used)]
        if not text:
            break
        found.append({**chunk, "text": text})
        used += len(text)
    return found
