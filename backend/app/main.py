
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import time
import html
from collections import Counter
from typing import Literal
from urllib.parse import (
    urlparse,
    urlunparse,
    parse_qsl,
    urlencode,
)

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

VERSION = "1.4.3"

app = FastAPI(
    title="ClaimTrace AI API",
    description="Evidence-aware research claim analysis.",
    version=VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
                "https://claimtrace-ai-web.onrender.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Status = Literal[
    "potentially_supported",
    "contradicted",
    "insufficient_evidence",
    "needs_review",
]

RelevanceLabel = Literal["Strong", "Partial", "Weak"]

SEARCH_STATS = {
    "successful_queries": 0,
    "empty_queries": 0,
    "failed_queries": 0,
    "last_error": None,
    "last_success_backend": None,
}

# ---------------------------------------------------------
# SOURCE CLASSIFICATION
# These are heuristic domain classifications, not proof.
# ---------------------------------------------------------

INTERNATIONAL_ORGANIZATIONS = {
    "who.int",
    "un.org",
    "unicef.org",
    "unesco.org",
    "worldbank.org",
    "imf.org",
    "wto.org",
    "irena.org",
    "iaea.org",
    "ilo.org",
    "oecd.org",
}

GOVERNMENT_DOMAINS = {
    "nasa.gov",
}

GOVERNMENT_SUFFIXES = (
    ".gov",
    ".gov.in",
    ".gov.uk",
    ".gov.au",
    ".gc.ca",
    ".gouv.fr",
    ".go.jp",
    ".govt.nz",
)

ACADEMIC_SUFFIXES = (
    ".edu",
    ".edu.in",
    ".edu.au",
    ".ac.uk",
    ".ac.in",
    ".ac.nz",
    ".edu.sg",
)

ACADEMIC_DOMAINS = {
    "mit.edu",
    "harvard.edu",
    "stanford.edu",
    "ox.ac.uk",
    "cam.ac.uk",
}

ESTABLISHED_PUBLISHERS = {
    "britannica.com",
    "reuters.com",
    "apnews.com",
    "bbc.com",
    "bbc.co.uk",
    "nature.com",
    "science.org",
    "scientificamerican.com",
    "nationalgeographic.com",
    "theguardian.com",
    "nytimes.com",
}

TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "dclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
}

MULTI_PART_SUFFIXES = {
    "co.uk",
    "org.uk",
    "gov.uk",
    "ac.uk",
    "com.au",
    "edu.au",
    "gov.au",
    "co.in",
    "org.in",
    "gov.in",
    "ac.in",
    "edu.in",
    "co.nz",
    "govt.nz",
}

# ---------------------------------------------------------
# RELEVANCE ANALYSIS
# This is a transparent heuristic, not semantic proof.
# ---------------------------------------------------------

STOPWORDS = {
    "about", "above", "after", "again", "against", "also",
    "among", "and", "any", "are", "because", "been",
    "before", "being", "between", "both", "but", "can",
    "could", "did", "does", "doing", "during", "each",
    "for", "from", "further", "had", "has", "have",
    "having", "here", "hers", "him", "his", "how",
    "into", "its", "itself", "just", "more", "most",
    "other", "our", "ours", "out", "over", "same",
    "she", "should", "some", "such", "than", "that",
    "the", "their", "them", "then", "there", "these",
    "they", "this", "those", "through", "under",
    "until", "very", "was", "were", "what", "when",
    "where", "which", "while", "who", "why", "will",
    "with", "would", "you", "your", "from", "using",
    "used", "use", "into", "its", "per", "via",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9]{2,}")


# ---------------------------------------------------------
# REQUEST / RESPONSE MODELS
# ---------------------------------------------------------

class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=30, max_length=12000)
    topic: str = Field(default="", max_length=200)


