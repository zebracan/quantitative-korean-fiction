<p align="center">
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/title-mobile-dark.svg" />
    <source media="(max-width: 600px)" srcset="assets/title-mobile-light.svg" />
    <source media="(prefers-color-scheme: dark)" srcset="assets/title-dark.svg" />
    <img src="assets/title-light.svg" alt="계량적 형식주의: 한국소설생성기 (Quantitative Formalism: Korean Fiction Generator)" width="820" />
  </picture>
</p>

<p align="center">
  <a href="https://zebracan.github.io/quantitative-korean-fiction/">
    <img src="assets/archive-preview.png" alt="한국 소설 생성기 생성 소설 아카이브 — 단편 10편 및 입력 프롬프트" width="600" />
  </a>
  <br />
  <sub><a href="https://zebracan.github.io/quantitative-korean-fiction/">생성 소설 아카이브 (단편 10편 · 입력 프롬프트 수록)</a></sub>
</p>

<p align="center">
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/essay-mobile-dark.svg" />
    <source media="(max-width: 600px)" srcset="assets/essay-mobile-light.svg" />
    <source media="(prefers-color-scheme: dark)" srcset="assets/essay-dark.svg" />
    <img src="assets/essay-light.svg" alt="계량적 형식주의: 한국소설생성기 본문 에세이 및 각주 (기성 한국어 소설 122편 계량문체학·서사학 연구)" width="820" />
  </picture>
</p>

---

<details>
<summary><strong>연구 개요: 관측 코퍼스와 형식 측정 지표 (AI 작성)</strong></summary>

<br />

<p align="center">
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/research-overview-mobile-dark.svg" />
    <source media="(max-width: 600px)" srcset="assets/research-overview-mobile-light.svg" />
    <source media="(prefers-color-scheme: dark)" srcset="assets/research-overview-dark.svg" />
    <img src="assets/research-overview-light.svg" alt="연구 개요: 관측 코퍼스와 형식 측정 지표 (AI 작성)" width="820" />
  </picture>
</p>

</details>

<details>
<summary><strong>사용 안내 (AI 작성)</strong></summary>

<br />

*본 저장소의 설치 및 실행 방법을 AI가 정리한 안내문이다.*

### 1. 환경 및 설치

로컬 파일 읽기와 Python 3.10 이상(표준 라이브러리만 사용), 서브에이전트 호출을 지원하는 에이전트 환경에서 동작하며, Google Antigravity와 Gemini 계열 모델에 맞추어 설계되어 있다.

Antigravity 채팅창에 아래 문장을 입력하면 플러그인으로 등록된다(목록에 바로 나타나지 않으면 앱을 재시작한다).

```text
https://github.com/zebracan/quantitative-korean-fiction 저장소를
내 Antigravity 전역 플러그인 폴더(~/.gemini/config/plugins/quantitative-korean-fiction)에 설치해 줘.
(git이 없으면 GitHub ZIP으로 내려받아 plugin.json이 폴더 최상위에 오도록 풀어 줘.)
```

- CLI 설치: `agy plugin install https://github.com/zebracan/quantitative-korean-fiction`
- 채팅창 업데이트 요청: `설치된 quantitative-korean-fiction 플러그인을 GitHub 최신 버전으로 업데이트해 줘.`

### 2. 실행 예시

플러그인 설치 후 원하는 작업 폴더에서 `/korean-fiction`으로 호출한다.

**짧은 소재로 작성할 때**

```text
/korean-fiction 아래 아이디어로 약 17,500자 한국어 단편소설 한 편을 작성해 줘.

[소재] 여기에 아이디어를 입력
```

**정해진 줄거리로 작성할 때**

```text
/korean-fiction 아래 줄거리와 결말을 바꾸지 말고(PLOT_GIVEN) 한국어 소설로 작성해 줘.

[줄거리] 여기에 줄거리나 사건 기록을 입력
```

**기존 초고를 검수·윤문할 때**

```text
/korean-fiction 현재 폴더의 한국어 소설 초고를 계량 기준과 독립 검수 절차에 따라 윤문해 줘.
```

### 3. 저장소 구조 및 라이선스

