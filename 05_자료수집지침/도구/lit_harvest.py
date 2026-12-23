#!/usr/bin/env python3
"""
다국어·다매체·휘발성 소설 자료 수집 파이프라인 (lit_harvest.py)

실행 권장:
  python -X utf8 -I -B "05_자료수집지침/도구/lit_harvest.py" <subcommand> [options]

기능:
  1. search   : KCI, Crossref(+OpenAlex 단건), EuropePMC, arXiv, J-STAGE, Zenodo,
                다국어 Wikisource, CText(서목), Internet Archive 동시 탐색
  2. snowball : 기준 논문의 DOI/OpenAlex ID로 인용문헌·연관문헌 확장 탐색
  3. download : 3단계 폭포수 라우팅(1차 합법 OA → 2차 공개 아카이브 → 3차 서지만 기록)으로
                선별된 항목만 임시 폴더(raw/)에 다운로드. 공개 원문이 없으면 내려받지 않고
                서지 정보만 수집기록_메타.json에 남긴다(단행본은 공개 원문과 서지 정보로만
                다룬다. 사용자 결정 2026-11-18)
  4. extract  : PyMuPDF(fitz)로 본문·각주·참고문헌 분리 추출 및 스캔본 쪽 이미지 변환
  5. purge    : 정독 노트 작성 후 raw/와 parsed/ 임시 파일을 일괄 삭제(서지 메타만 보존)
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_mod
import json
import os
import re
import shutil
import site
import sys
sys.dont_write_bytecode = True
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# python -I 격리 모드에서도 로컬 사용자 사이트 패키지의 PyMuPDF(fitz), bs4 등을 로드한다.
try:
    user_site = site.getusersitepackages()
    if user_site and user_site not in sys.path and os.path.isdir(user_site):
        sys.path.append(user_site)
except Exception:
    pass

# Windows 콘솔 CP949 인코딩 오류 방지 (한글·번체·간체·일본어·서구어 출력 보존)
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


DEFAULT_BOT_UA = "StoryResearchBot/1.0 (Literary Material Research Pipeline)"
DEFAULT_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)
ALL_SOURCES = [
    "kci",
    "crossref",
    "europepmc",
    "arxiv",
    "jstage",
    "zenodo",
    "wikisource",
    "archive",
]


def load_env_keys() -> dict[str, str]:
    """홈 디렉터리 또는 현재 폴더의 .env에서 선택적 API 키만 조용히 읽는다(출력 금지)."""
    keys: dict[str, str] = {}
    allowed = {"OPENALEX_API_KEY", "S2_API_KEY", "KCI_API_KEY", "CTEXT_API_KEY"}
    for name in allowed:
        val = os.environ.get(name, "").strip()
        if val:
            keys[name] = val
    candidates = [Path.home() / ".env", Path.cwd() / ".env"]
    for env_path in candidates:
        if not env_path.is_file():
            continue
        try:
            for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k in allowed and v and k not in keys:
                    keys[k] = v
        except Exception:
            pass
    return keys


def http_request(
    url: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
    retries: int = 1,
) -> tuple[bytes, dict[str, str], str]:
    """공통 HTTP 요청 헬퍼. (바이트, 소문자 헤더 사전, 최종 URL)을 반환한다."""
    hdrs = {"User-Agent": DEFAULT_BOT_UA}
    if headers:
        hdrs.update(headers)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                return raw, resp_headers, resp.geturl()
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(1.0)
                continue
            raise
    assert last_err is not None
    raise last_err


def clean_html_text(text: str) -> str:
    """HTML 태그·엔티티·과다 공백을 정리한다(인라인 강조 태그는 공백 없이 제거)."""
    if not text:
        return ""
    s = re.sub(r"</?(?:em|i|b|strong|span|mark|sub|sup)\b[^>]*>", "", text, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_mod.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def reconstruct_openalex_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    """OpenAlex의 abstract_inverted_index를 평문 초록으로 복원한다."""
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    max_pos = 0
    pairs: list[tuple[int, str]] = []
    for word, positions in inv_idx.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and pos >= 0:
                pairs.append((pos, word))
                if pos > max_pos:
                    max_pos = pos
    if not pairs:
        return ""
    buf = [""] * (max_pos + 1)
    for pos, word in pairs:
        buf[pos] = word
    return " ".join(w for w in buf if w).strip()


def normalize_candidate(
    *,
    uid: str,
    source: str,
    title: str,
    authors: list[str] | str = "",
    year: str | int = "",
    venue: str = "",
    doi: str = "",
    lang: str = "",
    abstract: str = "",
    oa_url: str = "",
    landing_url: str = "",
    fallback_id: str = "",
    license_info: str = "",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """모든 소스 결과를 동일한 스키마로 정규화한다."""
    if isinstance(authors, str):
        author_list = [a.strip() for a in authors.split(",") if a.strip()]
    else:
        author_list = [str(a).strip() for a in authors if str(a).strip()]
    doi_clean = re.sub(r"^https?://(dx\.)?doi\.org/", "", str(doi or "").strip(), flags=re.I)
    return {
        "uid": uid,
        "source": source,
        "title": clean_html_text(str(title or "")),
        "authors": author_list,
        "year": str(year or "").strip(),
        "venue": clean_html_text(str(venue or "")),
        "doi": doi_clean,
        "lang": str(lang or "").strip(),
        "abstract": clean_html_text(str(abstract or ""))[:1600],
        "oa_url": str(oa_url or "").strip(),
        "landing_url": str(landing_url or "").strip(),
        "fallback_id": str(fallback_id or "").strip(),
        "license": str(license_info or "").strip(),
        "extra": extra or {},
    }


# ---------------------------------------------------------------------------
# 1. 검색 어댑터 (KCI, Crossref, OpenAlex, EuropePMC, arXiv, J-STAGE, Zenodo,
#                 Wikisource, CText, Internet Archive)
# ---------------------------------------------------------------------------


def search_kci(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """KCI 국내학술지 웹 검색(키 불필요). 무료 원문 버튼 유무까지 파싱한다."""
    from bs4 import BeautifulSoup

    url = "https://www.kci.go.kr/kciportal/po/search/poArtiSearList.kci"
    form = urllib.parse.urlencode(
        {
            "poSearchBean.searType": "thesis",
            "poSearchBean.queryText": query,
            "poSearchBean.docsCount": str(max(max_results, 10)),
        }
    ).encode("utf-8")
    raw, _, _ = http_request(
        url,
        data=form,
        headers={"User-Agent": DEFAULT_BROWSER_UA},
        timeout=15,
    )
    soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "lxml")
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for tr in soup.find_all("tr"):
        subj = tr.find("a", class_="subject")
        if not subj:
            continue
        href = subj.get("href", "")
        m_id = re.search(r"artiId=(ART\d+)", href) or re.search(r"artiId=(ART\d+)", str(tr))
        if not m_id:
            continue
        arti_id = m_id.group(1)
        if arti_id in seen:
            continue
        title = re.sub(r"\s+", " ", subj.get_text()).strip()
        if not title:
            continue
        seen.add(arti_id)

        authors: list[str] = []
        venue_parts: list[str] = []
        year = ""
        ul = tr.find("ul", class_="subject-info")
        if ul:
            lis = [re.sub(r"\s+", " ", li.get_text()).strip() for li in ul.find_all("li")]
            lis = [x for x in lis if x]
            if lis:
                authors = [lis[0]]
                venue_parts = lis[1:]
                for item in lis:
                    ym = re.search(r"\b(19\d{2}|20\d{2})\b", item)
                    if ym:
                        year = ym.group(1)

        m_down = re.search(r"fncDown\(\s*'(ART\d+)'\s*,\s*'(KCI_FI\d+)'\s*\)", str(tr))
        oa_url = ""
        if m_down:
            oa_url = (
                "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/"
                f"ciSereArtiOrteServHistIFrame.kci?sereArticleSearchBean.artiId={m_down.group(1)}"
                f"&sereArticleSearchBean.orteFileId={m_down.group(2)}"
            )
        landing = (
            "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/"
            f"ciSereArtiView.kci?sereArticleSearchBean.artiId={arti_id}"
        )
        results.append(
            normalize_candidate(
                uid=f"KCI-{arti_id}",
                source="kci",
                title=title,
                authors=authors,
                year=year,
                venue=" | ".join(venue_parts),
                lang="ko",
                oa_url=oa_url,
                landing_url=landing,
                fallback_id=arti_id,
                license_info="KCI 무료 원문" if oa_url else "KCI 서지(외부 원문 링크 확인 필요)",
            )
        )
        if len(results) >= max_results:
            break
    return results


def search_crossref(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Crossref 다국어 학술 메타데이터 검색(API 키 불필요)."""
    url = (
        "https://api.crossref.org/works?query="
        + urllib.parse.quote(query)
        + f"&rows={max_results}"
    )
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    items = data.get("message", {}).get("items", [])
    results: list[dict[str, Any]] = []
    for it in items[:max_results]:
        doi = it.get("DOI", "")
        titles = it.get("title") or [""]
        title = titles[0] if titles else ""
        if not title:
            continue
        authors = []
        for a in it.get("author", [])[:6]:
            fam = a.get("family", "")
            giv = a.get("given", "")
            full = f"{giv} {fam}".strip() if giv else fam
            if full:
                authors.append(full)
        year = ""
        for field in ("published-print", "published-online", "issued", "created"):
            parts = it.get(field, {}).get("date-parts", [[]])
            if parts and parts[0]:
                year = str(parts[0][0])
                break
        venue = (it.get("container-title") or [""])[0]
        abstract = it.get("abstract", "")
        oa_url = ""
        for lk in it.get("link", []):
            ctype = str(lk.get("content-type", "")).lower()
            if "pdf" in ctype or "xml" in ctype:
                oa_url = lk.get("URL", "")
                break
        uid_hash = hashlib.md5(doi.encode("utf-8")).hexdigest()[:8] if doi else hashlib.md5(title.encode("utf-8")).hexdigest()[:8]
        results.append(
            normalize_candidate(
                uid=f"CR-{uid_hash}",
                source="crossref",
                title=title,
                authors=authors,
                year=year,
                venue=venue,
                doi=doi,
                lang=it.get("language", ""),
                abstract=abstract,
                oa_url=oa_url,
                landing_url=f"https://doi.org/{doi}" if doi else "",
            )
        )
    return results