class Evidence(BaseModel):
    title: str
    url: str
    snippet: str
    source: str
    credibility_score: int = Field(ge=0, le=100)
    credibility_tier: str
    source_type: str
    publisher_domain: str
    relevance_score: int = Field(ge=0, le=100)
    relevance_label: RelevanceLabel
    relevance_reason: str
    metadata_quality: str
    potentially_contradictory: bool = False
    contradiction_reason: str = ""


class SourceQuality(BaseModel):
    total_sources: int
    unique_domains: int
    unique_publishers: int
    average_credibility: int
    official_sources: int
    academic_sources: int
    established_publishers: int
    general_sources: int
    unknown_sources: int
    strong_relevance_sources: int
    partial_relevance_sources: int
    weak_relevance_sources: int
    largest_publisher_share: int


class ClaimResult(BaseModel):
    claim: str
    status: Status
    explanation: str
    evidence: list[Evidence]
    confidence: int = Field(ge=0, le=100)
    source_quality: SourceQuality


class AnalyzeResponse(BaseModel):
    title: str
    summary: str
    claims: list[ClaimResult]
    overall_status: str
    mode: str
    disclaimer: str
    elapsed_ms: int


# ---------------------------------------------------------
# CLAIM EXTRACTION
# ---------------------------------------------------------

def is_meaningful_input(text: str) -> bool:
    """Reject obvious repeated placeholder strings without judging claim truth."""
    compact = re.sub(r"[^a-z0-9]", "", text.lower())
    if len(compact) >= 18 and re.fullmatch(r"([a-z0-9]{2,}?)(?:\1){2,}", compact):
        return False
    words = TOKEN_PATTERN.findall(text.lower())
    if len(words) >= 5 and len(set(words)) == 1:
        return False
    return bool(words)


def extract_claims(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)

    predicate_pattern = re.compile(
        r"\b(is|are|was|were|be|been|being|has|have|had|"
        r"will|can|could|may|might|must|should|causes|cause|"
        r"caused|increases|increase|increased|decreases|decrease|"
        r"decreased|founded|established|created|invented|contains|"
        r"contain|requires|require|reached|reported|generates|"
        r"generate|generated|produces|produce|produced|uses|use|"
        r"used|consists|consist|belongs|belong|became|becomes|"
        r"serves|serve|operates|operate|provides|provide|"
        r"orbit|orbits|orbited|revolve|revolves|revolved|"
        r"rotate|rotates|rotated|located|lies|lie|"
        r"moves|move|moved|travels|travel|measures|"
        r"measured|weighs|weigh|weighed)\b",
        re.IGNORECASE,
    )

    candidates = []

    for sentence in sentences:
        sentence = sentence.strip(" \t\n-•")

        if len(sentence.split()) >= 5 and predicate_pattern.search(sentence):
            candidates.append(sentence)

    unique = list(dict.fromkeys(candidates))

    return unique[:8]


# ---------------------------------------------------------
# TEXT CLEANING
# ---------------------------------------------------------

def clean_text(value: object, max_length: int) -> str:
    text = html.unescape(str(value or ""))

    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text[:max_length]


