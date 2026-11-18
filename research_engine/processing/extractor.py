"""Document extraction, normalization, code block extraction, and quality scoring."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import html2text
from bs4 import BeautifulSoup
from pypdf import PdfReader

from research_engine.core.security import compute_sha256, sanitize_untrusted_text

FENCED_CODE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)


@dataclass
class ExtractedCodeBlock:
    language: str
    code: str
    code_hash: str
    description: str = ""


@dataclass
class ProcessedDocument:
    title: str
    markdown: str
    plain_text: str
    content_hash: str
    language: str
    code_blocks: list[ExtractedCodeBlock] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    quality_score: float = 0.0
    injection_flags: list[str] = field(default_factory=list)


def extract_pdf_text(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text.strip())
    return "\n\n".join(pages)


def html_to_clean_markdown(html: str) -> tuple[str, str, list[str]]:
    """Strip scripts/nav/styles, extract title & headings, and normalize to Markdown."""
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"]) if h.get_text(strip=True)]

    # Preserve <pre><code> blocks verbatim across html2text conversion using placeholders
    preserved_blocks: dict[str, str] = {}
    for idx, pre in enumerate(soup.find_all("pre")):
        code_tag = pre.find("code")
        lang = ""
        if code_tag:
            raw_classes = code_tag.get("class")
            class_list = raw_classes if isinstance(raw_classes, list) else ([raw_classes] if raw_classes else [])
            for cls in class_list:
                if isinstance(cls, str) and cls.startswith("language-"):
                    lang = cls.removeprefix("language-")
                    break
            code_text = code_tag.get_text()
        else:
            code_text = pre.get_text()
        token = f"JXcodeBLOCK{idx}TOKEN"
        preserved_blocks[token] = f"\n```{lang}\n{code_text.strip()}\n```\n"
        placeholder = soup.new_tag("p")
        placeholder.string = token
        pre.replace_with(placeholder)

    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = True
    converter.body_width = 0
    markdown = converter.handle(str(soup)).strip()
    for token, fenced_block in preserved_blocks.items():
        markdown = markdown.replace(token, fenced_block)
    return title, markdown.strip(), headings


def extract_code_blocks(markdown: str) -> list[ExtractedCodeBlock]:
    blocks: list[ExtractedCodeBlock] = []
    seen_hashes: set[str] = set()
    for match in FENCED_CODE_RE.finditer(markdown):
        lang = (match.group(1) or "text").strip().lower()
        code = match.group(2).strip()
        if len(code) < 12:
            continue
        digest = compute_sha256(code)
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        blocks.append(ExtractedCodeBlock(language=lang, code=code, code_hash=digest))
    return blocks


def score_document_quality(markdown: str, code_blocks: list[ExtractedCodeBlock], headings: list[str]) -> float:
    """Deterministic structural quality score in [0.0, 1.0]."""
    word_count = len(markdown.split())
    if word_count < 20:
        return 0.15
    length_score = min(word_count / 800.0, 1.0) * 0.5
    heading_score = min(len(headings) / 5.0, 1.0) * 0.25
    code_score = min(len(code_blocks) / 3.0, 1.0) * 0.25
    return round(min(1.0, length_score + heading_score + code_score), 3)


def process_raw_document(
    raw_content: bytes,
    content_type: str,
    title_hint: str = "",
    markdown_override: str | None = None,
) -> ProcessedDocument:
    """Extract, sanitize untrusted text, extract code blocks, and score quality."""
    headings: list[str] = []
    title = title_hint

    if markdown_override:
        markdown = markdown_override
    elif "pdf" in content_type.lower():
        markdown = extract_pdf_text(raw_content)
    elif "html" in content_type.lower():
        html_str = raw_content.decode("utf-8", errors="replace")
        extracted_title, markdown, headings = html_to_clean_markdown(html_str)
        if extracted_title and not title:
            title = extracted_title
    else:
        markdown = raw_content.decode("utf-8", errors="replace")

    sanitized_md, flags = sanitize_untrusted_text(markdown)
    if not headings:
        headings = [
            line.lstrip("# ").strip()
            for line in sanitized_md.splitlines()
            if line.startswith("#")
        ]

    code_blocks = extract_code_blocks(sanitized_md)
    plain_text = re.sub(r"```.*?```", "", sanitized_md, flags=re.DOTALL)
    plain_text = re.sub(r"[#*`>\[\]()]+", " ", plain_text)
    plain_text = " ".join(plain_text.split())

    quality = score_document_quality(sanitized_md, code_blocks, headings)
    return ProcessedDocument(
        title=title or "Untitled Document",
        markdown=sanitized_md,
        plain_text=plain_text,
        content_hash=compute_sha256(sanitized_md),
        language="en",
        code_blocks=code_blocks,
        headings=headings,
        quality_score=quality,
        injection_flags=flags,
    )