def openalex_singleton_get(identifier: str, api_key: str = "") -> dict[str, Any] | None:
    """OpenAlex 무료 단건 조회(DOI URL 또는 W... ID)."""
    ident = identifier.strip()
    if ident.startswith("10."):
        ident = "https://doi.org/" + ident
    elif ident.startswith("https://openalex.org/"):
        ident = ident.split("/")[-1]
    url = f"https://api.openalex.org/works/{urllib.parse.quote(ident, safe=':/')}"
    if api_key:
        url += f"?api_key={urllib.parse.quote(api_key)}"
    try:
        raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=12)
        return json.loads(raw.decode("utf-8", errors="ignore"))
    except Exception:
        return None


def enrich_with_openalex(candidates: list[dict[str, Any]], api_key: str = "", limit: int = 10) -> None:
    """DOI가 있는 후보들의 초록·오픈액세스 PDF URL·관련 문헌 수를 OpenAlex 단건 조회로 무료 보강한다."""
    count = 0
    for c in candidates:
        if count >= limit:
            break
        doi = c.get("doi", "")
        if not doi or (c.get("abstract") and c.get("oa_url")):
            continue
        w = openalex_singleton_get(doi, api_key=api_key)
        count += 1
        time.sleep(0.12)
        if not w:
            continue
        if not c.get("abstract"):
            abs_txt = reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
            if abs_txt:
                c["abstract"] = abs_txt[:1600]
        if not c.get("lang") and w.get("language"):
            c["lang"] = w["language"]
        oa = w.get("open_access") or {}
        best_loc = w.get("best_oa_location") or {}
        pdf_url = best_loc.get("pdf_url") or oa.get("oa_url") or ""
        if pdf_url and not c.get("oa_url"):
            c["oa_url"] = pdf_url
        if oa.get("is_oa"):
            c["license"] = f"OA ({best_loc.get('license') or 'open'})"
        c.setdefault("extra", {})["openalex_id"] = (w.get("id") or "").split("/")[-1]
        c["extra"]["related_count"] = len(w.get("related_works") or [])


def search_openalex(
    query: str,
    max_results: int = 5,
    lang: str = "",
    country: str = "",
    api_key: str = "",
) -> list[dict[str, Any]]:
    """OpenAlex 통합 검색(API 키 권장; 무키 시 429 발생 가능)."""
    params: dict[str, str] = {
        "search": query,
        "per-page": str(max_results),
        "select": "id,doi,display_name,publication_year,language,primary_location,best_oa_location,open_access,authorships,abstract_inverted_index",
    }
    filters: list[str] = []
    if lang:
        filters.append(f"language:{lang.split('-')[0].lower()}")
    if country:
        filters.append(f"institutions.country_code:{country.upper()}")
    if filters:
        params["filter"] = ",".join(filters)
    if api_key:
        params["api_key"] = api_key
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for w in data.get("results", [])[:max_results]:
        oa_id = (w.get("id") or "").split("/")[-1]
        authors = [
            (au.get("author") or {}).get("display_name", "")
            for au in (w.get("authorships") or [])[:6]
        ]
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name", "")
        best_loc = w.get("best_oa_location") or {}
        oa = w.get("open_access") or {}
        pdf_url = best_loc.get("pdf_url") or oa.get("oa_url") or ""
        results.append(
            normalize_candidate(
                uid=f"OA-{oa_id}",
                source="openalex",
                title=w.get("display_name") or "",
                authors=authors,
                year=w.get("publication_year") or "",
                venue=src,
                doi=w.get("doi") or "",
                lang=w.get("language") or "",
                abstract=reconstruct_openalex_abstract(w.get("abstract_inverted_index")),
                oa_url=pdf_url,
                landing_url=w.get("doi") or w.get("id") or "",
                license_info=best_loc.get("license") or ("OA" if oa.get("is_oa") else ""),
                extra={"openalex_id": oa_id},
            )
        )
    return results