def clean_title(value: object) -> tuple[str, str]:
    title = clean_text(value, 300)

    if not title:
        return "Untitled source", "Poor"

    normalized = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    words = normalized.split()

    if normalized in {
        "untitled",
        "unknown",
        "search result",
        "no title",
        "undefined",
        "none",
        "null",
    }:
        return "Untitled source", "Poor"

    # Detect a short phrase repeated consecutively, for example:
    # "Solar energy Solar energy Solar energy".
    # Only flag clear repeated blocks, not ordinary repeated topic words.
    repeated_phrase = False
    max_phrase_length = min(6, len(words) // 2)

    for phrase_length in range(1, max_phrase_length + 1):
        phrase = words[:phrase_length]
        repetitions = 1
        position = phrase_length

        while (
            position + phrase_length <= len(words)
            and words[position:position + phrase_length] == phrase
        ):
            repetitions += 1
            position += phrase_length

        if repetitions >= 3 and position == len(words):
            repeated_phrase = True
            break

    if repeated_phrase:
        return title, "Poor"

    # Detect adjacent duplicate words such as "energy energy".
    adjacent_duplicates = sum(
        1 for left, right in zip(words, words[1:]) if left == right
    )
    if adjacent_duplicates >= 2:
        return title, "Poor"

    # Detect highly repetitive long titles while avoiding a penalty
    # for a single common word appearing more than once.
    if len(words) >= 10:
        counts = Counter(words)
        repeated_word_count = sum(
            1 for count in counts.values() if count >= 4
        )
        if repeated_word_count >= 2:
            return title, "Poor"

    if len(title) < 8:
        return title, "Limited"

    return title, "Good"

# ---------------------------------------------------------
# URL NORMALIZATION
# ---------------------------------------------------------

def normalize_url(url: str) -> str:
    """Normalize URLs to help identify duplicate evidence."""

    try:
        parsed = urlparse(url.strip())

        if parsed.scheme.lower() not in {"http", "https"}:
            return ""

        hostname = (parsed.hostname or "").lower()

        if not hostname:
            return ""

        if hostname.startswith("www."):
            hostname = hostname[4:]

        port = parsed.port
        netloc = hostname

        if port and not (
            parsed.scheme.lower() == "https" and port == 443
        ) and not (
            parsed.scheme.lower() == "http" and port == 80
        ):
            netloc = f"{hostname}:{port}"

        path = re.sub(r"/+", "/", parsed.path or "/")

        if path != "/":
            path = path.rstrip("/")

        parameters = []

        for key, value in parse_qsl(
            parsed.query,
            keep_blank_values=True,
        ):
            lower_key = key.lower()

            if lower_key.startswith("utm_"):
                continue

            if lower_key in TRACKING_PARAMETERS:
                continue

            parameters.append((key, value))

        query = urlencode(sorted(parameters))

        return urlunparse((
            parsed.scheme.lower(),
            netloc,
            path,
            "",
            query,
            "",
        ))

    except Exception:
        return ""


def get_hostname(url: str) -> str:
    try:
        hostname = (urlparse(url).hostname or "").lower()

        if hostname.startswith("www."):
            hostname = hostname[4:]

        return hostname

    except Exception:
        return ""


def domain_matches(hostname: str, domain: str) -> bool:
    return hostname == domain or hostname.endswith("." + domain)


def get_publisher_domain(hostname: str) -> str:
    """
    Approximate registered publisher domain.

    This is a practical grouping heuristic, not a complete
    Public Suffix List implementation.
    """

    hostname = hostname.lower().strip(".")

    if not hostname:
        return ""

    parts = hostname.split(".")

    if len(parts) <= 2:
        return hostname

    last_two = ".".join(parts[-2:])

    if last_two in MULTI_PART_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])

    return last_two


# ---------------------------------------------------------
# SOURCE CREDIBILITY
# ---------------------------------------------------------

def assess_source(hostname: str) -> dict:
    """Assign heuristic credibility based on domain category."""

    hostname = hostname.lower().strip(".")

    if not hostname:
        return {
            "score": 10,
            "tier": "Unknown",
            "type": "Unknown source",
        }

    if any(
        domain_matches(hostname, domain)
        for domain in INTERNATIONAL_ORGANIZATIONS
    ):
        return {
            "score": 95,
            "tier": "Official",
            "type": "International organization",
        }

    if any(
        domain_matches(hostname, domain)
        for domain in GOVERNMENT_DOMAINS
    ):
        return {
            "score": 95,
            "tier": "Official",
            "type": "Government agency",
        }

    if any(
        hostname.endswith(suffix)
        for suffix in GOVERNMENT_SUFFIXES
    ):
        return {
            "score": 95,
            "tier": "Official",
            "type": "Government",
        }

    if (
        hostname in ACADEMIC_DOMAINS
        or any(
            hostname.endswith(suffix)
            for suffix in ACADEMIC_SUFFIXES
        )
    ):
        return {
            "score": 90,
            "tier": "Academic",
            "type": "Academic institution",
        }

    if any(
        domain_matches(hostname, domain)
        for domain in ESTABLISHED_PUBLISHERS
    ):
        return {
            "score": 80,
            "tier": "Established publisher",
            "type": "Established publication or reference",
        }

    return {
        "score": 50,
        "tier": "General",
        "type": "General website",
    }


