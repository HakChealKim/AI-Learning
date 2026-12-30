"""Chinese tokenization with a business keyword dictionary. No jieba required."""

from __future__ import annotations

import re

from crm_tool_retrieval.config import load_keyword_dictionary

_LATIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_CJK = re.compile(r"[\u4e00-\u9fff]+")


def dictionary_terms() -> list[str]:
    terms = set(load_keyword_dictionary())
    for values in load_keyword_dictionary().values():
        terms.update(values)
    # Longest match first.
    return sorted((t for t in terms if t), key=len, reverse=True)


def tokenize(text: str, extra_terms: list[str] | None = None) -> list[str]:
    if not text:
        return []
    lowered = text.lower()
    tokens: list[str] = []
    tokens.extend(m.group(0).lower() for m in _LATIN.finditer(text))

    dictionary = dictionary_terms()
    if extra_terms:
        dictionary = sorted(set(dictionary).union(extra_terms), key=len, reverse=True)

    for chunk in _CJK.findall(text):
        i = 0
        n = len(chunk)
        while i < n:
            matched = None
            for term in dictionary:
                if term and chunk.startswith(term, i):
                    matched = term
                    break
            if matched:
                tokens.append(matched.lower() if matched.isascii() else matched)
                i += len(matched)
                continue
            tokens.append(chunk[i])
            if i + 1 < n:
                tokens.append(chunk[i : i + 2])
            i += 1
    # Keep original query fragments that are dictionary hits even across latin.
    for term in dictionary:
        if term and term.lower() in lowered:
            tokens.append(term.lower() if term.isascii() else term)
    return tokens