def search_europepmc(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Europe PMC 오픈액세스 문헌 검색."""
    q = f"OPEN_ACCESS:y AND ({query})"
    url = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query="
        + urllib.parse.quote(q)
        + f"&format=json&pageSize={max_results}&resultType=core"
    )
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for item in data.get("resultList", {}).get("result", [])[:max_results]:
        pmcid = item.get("pmcid", "")
        uid = pmcid or item.get("id", "unknown")
        oa_pdf = ""
        for ft in (item.get("fullTextUrlList") or {}).get("fullTextUrl", []):
            if ft.get("availabilityCode") == "OA" and ft.get("documentStyle") == "pdf":
                oa_pdf = ft.get("url", "")
                break
        if not oa_pdf and pmcid:
            oa_pdf = f"https://europepmc.org/articles/{pmcid}?pdf=render"
        jinfo = (item.get("journalInfo") or {}).get("journal") or {}
        results.append(
            normalize_candidate(
                uid=f"EPMC-{uid}",
                source="europepmc",
                title=item.get("title", ""),
                authors=item.get("authorString", ""),
                year=item.get("pubYear", ""),
                venue=jinfo.get("title", ""),
                doi=item.get("doi", ""),
                lang=item.get("language", "en"),
                abstract=item.get("abstractText", ""),
                oa_url=oa_pdf,
                landing_url=f"https://europepmc.org/article/PMC/{pmcid}" if pmcid else "",
                license_info=item.get("license", "OA"),
                extra={"pmcid": pmcid},
            )
        )
    return results


def search_arxiv(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """arXiv 프리프린트 검색."""
    url = (
        "https://export.arxiv.org/api/query?search_query=all:"
        + urllib.parse.quote(query)
        + f"&max_results={max_results}"
    )
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    root = ET.fromstring(raw.decode("utf-8", errors="ignore"))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    results: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ns)[:max_results]:
        eid = (entry.findtext("a:id", "", ns) or "").strip()
        arxiv_id = eid.split("/abs/")[-1] if "/abs/" in eid else eid.split("/")[-1]
        title = entry.findtext("a:title", "", ns)
        summary = entry.findtext("a:summary", "", ns)
        published = (entry.findtext("a:published", "", ns) or "")[:4]
        authors = [a.findtext("a:name", "", ns) for a in entry.findall("a:author", ns)]
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else ""
        results.append(
            normalize_candidate(
                uid=f"ARXIV-{arxiv_id.replace('/', '_')}",
                source="arxiv",
                title=title,
                authors=authors,
                year=published,
                venue="arXiv",
                lang="en",
                abstract=summary,
                oa_url=pdf_url,
                landing_url=eid,
                license_info="arXiv OA",
            )
        )
    return results


def search_jstage(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """J-STAGE 일본 학술 논문 검색 (article 검색 후 없으면 text 폴백, 빈 엔트리 제외)."""
    ns = {
        "a": "http://www.w3.org/2005/Atom",
        "prism": "http://prismstandard.org/namespaces/basic/2.0/",
    }
    entries: list[ET.Element] = []
    for param_name in ("article", "text"):
        url = (
            f"https://api.jstage.jst.go.jp/searchapi/do?service=3&{param_name}="
            + urllib.parse.quote(query)
            + f"&count={max_results}"
        )
        raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
        root = ET.fromstring(raw.decode("utf-8", errors="ignore"))
        status = (root.findtext("a:result/a:status", "", ns) or "").strip()
        if status.startswith("ERR"):
            continue
        found = root.findall("a:entry", ns)
        if found:
            entries = found
            break

    results: list[dict[str, Any]] = []
    for entry in entries[:max_results]:
        t_ja = (entry.findtext("a:article_title/a:ja", "", ns) or "").strip()
        t_en = (entry.findtext("a:article_title/a:en", "", ns) or "").strip()
        t_fallback = (entry.findtext("a:title", "", ns) or "").strip()
        title = t_ja or t_en or t_fallback
        if not title:
            continue
        if t_ja and t_en and t_ja != t_en:
            title = f"{t_ja} ({t_en})"

        link_ja = (entry.findtext("a:article_link/a:ja", "", ns) or "").strip()
        link_en = (entry.findtext("a:article_link/a:en", "", ns) or "").strip()
        article_url = link_ja or link_en or (entry.findtext("a:id", "", ns) or "").strip()
        pdf_url = article_url.replace("/_article", "/_pdf") if "/_article" in article_url else ""

        authors = [
            n.text.strip()
            for n in entry.findall("a:author//a:name", ns)
            if n.text and n.text.strip()
        ]
        journal_ja = (entry.findtext("a:material_title/a:ja", "", ns) or "").strip()
        journal_en = (entry.findtext("a:material_title/a:en", "", ns) or "").strip()
        journal = journal_ja or journal_en
        vol = entry.findtext("prism:volume", "", ns)
        num = entry.findtext("prism:number", "", ns)
        sp = entry.findtext("prism:startingPage", "", ns)
        ep = entry.findtext("prism:endingPage", "", ns)
        vol_str = f"{vol}({num})" if (vol or num) else ""
        page_str = f"pp.{sp}-{ep}" if (sp or ep) else ""
        venue = " ".join(x for x in (journal, vol_str, page_str) if x).strip()
        year = entry.findtext("a:pubyear", "", ns)
        doi = entry.findtext("prism:doi", "", ns)
        uid_key = hashlib.md5((doi or article_url or title).encode("utf-8")).hexdigest()[:8]
        results.append(
            normalize_candidate(
                uid=f"JSTAGE-{uid_key}",
                source="jstage",
                title=title,
                authors=list(dict.fromkeys(authors))[:6],
                year=year,
                venue=venue,
                doi=doi,
                lang="ja" if t_ja else "en",
                oa_url=pdf_url,
                landing_url=article_url,
                license_info="J-STAGE (대부분 무료 PDF)",
            )
        )
    return results


def search_zenodo(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Zenodo 연구 보고서·인문 데이터 검색 (봇 UA 필수)."""
    url = f"https://zenodo.org/api/records?q={urllib.parse.quote(query)}&size={max_results}"
    raw, _, _ = http_request(
        url,
        headers={"User-Agent": DEFAULT_BOT_UA, "Accept": "application/json"},
        timeout=15,
    )
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for h in data.get("hits", {}).get("hits", [])[:max_results]:
        rec_id = str(h.get("id", ""))
        meta = h.get("metadata", {})
        files = h.get("files", [])
        pdf_url = ""
        for f in files:
            key = str(f.get("key", "")).lower()
            if key.endswith((".pdf", ".txt", ".epub")):
                pdf_url = (f.get("links") or {}).get("self", "")
                if key.endswith(".pdf"):
                    break
        creators = [c.get("name", "") for c in meta.get("creators", [])[:6]]
        lic = (meta.get("license") or {}).get("id", "Zenodo OA")
        results.append(
            normalize_candidate(
                uid=f"ZEN-{rec_id}",
                source="zenodo",
                title=meta.get("title", ""),
                authors=creators,
                year=str(meta.get("publication_date", ""))[:4],
                venue=meta.get("resource_type", {}).get("title", "Zenodo"),
                doi=meta.get("doi", ""),
                abstract=meta.get("description", ""),
                oa_url=pdf_url,
                landing_url=(h.get("links") or {}).get("self_html", ""),
                license_info=lic,
            )
        )
    return results


def detect_query_lang(query: str) -> str:
    """검색어의 문자 체계로부터 기본 위키문헌 언어판을 추정한다."""
    if re.search(r"[\uac00-\ud7af\u1100-\u11ff]", query):
        return "ko"
    if re.search(r"[\u3040-\u30ff]", query):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", query):
        return "zh"
    if re.search(r"[\u0400-\u04ff]", query):
        return "ru"
    return "en"


def search_wikisource(query: str, lang: str = "", max_results: int = 5) -> list[dict[str, Any]]:
    """다국어 위키문헌(고전·사료·민담 원문) 검색. lang=ko/zh/ja/en/fr/de 등."""
    raw_lang = lang.split("-")[0].lower() if lang else detect_query_lang(query)
    wiki_lang = raw_lang if raw_lang in ("ko", "zh", "ja", "en", "fr", "de", "es", "ru", "vi") else "en"
    api_url = (
        f"https://{wiki_lang}.wikisource.org/w/api.php?"
        + urllib.parse.urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": str(max_results),
            }
        )
    )
    raw, _, _ = http_request(api_url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=12)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for item in data.get("query", {}).get("search", [])[:max_results]:
        title = item.get("title", "")
        pid = item.get("pageid", "")
        page_url = f"https://{wiki_lang}.wikisource.org/wiki/{urllib.parse.quote(title)}"
        extract_api = (
            f"https://{wiki_lang}.wikisource.org/w/api.php?action=query&prop=extracts"
            f"&explaintext=1&titles={urllib.parse.quote(title)}&format=json"
        )
        results.append(
            normalize_candidate(
                uid=f"WS-{wiki_lang}-{pid}",
                source="wikisource",
                title=title,
                venue=f"{wiki_lang}.wikisource.org",
                lang=wiki_lang,
                abstract=item.get("snippet", ""),
                oa_url=extract_api,
                landing_url=page_url,
                license_info="CC BY-SA / Public Domain",
                extra={"wiki_lang": wiki_lang, "wiki_title": title},
            )
        )
    return results