# ---------------------------------------------------------
# CLAIM RELEVANCE
# ---------------------------------------------------------

TOKEN_ALIASES = {
    "turbines": "turbine",
    "generators": "generator",
    "generation": "generate",
    "generator": "generate",
    "generators": "generate",
    "generated": "generate",
    "generates": "generate",
    "produces": "produce",
    "produced": "produce",
    "producing": "produce",
    "blades": "blade",
    "air": "wind",
    "moving": "kinetic",
    "renewables": "renewable",
    "resources": "resource",
    "members": "member",
    "established": "establish",
    "establishment": "establish",
    "founded": "found",
    "founding": "found",
}


def tokenize(text: str) -> set[str]:
    words = TOKEN_PATTERN.findall(text.lower())

    return {
        TOKEN_ALIASES.get(word, word)
        for word in words
        if word not in STOPWORDS
    }


def assess_relevance(
    claim: str,
    title: str,
    snippet: str,
) -> dict:
    """
    Transparent lexical and phrase relevance heuristic.
    This ranks topical match; it does not determine truth.
    """

    claim_clean = re.sub(r"[^a-z0-9 ]+", " ", claim.lower())
    title_clean = re.sub(r"[^a-z0-9 ]+", " ", title.lower())
    snippet_clean = re.sub(r"[^a-z0-9 ]+", " ", snippet.lower())

    claim_tokens = tokenize(claim)
    title_tokens = tokenize(title)
    snippet_tokens = tokenize(snippet)

    if not claim_tokens:
        return {
            "score": 0,
            "label": "Weak",
            "reason": "The claim did not contain enough usable terms.",
        }

    title_overlap = claim_tokens.intersection(title_tokens)
    snippet_overlap = claim_tokens.intersection(snippet_tokens)

    title_coverage = len(title_overlap) / len(claim_tokens)
    snippet_coverage = len(snippet_overlap) / len(claim_tokens)

    # Title and snippet both matter, with snippet carrying more weight.
    base_score = (title_coverage * 35) + (snippet_coverage * 65)

    # Exact multi-word phrase matches are a useful relevance signal.
    meaningful = [
        token for token in TOKEN_PATTERN.findall(claim_clean)
        if token not in STOPWORDS
    ]
    phrase_bonus = 0
    for size in (2, 3, 4):
        if len(meaningful) >= size:
            phrase = " ".join(meaningful[:size])
            if phrase in title_clean:
                phrase_bonus = max(phrase_bonus, 12 if size >= 3 else 8)
            elif phrase in snippet_clean:
                phrase_bonus = max(phrase_bonus, 8 if size >= 3 else 5)

    # Reward coverage of the claim's important terms, not just raw overlap.
    coverage_bonus = min(10, len(snippet_overlap) * 2)

    score = round(min(100, base_score + phrase_bonus + coverage_bonus))

    if score >= 65:
        label = "Strong"
        reason = (
            "The title or snippet closely matches the claim's important terms "
            "or phrase structure. This is topical relevance, not proof of support."
        )
    elif score >= 35:
        label = "Partial"
        reason = (
            "The result matches some important claim terms, but coverage is "
            "incomplete. Review the source context before relying on it."
        )
    else:
        label = "Weak"
        reason = (
            "The result has limited overlap with the claim's important terms "
            "and may be only loosely related."
        )

    return {
        "score": score,
        "label": label,
        "reason": reason,
    }