- [`00_여기서_시작.md`](00_여기서_시작.md) · [`skills/`](skills/korean-fiction/SKILL.md) · [`agents/`](agents/) — 전체 실행 절차, `/korean-fiction` 스킬 및 독립 검수 에이전트 정의
- [`01_지침40_원본계승/`](01_지침40_원본계승/00_문체지침_안내.md) — 문장 길이·통사 구조·접속·내면·세부 묘사 분포 통계 및 계측 도구
- [`02_서사구상과_국면설계/`](02_서사구상과_국면설계/00_서사구상_핵심원리_v69.md) — 다원층화 코퍼스 통계, 장면·공간 스케일링, 복잡도 및 정량 검증 도구
- [`03_윤문지침/`](03_윤문지침/00_윤문지침_핵심_v69.md) · [`04_Gemini_집필어댑터/`](04_Gemini_집필어댑터/01_gemini_adapter.md) — 한국어 구어·연어 정화 규칙, 로컬 어법 검사기, 모델별 집필 어댑터
- [`05_자료수집지침/`](05_자료수집지침/00_자료수집지침_핵심.md) · [`06_제목지침/`](06_제목지침/00_제목지침_미학분석_및_생성규칙.md) — 사전 문헌 조사 도구(`lit_harvest.py`) 및 완고 후 표제 선정 규칙
- [`도구/`](도구/) · [`docs/`](docs/) — 중·장편 분할 연속성 원장(`continuity_ledger.py`) 및 아카이브 웹 페이지

**저작자 및 라이선스**: [@zebracan](https://github.com/zebracan) · 플러그인·지침·통계·코드 [MIT License](LICENSE) *(생성 소설 원고는 제한 없음)* / 수록 에세이(`assets/essay-*.svg`) 및 아카이브 예시 단편 10편·삽화(`docs/`)는 별도 [CC BY-NC-ND 4.0](docs/LICENSE-CONTENT.md) 적용.

</details>

<details>
<summary><strong>Overview in English (AI-generated)</strong></summary>

<br />

*An AI-summarized overview of the repository for international readers and search indexing.*

**Quantitative Formalism: Korean Fiction Generator (`quantitative-korean-fiction`)** is a Google Antigravity plugin and multi-stage agentic framework for writing, revising, and auditing Korean literary fiction (flash fiction, short stories, novellas, and full-length novels).

- **Empirical Stylometric & Narratological Baselines**: Calibrated on **122 published Korean literary works** (110 short stories as the primary reference corpus plus multi-scale sub-corpora covering sentence-length distributions, syntactic transitions, interiority mixing, dialogue dynamics, spatial entropy, and detail ecosystems).
- **6-Stage Generation & Verification Pipeline (`/korean-fiction`)**:
  1. **Stage 0–1 (Research & Narrative Design)**: Stage-routed input decomposition (`SEED_OPEN`, `ANCHOR_PARTIAL`, `PLOT_GIVEN`), literature harvesting (`lit_harvest.py`), complexity budgeting (`check_complexity_budget.py`), and log-scaled multi-part continuity ledgers (`continuity_ledger.py`) for novellas and novels.
  2. **Stage 2–3 (Drafting & Quantitative Gates)**: Distributional verification against human literary baselines (`syntax_statistics.py`, `check_v69_gate.py`, `loop10_lite_check.py`) and zero-tolerance Korean collocation/translationese linting (`check_local_prose_lint.py`).
  3. **Stage 4–5 (Independent Subagent Audits & Naming)**: Read-only `macro-sanity-auditor` (Pass A/C: timeline, physics, epistemic ledger, plot inviolability) and `prose-craft-auditor` (Pass B: literary subtext, anti-AI clichés, natural Korean dialogue), followed by post-completion title verification (`check_title_lint.py`).
- **Generated Story Archive**: Read 10 complete Korean short stories alongside their exact input prompts at https://zebracan.github.io/quantitative-korean-fiction/.
- **Install in Google Antigravity**:
  ```bash
  agy plugin install https://github.com/zebracan/quantitative-korean-fiction
  ```
- **Author & License**: [@zebracan](https://github.com/zebracan) · [MIT License](LICENSE) for the plugin, guidelines, anonymized statistics, and verification code (user-generated fiction manuscripts carry no license restrictions). The bundled research essay (`assets/essay-*.svg`) and the 10 archived example short stories & illustrations (`docs/`) are separately licensed under [CC BY-NC-ND 4.0](docs/LICENSE-CONTENT.md).

</details>