def search_ctext(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """CText 중국 고전 문헌 서목(URN) 검색. (본문 API는 유료 인증 필요하므로 서지/판본 위치 확인용)"""
    url = "https://api.ctext.org/searchtexts?title=" + urllib.parse.quote(query)
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=12)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for b in data.get("books", [])[:max_results]:
        urn = b.get("urn", "")
        title = b.get("title", "")
        uid_clean = re.sub(r"[^A-Za-z0-9_-]", "_", urn)
        results.append(
            normalize_candidate(
                uid=f"CTEXT-{uid_clean}",
                source="ctext",
                title=title,
                venue="Chinese Text Project (서목/판본 확인)",
                lang="zh",
                landing_url=f"https://ctext.org/text.pl?if=gb&remap=gb&searchu={urllib.parse.quote(title)}",
                license_info="서목 무료 (API 본문 추출은 구독 키 필요 → Wikisource·Internet Archive 공개 원문 병행)",
                extra={"urn": urn},
            )
        )
    return results


def search_archive(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Internet Archive 공개 텍스트 검색(대출 전용 inlibrary 제외)."""
    q = f"({query}) AND mediatype:texts AND -collection:inlibrary"
    url = (
        "https://archive.org/advancedsearch.php?"
        + urllib.parse.urlencode(
            {
                "q": q,
                "fl[]": ["identifier", "title", "creator", "year", "language"],
                "rows": str(max_results),
                "output": "json",
            },
            doseq=True,
        )
    )
    raw, _, _ = http_request(url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    results: list[dict[str, Any]] = []
    for doc in data.get("response", {}).get("docs", [])[:max_results]:
        ident = doc.get("identifier", "")
        if not ident:
            continue
        creator = doc.get("creator", "")
        authors = creator if isinstance(creator, list) else [creator] if creator else []
        lang_val = doc.get("language", "")
        if isinstance(lang_val, list):
            lang_val = ",".join(lang_val)
        results.append(
            normalize_candidate(
                uid=f"IA-{ident[:28]}",
                source="archive",
                title=doc.get("title", ident),
                authors=authors,
                year=doc.get("year", ""),
                venue="Internet Archive",
                lang=str(lang_val),
                landing_url=f"https://archive.org/details/{ident}",
                fallback_id=ident,
                license_info="Internet Archive 공개 텍스트",
                extra={"ia_identifier": ident},
            )
        )
    return results


# ---------------------------------------------------------------------------
# 2. 후보 저장 및 출력
# ---------------------------------------------------------------------------


def write_candidates(out_dir: Path, query: str, candidates: list[dict[str, Any]]) -> None:
    """01_후보목록.json 및 사람·에이전트가 읽기 좋은 01_후보목록.md를 저장한다."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "01_후보목록.json"
    md_path = out_dir / "01_후보목록.md"
    payload = {
        "query": query,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(candidates),
        "candidates": candidates,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        f"# 자료 탐색 후보 목록 (`{query}`)",
        "",
        f"- 생성 시각: {payload['generated_at']} / 총 {len(candidates)}건",
        "- 다음 단계: 아래 제목과 초록만 보고 소설의 4대 역할(무대·기준·걸린 것·감각)에 맞을 3~8건의 번호 또는 `uid`를 골라 `download --pick ...`으로 내려받는다.",
        "",
        "| # | UID | 출처 | 언어·연도 | 제목 | 저자·매체 | 원문 경로 |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx, c in enumerate(candidates, 1):
        auth = ", ".join(c.get("authors", [])[:2])
        meta = " / ".join(x for x in (auth, c.get("venue", "")) if x)[:80]
        oa_badge = "OA직통" if c.get("oa_url") else "DOI/탐색"
        title_short = c["title"].replace("|", "/")[:90]
        lines.append(
            f"| {idx} | `{c['uid']}` | {c['source']} | {c.get('lang') or '-'} · {c.get('year') or '-'} | {title_short} | {meta.replace('|', '/')} | {oa_badge} |"
        )
    lines.append("")
    lines.append("## 초록 및 세부 정보")
    lines.append("")
    for idx, c in enumerate(candidates, 1):
        lines.append(f"### {idx}. [{c['uid']}] {c['title']}")
        lines.append(f"- **출처/연도/언어**: {c['source']} / {c.get('year') or '-'} / {c.get('lang') or '-'}")
        if c.get("authors"):
            lines.append(f"- **저자**: {', '.join(c['authors'])}")
        if c.get("venue"):
            lines.append(f"- **매체/서지**: {c['venue']}")
        if c.get("doi"):
            lines.append(f"- **DOI**: {c['doi']}")
        if c.get("oa_url"):
            lines.append(f"- **OA URL**: {c['oa_url']}")
        if c.get("landing_url"):
            lines.append(f"- **랜딩 URL**: {c['landing_url']}")
        if c.get("abstract"):
            lines.append(f"- **초록**: {c['abstract']}")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# 3. 3단계 폭포수 다운로드
# ---------------------------------------------------------------------------


def _safe_filename(name: str, max_len: int = 48) -> str:
    s = re.sub(r"[^0-9A-Za-z가-힣_\-]+", "_", name).strip("_")
    return s[:max_len] or "item"


def _verify_binary_and_ext(data: bytes, guessed_ext: str) -> tuple[bool, str, str]:
    """내려받은 바이트가 가짜 HTML 오류 페이지가 아닌지 검증하고 확장자를 확정한다."""
    if not data or len(data) < 64:
        return False, guessed_ext, "빈 파일 또는 과소 크기"
    head = data[:512].lstrip()
    if head.startswith(b"%PDF"):
        return True, ".pdf", "PDF 헤더 확인"
    if head.startswith(b"PK\x03\x04"):
        ext = guessed_ext if guessed_ext in (".epub", ".zip", ".docx") else ".epub"
        return True, ext, "ZIP/EPUB 시그니처 확인"
    head_low = head.lower()
    if head_low.startswith(b"<!doctype html") or head_low.startswith(b"<html"):
        if b"citation_pdf_url" in data[:16384]:
            return False, ".html", "PDF 랜딩 HTML(메타 링크 추적 필요)"
        return False, ".html", "HTML 오류/로그인/차단 페이지"
    if guessed_ext in (".txt", ".md", ".xml"):
        return True, guessed_ext, "텍스트/XML 파일 확인"
    # UTF-8 평문 판정
    try:
        data[:2048].decode("utf-8")
        return True, ".txt", "UTF-8 텍스트 확인"
    except UnicodeDecodeError:
        return False, guessed_ext, "알 수 없는 바이너리 형식"


def _fetch_pdf_or_follow_meta(url: str, headers: dict[str, str]) -> tuple[bytes, str] | None:
    """URL에서 PDF/텍스트를 받거나, HTML 랜딩 페이지일 경우 citation_pdf_url을 1회 추적한다."""
    raw, resp_h, final_url = http_request(url, headers=headers, timeout=25, retries=1)
    ctype = resp_h.get("content-type", "").lower()
    ext = ".pdf" if "pdf" in ctype or url.lower().endswith(".pdf") else ".txt"
    ok, real_ext, msg = _verify_binary_and_ext(raw, ext)
    if ok:
        return raw, real_ext
    if "citation_pdf_url" in msg:
        text_head = raw[:32768].decode("utf-8", errors="ignore")
        m = re.search(
            r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)["\']',
            text_head,
            flags=re.I,
        )
        if not m:
            m = re.search(
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url["\']',
                text_head,
                flags=re.I,
            )
        if m:
            pdf_link = urllib.parse.urljoin(final_url, html_mod.unescape(m.group(1)))
            raw2, _, _ = http_request(pdf_link, headers=headers, timeout=25, retries=1)
            ok2, real_ext2, _ = _verify_binary_and_ext(raw2, ".pdf")
            if ok2:
                return raw2, real_ext2
    return None


def _download_wikisource(cand: dict[str, Any]) -> tuple[bytes, str] | None:
    """위키문헌 페이지 본문(평문)을 API로 내려받는다."""
    extra = cand.get("extra", {})
    wlang = extra.get("wiki_lang") or (cand.get("lang") or "ko").split("-")[0]
    wtitle = extra.get("wiki_title") or cand.get("title", "")
    api_url = cand.get("oa_url") or (
        f"https://{wlang}.wikisource.org/w/api.php?action=query&prop=extracts"
        f"&explaintext=1&titles={urllib.parse.quote(wtitle)}&format=json"
    )
    raw, _, _ = http_request(api_url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    data = json.loads(raw.decode("utf-8", errors="ignore"))
    pages = data.get("query", {}).get("pages", {})
    texts: list[str] = []
    for p in pages.values():
        ext_txt = p.get("extract", "").strip()
        if ext_txt:
            texts.append(f"# {p.get('title', wtitle)}\n\n{ext_txt}")
    if not texts:
        return None
    return "\n\n".join(texts).encode("utf-8"), ".txt"


IA_OPEN_YEAR_MAX = 1900  # 권리 표시가 없으면 이 해 이전 출판물만 받는다(사용자 결정 2026-11-24)


def _ia_is_open(meta: dict[str, Any]) -> bool:
    """Internet Archive 항목이 공개 도메인·CC 표시를 가졌거나 아주 오래된 출판물인지 본다."""
    lic = str(meta.get("licenseurl", "")).lower()
    if "creativecommons.org" in lic or "publicdomain" in lic:
        return True
    status = str(meta.get("possible-copyright-status", "")).upper()
    if "NOT_IN_COPYRIGHT" in status:
        return True
    m = re.search(r"\d{4}", str(meta.get("year") or meta.get("date") or ""))
    return bool(m) and int(m.group(0)) <= IA_OPEN_YEAR_MAX


def _download_archive(cand: dict[str, Any]) -> tuple[bytes, str] | None:
    """Internet Archive 공개 도메인 항목의 PDF 또는 _djvu.txt를 내려받는다."""
    ident = cand.get("extra", {}).get("ia_identifier") or cand.get("fallback_id")
    if not ident:
        return None
    meta_url = f"https://archive.org/metadata/{urllib.parse.quote(ident)}"
    raw_m, _, _ = http_request(meta_url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=15)
    item = json.loads(raw_m.decode("utf-8", errors="ignore"))
    if not _ia_is_open(item.get("metadata") or {}):
        return None
    files = item.get("files") or []
    chosen: tuple[int, str, str] | None = None
    for f in files:
        if str(f.get("private", "")).lower() == "true":
            continue
        name = str(f.get("name", ""))
        low = name.lower()
        if low.endswith(".pdf"):
            cand_prio = (1, name, ".pdf")
        elif low.endswith("_djvu.txt"):
            cand_prio = (2, name, ".txt")
        elif low.endswith(".epub"):
            cand_prio = (3, name, ".epub")
        else:
            continue
        if chosen is None or cand_prio[0] < chosen[0]:
            chosen = cand_prio
    if not chosen:
        return None
    dl_url = f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(chosen[1])}"
    raw_f, _, _ = http_request(dl_url, headers={"User-Agent": DEFAULT_BOT_UA}, timeout=40)
    ok, real_ext, _ = _verify_binary_and_ext(raw_f, chosen[2])
    if ok:
        return raw_f, real_ext
    return None


def download_candidate(
    cand: dict[str, Any],
    raw_dir: Path,
    idx: int,
    *,
    api_key: str = "",
) -> dict[str, Any]:
    """한 후보를 3단계 폭포수(1차 OA → 2차 공개 아카이브 → 3차 서지만)로 처리하고 결과 메타를 반환한다."""
    uid = cand["uid"]
    src = cand["source"]
    stem = f"{idx:02d}_{_safe_filename(uid)}"
    record: dict[str, Any] = {
        "uid": uid,
        "source": src,
        "title": cand.get("title", ""),
        "authors": cand.get("authors", []),
        "year": cand.get("year", ""),
        "venue": cand.get("venue", ""),
        "doi": cand.get("doi", ""),
        "lang": cand.get("lang", ""),
        "landing_url": cand.get("landing_url", ""),
        "status": "failed",
        "tier": "",
        "downloaded_from": "",
        "local_file": "",
        "bytes": 0,
        "note": "",
    }

    # DOI만 있고 oa_url이 없으면 OpenAlex 단건 조회로 마지막 OA 확인
    if cand.get("doi") and not cand.get("oa_url") and src not in ("wikisource", "archive"):
        w = openalex_singleton_get(cand["doi"], api_key=api_key)
        if w:
            best = w.get("best_oa_location") or {}
            oa = w.get("open_access") or {}
            pdf_u = best.get("pdf_url") or oa.get("oa_url") or ""
            if pdf_u:
                cand["oa_url"] = pdf_u

    # --- 1차: 합법 오픈액세스 / KCI / J-STAGE / arXiv / EuropePMC / Zenodo ---
    if src == "wikisource":
        res = _download_wikisource(cand)
        if res:
            out_path = raw_dir / f"{stem}{res[1]}"
            out_path.write_bytes(res[0])
            record.update(status="ok", tier="2차-아카이브(위키문헌)", downloaded_from=cand.get("landing_url", ""), local_file=str(out_path), bytes=len(res[0]))
            return record

    if src == "archive":
        res = _download_archive(cand)
        if res:
            out_path = raw_dir / f"{stem}{res[1]}"
            out_path.write_bytes(res[0])
            record.update(status="ok", tier="2차-아카이브(IA)", downloaded_from=cand.get("landing_url", ""), local_file=str(out_path), bytes=len(res[0]))
            return record

    if cand.get("oa_url"):
        hdrs = {"User-Agent": DEFAULT_BROWSER_UA if src in ("kci", "jstage") else DEFAULT_BOT_UA}
        if src == "kci":
            hdrs["Referer"] = "https://www.kci.go.kr/kciportal/po/search/poArtiSearList.kci"
        try:
            res = _fetch_pdf_or_follow_meta(cand["oa_url"], hdrs)
            if res:
                out_path = raw_dir / f"{stem}{res[1]}"
                out_path.write_bytes(res[0])
                record.update(status="ok", tier="1차-합법OA", downloaded_from=cand["oa_url"], local_file=str(out_path), bytes=len(res[0]))
                return record
        except Exception as e:
            record["note"] = f"1차 OA 실패({e})"

    # --- 3차: 서지만 기록 (공개 원문이 없으면 내려받지 않는다) ---
    # 단행본은 공개 원문(오픈 액세스, 저작권이 풀린 고전)과 서지 정보로만 다룬다(사용자 결정 2026-11-18).
    bib_note = "공개 원문(1차 OA·2차 공개 아카이브) 미발견: 서지 정보만 남김 (핵심 자료면 유료·대출 여부를 적어 사용자에게 요청)"
    record.update(status="bib-only", tier="3차-서지만")
    record["note"] = f"{record['note']} / {bib_note}" if record["note"] else bib_note
    return record


# ---------------------------------------------------------------------------
# 4. 로컬 텍스트 추출 (PyMuPDF / 참고문헌 분리 / 스캔본 쪽 이미지)
# ---------------------------------------------------------------------------


REF_HEADING_RE = re.compile(
    r"^\s*(?:[IVX\d.]*\s*)?(?:참고\s*문헌|參考文獻|参考文献|引用文獻|References|Bibliography|Works\s+Cited|Literature\s+Cited)\s*$",
    re.I | re.M,
)


def _split_refs(pages_text: list[str]) -> tuple[str, str]:
    """전체 페이지 텍스트에서 참고문헌 이후를 분리해 본문 토큰 낭비를 막는다."""
    total = len(pages_text)
    full_joined = "\n\n".join(pages_text)
    if total < 3:
        return full_joined, ""
    start_scan = max(1, int(total * 0.5))
    split_page_idx = None
    split_char_idx = None
    for idx in range(start_scan, total):
        m = REF_HEADING_RE.search(pages_text[idx])
        if m:
            split_page_idx = idx
            split_char_idx = m.start()
            break
    if split_page_idx is None:
        return full_joined, ""
    body_pages = pages_text[:split_page_idx]
    cut_page = pages_text[split_page_idx]
    body_pages.append(cut_page[:split_char_idx].rstrip())
    refs_pages = [cut_page[split_char_idx:].lstrip()] + pages_text[split_page_idx + 1 :]
    return "\n\n".join(p for p in body_pages if p.strip()), "\n\n".join(p for p in refs_pages if p.strip())


def extract_session(
    session_dir: Path,
    *,
    max_preview_pages: int = 2,
    render_scan_dpi: int = 150,
    max_scan_pages: int = 30,
) -> list[dict[str, Any]]:
    """raw/의 모든 문서를 parsed/로 추출한다. 스캔본은 PNG 페이지 이미지로 변환한다."""
    import fitz  # PyMuPDF

    raw_dir = session_dir / "raw"
    parsed_dir = session_dir / "parsed"
    parsed_dir.mkdir(parents=True, exist_ok=True)

    summaries: list[dict[str, Any]] = []
    files = sorted(p for p in raw_dir.iterdir() if p.is_file())
    for fpath in files:
        stem = fpath.stem
        ext = fpath.suffix.lower()
        info: dict[str, Any] = {
            "file": fpath.name,
            "ext": ext,
            "pages": 0,
            "body_chars": 0,
            "refs_chars": 0,
            "is_scanned": False,
            "preview_file": "",
            "body_file": "",
            "scan_dir": "",
        }
        if ext in (".pdf", ".epub", ".xps", ".mobi"):
            doc = fitz.open(str(fpath))
            info["pages"] = len(doc)
            pages_text: list[str] = []
            for pno, page in enumerate(doc, 1):
                txt = page.get_text("text") or ""
                pages_text.append(f"--- [p.{pno}] ---\n{txt.strip()}")

            raw_chars = sum(len(t) for t in pages_text)
            avg_chars = raw_chars / max(len(doc), 1)
            if ext == ".pdf" and avg_chars < 65:
                # 스캔본 PDF 판정 → 임시 페이지 PNG 렌더링
                info["is_scanned"] = True
                scan_dir = parsed_dir / f"{stem}_pages"
                scan_dir.mkdir(parents=True, exist_ok=True)
                rendered = 0
                for pno, page in enumerate(doc, 1):
                    if pno > max_scan_pages:
                        break
                    pix = page.get_pixmap(dpi=render_scan_dpi)
                    pix.save(str(scan_dir / f"page_{pno:03d}.png"))
                    rendered += 1
                info["scan_dir"] = str(scan_dir)
                preview_path = parsed_dir / f"{stem}_preview.md"
                preview_path.write_text(
                    f"# {fpath.name} (스캔본 판정)\n\n"
                    f"- 총 {len(doc)}쪽, 평균 추출 글자 {avg_chars:.1f}자/쪽\n"
                    f"- PNG {rendered}장을 `{scan_dir}`에 렌더링함. 이미지 열람 도구로 읽고 `정독노트.md` 작성 후 `purge`할 것.\n",
                    encoding="utf-8",
                )
                info["preview_file"] = str(preview_path)
            else:
                body_txt, refs_txt = _split_refs(pages_text)
                body_path = parsed_dir / f"{stem}_body.md"
                body_path.write_text(body_txt, encoding="utf-8")
                info["body_file"] = str(body_path)
                info["body_chars"] = len(body_txt)
                if refs_txt:
                    refs_path = parsed_dir / f"{stem}_refs.txt"
                    refs_path.write_text(refs_txt, encoding="utf-8")
                    info["refs_chars"] = len(refs_txt)

                head_part = "\n\n".join(pages_text[:max_preview_pages])
                tail_part = "\n\n".join(pages_text[-max_preview_pages:]) if len(pages_text) > max_preview_pages else ""
                toc = doc.get_toc()
                toc_lines = "\n".join(f"{'  ' * (lvl - 1)}- {ttl} (p.{pg})" for lvl, ttl, pg in toc[:40]) if toc else "(내장 목차 없음)"
                preview_path = parsed_dir / f"{stem}_preview.md"
                preview_path.write_text(
                    f"# {fpath.name} 미리보기\n\n"
                    f"- 총 {len(doc)}쪽 / 본문 {len(body_txt):,}자 / 참고문헌 {len(refs_txt):,}자\n\n"
                    f"## 목차\n{toc_lines}\n\n"
                    f"## 앞 {max_preview_pages}쪽\n{head_part}\n\n"
                    f"## 뒤 {max_preview_pages}쪽\n{tail_part}\n",
                    encoding="utf-8",
                )
                info["preview_file"] = str(preview_path)
            doc.close()
        else:
            # .txt / .md / .html
            raw_txt = fpath.read_text(encoding="utf-8", errors="ignore")
            if ext in (".html", ".htm", ".xml"):
                raw_txt = clean_html_text(raw_txt)
            body_path = parsed_dir / f"{stem}_body.md"
            body_path.write_text(raw_txt, encoding="utf-8")
            preview_path = parsed_dir / f"{stem}_preview.md"
            preview_path.write_text(
                f"# {fpath.name} 미리보기\n\n- 총 {len(raw_txt):,}자\n\n{raw_txt[:2500]}\n",
                encoding="utf-8",
            )
            info["body_file"] = str(body_path)
            info["preview_file"] = str(preview_path)
            info["body_chars"] = len(raw_txt)
        summaries.append(info)
    return summaries


# ---------------------------------------------------------------------------
# 5. 원본 및 임시 추출물 삭제 (용량 제로 원칙)
# ---------------------------------------------------------------------------


def purge_session(session_dir: Path, keep_meta_to: Path | None = None, remove_session_dir: bool = False) -> dict[str, Any]:
    """정독 노트 작성 뒤 raw/와 parsed/를 완전히 삭제하고 서지 메타만 남긴다."""
    meta_src = session_dir / "수집기록_메타.json"
    if keep_meta_to and meta_src.is_file():
        keep_meta_to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(meta_src, keep_meta_to)

    deleted_files = 0
    reclaimed_bytes = 0
    for sub in ("raw", "parsed"):
        target = session_dir / sub
        if target.exists():
            for root_dir, _, filenames in os.walk(target):
                for fn in filenames:
                    fp = Path(root_dir) / fn
                    try:
                        reclaimed_bytes += fp.stat().st_size
                        deleted_files += 1
                    except OSError:
                        pass
            shutil.rmtree(target, ignore_errors=True)

    if remove_session_dir and session_dir.exists():
        # 수집기록_메타.json이 다른 곳에 복사되었거나 없을 때만 세션 폴더 자체를 지운다.
        if keep_meta_to or not meta_src.is_file():
            shutil.rmtree(session_dir, ignore_errors=True)

    return {
        "deleted_files": deleted_files,
        "reclaimed_mb": round(reclaimed_bytes / (1024 * 1024), 3),
        "meta_preserved": str(keep_meta_to if keep_meta_to else meta_src),
    }


# ---------------------------------------------------------------------------
# 6. CLI 진입점
# ---------------------------------------------------------------------------


def cmd_search(args: argparse.Namespace) -> int:
    keys = load_env_keys()
    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    all_candidates: list[dict[str, Any]] = []
    errors: list[str] = []

    for src in sources:
        try:
            if src == "kci":
                all_candidates.extend(search_kci(args.query, args.max_results))
            elif src == "crossref":
                all_candidates.extend(search_crossref(args.query, args.max_results))
            elif src == "openalex":
                all_candidates.extend(
                    search_openalex(
                        args.query,
                        args.max_results,
                        lang=args.lang,
                        country=args.country,
                        api_key=keys.get("OPENALEX_API_KEY", ""),
                    )
                )
            elif src == "europepmc":
                all_candidates.extend(search_europepmc(args.query, args.max_results))
            elif src == "arxiv":
                all_candidates.extend(search_arxiv(args.query, args.max_results))
            elif src == "jstage":
                all_candidates.extend(search_jstage(args.query, args.max_results))
            elif src == "zenodo":
                all_candidates.extend(search_zenodo(args.query, args.max_results))
            elif src == "wikisource":
                all_candidates.extend(search_wikisource(args.query, lang=args.lang, max_results=args.max_results))
            elif src == "ctext":
                all_candidates.extend(search_ctext(args.query, args.max_results))
            elif src == "archive":
                all_candidates.extend(search_archive(args.query, args.max_results))
            else:
                errors.append(f"알 수 없는 소스: {src}")
        except Exception as e:
            errors.append(f"{src}: {e}")

    # DOI 기반 OpenAlex 무료 단건 보강 (초록·OA PDF 링크·관련 문헌 수 확보)
    if not args.no_enrich:
        enrich_with_openalex(all_candidates, api_key=keys.get("OPENALEX_API_KEY", ""), limit=12)

    out_dir = Path(args.out_dir)
    write_candidates(out_dir, args.query, all_candidates)
    print(f"탐색 완료: 총 {len(all_candidates)}건 -> {out_dir / '01_후보목록.md'}")
    if errors:
        print("경고(일부 소스 오류):", " | ".join(errors), file=sys.stderr)
    return 0


def cmd_snowball(args: argparse.Namespace) -> int:
    keys = load_env_keys()
    seed = args.doi or args.openalex_id
    if not seed:
        print("--doi 또는 --openalex-id 중 하나가 필요합니다.", file=sys.stderr)
        return 1
    w = openalex_singleton_get(seed, api_key=keys.get("OPENALEX_API_KEY", ""))
    if not w:
        print(f"OpenAlex에서 기준 문헌을 찾을 수 없습니다: {seed}", file=sys.stderr)
        return 1
    rel_ids = list(dict.fromkeys((w.get("related_works") or []) + (w.get("referenced_works") or [])))
    candidates: list[dict[str, Any]] = []
    for wid in rel_ids[: args.max_results]:
        rw = openalex_singleton_get(wid, api_key=keys.get("OPENALEX_API_KEY", ""))
        time.sleep(0.1)
        if not rw:
            continue
        oa_id = (rw.get("id") or "").split("/")[-1]
        best = rw.get("best_oa_location") or {}
        oa = rw.get("open_access") or {}
        authors = [(a.get("author") or {}).get("display_name", "") for a in (rw.get("authorships") or [])[:6]]
        src = ((rw.get("primary_location") or {}).get("source") or {}).get("display_name", "")
        candidates.append(
            normalize_candidate(
                uid=f"SNOW-{oa_id}",
                source="openalex-snowball",
                title=rw.get("display_name") or "",
                authors=authors,
                year=rw.get("publication_year") or "",
                venue=src,
                doi=rw.get("doi") or "",
                lang=rw.get("language") or "",
                abstract=reconstruct_openalex_abstract(rw.get("abstract_inverted_index")),
                oa_url=best.get("pdf_url") or oa.get("oa_url") or "",
                landing_url=rw.get("doi") or rw.get("id") or "",
                license_info=best.get("license") or ("OA" if oa.get("is_oa") else ""),
            )
        )
    out_dir = Path(args.out_dir)
    write_candidates(out_dir, f"snowball:{seed}", candidates)
    print(f"인용 확장 완료: {len(candidates)}건 -> {out_dir / '01_후보목록.md'}")
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    keys = load_env_keys()
    session_dir = Path(args.session_dir)
    raw_dir = session_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    targets: list[dict[str, Any]] = []
    if args.candidates:
        cpath = Path(args.candidates)
        cdata = json.loads(cpath.read_text(encoding="utf-8"))
        cands = cdata.get("candidates", [])
        if args.pick:
            picks = [x.strip() for x in args.pick.split(",") if x.strip()]
            for p in picks:
                if p.isdigit() and 1 <= int(p) <= len(cands):
                    targets.append(cands[int(p) - 1])
                else:
                    matched = [c for c in cands if c.get("uid") == p]
                    targets.extend(matched)
        else:
            targets = cands

    if args.doi:
        for d in args.doi:
            targets.append(normalize_candidate(uid=f"DOI-{hashlib.md5(d.encode()).hexdigest()[:8]}", source="doi", title=d, doi=d, landing_url=f"https://doi.org/{d}"))
    if args.kci:
        for pair in args.kci:
            # ART...|KCI_FI... 또는 ART...
            if "|" in pair:
                aid, fid = pair.split("|", 1)
            else:
                aid, fid = pair, pair.replace("ART", "KCI_FI")
            oa_u = (
                "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/"
                f"ciSereArtiOrteServHistIFrame.kci?sereArticleSearchBean.artiId={aid}&sereArticleSearchBean.orteFileId={fid}"
            )
            targets.append(normalize_candidate(uid=f"KCI-{aid}", source="kci", title=aid, lang="ko", oa_url=oa_u))
    if args.wikisource:
        for ws in args.wikisource:
            wlang, wtitle = ws.split(":", 1) if ":" in ws else ("ko", ws)
            targets.append(normalize_candidate(uid=f"WS-{wlang}-{hashlib.md5(wtitle.encode()).hexdigest()[:6]}", source="wikisource", title=wtitle, lang=wlang, extra={"wiki_lang": wlang, "wiki_title": wtitle}))
    if args.url:
        for u in args.url:
            targets.append(normalize_candidate(uid=f"URL-{hashlib.md5(u.encode()).hexdigest()[:8]}", source="direct-url", title=u, oa_url=u))

    if not targets:
        print("다운로드할 대상이 없습니다. --candidates + --pick 또는 직접 인자를 지정하세요.", file=sys.stderr)
        return 1

    meta_path = session_dir / "수집기록_메타.json"
    existing_records: list[dict[str, Any]] = []
    if meta_path.is_file():
        try:
            existing_records = json.loads(meta_path.read_text(encoding="utf-8")).get("downloads", [])
        except Exception:
            existing_records = []

    start_idx = len(existing_records) + 1
    new_records: list[dict[str, Any]] = []
    for offset, cand in enumerate(targets):
        rec = download_candidate(
            cand,
            raw_dir,
            start_idx + offset,
            api_key=keys.get("OPENALEX_API_KEY", ""),
        )
        new_records.append(rec)
        print(f"[{rec['status'].upper()}] {rec['uid']} | {rec['tier']} | {rec['title'][:60]} -> {rec['local_file'] or rec['note']}")

    all_records = existing_records + new_records
    meta_path.write_text(
        json.dumps(
            {
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "session_dir": str(session_dir),
                "downloads": all_records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    session_dir = Path(args.session_dir)
    if not (session_dir / "raw").is_dir():
        print(f"raw 폴더가 없습니다: {session_dir / 'raw'}", file=sys.stderr)
        return 1
    summaries = extract_session(
        session_dir,
        max_preview_pages=args.max_preview_pages,
        render_scan_dpi=args.dpi,
        max_scan_pages=args.max_scan_pages,
    )
    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    return 0


def cmd_purge(args: argparse.Namespace) -> int:
    session_dir = Path(args.session_dir)
    keep_to = Path(args.keep_meta_to) if args.keep_meta_to else None
    res = purge_session(session_dir, keep_meta_to=keep_to, remove_session_dir=args.remove_session_dir)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="다국어·휘발성 소설 자료 수집 파이프라인")
    sub = p.add_subparsers(dest="command", required=True)

    ps = sub.add_parser("search", help="메타데이터·초록 광역 탐색 (다운로드 없음)")
    ps.add_argument("--query", required=True, help="검색어 (한국어/한자/일본어/영어/서구어 모두 가능)")
    ps.add_argument("--sources", default="kci,openalex,crossref,europepmc,arxiv,jstage,wikisource,archive", help="쉼표 구분 소스 목록")
    ps.add_argument("--lang", default="", help="언어 코드 필터 (비우면 전 언어; ko, zh, ja, en, fr, de 등)")
    ps.add_argument("--country", default="", help="국가 코드 (OpenAlex용: KR, TW, CN, JP 등)")
    ps.add_argument("--max-results", type=int, default=5, help="소스별 최대 건수")
    ps.add_argument("--no-enrich", action="store_true", help="OpenAlex 단건 초록/OA 보강 건너뛰기")
    ps.add_argument("--out-dir", required=True, help="후보 목록 출력 폴더")
    ps.set_defaults(func=cmd_search)

    pn = sub.add_parser("snowball", help="핵심 논문 DOI/OpenAlex ID 기반 인용·연관문헌 확장")
    pn.add_argument("--doi", default="", help="기준 논문 DOI")
    pn.add_argument("--openalex-id", default="", help="기준 논문 OpenAlex ID")
    pn.add_argument("--max-results", type=int, default=10)
    pn.add_argument("--out-dir", required=True)
    pn.set_defaults(func=cmd_snowball)

    pd = sub.add_parser("download", help="선별된 항목만 3단계 폭포수로 다운로드 (공개 원문이 없으면 서지만 기록)")
    pd.add_argument("--session-dir", required=True, help="임시 작업 세션 폴더")
    pd.add_argument("--candidates", default="", help="01_후보목록.json 경로")
    pd.add_argument("--pick", default="", help="내려받을 번호(1,3) 또는 UID(KCI-...,CR-...) 쉼표 구분")
    pd.add_argument("--doi", action="append", help="직접 지정할 DOI")
    pd.add_argument("--kci", action="append", help="직접 지정할 KCI artiId 또는 artiId|orteFileId")
    pd.add_argument("--wikisource", action="append", help="직접 지정할 위키문헌(예: zh:搜神記/第01卷)")
    pd.add_argument("--url", action="append", help="직접 지정할 공개 URL")
    pd.set_defaults(func=cmd_download)

    pe = sub.add_parser("extract", help="임시 폴더의 PDF/EPUB/TXT에서 본문 추출 및 스캔본 렌더링")
    pe.add_argument("--session-dir", required=True)
    pe.add_argument("--max-preview-pages", type=int, default=2)
    pe.add_argument("--dpi", type=int, default=150)
    pe.add_argument("--max-scan-pages", type=int, default=30)
    pe.set_defaults(func=cmd_extract)

    pp = sub.add_parser("purge", help="원본 파일 및 임시 추출물 삭제 (서지 메타만 보존)")
    pp.add_argument("--session-dir", required=True)
    pp.add_argument("--keep-meta-to", default="", help="삭제 전 수집기록_메타.json을 백업할 경로")
    pp.add_argument("--remove-session-dir", action="store_true", help="정리 뒤 세션 폴더 자체도 제거")
    pp.set_defaults(func=cmd_purge)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