def assess_contradiction_hint(claim: str, snippet: str) -> tuple[bool, str]:
    """Flag possible contradiction language for human review only."""
    claim_tokens = tokenize(claim)
    snippet_tokens = tokenize(snippet)
    if not claim_tokens or not snippet_tokens:
        return False, ""
    overlap = len(claim_tokens.intersection(snippet_tokens)) / max(1, len(claim_tokens))
    if overlap < 0.25:
        return False, ""
    lower = snippet.lower()
    markers = (
        "not visible", "isn't visible", "is not visible", "cannot be seen",
        "can't be seen", "not true", "false", "incorrect", "disproved",
        "debunked", "a myth", "not supported", "no evidence",
        "does not", "do not", "never",
    )
    if any(marker in lower for marker in markers):
        return True, (
            "The snippet contains language that may challenge the claim. "
            "Open the source and verify its context; this is not an automated verdict."
        )
    return False, ""


# ---------------------------------------------------------
# EVIDENCE ENRICHMENT
# ---------------------------------------------------------

def enrich_evidence(item: dict, claim: str) -> dict:
    url = normalize_url(item.get("url", ""))
    hostname = get_hostname(url)

    assessment = assess_source(hostname)

    title, metadata_quality = clean_title(item.get("title"))

    snippet = clean_text(
        item.get("snippet"),
        1200,
    )

    relevance = assess_relevance(
        claim,
        title,
        snippet,
    )
    potentially_contradictory, contradiction_reason = assess_contradiction_hint(
        claim,
        snippet,
    )

    if not snippet:
        metadata_quality = "Limited"

    return {
        "title": title,
        "url": url,
        "snippet": snippet,
        "source": hostname or "Unknown source",
        "credibility_score": assessment["score"],
        "credibility_tier": assessment["tier"],
        "source_type": assessment["type"],
        "publisher_domain": get_publisher_domain(hostname),
        "relevance_score": relevance["score"],
        "relevance_label": relevance["label"],
        "relevance_reason": relevance["reason"],
        "metadata_quality": metadata_quality,
        "potentially_contradictory": potentially_contradictory,
        "contradiction_reason": contradiction_reason,
    }


def deduplicate_evidence(
    items: list[dict],
    claim: str,
) -> list[dict]:
    """Remove duplicate URLs and rank evidence using relevance and source class."""

    unique = {}

    for item in items:
        normalized = enrich_evidence(item, claim)
        if not normalized["url"]:
            continue

        key = normalized["url"]
        existing = unique.get(key)
        if existing is None or len(normalized["snippet"]) > len(existing["snippet"]):
            unique[key] = normalized

    evidence = list(unique.values())

    tier_priority = {
        "Official": 4,
        "Academic": 3,
        "Established publisher": 2,
        "General": 1,
        "Unknown": 0,
    }

    def ranking(item):
        # Relevance remains visible as its own score. Credibility is a
        # separate ranking signal and cannot turn a weak match into proof.
        return (
            item["relevance_score"] * 0.70
            + tier_priority.get(item["credibility_tier"], 0) * 5
            + min(len(item["snippet"]), 500) / 500
        )

    evidence.sort(key=ranking, reverse=True)

    # Diversity-aware selection: prefer distinct publishers early, while
    # retaining additional authoritative sources if the pool is small.
    selected = []
    deferred = []
    seen_publishers = set()

    for item in evidence:
        publisher = item["publisher_domain"] or item["source"]
        if publisher not in seen_publishers:
            selected.append(item)
            seen_publishers.add(publisher)
        else:
            deferred.append(item)

    selected.extend(deferred)

    # Exclude zero-overlap results from displayed evidence.
    return [item for item in selected if item["relevance_score"] > 0]

# ---------------------------------------------------------
# SOURCE QUALITY STATISTICS
# ---------------------------------------------------------

def build_source_quality(
    evidence: list[dict],
) -> SourceQuality:
    scores = [
        item["credibility_score"]
        for item in evidence
    ]

    tiers = {
        "Official": 0,
        "Academic": 0,
        "Established publisher": 0,
        "General": 0,
        "Unknown": 0,
    }

    relevance_counts = {
        "Strong": 0,
        "Partial": 0,
        "Weak": 0,
    }

    for item in evidence:
        tier = item["credibility_tier"]

        if tier in tiers:
            tiers[tier] += 1

        label = item["relevance_label"]

        if label in relevance_counts:
            relevance_counts[label] += 1

    average = (
        round(sum(scores) / len(scores))
        if scores else 0
    )

    domains = {
        item["source"]
        for item in evidence
        if item["source"] != "Unknown source"
    }

    publishers = [
        item["publisher_domain"]
        for item in evidence
        if item["publisher_domain"]
    ]

    publisher_counts = Counter(publishers)

    unique_publishers = len(publisher_counts)

    largest_share = (
        round(
            max(publisher_counts.values()) / len(publishers) * 100
        )
        if publishers else 0
    )

    return SourceQuality(
        total_sources=len(evidence),
        unique_domains=len(domains),
        unique_publishers=unique_publishers,
        average_credibility=average,
        official_sources=tiers["Official"],
        academic_sources=tiers["Academic"],
        established_publishers=tiers["Established publisher"],
        general_sources=tiers["General"],
        unknown_sources=tiers["Unknown"],
        strong_relevance_sources=relevance_counts["Strong"],
        partial_relevance_sources=relevance_counts["Partial"],
        weak_relevance_sources=relevance_counts["Weak"],
        largest_publisher_share=largest_share,
    )


# ---------------------------------------------------------
# LLM CONNECTION
# ---------------------------------------------------------

def llm_chat(
    messages: list[dict],
    temperature: float = 0.1,
) -> str | None:
    key = os.getenv("LLM_API_KEY", "").strip()

    if not key:
        return None

    import requests

    base = os.getenv(
        "LLM_BASE_URL",
        "https://api.openai.com/v1",
    ).rstrip("/")

    model = os.getenv("LLM_MODEL", "gpt-4o-mini")

    try:
        response = requests.post(
            f"{base}/chat/completions",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
            },
            timeout=45,
        )

        response.raise_for_status()

        return response.json()["choices"][0]["message"]["content"]

    except Exception:
        return None


# ---------------------------------------------------------
# WEB SEARCH
# ---------------------------------------------------------

def search_web(
    query: str,
    claim: str,
) -> list[dict]:
    """
    Search Brave first, then Auto fallback.
    Avoids redundant query/backend attempts when a useful result set exists.
    """

    from ddgs import DDGS

    limit = max(1, min(int(os.getenv("SEARCH_MAX_RESULTS", "5")), 8))
    simplified = re.sub(
        r"^(the|a|an)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    ).strip().rstrip(".!?")

    queries = list(dict.fromkeys([query.strip(), simplified]))
    errors = []

    for search_query in queries:
        for backend in ("brave", "auto"):
            try:
                with DDGS(timeout=10) as ddgs:
                    rows = ddgs.text(
                        search_query,
                        max_results=max(limit * 2, 8),
                        backend=backend,
                    )

                raw = []
                for row in rows:
                    url = row.get("href") or row.get("url") or ""
                    if not url.startswith(("http://", "https://")):
                        continue
                    raw.append({
                        "title": row.get("title") or "Untitled source",
                        "url": url,
                        "snippet": row.get("body") or row.get("snippet") or "",
                    })

                output = deduplicate_evidence(raw, claim)
                if output:
                    SEARCH_STATS["successful_queries"] += 1
                    SEARCH_STATS["last_error"] = None
                    SEARCH_STATS["last_success_backend"] = backend
                    return output[:limit]

            except Exception as error:
                errors.append(
                    f"{backend}: {type(error).__name__}: {str(error)[:150]}"
                )

    if errors:
        SEARCH_STATS["failed_queries"] += 1
        SEARCH_STATS["last_error"] = " | ".join(errors[-4:])
    else:
        SEARCH_STATS["empty_queries"] += 1
        SEARCH_STATS["last_error"] = None

    return []

# ---------------------------------------------------------
# CLAIM EVALUATION
# ---------------------------------------------------------

def evaluate_claim(
    claim: str,
    evidence: list[dict],
    use_llm: bool,
) -> tuple[Status, str, int]:

    if not evidence:
        return (
            "insufficient_evidence",
            (
                "No usable search results were retrieved after "
                "trying the available search routes. This does not "
                "mean the claim is false. Check authoritative sources manually."
            ),
            0,
        )

    if use_llm:
        prompt = (
            "Evaluate the claim only against the supplied search snippets. "
            "Do not use outside knowledge. A snippet is not proof. "
            "Return exactly three lines: "
            "STATUS: potentially_supported OR contradicted OR insufficient_evidence; "
            "CONFIDENCE: integer 0-100; REASON: concise explanation. "
            "Use potentially_supported only when evidence directly supports "
            "the claim; contradicted only when evidence directly conflicts; "
            "otherwise insufficient_evidence.\n\n"
            f"CLAIM: {claim}\n\nEVIDENCE:\n"
            + "\n".join(
                f"[{i + 1}] {e['title']} | {e['url']} | {e['snippet']}"
                for i, e in enumerate(evidence)
            )
        )

        answer = llm_chat([
            {
                "role": "system",
                "content": (
                    "You are a cautious evidence analyst. "
                    "Never invent facts."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ])

        if answer:
            status_match = re.search(
                r"STATUS:\s*(potentially_supported|contradicted|insufficient_evidence)",
                answer,
                re.IGNORECASE,
            )

            confidence_match = re.search(
                r"CONFIDENCE:\s*(\d{1,3})",
                answer,
                re.IGNORECASE,
            )

            reason_match = re.search(
                r"REASON:\s*(.*)",
                answer,
                re.IGNORECASE | re.DOTALL,
            )

            if status_match:
                status = status_match.group(1).lower()

                confidence = (
                    min(100, int(confidence_match.group(1)))
                    if confidence_match else 40
                )

                reason = (
                    reason_match.group(1).strip()[:1000]
                    if reason_match
                    else "Model assessment based on retrieved snippets."
                )

                return status, reason, confidence

    return (
        "needs_review",
        (
            "Search results were found, but automatic verification "
            "is disabled in free mode. Review the linked sources "
            "to determine whether they directly support or contradict "
            "the claim. Source credibility and relevance scores are "
            "heuristic indicators and do not establish whether the claim is true."
        ),
        0,
    )


# ---------------------------------------------------------
# HEALTH ENDPOINT
# ---------------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": "ClaimTrace AI",
        "version": VERSION,
        "llm_configured": bool(
            os.getenv("LLM_API_KEY", "").strip()
        ),
        "search": "DDGS Brave-first with Auto fallback",
        "source_intelligence": {
            "enabled": True,
            "version": VERSION,
            "scoring": "Heuristic domain-based scoring with evidence ranking",
            "duplicate_detection": "Normalized URL matching with publisher-aware ordering",
            "publisher_counting": "Approximate registered-domain grouping",
        },
        "evidence_intelligence": {
            "enabled": True,
            "version": VERSION,
            "relevance_scoring": "Weighted lexical coverage and phrase matching heuristic",
            "relevance_labels": [
                "Strong",
                "Partial",
                "Weak",
            ],
            "metadata_cleaning": True,
            "publisher_diversity": True,
            "search_execution": "Bounded parallel claim searches",
        },
        "search_stats": SEARCH_STATS,
    }


# ---------------------------------------------------------
# ANALYZE ENDPOINT
# ---------------------------------------------------------

@app.post(
    "/api/analyze",
    response_model=AnalyzeResponse,
)
def analyze(payload: AnalyzeRequest):
    started = time.time()

    if not is_meaningful_input(payload.text):
        raise HTTPException(
            status_code=422,
            detail="Please enter meaningful factual text, not repeated placeholder text.",
        )

    llm_enabled = bool(
        os.getenv("LLM_API_KEY", "").strip()
    )

    claims = extract_claims(payload.text)

    if not claims:
        raise HTTPException(
            status_code=422,
            detail="No checkable factual claims could be extracted. Please enter complete factual sentences.",
        )

    if llm_enabled:
        extraction = llm_chat([
            {
                "role": "system",
                "content": (
                    "Extract up to 8 independently checkable factual claims. "
                    "Return one claim per line, without numbering or commentary. "
                    "Do not add facts."
                ),
            },
            {
                "role": "user",
                "content": payload.text,
            },
        ])

        if extraction:
            extracted = [
                re.sub(r"^[-*\d.)\s]+", "", line).strip()
                for line in extraction.splitlines()
            ]

            extracted = [
                claim
                for claim in extracted
                if len(claim.split()) >= 5
            ]

            if extracted:
                claims = extracted[:8]

    if not claims:
        raise HTTPException(
            status_code=422,
            detail="No checkable factual claims could be extracted. Please enter complete factual sentences.",
        )

    results = []

    # Search independent claims concurrently to reduce total wall-clock time.
    # Keep the worker count bounded to avoid overloading search providers.
    evidence_by_claim = {}
    max_workers = min(4, max(1, len(claims)))

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_claim = {
            executor.submit(search_web, claim, claim): claim
            for claim in claims
        }

        for future in as_completed(future_to_claim):
            claim = future_to_claim[future]
            try:
                evidence_by_claim[claim] = future.result()
            except Exception as error:
                SEARCH_STATS["failed_queries"] += 1
                SEARCH_STATS["last_error"] = (
                    f"Parallel search failed: {type(error).__name__}: "
                    f"{str(error)[:150]}"
                )
                evidence_by_claim[claim] = []

    # Preserve original claim order in the API response.
    for claim in claims:
        evidence = evidence_by_claim.get(claim, [])

        status, explanation, confidence = evaluate_claim(
            claim,
            evidence,
            llm_enabled,
        )

        results.append(
            ClaimResult(
                claim=claim,
                status=status,
                explanation=explanation,
                evidence=[
                    Evidence(**item)
                    for item in evidence
                ],
                confidence=confidence,
                source_quality=build_source_quality(evidence),
            )
        )

    if not results:
        raise HTTPException(
            status_code=422,
            detail="No checkable claims could be extracted.",
        )

    statuses = [
        "potentially_supported",
        "contradicted",
        "insufficient_evidence",
        "needs_review",
    ]

    counts = {
        status: sum(
            1
            for result in results
            if result.status == status
        )
        for status in statuses
    }

    if counts["needs_review"] or counts["insufficient_evidence"]:
        overall = "Needs human review"

    elif counts["contradicted"]:
        overall = "Potential conflict detected"

    else:
        overall = "Potential support found"

    mode = (
        "LLM-assisted analysis"
        if llm_enabled
        else "Transparent demo mode (no LLM key)"
    )

    summary = (
        f"Analyzed {len(results)} claim(s): "
        f"{counts['potentially_supported']} potentially supported, "
        f"{counts['contradicted']} contradicted, "
        f"{counts['insufficient_evidence']} with insufficient evidence, "
        f"and {counts['needs_review']} requiring human review."
    )

    return AnalyzeResponse(
        title=payload.topic.strip() or "Research verification report",
        summary=summary,
        claims=results,
        overall_status=overall,
        mode=mode,
        disclaimer=(
            "ClaimTrace provides research assistance, not a guarantee "
            "of truth. Search snippets can be incomplete or misleading. "
            "Source credibility scores are heuristic domain classifications, "
            "not proof of accuracy or independence. Relevance scores use "
            "lexical overlap and are not semantic verification. Publisher "
            "counts are approximate domain groupings and do not prove that "
            "sources are editorially independent. Open primary sources, "
            "verify publication dates and context, and make final judgments yourself."
        ),
        elapsed_ms=int((time.time() - started) * 1000),
    )
