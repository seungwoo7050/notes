# citeguard — 증분 해시 동기화, 한국어 조사 분리 Hybrid RRF 및 3중 근거 검증 RAG 아키텍처

웹에서 수집한 약관·운송 규정 문서를 표 구조와 조항 계층을 유지한 채 청킹하여 `Qdrant` 벡터 데이터베이스와 관계형 청크 원장(`SQLite`/`PostgreSQL`)에 `SHA-256` 해시 단위로 증분 동기화하고, 한국어 조사 분리 `Okapi BM25`와 밀집 벡터 코사인 검색을 `Reciprocal Rank Fusion`(`k=60`)으로 결합한 뒤, 로컬 `Ollama` 초경량 LLM의 출처·인용 스팬·숫자 단어 경계 날조를 3중 검증해 안전 발췌로 교정하는 Hybrid RAG 서버 및 CLI 시스템입니다.

> **기준 저장소:** `citeguard` (`main` @ `4384274`) · **기술 스택:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Qdrant (`qdrant-client`), Ollama (`all-minilm`, `qwen2.5:0.5b`), `markdownify`, `kiwipiepy`, `rank-bm25`, `tenacity`, `prometheus-client`, Typer · **연관 이론 단권:** [AI · LLM 학습/서빙 · 에이전트 시스템](../cs/systems/06-ai-systems.md#hybrid-rag-bm25-dense-rrf), [스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies), [Python / FastAPI 백엔드](../web/python-fastapi.md#sqlalchemy-declarative-mapping-and-uow)

## 이 문서의 사용법

- **선행·타 문서 경계:** 본 단권은 하이브리드 검색(`BM25 + Dense + RRF`)과 결정론적 Eval 하네스([AI · LLM 학습/서빙 · 에이전트 시스템](../cs/systems/06-ai-systems.md#hybrid-rag-bm25-dense-rrf), [LLM Eval 하네스](../cs/systems/06-ai-systems.md#deterministic-eval-harness-for-llms)), SQLAlchemy 2.0 선언형 원장 및 Pydantic v2 경계 검증([Python / FastAPI 백엔드](../web/python-fastapi.md#sqlalchemy-declarative-mapping-and-uow), [Pydantic v2 검증](../web/python-fastapi.md#pydantic-v2-rust-core-vs-zod)), 프로브 분리 및 `ASGITransport` 통합 테스트([프로덕션 프로브](../web/python-fastapi.md#healthz-readyz-metrics-probes), [ASGITransport 격리 테스트](../web/python-fastapi.md#asgi-transport-and-savepoint-rollback)) 원리가 폐쇄형 로컬 RAG 사이드카 안에서 어떻게 결합되는지 추적합니다.
- **실행 검증 규율:** 저장소 코어 로직과 테스트는 Python 3.12+로 작성되어 있습니다. 각 장의 실행 검증(`N.3`)은 `pydantic`, `fastapi`, `qdrant-client`, `httpx`, `kiwipiepy`, `rank-bm25` 등 외부 패키지를 전혀 임포트하지 않고 Python 3.12 표준 라이브러리만으로 핵심 불변식을 재현합니다.
- **읽는 법:** `0장`에서 문제 공간과 의도적 범위 절삭, 저장소 전 파일 매핑과 핵심 불변식을 먼저 확인한 뒤, `1~4장`에서 문서 수집·청킹·증분 동기화 → 한국어 Hybrid RRF 검색 → 3중 근거 검증·발췌 폴백 → FastAPI·CLI·정량 평가 하네스 순으로 원리와 경계 코드를 대조하며 읽습니다.

## 목차

- [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](#ch0-architecture-and-module-map)
- [1장. HTML 표 보존 변환, 상위 경로 프리픽스 청킹 및 SHA-256 증분 동기화·소거](#ch1-incremental-chunk-sync)
- [2장. 한국어 조사 분리 BM25와 밀집 벡터 코사인 검색의 RRF(k=60) 결합](#ch2-hybrid-rrf-retrieval)
- [3장. 3중 근거 검증기(GroundingVerifier)와 원문 발췌 폴백 아키텍처](#ch3-grounding-verifier-fallback)
- [4장. FastAPI 비동기 서빙, Typer CLI 및 정량 RAG 평가 하네스](#ch4-api-cli-and-eval-harness)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식

### 0.1 해결하려는 문제와 의도적 범위 절삭

약관·운임·환불 규정을 다루는 질의응답 시스템은 일반 문서 요약 RAG와 달리 **조항 번호의 정확한 식별**, **개정 시 구버전 규정의 즉시 배제**, **수치(일수·금액·수수료율)의 무결성 보존**을 동시에 충족해야 합니다. 로컬 Docker 환경의 소형 모델(`all-minilm` 384차원 임베딩, `qwen2.5:0.5b` 0.5B 생성 모델)을 전제로 할 때 네 가지 구조적 병목이 발생합니다.

1. **문단 절단으로 인한 문맥·표 파괴:** 고정 글자 수 슬라이딩 윈도우로 HTML이나 마크다운 약관을 자르면 `<table>` 행이 중간에 쪼개지고 하위 조항(`7일 이내`)에서 상위 제목(`제17조 청약철회등`)이 떨어져 나갑니다.
2. **부분 개정 시 재임베딩 낭비와 구버전 벡터 잔류:** 문서가 개정될 때 전체 문단을 다시 임베딩하면 로컬 CPU/GPU 연산 비용이 불필요하게 소모되며, 삭제되거나 수정된 옛 조항의 벡터 포인트를 Qdrant에서 즉시 지우지 않으면 폐지된 규정이 검색 결과에 남습니다.
3. **Dense 단독 검색의 조항 번호·코드 식별 실패:** 의미 벡터 검색만 사용하면 `제17조`(일반 청약철회)와 `제18조의2`(대금환급 지연이자) 또는 코드명 `FTC-DELAY-15`처럼 의미는 유사하지만 조항 코드가 다른 문단을 구분하기 어렵습니다. 반대로 한국어 문장은 조사가 어절에 붙어 있어 단순 공백 토큰화 기반 키워드 검색이 어간 일치를 놓칩니다.
4. **초경량 LLM의 숫자·출처 날조:** `0.5B`급 로컬 모델은 프롬프트에 원문을 주더라도 학습 편향에 따라 `7일`을 `14일`로 바꾸거나 원문에 없는 `5,000원`을 생성하고, 존재하지 않는 `chunk_uid`나 지어낸 인용구를 출력할 수 있습니다.

이를 위해 초기 설계 단계에서 다음 범위를 의도적으로 절삭(Scope Cut)했습니다.

- **PDF/OCR 및 스캔 문서 파싱 절삭:** 수집 대상을 웹 HTML과 마크다운 약관 원문으로 한정해 `markdownify` + 정규식 노이즈 제거만으로 결정론적 표 변환을 보장하고 무거운 OCR/레이아웃 추론 모델을 배제했습니다.
- **대규모 분산 역색인 엔진 절삭:** BM25 점수는 메타데이터 필터(`category`, `language`, `doc_key`, `min_source_grade`, `effective_after`)로 1차 축소된 후보 청크 집합 위에서 인메모리 `BM25Okapi`로 계산합니다. 수백만 청크 규모가 아니라 수백~수만 건의 약관 코퍼스에 맞춰 외부 Elasticsearch 클러스터를 제외했습니다.
- **NLI/LLM-as-a-Judge 2차 호출 절삭:** 환각 검사를 위해 두 번째 LLM을 호출하면 로컬 추론 지연이 배로 늘고 판정 모델 자체가 오판할 위험이 남습니다. 따라서 인용 ID·원문 스팬·숫자 단어 경계 집합 비교만 결정론적으로 검사하고, 원문 내 두 숫자의 조건 관계를 뒤바꾸는 의미적 오독 판별은 범위에서 제외했습니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart TB
  subgraph Entry["진입 계층 (FastAPI / Typer CLI)"]
    API["FastAPI (create_app)<br/>/v1/documents/sync, /v1/search, /v1/ask, /v1/eval, /metrics"]
    CLI["Typer CLI (citeguard.cli)<br/>serve, sync, ask"]
  end

  subgraph Ingestion["수집 · 청킹 · 증분 동기화 계층"]
    SCRAPER["LiveDocumentScraper & html_to_markdown<br/>노이즈 태그 제거 + 표 보존 마크다운"]
    CHUNKER["BreadcrumbChunker<br/>heading_stack 프리픽스 + SHA-256 + UUIDv5 + Kiwi 토큰"]
    SYNC["IncrementalSyncEngine<br/>unchanged(스킵) / stale(소거) / new(배치 임베딩)"]
  end

  subgraph RetrievalVerify["검색 · 생성 · 검증 · 평가 계층"]
    RETRIEVER["HybridRRFRetriever<br/>SQLite 사전 필터 + Qdrant Dense + BM25Okapi + RRF(k=60)"]
    VERIFIER["GroundingVerifier<br/>chunk_uid · quote 스팬 · 숫자 단어 경계 + FALLBACK_EXTRACTIVE"]
    EVAL["RAGEvaluator<br/>Recall@K, MRR (Hybrid/Dense/BM25), Grounding Pass Rate"]
  end

  subgraph Infra["영속 원장 · 로컬 AI · 벡터 DB"]
    DB[("SQLite / PostgreSQL (SQLAlchemy 2.0)<br/>DocumentSource, DocumentChunk, SyncAuditLog, QueryAuditLog")]
    QDRANT[("Qdrant (:6333 / :memory:)<br/>Cosine 384d + Payload Filter")]
    OLLAMA["Docker Ollama (:11434)<br/>/api/embed (all-minilm) · /api/chat (qwen2.5:0.5b)"]
  end

  CLI --> API & SYNC & RETRIEVER & VERIFIER
  API --> SYNC & RETRIEVER & VERIFIER & EVAL
  SYNC --> SCRAPER --> CHUNKER
  SYNC --> DB
  SYNC -- "new_chunks만 배치 호출" --> OLLAMA
  SYNC -- "stale 소거 + new 업서트" --> QDRANT
  RETRIEVER --> DB
  RETRIEVER -- "질의 임베딩" --> OLLAMA
  RETRIEVER -- "Cosine Top-N" --> QDRANT
  VERIFIER -- "JSON Schema 추론" --> OLLAMA
  VERIFIER -- "QueryAuditLog" --> DB
  EVAL --> RETRIEVER & VERIFIER
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소(`citeguard` @ `4384274`)의 패키지 모듈 `citeguard/*.py` 전 14개 파일, 스크립트(`scripts/`), 테스트 스위트(`tests/`), 프로젝트 설정 파일을 누락 없이 수록 장에 1:1로 매핑합니다.

| 디렉터리 / 파일 | 포함 클래스·함수 및 핵심 심볼 | 담당 기능 | 수록 장 |
| :--- | :--- | :--- | :---: |
| `citeguard/__init__.py` | `__version__` | 패키지 메타데이터 및 버전(`"0.1.0"`) 노출 | [4장](#ch4-api-cli-and-eval-harness) |
| `citeguard/db.py` | `Base`, `build_engine`, `DatabaseManager` | SQLite `check_same_thread=False` 엔진 구성 및 `expire_on_commit=False` 트랜잭션 세션 관리 | [1장](#ch1-incremental-chunk-sync) |
| `citeguard/models.py` | `utc_now`, `DocumentSource`, `DocumentChunk`, `SyncAuditLog`, `QueryAuditLog` | 문서 메타데이터, `(document_id, chunk_hash)` 복합 유니크 원장, 동기화·질의 감사 로그 테이블 | [1장](#ch1-incremental-chunk-sync), [4장](#ch4-api-cli-and-eval-harness) |
| `citeguard/schemas.py` | `SourceGrade`, `GroundingStatus`, `ViolationType`, `DocumentSyncRequest/Response`, `MetadataFilter`, `SearchRequest/Response`, `RetrievedChunkItem`, `CitationItem`, `LLMRawCitation`, `LLMRawOutput`, `AskRequest/Response`, `EvalCase/Request/ComparisonMetrics` | API 입출력 경계 검증 및 LLM 비정형 출력(`LLMRawOutput`)과 검증 응답(`AskResponse`) 계약 분리 | [3장](#ch3-grounding-verifier-fallback), [4장](#ch4-api-cli-and-eval-harness) |
| `citeguard/scraper.py` | `NOISE_TAGS_RE`, `html_to_markdown`, `LiveDocumentScraper` | HTML 노이즈 태그 제거, `markdownify` ATX 제목·표 보존 변환 및 비동기 HTTP 수집 | [1장](#ch1-incremental-chunk-sync) |
| `citeguard/chunker.py` | `HEADING_RE`, `CLAUSE_RE`, `TOKEN_RE`, `ParsedChunk`, `normalize_whitespace`, `compute_sha256`, `extract_clause_code`, `tokenize_for_bm25`, `BreadcrumbChunker` | 상위 조항 계층 스택 유지, 표 원자성 보존 청킹, `SHA-256`·`UUIDv5` 생성, `Kiwi` 한국어 조사 분리 | [1장](#ch1-incremental-chunk-sync), [2장](#ch2-hybrid-rrf-retrieval) |
| `citeguard/ollama_client.py` | `EmbedderProtocol`, `ChatGeneratorProtocol`, `OllamaEmbedder`, `SYSTEM_PROMPT`, `OllamaChatGenerator` | `tenacity` 지수 백오프 재시도 기반 `/api/embed` 배치 임베딩 및 `/api/chat` JSON 스키마 생성 | [1장](#ch1-incremental-chunk-sync), [3장](#ch3-grounding-verifier-fallback) |
| `citeguard/qdrant_store.py` | `GRADE_ALLOWED_MAP`, `QdrantPoint`, `QdrantScoredHit`, `InMemoryQdrantTransport`, `QdrantVectorStore` | `AsyncQdrantClient` 래퍼, 코사인 컬렉션 초기화, 등급·카테고리 페이로드 필터 검색, 업서트·삭제 | [1장](#ch1-incremental-chunk-sync), [2장](#ch2-hybrid-rrf-retrieval) |
| `citeguard/indexer.py` | `IncrementalSyncEngine` | `unchanged`/`stale`/`new` 해시 집합 차분, 선택적 임베딩, 구버전 Qdrant 포인트 소거 및 감사 기록 | [1장](#ch1-incremental-chunk-sync) |
| `citeguard/retriever.py` | `HybridRRFRetriever` | SQLite 사전 필터링, Qdrant Dense + `BM25Okapi` 순위 산출, `RRF(k=60)` 점수 융합 및 정렬 | [2장](#ch2-hybrid-rrf-retrieval) |
| `citeguard/grounding.py` | `NUMERIC_TOKEN_RE`, `SENTENCE_SPLIT_RE`, `extract_normalized_numbers`, `normalize_for_span_match`, `build_extractive_fallback`, `GroundingVerifier` | 인용 존재·청크 ID 실존·원문 스팬 포함·숫자 단어 경계 검증 및 `FALLBACK_EXTRACTIVE` 발췌 교정 | [3장](#ch3-grounding-verifier-fallback) |
| `citeguard/eval.py` | `_find_matching_rank`, `RAGEvaluator` | `hybrid`/`dense_only`/`bm25_only` 3모드 `Recall@K`·`MRR` 및 `grounding_pass_rate` 산출 | [4장](#ch4-api-cli-and-eval-harness) |
| `citeguard/api.py` | `create_app` | DI 기반 FastAPI 앱 팩토리, `/healthz`, `/v1/{documents/sync,search,ask,eval}`, Prometheus `/metrics` | [4장](#ch4-api-cli-and-eval-harness) |
| `citeguard/cli.py` | `app`, `serve`, `sync`, `ask`, `main` | Typer 기반 CLI 진입점 및 비동기 동기화·질의 명령 실행 | [4장](#ch4-api-cli-and-eval-harness) |
| `scripts/init_ollama.sh` | `docker exec citeguard-ollama ollama pull ...` | 로컬 Ollama 컨테이너에 `all-minilm`·`qwen2.5:0.5b` 모델 적재 | [1장](#ch1-incremental-chunk-sync) |
| `tests/test_models_schemas.py` | `test_document_and_chunk_unique_hash_constraint`, `test_schema_validation_bounds` | `(document_id, chunk_hash)` 유니크 제약 `IntegrityError` 및 Pydantic 범위 검증 | [1장](#ch1-incremental-chunk-sync), [4장](#ch4-api-cli-and-eval-harness) |
| `tests/test_scraper_chunker.py` | `test_live_scraper_strips_noise_and_converts_html_table`, `test_breadcrumb_chunker_preserves_hierarchy_and_clause_code`, `test_bm25_tokenizer_strips_korean_particles` | HTML 노이즈 제거·표 변환, 계층 프리픽스·조항 코드·결정론적 해시, 조사 분리 검증 | [1장](#ch1-incremental-chunk-sync), [2장](#ch2-hybrid-rrf-retrieval) |
| `tests/test_incremental_qdrant_ollama.py` | `test_incremental_sync_skips_unchanged_and_purges_stale_qdrant_points` | 재동기화 0-임베딩 스킵, 개정 시 변경분만 임베딩 및 구버전 포인트 소거, Qdrant 필터 검증 | [1장](#ch1-incremental-chunk-sync) |
| `tests/test_hybrid_rrf_retriever.py` | `test_hybrid_rrf_outperforms_dense_only_on_exact_clause_and_bm25_on_paraphrase` | 조항 번호(`제18조의2`)·코드 질의와 어휘 중첩 0 패러프레이즈 질의의 RRF 상호 보완 검증 | [2장](#ch2-hybrid-rrf-retrieval) |
| `tests/test_grounding_verifier.py` | `test_grounding_verifier_passes_valid_numbers_and_quote`, `test_grounding_verifier_blocks_numeric_hallucination_from_small_llm`, `test_grounding_verifier_blocks_unknown_chunk_id_and_fabricated_quote` | 정상 인용 통과, `"7일"→"14일"` 숫자 환각 차단, 미존재 ID 및 날조 인용구 차단 검증 | [3장](#ch3-grounding-verifier-fallback) |
| `tests/test_api_and_eval.py` | `test_fastapi_end_to_end_sync_search_ask_eval_and_metrics`, `test_fastapi_ask_intercepts_hallucinating_llm` | `ASGITransport` E2E 파이프라인(`sync→search→ask→eval→metrics`) 및 환각 인터셉트 검증 | [4장](#ch4-api-cli-and-eval-harness) |
| `pyproject.toml`, `docker-compose.yml`, `Makefile` | 의존성·린트/타입체크 설정, Qdrant·Ollama 컨테이너 정의 | Python 3.12+, `ruff`/`mypy(strict)`/`pytest(asyncio_mode=auto)` 게이트 및 로컬 스택 기동 | [1장](#ch1-incremental-chunk-sync), [4장](#ch4-api-cli-and-eval-harness) |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`citeguard/models.py`에 정의된 4개 테이블(`DocumentSource`, `DocumentChunk`, `SyncAuditLog`, `QueryAuditLog`)과 `citeguard/grounding.py`의 검증 상태 전이는 다섯 가지 핵심 불변식을 강제합니다.

```mermaid
stateDiagram-v2
  [*] --> NoContext: retrieved_chunks == []
  NoContext --> ABSTAINED: violation = INSUFFICIENT_CONTEXT

  [*] --> Retrieved: retrieved_chunks 존재 (Top-K)
  Retrieved --> LLMCalled: OllamaChatGenerator.generate_grounded
  LLMCalled --> FALLBACK_EXTRACTIVE: 네트워크/파싱 예외 (EMPTY_CITATIONS)
  LLMCalled --> ABSTAINED: llm_out.abstained == True (NONE)
  LLMCalled --> GuardCheck: llm_out.abstained == False

  GuardCheck --> FALLBACK_EXTRACTIVE: citations 비어 있음 (EMPTY_CITATIONS)
  GuardCheck --> FALLBACK_EXTRACTIVE: chunk_uid 미존재 (UNKNOWN_CHUNK_ID)
  GuardCheck --> FALLBACK_EXTRACTIVE: quote 원문 미포함 (UNVERIFIED_QUOTE_SPAN)
  GuardCheck --> FALLBACK_EXTRACTIVE: answer 숫자 집합 초과 (NUMERIC_HALLUCINATION)
  GuardCheck --> GROUNDED: 전 가드 통과 (NONE)
```

1. **원장-벡터 1:1 결정론적 결합 불변식:** 모든 활성 `DocumentChunk`는 `chunk_hash = SHA-256(f"{breadcrumb}\n{norm_body}")`와 `qdrant_point_id = uuid5(NAMESPACE_URL, f"citeguard:{doc_key}:{chunk_hash}")`를 가집니다. 동일 문서 내 `(document_id, chunk_hash)` 중복은 `uq_doc_chunk_hash` 제약이 차단하며, 개정 시 `existing - incoming` 차집합에 속한 포인트는 DB 행 삭제와 함께 Qdrant에서도 제거됩니다.
2. **원문(`raw_content`)과 검색 문맥(`indexed_text`) 분리 불변식:** 임베딩과 BM25 토큰화에는 상위 계층 경로를 붙인 `indexed_text = f"[{breadcrumb}]\n{norm_body}"`를 사용하지만, 인용 스팬 대조와 사용자 반환 인용에는 프리픽스가 섞이지 않은 순수 `raw_content`를 유지합니다.
3. **등급 단조 필터링 불변식:** `MetadataFilter.min_source_grade`는 `GRADE_ALLOWED_MAP`(`A→["A"]`, `B→["A","B"]`, `C→["A","B","C"]`)으로 매핑되어 지정 등급 이상만 SQLite 후보 조회와 Qdrant `MatchAny` 필터를 동시에 통과합니다.
4. **LLM 출력과 서버 메타데이터 권한 분리 불변식:** 로컬 LLM은 `chunk_uid`와 `quote`만 포함된 `LLMRawOutput`만 반환하며, 최종 `CitationItem`의 `breadcrumb`, `source_url`, `source_grade`, `effective_date`는 서버가 검증된 `RetrievedChunkItem`에서 직접 주입합니다.
5. **무결성 실패 시 비파괴 폴백 및 감사 영속화 불변식:** `GroundingVerifier`의 어떤 가드라도 실패하거나 LLM 호출 예외가 발생하면 HTTP 500이나 거짓 답변을 내보내지 않고 1순위 청크 원문 발췌(`FALLBACK_EXTRACTIVE`)를 반환하며, 모든 질의 결과는 `QueryAuditLog`에 기록됩니다.

---

<a id="ch1-incremental-chunk-sync"></a>
## 1장. HTML 표 보존 변환, 상위 경로 프리픽스 청킹 및 SHA-256 증분 동기화·소거

### 1.1 문제 정의와 기저 런타임·시스템 원리

웹 약관·운송 규정 문서는 HTML `<nav>`, `<script>`, `<footer>` 같은 탐색 노이즈와 요금·수수료 조건이 담긴 `<table>` 구조, 그리고 `장 > 절 > 조항`으로 중첩된 계층 구조를 동시에 가집니다. 이 입력을 일반 RAG 튜토리얼처럼 고정 크기 문자 분할과 단순 `upsert`로 처리하면 세 가지 물리적 결함이 발생합니다.

- **표·제목 단절로 인한 검색 적합도 붕괴:** `<table>` 행들이 서로 다른 청크로 잘리면 `직통열차 | 출발 전 | 무료 (0원)`이라는 헤더-셀 대응이 소실됩니다. 또한 본문이 `"제1항에 따라 7일 이내에..."`처럼 상위 조항명을 생략하고 작성된 경우, 청크 자체에 상위 제목 경로가 없으면 임베딩 벡터와 BM25 토큰이 어떤 권리/의무 조항인지 식별하지 못합니다.
- **무작위 UUID(`uuid4`) 재적재와 부분 개정 시 고아 벡터 잔류:** 청크 ID를 매번 `uuid4()`로 생성하면 동일 문서를 재동기화할 때 중복 포인트가 쌓여 Top-K 검색 슬롯을 같은 문단이 독점합니다. 반대로 기존 포인트를 지우지 않은 채 개정 문단만 추가하면 폐지된 구버전 조항(예: 구 `"7일"` 규정과 신 `"14일"` 특약)이 Qdrant 컬렉션에 공존합니다.
- **SQLite 스레드 경계와 ORM 세션 분리 오류:** FastAPI 비동기 서버와 CLI/테스트가 SQLite를 공유할 때 기본 `check_same_thread=True` 설정은 다른 워커 스레드에서 커넥션을 재사용하는 순간 `ProgrammingError`를 유발합니다. 또한 `sessionmaker` 기본값(`expire_on_commit=True`)은 `with db_mgr.session()` 블록 종료 후 커밋된 ORM 객체 속성을 읽을 때 `DetachedInstanceError`를 일으킵니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `NOISE_TAGS_RE` 선제거 + `markdownify` 표 보존 변환 (`citeguard/scraper.py`)**

초기 구현에서는 표준 라이브러리 `HTMLParser`를 상속한 수동 태그 스택 파서(`PolicyHTMLParser`)를 두었으나, 깨진 태그와 중첩 요소 처리 유지보수 부담이 커 `NOISE_TAGS_RE`와 `markdownify` 조합으로 치환했습니다. `html_to_markdown`은 HTML 태그 흔적이 전혀 없는 순수 마크다운 입력을 불필요하게 변형하지 않도록 태그 존재 여부를 먼저 확인한 뒤, 노이즈 태그(`<script>`, `<style>`, `<nav>`, `<footer>`, `<noscript>`, `svg`, `iframe`)를 정규식으로 비우고 `heading_style="ATX"`로 변환해 `<table>`을 마크다운 파이프 표로 보존합니다.

```python
# citeguard/scraper.py:8-27
NOISE_TAGS_RE = re.compile(
    r"<(script|style|nav|footer|noscript|svg|iframe)\b[\s\S]*?</\1>",
    re.IGNORECASE,
)


def html_to_markdown(raw_html: str) -> str:
    """Converts HTML to Markdown, stripping noise tags and preserving headings and tables."""
    if (
        "<html" not in raw_html.lower()
        and "<body" not in raw_html.lower()
        and "<h" not in raw_html.lower()
        and "<table" not in raw_html.lower()
        and "<p" not in raw_html.lower()
    ):
        return raw_html.strip()
    cleaned = NOISE_TAGS_RE.sub("", raw_html)
    md = markdownify.markdownify(cleaned, heading_style="ATX")
    return re.sub(r"\n{3,}", "\n\n", md).strip()
```

**2) 계층 스택(`heading_stack`), 표 원자적 묶음, `SHA-256`·`UUIDv5` 결정론적 청킹 (`citeguard/chunker.py`)**

단순 문자 분할기(예: `RecursiveCharacterTextSplitter`)만 쓰면 제목 계층과 표 경계가 무너집니다. `BreadcrumbChunker`는 `_split_into_semantic_blocks`에서 마크다운 표 행(`|`로 시작해 `|`로 끝나는 연속 줄)을 단일 블록으로 묶고, `_pack_paragraphs`에서 `not is_table_row` 조건을 두어 표가 `max_chunk_chars`를 넘더라도 행 중간에서 절단되지 않게 고정합니다. 모든 청크 해시는 본문 단독이 아니라 `f"{breadcrumb}\n{norm_body}"`의 `SHA-256`으로 계산해, 본문이 같더라도 상위 조항 제목이 변경되면 재임베딩 대상이 되도록 강제했습니다.

```python
# citeguard/chunker.py:82-154 (BreadcrumbChunker.chunk_document 발췌)
def chunk_document(self, doc_key: str, doc_title: str, markdown_text: str) -> list[ParsedChunk]:
    # ... heading_stack · section_buffers 누적 이후 ...
    chunks: list[ParsedChunk] = []
    seen_hashes: set[str] = set()
    for breadcrumb, raw_body in section_buffers:
        norm_body = normalize_whitespace(raw_body)
        if not norm_body:
            continue
        chunk_hash = compute_sha256(f"{breadcrumb}\n{norm_body}")
        if chunk_hash in seen_hashes:
            continue
        seen_hashes.add(chunk_hash)

        idx = len(chunks)
        point_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"citeguard:{doc_key}:{chunk_hash}"))
        chunk_uid = f"{doc_key}:{chunk_hash[:12]}"
        indexed_text = f"[{breadcrumb}]\n{norm_body}"
        clause_code = extract_clause_code(breadcrumb, norm_body)
        tokens = tokenize_for_bm25(indexed_text)

        chunks.append(
            ParsedChunk(
                chunk_uid=chunk_uid,
                qdrant_point_id=point_uuid,
                chunk_index=idx,
                breadcrumb=breadcrumb,
                clause_code=clause_code,
                raw_content=norm_body,
                indexed_text=indexed_text,
                chunk_hash=chunk_hash,
                tokens=tokens,
            )
        )
    return chunks
```

**3) 관계형 청크 원장(`db.py`, `models.py`) + 해시 집합 차분 및 `tenacity` 배치 동기화 (`indexer.py`, `qdrant_store.py`, `ollama_client.py`)**

문서 개정 시 `doc_key` 전체 포인트를 삭제하고 재적재하는 대안을 기각하고, `DocumentChunk` 원장에 `(document_id, chunk_hash)` 복합 유니크 제약(`uq_doc_chunk_hash`)과 `qdrant_point_id`를 영속화했습니다. `IncrementalSyncEngine.sync_document`는 기존 해시 집합(`existing_by_hash`)과 신규 해시 집합(`incoming_by_hash`)의 교집합·차집합을 계산해:
- `unchanged_hashes` (`existing & incoming`): 임베딩 API 호출 없이 `chunk_index`와 메타데이터만 갱신(`skipped_chunks`)합니다.
- `stale_hashes` (`existing - incoming`): SQLite 행 삭제와 동시에 `qdrant.delete_points(stale_point_ids)`로 구버전 벡터를 소거(`purged_chunks`)합니다.
- `new_chunks` (`incoming - existing`): `OllamaEmbedder.embed_batch`를 1회 배치 호출(`tenacity` 3회 지수 백오프 재시도)해 `QdrantVectorStore.upsert_points`로 적재(`added_chunks`)합니다.

```python
# citeguard/indexer.py:31-104 (IncrementalSyncEngine.sync_document 발췌)
async def sync_document(self, req: DocumentSyncRequest) -> DocumentSyncResponse:
    with self.db_manager.session() as session:
        existing_by_hash = {row.chunk_hash: row for row in existing_rows}

        unchanged_hashes = set(existing_by_hash.keys()) & set(incoming_by_hash.keys())
        stale_hashes = set(existing_by_hash.keys()) - set(incoming_by_hash.keys())
        new_chunks = [
            ch for ch in incoming_chunks if ch.chunk_hash not in existing_by_hash
        ]

        stale_point_ids = [existing_by_hash[h].qdrant_point_id for h in stale_hashes]
        for h in stale_hashes:
            session.delete(existing_by_hash[h])

        # Update chunk_index or metadata on unchanged chunks if order shifted
        for h in unchanged_hashes:
            row = existing_by_hash[h]
            inc = incoming_by_hash[h]
            row.chunk_index = inc.chunk_index
            row.category = req.category
            row.language = req.language
            row.source_grade = req.source_grade
            row.effective_date = req.effective_date
            row.source_url = req.source_url

        embed_calls = 0
        vectors: list[list[float]] = []
        if new_chunks:
            vectors = await self.embedder.embed_batch([c.indexed_text for c in new_chunks])
            embed_calls = 1
```

SQLite 엔진과 세션 경계는 `citeguard/db.py`에서 `check_same_thread=False`와 `expire_on_commit=False`를 명시해 스레드 전환 및 커밋 후 속성 접근 안전성을 보장하며([스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies)), `citeguard/qdrant_store.py`는 `AsyncQdrantClient(location=":memory:")`와 `InMemoryQdrantTransport`를 병행 지원해 Docker Qdrant 데몬 없이도 동일한 필터·업서트·삭제 계약을 테스트합니다.

### 1.3 표준 라이브러리 기반 결정론적 검증 구현

아래 코드는 외부 패키지 없이 Python 3.12 표준 라이브러리(`html.parser`, `hashlib`, `uuid`, `sqlite3`, `re`, `dataclasses`)만으로 HTML 표 보존 마크다운 변환, 계층 프리픽스 청킹, `SHA-256` 해시 차분 기반 증분 임베딩 스킵(`skipped_chunks`) 및 폐지 문단 소거(`purged_chunks`)를 재현합니다.

```python
from __future__ import annotations

import hashlib
import re
import sqlite3
import uuid
from dataclasses import dataclass
from html.parser import HTMLParser

HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
CLAUSE_RE = re.compile(r"(제\s*\d+\s*조(?:의\s*\d+)?|Article\s+\d+(?:\.\d+)?)", re.IGNORECASE)
NOISE_RE = re.compile(r"<(script|style|nav|footer)\b[\s\S]*?</\1>", re.IGNORECASE)


class StdlibTableMarkdownParser(HTMLParser):
    """노이즈 태그 제거 후 제목(h1~h4), 문단, <table>을 마크다운으로 변환합니다."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._lines: list[str] = []
        self._buf: list[str] = []
        self._heading_level = 0
        self._in_table = False
        self._table_rows: list[list[str]] = []
        self._cur_row: list[str] = []
        self._in_cell = False
        self._cell_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in {"h1", "h2", "h3", "h4"}:
            self._flush_buf()
            self._heading_level = int(t[1])
        elif t == "p":
            self._flush_buf()
        elif t == "table":
            self._flush_buf()
            self._in_table = True
            self._table_rows = []
        elif t == "tr" and self._in_table:
            self._cur_row = []
        elif t in {"th", "td"} and self._in_table:
            self._in_cell = True
            self._cell_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"h1", "h2", "h3", "h4"}:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self._buf.clear()
            if text:
                self._lines.append(f"{'#' * self._heading_level} {text}")
            self._heading_level = 0
        elif t == "p":
            self._flush_buf()
        elif t in {"th", "td"} and self._in_cell:
            self._cur_row.append(re.sub(r"\s+", " ", "".join(self._cell_buf)).strip())
            self._in_cell = False
        elif t == "tr" and self._in_table and self._cur_row:
            self._table_rows.append(self._cur_row)
            self._cur_row = []
        elif t == "table" and self._in_table:
            self._flush_table()
            self._in_table = False

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell_buf.append(data)
        else:
            self._buf.append(data)

    def _flush_buf(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        self._buf.clear()
        if text:
            self._lines.append(text)

    def _flush_table(self) -> None:
        if not self._table_rows:
            return
        cols = max(len(r) for r in self._table_rows)
        md_rows: list[str] = []
        for idx, row in enumerate(self._table_rows):
            padded = row + [""] * (cols - len(row))
            md_rows.append("| " + " | ".join(padded) + " |")
            if idx == 0:
                md_rows.append("| " + " | ".join(["---"] * cols) + " |")
        self._lines.append("\n".join(md_rows))

    def render(self) -> str:
        self._flush_buf()
        return "\n\n".join(self._lines).strip()


def html_to_markdown_stdlib(raw: str) -> str:
    if not any(tag in raw.lower() for tag in ("<html", "<body", "<h", "<table", "<p")):
        return raw.strip()
    parser = StdlibTableMarkdownParser()
    parser.feed(NOISE_RE.sub("", raw))
    parser.close()
    return parser.render()


@dataclass(frozen=True)
class StdlibChunk:
    chunk_uid: str
    point_id: str
    chunk_index: int
    breadcrumb: str
    clause_code: str | None
    raw_content: str
    indexed_text: str
    chunk_hash: str


class StdlibBreadcrumbChunker:
    def __init__(self, max_chunk_chars: int = 480) -> None:
        self.max_chunk_chars = max_chunk_chars

    def chunk_document(self, doc_key: str, doc_title: str, markdown: str) -> list[StdlibChunk]:
        heading_stack: dict[int, str] = {0: doc_title.strip()}
        blocks = self._split_blocks(markdown.strip())
        sections: list[tuple[str, str]] = []
        paras: list[str] = []

        def cur_crumb() -> str:
            ordered = [heading_stack[k] for k in sorted(heading_stack)]
            deduped: list[str] = []
            for item in ordered:
                if not deduped or deduped[-1] != item:
                    deduped.append(item)
            return " > ".join(deduped)

        def flush_section(crumb: str) -> None:
            if not paras:
                return
            combined = "\n".join(paras).strip()
            paras.clear()
            if combined:
                sections.extend(self._pack(crumb, combined))

        for block in blocks:
            m = HEADING_RE.match(block)
            if m and "\n" not in block:
                flush_section(cur_crumb())
                lvl = len(m.group(1))
                for k in [lv for lv in list(heading_stack) if lv >= lvl]:
                    del heading_stack[k]
                heading_stack[lvl] = m.group(2).strip()
            else:
                paras.append(block)
        flush_section(cur_crumb())

        chunks: list[StdlibChunk] = []
        seen: set[str] = set()
        for crumb, body in sections:
            norm = "\n".join(
                re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines() if ln.strip()
            )
            if not norm:
                continue
            chash = hashlib.sha256(f"{crumb}\n{norm}".encode("utf-8")).hexdigest()
            if chash in seen:
                continue
            seen.add(chash)
            cm = CLAUSE_RE.search(crumb) or CLAUSE_RE.search(norm)
            clause = re.sub(r"\s+", "", cm.group(1)) if cm else None
            chunks.append(
                StdlibChunk(
                    chunk_uid=f"{doc_key}:{chash[:12]}",
                    point_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"citeguard:{doc_key}:{chash}")),
                    chunk_index=len(chunks),
                    breadcrumb=crumb,
                    clause_code=clause,
                    raw_content=norm,
                    indexed_text=f"[{crumb}]\n{norm}",
                    chunk_hash=chash,
                )
            )
        return chunks

    def _split_blocks(self, text: str) -> list[str]:
        blocks, tbl, para = [], [], []
        for ln in (r.strip() for r in text.splitlines()):
            if not ln:
                if tbl:
                    blocks.append("\n".join(tbl))
                    tbl.clear()
                if para:
                    blocks.append("\n".join(para))
                    para.clear()
            elif HEADING_RE.match(ln):
                if tbl:
                    blocks.append("\n".join(tbl))
                    tbl.clear()
                if para:
                    blocks.append("\n".join(para))
                    para.clear()
                blocks.append(ln)
            elif ln.startswith("|") and ln.endswith("|"):
                if para:
                    blocks.append("\n".join(para))
                    para.clear()
                tbl.append(ln)
            else:
                if tbl:
                    blocks.append("\n".join(tbl))
                    tbl.clear()
                para.append(ln)
        if tbl:
            blocks.append("\n".join(tbl))
        if para:
            blocks.append("\n".join(para))
        return blocks

    def _pack(self, crumb: str, body: str) -> list[tuple[str, str]]:
        out, buf, blen = [], [], 0
        for p in (x.strip() for x in body.split("\n") if x.strip()):
            is_row = p.startswith("|") and p.endswith("|")
            if buf and blen + len(p) + 1 > self.max_chunk_chars and not is_row:
                out.append((crumb, "\n".join(buf)))
                buf, blen = [p], len(p)
            else:
                buf.append(p)
                blen += len(p) + 1
        if buf:
            out.append((crumb, "\n".join(buf)))
        return out


class StdlibIncrementalLedger:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            """CREATE TABLE chunks (
                doc_key TEXT NOT NULL,
                chunk_hash TEXT NOT NULL,
                point_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                raw_content TEXT NOT NULL,
                PRIMARY KEY (doc_key, chunk_hash)
            )"""
        )
        self.vector_store: dict[str, dict[str, object]] = {}
        self.embed_batches: list[list[str]] = []

    def sync(self, doc_key: str, title: str, raw_content: str, max_chunk_chars: int = 120) -> dict[str, int]:
        md = html_to_markdown_stdlib(raw_content)
        incoming = StdlibBreadcrumbChunker(max_chunk_chars=max_chunk_chars).chunk_document(
            doc_key, title, md
        )
        inc_map = {c.chunk_hash: c for c in incoming}
        rows = self.conn.execute(
            "SELECT chunk_hash, point_id FROM chunks WHERE doc_key = ?", (doc_key,)
        ).fetchall()
        ext_map = {r[0]: r[1] for r in rows}

        unchanged = set(ext_map) & set(inc_map)
        stale = set(ext_map) - set(inc_map)
        new_chunks = [c for c in incoming if c.chunk_hash not in ext_map]

        for h in stale:
            self.conn.execute("DELETE FROM chunks WHERE doc_key = ? AND chunk_hash = ?", (doc_key, h))
            self.vector_store.pop(ext_map[h], None)

        for h in unchanged:
            self.conn.execute(
                "UPDATE chunks SET chunk_index = ? WHERE doc_key = ? AND chunk_hash = ?",
                (inc_map[h].chunk_index, doc_key, h),
            )

        if new_chunks:
            self.embed_batches.append([c.indexed_text for c in new_chunks])
            for c in new_chunks:
                self.conn.execute(
                    "INSERT INTO chunks VALUES (?, ?, ?, ?, ?)",
                    (doc_key, c.chunk_hash, c.point_id, c.chunk_index, c.raw_content),
                )
                self.vector_store[c.point_id] = {
                    "chunk_uid": c.chunk_uid,
                    "breadcrumb": c.breadcrumb,
                    "raw_content": c.raw_content,
                }
        self.conn.commit()
        return {
            "total": len(incoming),
            "added": len(new_chunks),
            "skipped": len(unchanged),
            "purged": len(stale),
            "embed_calls": 1 if new_chunks else 0,
        }


if __name__ == "__main__":
    html_sample = """
    <html><head><script>ads()</script></head><body>
      <nav>메뉴</nav>
      <h1>공항철도 운송약관</h1>
      <h2>제12조 환불 수수료</h2>
      <p>출발 시각 기준 차등 부과됩니다.</p>
      <table>
        <tr><th>열차</th><th>시점</th><th>수수료</th></tr>
        <tr><td>직통열차</td><td>출발 전</td><td>무료 (0원)</td></tr>
        <tr><td>직통열차</td><td>출발 후</td><td>환불 불가</td></tr>
      </table>
      <footer>Copyright</footer>
    </body></html>
    """
    md_out = html_to_markdown_stdlib(html_sample)
    assert "ads()" not in md_out and "메뉴" not in md_out and "Copyright" not in md_out
    assert "| 직통열차 | 출발 전 | 무료 (0원) |" in md_out

    chunks = StdlibBreadcrumbChunker(max_chunk_chars=25).chunk_document("arex", "공항철도 운송약관", md_out)
    table_chunks = [c for c in chunks if "| 직통열차 |" in c.raw_content]
    assert len(table_chunks) == 1  # max_chunk_chars=25여도 표 행이 분리되지 않음
    assert table_chunks[0].clause_code == "제12조"
    assert table_chunks[0].indexed_text.startswith("[공항철도 운송약관 > 제12조 환불 수수료]")

    ledger = StdlibIncrementalLedger()
    v1 = (
        "# 전자상거래 표준약관\n\n"
        "## 제17조 (청약철회)\n7일 이내 청약철회가 가능합니다.\n\n"
        "## 제18조 (환급)\n3영업일 이내 환급합니다.\n\n"
        "## 제19조 (특례)\n한시 무료 반품 쿠폰 지급.\n"
    )
    r1 = ledger.sync("ftc", "전자상거래 표준약관", v1)
    assert r1 == {"total": 3, "added": 3, "skipped": 0, "purged": 0, "embed_calls": 1}

    # 동일 문서 재동기화 -> 임베딩 호출 0회, 전체 스킵
    r2 = ledger.sync("ftc", "전자상거래 표준약관", v1)
    assert r2 == {"total": 3, "added": 0, "skipped": 3, "purged": 0, "embed_calls": 0}

    # 제17조 수정 + 제18조 유지 + 제19조 폐지
    v2 = (
        "# 전자상거래 표준약관\n\n"
        "## 제17조 (청약철회)\n14일 이내 청약철회가 가능합니다.\n\n"
        "## 제18조 (환급)\n3영업일 이내 환급합니다.\n"
    )
    r3 = ledger.sync("ftc", "전자상거래 표준약관", v2)
    assert r3 == {"total": 2, "added": 1, "skipped": 1, "purged": 2, "embed_calls": 1}
    assert len(ledger.vector_store) == 2
    stored_text = " ".join(str(v["raw_content"]) for v in ledger.vector_store.values())
    assert "14일 이내" in stored_text and "3영업일 이내" in stored_text
    assert "7일 이내" not in stored_text and "한시 무료 반품" not in stored_text
    print("CH1_OK", r1, r2, r3)
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `chunk_hash`를 계산할 때 본문(`norm_body`)만 해싱하지 않고 `breadcrumb`까지 결합하는 이유는 무엇입니까?**
>   **A.** `citeguard/chunker.py:129`에서 `compute_sha256(f"{breadcrumb}\n{norm_body}")`를 사용합니다. `"7일 이내 신청할 수 있습니다."`라는 동일한 문장이라도 상위 제목이 `제17조 청약철회`에서 `제21조 교환 특례`로 바뀌면 `indexed_text`의 의미와 법적 적용 범위가 달라지므로, 해시를 다르게 산출해 재임베딩과 Qdrant 교체를 강제하기 위해서입니다.
> - **Q. Qdrant 포인트 ID를 무작위 `uuid4()` 대신 `uuid5`로 생성하는 이유는 무엇입니까?**
>   **A.** `citeguard/chunker.py:135`에서 `uuid.uuid5(uuid.NAMESPACE_URL, f"citeguard:{doc_key}:{chunk_hash}")`를 사용해 결정론적 UUID를 생성합니다. 네트워크 재시도나 동일 문서 재적재 시 같은 문서·같은 해시 청크가 항상 동일한 `point_id`를 가지므로 Qdrant `upsert`가 멱등하게 덮어써 중복 적재가 발생하지 않습니다.
> - **Q. HTML 전처리에서 `NOISE_TAGS_RE`와 `markdownify`를 함께 쓰는 이유는 무엇입니까?**
>   **A.** `markdownify`만 호출하면 `<script>`나 `<nav>` 안의 링크 텍스트가 마크다운 본문에 섞여 청크를 오염시킵니다. `NOISE_TAGS_RE`로 불필요한 블록 태그를 먼저 제거한 뒤 `markdownify(..., heading_style="ATX")`를 호출해야 헤더와 `<table>` 구조만 남길 수 있습니다.

**운영 한계:**
- `IncrementalSyncEngine.sync_document`는 하나의 `with self.db_manager.session()` 블록 안에서 SQLite 세션 갱신, `qdrant.delete_points`, `qdrant.upsert_points`를 순차 실행합니다. 만약 `delete_points`가 성공한 직후 `upsert_points`에서 Qdrant 장애가 발생하면 SQLite 트랜잭션은 롤백되지만 Qdrant에서 삭제된 구버전 포인트는 복구되지 않으므로, 장애 후 동일 문서의 `sync_document`를 1회 재실행해 원장 기준으로 정합성을 맞춰야 합니다.
- `unchanged_hashes` 분기(`citeguard/indexer.py:86-94`)는 SQLite의 `category`, `language`, `source_grade`, `effective_date`, `source_url`을 갱신하지만 본문 해시가 같으면 Qdrant 포인트 페이로드는 재업서트하지 않습니다. 따라서 본문 변경 없이 문서의 `category`나 `source_grade`만 바꾼 경우에는 Qdrant 측 페이로드 필터와 불일치가 생길 수 있습니다.

---

<a id="ch2-hybrid-rrf-retrieval"></a>
## 2장. 한국어 조사 분리 BM25와 밀집 벡터 코사인 검색의 RRF(k=60) 결합

### 2.1 문제 정의와 기저 런타임·시스템 원리

약관·운송 규정 검색에서는 두 가지 상반된 질의 패턴이 동시에 들어옵니다.
- **정확한 조항 번호·식별 코드 질의:** `"제18조의2 FTC-DELAY-15 기준"`처럼 조항 번호나 코드명이 포함된 질의입니다. 경량 밀집 임베딩(`all-minilm`)은 `"제17조 (청약철회 기간)"`과 `"제18조의2 (대금환급 지연이자)"`를 모두 "환불/전자상거래 약관" 영역의 인접 벡터로 투영하기 때문에 코사인 유사도만으로 조항 번호 차이를 구분하지 못합니다.
- **동의어·구어체 패러프레이즈 질의:** `"마음이 바뀌어 물건을 물리고 싶을 때"`처럼 원문(`"청약철회"`)과 어휘 교집합이 0인 질의입니다. BM25 어휘 검색은 토큰 일치가 없으면 점수가 `0.0`이 되어 후보를 전혀 찾지 못합니다.

여기에 한국어 교착어 특성이 겹칩니다. 원문에 `"청약철회를"`, `"청약철회가"`, `"7일 이내에"`처럼 어절 끝에 조사(`를`, `가`, `에`)가 결합되면 단순 공백·정규식 토큰화만으로는 질의어 `"청약철회"`와 매칭되지 않습니다. 또한 Dense 코사인 점수(`[0, 1]`)와 Okapi BM25 점수(`[0, +∞)`)는 분포와 상한이 전혀 달라 원점수를 직접 가중합하면 특정 희소 토큰의 BM25 점수가 전체 순위를 독점합니다([AI · LLM 학습/서빙 · 에이전트 시스템](../cs/systems/06-ai-systems.md#hybrid-rag-bm25-dense-rrf)).

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `kiwipiepy.Kiwi` 역순 조사 절단과 최소 어간 길이 하한 (`citeguard/chunker.py`)**

초기 구현의 고정 조사 튜플(`KO_PARTICLES`) 대신 `kiwipiepy.Kiwi` 형태소 분석기를 싱글턴(`_get_kiwi()`)으로 적재하고, 어절 뒤에서부터 품사 태그가 조사(`m.tag.startswith("J")`)인 형태소의 길이만 누적해 원형 토큰과 조사 분리 어간을 **함께** 색인합니다. 이때 `"때에"`처럼 조사를 떼고 남은 어간이 1글자(`"때"`)가 되는 경우를 막기 위해 `len(tok) >= 3` 및 `len(stem) >= 2` 하한을 두었습니다. 또한 `TOKEN_RE`는 `[가-힣A-Za-z0-9]+(?:-\d+)?` 패턴으로 숫자·조항 번호와 하이픈 결합 접미사(`-15`)를 보존합니다.

```python
# citeguard/chunker.py:54-73
def tokenize_for_bm25(text: str) -> list[str]:
    """Tokenizes Korean/English text, strips trailing Korean particles via Kiwi, and preserves numbers/codes."""
    raw_tokens = TOKEN_RE.findall(text.lower())
    result: list[str] = []
    kiwi = _get_kiwi()
    for tok in raw_tokens:
        result.append(tok)
        if any("가" <= ch <= "힣" for ch in tok) and len(tok) >= 3:
            morphemes = kiwi.tokenize(tok)
            p_len = 0
            for m in reversed(morphemes):
                if m.tag.startswith("J"):
                    p_len += m.len
                else:
                    break
            if p_len > 0:
                stem = tok[:-p_len]
                if len(stem) >= 2 and stem != tok:
                    result.append(stem)
    return result
```

**2) 메타데이터 사전 필터링 + `Qdrant Dense`·`BM25Okapi` 병행 조회 (`citeguard/qdrant_store.py`, `citeguard/retriever.py`)**

`HybridRRFRetriever.retrieve`는 먼저 SQLite에서 `MetadataFilter`(`category`, `language`, `doc_key`, `min_source_grade`, `effective_after`) 조건으로 후보 청크 집합(`candidate_by_uid`)을 추린 뒤, `candidate_pool_size = max(top_k * 4, 16)` 크기만큼 Qdrant 코사인 유사도 순위(`dense_ranks`)와 `BM25Okapi(doc_tokens_list, k1=1.5, b=0.75)` 순위(`bm25_ranks`)를 독립적으로 산출합니다. BM25는 `score > 0.0`인 청크만 순위에 올려 어휘 중첩이 없는 청크가 RRF 가점을 얻지 않게 막습니다.

```python
# citeguard/qdrant_store.py:117-142 (QdrantVectorStore.query_similar 발췌)
async def query_similar(
    self,
    query_vector: list[float],
    filters: MetadataFilter,
    limit: int = 10,
) -> list[QdrantScoredHit]:
    await self.ensure_collection(len(query_vector))
    must: list[Any] = []
    if filters.category:
        must.append(FieldCondition(key="category", match=MatchValue(value=filters.category)))
    if filters.language:
        must.append(FieldCondition(key="language", match=MatchValue(value=filters.language)))
    if filters.doc_key:
        must.append(FieldCondition(key="doc_key", match=MatchValue(value=filters.doc_key)))
    if filters.min_source_grade:
        allowed = GRADE_ALLOWED_MAP.get(filters.min_source_grade, ["A", "B", "C"])
        must.append(FieldCondition(key="source_grade", match=MatchAny(any=allowed)))

    q_filter = Filter(must=must) if must else None
    res = await self._client.query_points(
        collection_name=self.collection_name,
        query=query_vector,
        query_filter=q_filter,
        limit=limit,
        with_payload=True,
    )
```

**3) 스케일 불변 `Reciprocal Rank Fusion`(`k=60`)과 3단 결정론적 타이브레이킹 (`citeguard/retriever.py`)**

Min-Max 점수 정규화 가중합 대신 순위 역수 합산 공식 `RRF(d) = 1 / (rrf_k + r_dense(d)) + 1 / (rrf_k + r_bm25(d))`를 사용합니다. 한쪽 검색기에서만 순위에 든 청크도 버리지 않고 부분 점수를 부여하며, 양쪽 상위권에 모두 든 청크가 자연스럽게 1순위로 부상합니다. 동점 시에는 `(item.rrf_score, item.bm25_score, item.dense_score)` 내림차순으로 결정론적 순위를 확정합니다.

```python
# citeguard/retriever.py:34-121 (HybridRRFRetriever.retrieve RRF 융합 발췌)
async def retrieve(
    self,
    query: str,
    filters: MetadataFilter,
    top_k: int = 4,
    rrf_k: int = 60,
    mode: Literal["hybrid", "dense_only", "bm25_only"] = "hybrid",
) -> list[RetrievedChunkItem]:
    # ... dense_ranks · bm25_ranks 산출 이후 ...
    scored_items: list[RetrievedChunkItem] = []
    all_uids = set(dense_ranks.keys()) | set(bm25_ranks.keys())

    for uid in all_uids:
        ch = candidate_by_uid[uid]
        d_entry = dense_ranks.get(uid)
        b_entry = bm25_ranks.get(uid)

        d_rank = d_entry[0] if d_entry else None
        d_score = d_entry[1] if d_entry else 0.0
        b_rank = b_entry[0] if b_entry else None
        b_score = b_entry[1] if b_entry else 0.0

        if mode == "dense_only":
            if d_rank is None:
                continue
            rrf_score = 1.0 / (rrf_k + d_rank)
        elif mode == "bm25_only":
            if b_rank is None:
                continue
            rrf_score = 1.0 / (rrf_k + b_rank)
        else:
            rrf_score = 0.0
            if d_rank is not None:
                rrf_score += 1.0 / (rrf_k + d_rank)
            if b_rank is not None:
                rrf_score += 1.0 / (rrf_k + b_rank)

        scored_items.append(
            RetrievedChunkItem(
                chunk_uid=ch.chunk_uid,
                doc_key=ch.doc_key,
                breadcrumb=ch.breadcrumb,
                clause_code=ch.clause_code,
                raw_content=ch.raw_content,
                source_url=ch.source_url,
                source_grade=cast(SourceGrade, ch.source_grade),
                effective_date=ch.effective_date,
                dense_rank=d_rank,
                dense_score=round(d_score, 6),
                bm25_rank=b_rank,
                bm25_score=round(b_score, 6),
                rrf_score=round(rrf_score, 6),
            )
        )

    scored_items.sort(
        key=lambda item: (item.rrf_score, item.bm25_score, item.dense_score),
        reverse=True,
    )
    return scored_items[:top_k]
```

### 2.3 표준 라이브러리 기반 결정론적 검증 구현

아래 코드는 Python 3.12 표준 라이브러리(`math`, `re`, `collections`, `dataclasses`)만으로 한국어 조사 분리 토크나이저, `Okapi BM25`(`k1=1.5`, `b=0.75`), 코사인 유사도 밀집 검색, 그리고 `RRF(k=60)` 순위 융합을 구현하고, 조항 번호 질의와 패러프레이즈 질의 양쪽에서 `hybrid` 모드가 단일 모드의 실패를 보완함을 `assert`로 검증합니다.

```python
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[가-힣A-Za-z0-9]+(?:-\d+)?")
KO_PARTICLES = (
    "으로부터", "로부터", "에게는", "한테는", "에서는", "까지는", "부터는",
    "으로", "로서", "로써", "에게", "한테", "에서", "까지", "부터", "처럼",
    "만큼", "보다", "라고", "이나", "이며", "이고", "에는",
    "은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "도", "만", "로",
)


def tokenize_ko_bm25(text: str) -> list[str]:
    """어절 원형과 2글자 이상 어간(후행 조사 절단)을 함께 색인합니다."""
    tokens: list[str] = []
    for tok in TOKEN_RE.findall(text.lower()):
        tokens.append(tok)
        if any("가" <= ch <= "힣" for ch in tok) and len(tok) >= 3:
            for p in KO_PARTICLES:
                if tok.endswith(p) and len(tok) - len(p) >= 2:
                    tokens.append(tok[: -len(p)])
                    break
    return tokens


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def score_bm25(
    query: str,
    docs: list[tuple[str, list[str]]],
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[str, float]]:
    q_tokens = tokenize_ko_bm25(query)
    if not q_tokens or not docs:
        return []
    n_docs = len(docs)
    avgdl = sum(len(toks) for _, toks in docs) / n_docs
    if avgdl == 0.0:
        avgdl = 1.0

    df_counter: Counter[str] = Counter()
    for _, toks in docs:
        for t in set(toks):
            df_counter[t] += 1

    scored: list[tuple[str, float]] = []
    for uid, toks in docs:
        tf_map = Counter(toks)
        dl = len(toks)
        score = 0.0
        for qt in q_tokens:
            tf = tf_map.get(qt, 0)
            if tf == 0:
                continue
            df = df_counter.get(qt, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / avgdl))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        scored.append((uid, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


@dataclass(frozen=True)
class ChunkDoc:
    uid: str
    clause: str
    text: str
    vector: list[float]


def retrieve_hybrid_rrf(
    query: str,
    query_vec: list[float],
    corpus: list[ChunkDoc],
    top_k: int = 3,
    rrf_k: int = 60,
    mode: str = "hybrid",
) -> list[tuple[str, float, int | None, int | None]]:
    pool_size = max(top_k * 4, 16)
    by_uid = {c.uid: c for c in corpus}

    dense_scored = sorted(
        ((c.uid, cosine_similarity(query_vec, c.vector)) for c in corpus),
        key=lambda x: x[1],
        reverse=True,
    )
    dense_ranks = {
        uid: (rank, sc) for rank, (uid, sc) in enumerate(dense_scored[:pool_size], start=1)
    }

    tokenized_docs = [(c.uid, tokenize_ko_bm25(f"{c.clause} {c.text}")) for c in corpus]
    bm25_scored = score_bm25(query, tokenized_docs)
    bm25_ranks = {
        uid: (rank, sc)
        for rank, (uid, sc) in enumerate(bm25_scored[:pool_size], start=1)
        if sc > 0.0
    }

    rows: list[tuple[str, float, float, float, int | None, int | None]] = []
    for uid in set(dense_ranks) | set(bm25_ranks):
        d_entry = dense_ranks.get(uid)
        b_entry = bm25_ranks.get(uid)
        d_rank, d_sc = d_entry if d_entry else (None, 0.0)
        b_rank, b_sc = b_entry if b_entry else (None, 0.0)

        if mode == "dense_only":
            if d_rank is None:
                continue
            rrf = 1.0 / (rrf_k + d_rank)
        elif mode == "bm25_only":
            if b_rank is None:
                continue
            rrf = 1.0 / (rrf_k + b_rank)
        else:
            rrf = (1.0 / (rrf_k + d_rank) if d_rank is not None else 0.0) + (
                1.0 / (rrf_k + b_rank) if b_rank is not None else 0.0
            )
        rows.append((by_uid[uid].clause, round(rrf, 6), b_sc, d_sc, d_rank, b_rank))

    rows.sort(key=lambda r: (r[1], r[2], r[3]), reverse=True)
    return [(r[0], r[1], r[4], r[5]) for r in rows[:top_k]]


if __name__ == "__main__":
    assert "청약철회" in tokenize_ko_bm25("청약철회를 7일 이내에 요청")
    assert "때" not in tokenize_ko_bm25("때에 따라")  # 1글자 어간 유입 방지

    corpus = [
        ChunkDoc("c17", "제17조", "소비자는 재화등을 공급받은 날부터 7일 이내에 청약철회를 할 수 있습니다.", [0.95, 0.20, 0.10, 0.05]),
        ChunkDoc("c18_2", "제18조의2", "대금 환급 지연 시 연 15% 지연배상금 지급. 코드: FTC-DELAY-15", [0.70, 0.65, 0.10, 0.05]),
        ChunkDoc("c24", "제24조", "천재지변으로 인한 배송 지연은 면책됩니다.", [0.10, 0.15, 0.90, 0.20]),
    ]

    # Case 1: 정확한 조항 번호/코드 질의에서 Dense 단독은 제17조를 1위로 오판, RRF(k=60)은 제18조의2를 1위로 역전
    q_clause = "제18조의2 FTC-DELAY-15 기준"
    q_clause_vec = [0.92, 0.25, 0.10, 0.05]
    dense_res = retrieve_hybrid_rrf(q_clause, q_clause_vec, corpus, mode="dense_only")
    assert dense_res[0][0] == "제17조"

    # c17: dense_rank=1, bm25_rank=None -> 1/(60+1) = 0.016393
    # c18_2: dense_rank=2, bm25_rank=1 -> 1/(60+2) + 1/(60+1) = 0.032522
    hybrid_res = retrieve_hybrid_rrf(q_clause, q_clause_vec, corpus, rrf_k=60, mode="hybrid")
    assert hybrid_res[0][0] == "제18조의2"
    assert hybrid_res[0][2] == 2 and hybrid_res[0][3] == 1
    assert hybrid_res[0][1] > hybrid_res[1][1]

    # Case 2: 어휘 교집합 0인 패러프레이즈 질의 -> BM25 단독 0건, Hybrid는 Dense 신호로 제17조 1위 복구
    q_para = "마음이 바뀌어 물건을 물리고 싶을 때"
    q_para_vec = [0.95, 0.20, 0.10, 0.05]
    assert retrieve_hybrid_rrf(q_para, q_para_vec, corpus, mode="bm25_only") == []
    para_res = retrieve_hybrid_rrf(q_para, q_para_vec, corpus, mode="hybrid")
    assert len(para_res) == 3 and para_res[0][0] == "제17조"
    print("CH2_OK", hybrid_res[0], para_res[0])
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. RRF 결합 시 기본 상수 `rrf_k=60`을 사용하는 이유는 무엇입니까?**
>   **A.** `citeguard/retriever.py:39`의 `rrf_k=60`은 순위 차이에 따른 역수 급락을 완만하게 만드는 평활화 상수입니다. `k=1`이면 1위(`0.5`)와 2위(`0.333`)의 점수 차가 커서 한쪽 검색기 1위가 다른 검색기와의 교차 합의를 쉽게 덮어버리지만, `k=60`에서는 양쪽 검색기에서 모두 상위권(예: Dense 2위 + BM25 1위 = `0.0325`)에 든 문서가 한쪽에서만 1위(`0.0164`)를 차지한 문서를 안정적으로 앞섭니다.
> - **Q. 한국어 조사 분리 시 원형 토큰(`tok`)을 지우지 않고 어간(`stem`)과 함께 저장하는 이유는 무엇입니까?**
>   **A.** `citeguard/chunker.py:60`에서 원형 `tok`을 먼저 넣은 뒤 조사를 떼어낸 `stem`을 추가합니다. 형태소 분석기가 고유명사나 합성어 끝 음절을 조사로 오분류해 과절단하는 경우에도 원형 토큰이 그대로 남아 있어 완전 일치 검색이 깨지지 않습니다.
> - **Q. `effective_after` 날짜 필터가 `QdrantVectorStore.query_similar` 내부의 `Filter(must=...)`가 아니라 응답 후처리로 구현된 이유는 무엇입니까?**
>   **A.** `citeguard/models.py`와 `citeguard/qdrant_store.py:146-150`에서 `effective_date`가 `"YYYY-MM-DD"` 문자열로 저장되므로, Qdrant의 `FieldCondition` `MatchValue`/`MatchAny` 대신 조회 결과 루프에서 문자열 사전순 비교(`payload["effective_date"] < filters.effective_after`)로 거르고 동시에 SQLite `_load_filtered_chunks`의 `DocumentChunk.effective_date >= filters.effective_after`와 교집합을 맞춥니다.

**운영 한계:**
- `HybridRRFRetriever._score_bm25`는 SQLite 필터를 통과한 후보 전체의 `tokens_json`을 메모리에 올려 `BM25Okapi` 객체를 매 질의마다 생성합니다. 후보 청크가 수십만 건 규모로 늘어나면 매 요청의 역색인 구축 지연이 커지므로, Qdrant Sparse Vector 인덱스나 PostgreSQL `tsvector` GIN 인덱스로 BM25 계산을 오프로드해야 합니다.
- `effective_after` 조건이 `query_similar(..., limit=candidate_pool_size)` 이후에 적용되므로, 같은 카테고리에 구시행일 청크가 `candidate_pool_size` 이상 쌓여 있으면 Qdrant `limit` 상한에 의해 최신 시행일 청크가 일부 누락될 수 있습니다.

---

<a id="ch3-grounding-verifier-fallback"></a>
## 3장. 3중 근거 검증기(GroundingVerifier)와 원문 발췌 폴백 아키텍처

### 3.1 문제 정의와 기저 런타임·시스템 원리

소형 로컬 LLM(`qwen2.5:0.5b`)은 온프레미스·폐쇄망 실행과 낮은 지연 시간이라는 장점이 있지만, 규정·요금 질의에서 치명적인 구조적 위험을 안고 있습니다.

- **JSON 스키마 강제만으로 내용 날조를 막을 수 없음:** `Ollama` `/api/chat`에 `format=LLMRawOutput.model_json_schema()`와 `temperature=0.0`을 주더라도 형식(`answer`, `citations[{chunk_uid, quote}]`)만 강제될 뿐, 소형 모델이 원문의 `"7일 이내"`를 `"14일 이내"`로 바꾸거나 존재하지 않는 `chunk_uid`·인용 문장을 채워 넣는 현상은 막지 못합니다.
- **단순 `\d+` 숫자 추출의 부분 숫자 오염 구멍:** 원문에 `"11,000원"` 또는 `"1500원"`이 있을 때 단순 `\d+` 정규식을 쓰면 `"11,000"`이 `"11"`과 `"000"` 두 토큰으로 분리됩니다. 이 경우 LLM이 `"11일 이내"`라고 거짓 응답을 생성해도 허용 집합에 `"11"`이 존재해 검증을 통과하는 보안 구멍이 생깁니다. 반대로 원문의 `"3,000원"`을 모델이 `"3000원"`으로 쉼표 없이 적을 때 오탐하지 않으려면 천 단위 쉼표 정규화가 필요합니다.
- **검증 실패 시 서비스 가용성 유지:** 검증에서 환각이 잡혔다고 HTTP 500이나 빈 에러 메시지만 반환하면 이미 `HybridRRFRetriever`가 찾아낸 정확한 원문 청크까지 활용하지 못하게 됩니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) LLM 원시 출력(`LLMRawOutput`)과 서버 검증 응답(`AskResponse`) 분리 (`citeguard/schemas.py`, `citeguard/ollama_client.py`)**

LLM에게 `source_url`, `source_grade`, `effective_date`까지 생성하도록 맡기는 대안을 기각하고, 모델은 `answer`, `abstained`, `citations[{chunk_uid, quote}]`만 출력하도록 격리했습니다. `OllamaChatGenerator.generate_grounded`는 검색된 청크를 `[1] chunk_uid=... | 경로=...\n원문: ...` 형태로 프롬프트에 주입하고 `tenacity` 재시도를 거쳐 `LLMRawOutput.model_validate`로 파싱합니다.

**2) 인용 존재 + 3중 근거 검증(`chunk_uid` 실존 · `quote` 원문 스팬 포함 · 숫자 단어 경계 대조) (`citeguard/grounding.py`)**

`GroundingVerifier.verify_output`은 검색 결과 부재(`INSUFFICIENT_CONTEXT`)와 모델의 자발적 보류(`abstained=True`)를 먼저 `ABSTAINED`로 분기한 뒤, `citations` 비어 있음(`EMPTY_CITATIONS`)을 거치고 3중 핵심 검증을 순차 실행합니다.
1. **인용 청크 실존 검증 (`UNKNOWN_CHUNK_ID`):** 각 `raw_cit.chunk_uid`가 검색기가 반환한 `retrieved_chunks` 집합(`chunk_by_uid`) 안에 실제로 존재하는지 확인합니다.
2. **원문 `quote` 스팬 포함 검증 (`UNVERIFIED_QUOTE_SPAN`):** 공백을 단일 스페이스로 정규화(`normalize_for_span_match`)한 뒤 `norm_quote`가 해당 청크 `raw_content`의 실제 부분 문자열인지 검증합니다.
3. **숫자 단어 경계 정규식 대조 (`NUMERIC_HALLUCINATION`):** `NUMERIC_TOKEN_RE = re.compile(r"(?<!\d)\d+(?:,\d{3})*(?:\.\d+)?(?!\d)")`로 앞뒤가 숫자와 이어지지 않는 온전한 숫자 토큰만 추출해 쉼표를 제거한 뒤, `answer_numbers - allowed_numbers` 차집합이 공집합인지 확인합니다. 이때 `allowed_numbers`에는 `ch.raw_content`뿐 아니라 `ch.breadcrumb`의 숫자(예: `제17조`의 `17`)도 합산해 조항 번호 인용이 오탐되지 않게 합니다.

```python
# citeguard/grounding.py:18-29, 122-191
NUMERIC_TOKEN_RE = re.compile(r"(?<!\d)\d+(?:,\d{3})*(?:\.\d+)?(?!\d)")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?다요])\s+|\n+")


def extract_normalized_numbers(text: str) -> set[str]:
    """Extracts all numeric values using word boundaries and strips thousand-separator commas."""
    matches = NUMERIC_TOKEN_RE.findall(text)
    return {m.replace(",", "") for m in matches}


def normalize_for_span_match(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
```

```python
# citeguard/grounding.py:72-191 (GroundingVerifier.verify_output 발췌)
def verify_output(
    self,
    question: str,
    llm_out: LLMRawOutput,
    retrieved_chunks: list[RetrievedChunkItem],
    model_name: str,
) -> AskResponse:
    # ... 빈 청크·abstained·EMPTY_CITATIONS 검사 이후 ...
    for raw_cit in llm_out.citations:
        target = chunk_by_uid.get(raw_cit.chunk_uid)
        # Guard 2: Cited chunk_uid must exist in the retrieved top-k set
        if target is None:
            return self._trigger_fallback(
                question=question,
                retrieved_chunks=retrieved_chunks,
                violation="UNKNOWN_CHUNK_ID",
                detail=f"LLM cited non-existent chunk_uid '{raw_cit.chunk_uid}'.",
                model_name=model_name,
            )

        # Guard 3: Cited quote must be a real substring of the source chunk
        norm_quote = normalize_for_span_match(raw_cit.quote)
        norm_source = normalize_for_span_match(target.raw_content)
        if not norm_quote or norm_quote not in norm_source:
            return self._trigger_fallback(
                question=question,
                retrieved_chunks=retrieved_chunks,
                violation="UNVERIFIED_QUOTE_SPAN",
                detail=(
                    f"Quote '{raw_cit.quote}' is not an exact span of chunk '{target.chunk_uid}'."
                ),
                model_name=model_name,
            )

        cited_chunks.append(target)
        verified_citations.append(
            CitationItem(
                chunk_uid=target.chunk_uid,
                breadcrumb=target.breadcrumb,
                quote=raw_cit.quote.strip(),
                source_url=target.source_url,
                source_grade=target.source_grade,
                effective_date=target.effective_date,
            )
        )

    # Guard 4: Numeric word-boundary verification
    answer_numbers = extract_normalized_numbers(llm_out.answer)
    allowed_numbers: set[str] = set()
    for ch in cited_chunks:
        allowed_numbers |= extract_normalized_numbers(ch.raw_content)
        allowed_numbers |= extract_normalized_numbers(ch.breadcrumb)

    ungrounded_numbers = answer_numbers - allowed_numbers
    if ungrounded_numbers:
        sorted_bad = ", ".join(sorted(ungrounded_numbers))
        return self._trigger_fallback(
            question=question,
            retrieved_chunks=retrieved_chunks,
            violation="NUMERIC_HALLUCINATION",
            detail=(
                f"Answer contains ungrounded numbers [{sorted_bad}] not present in cited source chunks."
            ),
            model_name=model_name,
        )

    resp = AskResponse(
        question=question,
        answer=llm_out.answer.strip(),
        status="GROUNDED",
        violation="NONE",
        violation_detail=None,
        citations=verified_citations,
        retrieved_chunks=retrieved_chunks,
        model_used=model_name,
    )
    self._log_audit(resp)
    return resp
```

**3) `FALLBACK_EXTRACTIVE` 원문 발췌 교정 및 감사 로그 영속화 (`citeguard/grounding.py`)**

4개 가드 중 하나라도 실패하거나 `generator.generate_grounded`에서 예외가 발생하면 `_trigger_fallback`이 `build_extractive_fallback`을 호출합니다. 이 함수는 검색 1순위 청크(`chunks[0]`)를 문장 경계(`SENTENCE_SPLIT_RE`)로 나눈 뒤 질문 토큰(`tokenize_for_bm25(question)`)과 가장 많이 겹치는 원문 문장을 그대로 `[breadcrumb] {best_sentence}` 형식으로 반환하고 `status="FALLBACK_EXTRACTIVE"`, `model_used=f"{model_name}+extractive_guard"`로 `QueryAuditLog`에 기록합니다.

### 3.3 표준 라이브러리 기반 결정론적 검증 구현

아래 코드는 Python 3.12 표준 라이브러리(`re`, `dataclasses`)만으로 `GroundingVerifier`와 `build_extractive_fallback`을 구현하며, `"7일"` → `"14일"` 숫자 변조, 부분 숫자 경계 케이스(`"15"` vs `"1500"`, `"11,000"` vs `"11"`), 천 단위 쉼표 동치성(`"3,000"` vs `"3000"`), 미존재 `chunk_uid`, 날조된 `quote`, 빈 인용, `breadcrumb` 조항 번호 인용을 모두 `assert`로 검증합니다.

```python
from __future__ import annotations

import re
from dataclasses import dataclass, field

NUMERIC_TOKEN_RE = re.compile(r"(?<!\d)\d+(?:,\d{3})*(?:\.\d+)?(?!\d)")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?다요])\s+|\n+")
TOKEN_RE = re.compile(r"[가-힣A-Za-z0-9]+(?:-\d+)?")


def extract_normalized_numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in NUMERIC_TOKEN_RE.findall(text)}


def normalize_span(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class ChunkItem:
    chunk_uid: str
    breadcrumb: str
    raw_content: str
    source_url: str = "https://official.example.org/policy"
    source_grade: str = "A"
    effective_date: str = "2026-01-01"


@dataclass(frozen=True)
class RawCitation:
    chunk_uid: str
    quote: str


@dataclass(frozen=True)
class RawLLMOutput:
    answer: str
    abstained: bool = False
    citations: list[RawCitation] = field(default_factory=list)


@dataclass(frozen=True)
class VerifiedResponse:
    answer: str
    status: str
    violation: str
    violation_detail: str | None
    citations: list[RawCitation]


def extractive_fallback(question: str, chunks: list[ChunkItem]) -> tuple[str, list[RawCitation]]:
    top = chunks[0]
    q_toks = set(TOKEN_RE.findall(question.lower()))
    sents = [s.strip() for s in SENTENCE_SPLIT_RE.split(top.raw_content) if s.strip()] or [
        top.raw_content.strip()
    ]
    best_sent = max(sents, key=lambda s: len(q_toks & set(TOKEN_RE.findall(s.lower()))))
    return f"[{top.breadcrumb}] {best_sent}", [RawCitation(top.chunk_uid, best_sent)]


class StdlibGroundingVerifier:
    def verify(
        self, question: str, llm_out: RawLLMOutput, retrieved: list[ChunkItem]
    ) -> VerifiedResponse:
        if not retrieved:
            return VerifiedResponse(
                "검색된 규정 원문이 없어 답변을 보류합니다.",
                "ABSTAINED",
                "INSUFFICIENT_CONTEXT",
                "No matching chunks retrieved.",
                [],
            )
        if llm_out.abstained:
            return VerifiedResponse(
                llm_out.answer or "제공된 규정 근거만으로 답변할 수 없습니다.",
                "ABSTAINED",
                "NONE",
                None,
                [],
            )
        if not llm_out.citations:
            ans, cits = extractive_fallback(question, retrieved)
            return VerifiedResponse(ans, "FALLBACK_EXTRACTIVE", "EMPTY_CITATIONS", "Empty citations.", cits)

        by_uid = {c.chunk_uid: c for c in retrieved}
        cited_chunks: list[ChunkItem] = []
        verified_cits: list[RawCitation] = []
        for cit in llm_out.citations:
            target = by_uid.get(cit.chunk_uid)
            if target is None:
                ans, cits = extractive_fallback(question, retrieved)
                return VerifiedResponse(
                    ans, "FALLBACK_EXTRACTIVE", "UNKNOWN_CHUNK_ID", f"Unknown {cit.chunk_uid}", cits
                )
            nq, ns = normalize_span(cit.quote), normalize_span(target.raw_content)
            if not nq or nq not in ns:
                ans, cits = extractive_fallback(question, retrieved)
                return VerifiedResponse(
                    ans, "FALLBACK_EXTRACTIVE", "UNVERIFIED_QUOTE_SPAN", f"Bad span: {cit.quote}", cits
                )
            cited_chunks.append(target)
            verified_cits.append(RawCitation(target.chunk_uid, cit.quote.strip()))

        ans_nums = extract_normalized_numbers(llm_out.answer)
        allowed_nums: set[str] = set()
        for ch in cited_chunks:
            allowed_nums |= extract_normalized_numbers(ch.raw_content)
            allowed_nums |= extract_normalized_numbers(ch.breadcrumb)

        bad_nums = ans_nums - allowed_nums
        if bad_nums:
            ans, cits = extractive_fallback(question, retrieved)
            return VerifiedResponse(
                ans,
                "FALLBACK_EXTRACTIVE",
                "NUMERIC_HALLUCINATION",
                f"Ungrounded numbers: {', '.join(sorted(bad_nums))}",
                cits,
            )
        return VerifiedResponse(llm_out.answer.strip(), "GROUNDED", "NONE", None, verified_cits)


if __name__ == "__main__":
    verifier = StdlibGroundingVerifier()
    chunks = [
        ChunkItem(
            chunk_uid="ftc:c17",
            breadcrumb="전자상거래 표준약관 > 제17조(청약철회등)",
            raw_content=(
                "소비자는 재화등을 공급받은 날부터 7일 이내에 청약철회를 할 수 있습니다. "
                "반품 배송비는 편도 3,000원이며 기본 수수료는 1500원입니다."
            ),
        )
    ]
    quote_7d = "소비자는 재화등을 공급받은 날부터 7일 이내에 청약철회를 할 수 있습니다."

    # 1. 정상 통과 + 천 단위 쉼표 정규화("3,000" -> "3000") + breadcrumb 조항 번호("17") 허용
    ok = verifier.verify(
        "청약철회 기간과 반품 배송비는?",
        RawLLMOutput(
            answer="제17조에 따라 7일 이내 청약철회가 가능하며 배송비는 3000원입니다.",
            citations=[RawCitation("ftc:c17", quote_7d)],
        ),
        chunks,
    )
    assert ok.status == "GROUNDED" and ok.violation == "NONE"

    # 2. "7일" -> "14일" 변조 차단 및 FALLBACK_EXTRACTIVE 원문 교정
    hall_14 = verifier.verify(
        "청약철회 기간은 며칠인가요?",
        RawLLMOutput(
            answer="공급받은 날부터 14일 이내에 청약철회가 가능합니다.",
            citations=[RawCitation("ftc:c17", quote_7d)],
        ),
        chunks,
    )
    assert hall_14.status == "FALLBACK_EXTRACTIVE"
    assert hall_14.violation == "NUMERIC_HALLUCINATION"
    assert hall_14.violation_detail is not None and "14" in hall_14.violation_detail
    assert "7일 이내" in hall_14.answer and "14일" not in hall_14.answer

    # 3. 부분 숫자 단어 경계 검증: 원문의 "1500"이 답변의 "15"를 허용하면 안 되며, "3,000"이 "3"을 허용해서도 안 됨
    assert extract_normalized_numbers("수수료 1500원, 운임 11,000원") == {"1500", "11000"}
    partial_15 = verifier.verify(
        "기본 수수료는?",
        RawLLMOutput(
            answer="기본 수수료는 15원입니다.",
            citations=[RawCitation("ftc:c17", quote_7d)],
        ),
        chunks,
    )
    assert partial_15.status == "FALLBACK_EXTRACTIVE"
    assert partial_15.violation == "NUMERIC_HALLUCINATION"
    assert partial_15.violation_detail is not None and "15" in partial_15.violation_detail

    # 4. 반대 방향 경계 케이스: 원문에 "15"만 있을 때 답변의 "1500"도 차단
    chunk_15 = [ChunkItem("c15", "규정 > 제1조", "할인율은 15%입니다.")]
    partial_1500 = verifier.verify(
        "할인율은?",
        RawLLMOutput("할인율은 1500%입니다.", citations=[RawCitation("c15", "할인율은 15%입니다.")]),
        chunk_15,
    )
    assert partial_1500.status == "FALLBACK_EXTRACTIVE" and partial_1500.violation == "NUMERIC_HALLUCINATION"

    # 5. EMPTY_CITATIONS / UNKNOWN_CHUNK_ID / UNVERIFIED_QUOTE_SPAN / INSUFFICIENT_CONTEXT 검증
    assert verifier.verify("q", RawLLMOutput("7일 이내"), chunks).violation == "EMPTY_CITATIONS"
    assert (
        verifier.verify("q", RawLLMOutput("7일", citations=[RawCitation("bad", quote_7d)]), chunks).violation
        == "UNKNOWN_CHUNK_ID"
    )
    assert (
        verifier.verify(
            "q", RawLLMOutput("7일", citations=[RawCitation("ftc:c17", "원문에 없는 문장")]), chunks
        ).violation
        == "UNVERIFIED_QUOTE_SPAN"
    )
    empty_ctx = verifier.verify("q", RawLLMOutput("7일"), [])
    assert empty_ctx.status == "ABSTAINED" and empty_ctx.violation == "INSUFFICIENT_CONTEXT"
    print("CH3_OK", ok.status, hall_14.violation, partial_15.violation)
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `extract_normalized_numbers`에서 단순 `\d+`가 아니라 `(?<!\d)\d+(?:,\d{3})*(?:\.\d+)?(?!\d)` 정규식을 쓴 이유는 무엇입니까?**
>   **A.** `citeguard/grounding.py:18`의 전후방 부정 탐색(`(?<!\d)`, `(?!\d)`)과 천 단위 쉼표 그룹 `(?:,\d{3})*`가 없으면 `"11,000원"`이 `"11"`과 `"000"`으로 쪼개집니다. 그 결과 LLM이 `"11일"`로 환각해도 `"11"`이 허용 집합에 남아 통과할 수 있습니다. 온전한 숫자 토큰 전체를 추출해 쉼표만 제거해야 부분 숫자 일치를 차단하면서 `"3,000"`과 `"3000"`의 동치성은 인정할 수 있습니다.
> - **Q. `allowed_numbers`에 `ch.raw_content` 외에 `ch.breadcrumb`의 숫자까지 포함하는 이유는 무엇입니까?**
>   **A.** `citeguard/grounding.py:165`에서 `ch.breadcrumb` 숫자를 함께 합집합(`|=`)합니다. 모델이 `"제17조에 따라 7일 이내..."`처럼 인용한 청크의 조항 번호(`17`)를 답변 서두에 언급할 때, 본문에 `17`이 반복되지 않으면 숫자 환각으로 오탐되는 문제를 막기 위해서입니다.
> - **Q. 검증 실패 시 HTTP 에러 대신 `FALLBACK_EXTRACTIVE`를 반환하는 이유는 무엇입니까?**
>   **A.** 이미 1단계 하이브리드 검색이 관련 원문 청크를 찾아낸 상태이므로, 생성 모델의 요약 실패 때문에 전체 질의 응답을 실패 처리할 필요가 없습니다. 질문 토큰과 중첩도가 가장 높은 1순위 청크의 원문 문장을 직접 발췌하면 지연이나 환각 없이 근거 기반 응답을 유지할 수 있습니다.

**운영 한계:**
- 숫자 집합 포함 검사(`answer_numbers - allowed_numbers`)는 원문에 없는 숫자의 창작을 차단하지만, 같은 청크 안에 복수의 숫자가 있을 때 두 숫자의 조건 관계를 뒤바꾸는 문맥 오류(예: `"국내선 7일, 국제선 14일"`을 `"국내선 14일"`로 서술)까지는 의미적으로 판별하지 못합니다.
- `UNVERIFIED_QUOTE_SPAN` 검사는 `normalize_for_span_match`로 공백을 정규화한 뒤 정확한 부분 문자열 포함(`norm_quote in norm_source`)을 요구하므로, 소형 LLM이 인용 문장 중간을 `...`으로 생략하거나 말끝 어미를 변형하면 원문 기반 답변이라도 `FALLBACK_EXTRACTIVE`로 강등됩니다.

---

<a id="ch4-api-cli-and-eval-harness"></a>
## 4장. FastAPI 비동기 서빙, Typer CLI 및 정량 RAG 평가 하네스

### 4.1 문제 정의와 기저 런타임·시스템 원리

검색기와 검증기가 동작하더라도 RAG 서비스는 다음 두 가지 운영 경계에서 품질이 조용히 무너집니다.

- **전역 싱글턴 결합으로 인한 테스트 오염과 네트워크 의존성:** FastAPI 앱 모듈 임포트 시점에 `OllamaEmbedder`, `QdrantVectorStore`, SQLite 파일을 전역 싱글턴으로 고정 생성하면, 통합 테스트(`pytest`)가 실제 Docker 데몬 없이 인메모리 DB·모의 HTTP 전송 계층으로 전 엔드포인트를 검증하기 어렵습니다.
- **침묵하는 검색·생성 회귀(Silent Regression):** 청킹 크기(`max_chunk_chars`)나 프롬프트·모델 버전을 바꾼 뒤에도 `/v1/ask`는 항상 HTTP 200을 반환합니다. 검색 단계(`hybrid` vs `dense_only` vs `bm25_only`)의 순위 하락과 생성 단계의 환각 비율 변화를 한 번에 측정하는 결정론적 평가 하네스([LLM Eval 하네스](../cs/systems/06-ai-systems.md#deterministic-eval-harness-for-llms))와 영속 감사 메트릭이 없으면 품질 저하를 사전에 감지할 수 없습니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 의존성 주입 앱 팩토리(`create_app`)와 영속 감사 로그 기반 `/metrics` (`citeguard/api.py`, `citeguard/models.py`)**

전역 앱 싱글턴을 기각하고 `create_app(db_url=None, embedder=None, generator=None, qdrant=None, scraper=None)` 팩토리 함수를 채택했습니다. 운영 환경에서는 기본 `OllamaEmbedder`, `OllamaChatGenerator`, `QdrantVectorStore`를 연결하고, 테스트에서는 `httpx.MockTransport`와 `InMemoryQdrantTransport`, `sqlite:///:memory:`를 주입해 `httpx.ASGITransport(app=app)`로 전체 HTTP 계약을 검증합니다([ASGITransport 격리 테스트](../web/python-fastapi.md#asgi-transport-and-savepoint-rollback)). 또한 `/metrics`는 프로세스 재시작이나 CLI 실행(`citeguard sync`, `citeguard ask`)에서도 누적 이력이 유실되지 않도록 SQLite `SyncAuditLog`와 `QueryAuditLog`를 `func.coalesce(func.sum(...), 0)`로 집계하고, 요청마다 격리된 `prometheus_client.CollectorRegistry()`를 생성해 `PlainTextResponse`로 노출합니다([프로덕션 프로브](../web/python-fastapi.md#healthz-readyz-metrics-probes)).

```python
# citeguard/api.py:34-48, 109-171
def create_app(
    db_url: str | None = None,
    embedder: EmbedderProtocol | None = None,
    generator: ChatGeneratorProtocol | None = None,
    qdrant: QdrantVectorStore | None = None,
    scraper: LiveDocumentScraper | None = None,
) -> FastAPI:
    db_mgr = DatabaseManager(db_url)
    db_mgr.create_tables()

    resolved_embedder = embedder or OllamaEmbedder()
    resolved_generator = generator or OllamaChatGenerator()
    resolved_qdrant = qdrant or QdrantVectorStore()
    resolved_scraper = scraper or LiveDocumentScraper()
```

```python
# citeguard/api.py:109-170 (prometheus_metrics 엔드포인트 발췌)
async def prometheus_metrics() -> str:
    # ... SyncAuditLog · QueryAuditLog 집계 이후 ...
    status_counts = {str(st): int(cnt) for st, cnt in status_rows}

    registry = CollectorRegistry()
    g_active = Gauge(
        "citeguard_active_chunks",
        "Total active chunks indexed in ledger and Qdrant",
        registry=registry,
    )
    g_sync = Gauge(
        "citeguard_sync_chunks_total",
        "Cumulative chunk sync operations by action",
        ["action"],
        registry=registry,
    )
    g_queries = Gauge(
        "citeguard_queries_total",
        "Total RAG queries by grounding status",
        ["status"],
        registry=registry,
    )

    g_active.set(active_chunks)
    g_sync.labels(action="added").set(added_sum)
    g_sync.labels(action="skipped").set(skipped_sum)
    g_sync.labels(action="purged").set(purged_sum)
    g_queries.labels(status="GROUNDED").set(status_counts.get("GROUNDED", 0))
    g_queries.labels(status="FALLBACK_EXTRACTIVE").set(
        status_counts.get("FALLBACK_EXTRACTIVE", 0)
    )
    g_queries.labels(status="ABSTAINED").set(status_counts.get("ABSTAINED", 0))

    return generate_latest(registry).decode("utf-8")
```

**2) 3모드 `Recall@K`·`MRR` 및 `grounding_pass_rate` 정량 평가기 (`citeguard/eval.py`, `citeguard/schemas.py`)**

`RAGEvaluator.evaluate`는 Golden QA 세트(`list[EvalCase]`)의 각 질문에 대해 `hybrid`, `dense_only`, `bm25_only` 세 모드를 모두 실행해 기대 문서(`expected_doc_key`)와 키워드(`expected_clause_or_keyword`)의 최초 등장 순위 `rank`로 `Recall@K`와 `MRR`(`1.0 / rank`)을 나란히 산출합니다. 이어서 `hybrid` 상위 청크로 `verifier.generate_and_verify`를 수행하고, 최종 응답 상태가 `GROUNDED` 또는 `FALLBACK_EXTRACTIVE`이면서 기대 숫자 집합(`expected_nums`)이 답변 숫자 집합(`ans_numbers`)의 부분집합일 때만 통과로 집계해 `grounding_pass_rate`를 계산합니다.

```python
# citeguard/eval.py:37-99 (RAGEvaluator.evaluate 발췌)
async def evaluate(self, req: EvalRequest) -> EvalComparisonMetrics:
    # ... mode_hits · mode_rr 초기화 이후 ...
    for case in req.cases:
        hybrid_results: list[RetrievedChunkItem] = []
        for mode in ("hybrid", "dense_only", "bm25_only"):
            hits = await self.retriever.retrieve(
                query=case.question,
                filters=case.filters,
                top_k=req.top_k,
                mode=mode,
            )
            if mode == "hybrid":
                hybrid_results = hits
            rank = _find_matching_rank(case, hits)
            if rank is not None:
                mode_hits[mode] += 1
                mode_rr[mode] += 1.0 / rank

        ask_resp = await self.verifier.generate_and_verify(
            question=case.question,
            retrieved_chunks=hybrid_results,
            generator=self.generator,
        )
        ans_numbers = extract_normalized_numbers(ask_resp.answer)
        expected_nums = {n.replace(",", "") for n in case.expected_numbers}
        if ask_resp.status in {"GROUNDED", "FALLBACK_EXTRACTIVE"} and expected_nums.issubset(
            ans_numbers
        ):
            grounded_passes += 1

    total = len(req.cases)
    return EvalComparisonMetrics(
        total_cases=total,
        hybrid_recall_at_k=round(mode_hits["hybrid"] / total, 4),
        dense_only_recall_at_k=round(mode_hits["dense_only"] / total, 4),
        bm25_only_recall_at_k=round(mode_hits["bm25_only"] / total, 4),
        hybrid_mrr=round(mode_rr["hybrid"] / total, 4),
        dense_only_mrr=round(mode_rr["dense_only"] / total, 4),
        bm25_only_mrr=round(mode_rr["bm25_only"] / total, 4),
        grounding_pass_rate=round(grounded_passes / total, 4),
    )
```

**3) `Typer` CLI와 `Ruff B008` 준수 선언 (`citeguard/cli.py`)**

CLI는 `serve`, `sync`, `ask` 세 명령을 `typer.Typer`로 노출하며, `Annotated[str, typer.Option(...)]` 형식을 사용해 `Ruff`의 `flake8-bugbear` 규칙(`B008`: 함수 기본값 내 함수 호출 금지)을 회피하면서도 타입 안전한 선언형 CLI를 유지합니다. `sync`와 `ask`는 내부 `_run()` 코루틴을 `asyncio.run(_run())`으로 실행해 FastAPI 서버와 동일한 `IncrementalSyncEngine`, `HybridRRFRetriever`, `GroundingVerifier` 코어를 공유합니다.

### 4.3 표준 라이브러리 기반 결정론적 검증 구현

아래 코드는 외부 패키지 없이 Python 3.12 표준 라이브러리만으로 `Recall@K`, `MRR`, 인용 정확도(`citation_accuracy`: `chunk_uid` 실존 및 원문 `quote` 스팬 일치), 그리고 환각 차단율(`hallucination_block_rate` 및 `grounding_pass_rate`)을 계산하는 결정론적 RAG 평가 하네스를 구현하고 `assert`로 검증합니다.

```python
from __future__ import annotations

import re
from dataclasses import dataclass, field

NUMERIC_RE = re.compile(r"(?<!\d)\d+(?:,\d{3})*(?:\.\d+)?(?!\d)")


def norm_numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in NUMERIC_RE.findall(text)}


@dataclass(frozen=True)
class Chunk:
    chunk_uid: str
    doc_key: str
    breadcrumb: str
    clause_code: str | None
    raw_content: str


@dataclass(frozen=True)
class GoldenCase:
    question: str
    expected_doc_key: str
    expected_keyword: str
    expected_numbers: list[str]
    simulate_hallucination: bool = False


@dataclass(frozen=True)
class EvalReport:
    total_cases: int
    recall_at_k: dict[str, float]
    mrr: dict[str, float]
    citation_accuracy: float
    hallucination_block_rate: float
    grounding_pass_rate: float


def find_match_rank(case: GoldenCase, hits: list[Chunk]) -> int | None:
    kw = case.expected_keyword.lower()
    for rank, h in enumerate(hits, start=1):
        if h.doc_key != case.expected_doc_key:
            continue
        haystack = f"{h.breadcrumb} {h.clause_code or ''} {h.raw_content}".lower()
        if kw in haystack:
            return rank
    return None


def verify_and_extract(
    chunks: list[Chunk],
    answer: str,
    cited_uid: str,
    cited_quote: str,
) -> tuple[str, str, list[tuple[str, str]]]:
    if not chunks:
        return "검색된 원문 없음", "ABSTAINED", []
    by_uid = {c.chunk_uid: c for c in chunks}
    target = by_uid.get(cited_uid)
    if target is None:
        top = chunks[0]
        return f"[{top.breadcrumb}] {top.raw_content}", "FALLBACK_EXTRACTIVE", [(top.chunk_uid, top.raw_content)]
    if re.sub(r"\s+", " ", cited_quote).strip() not in re.sub(r"\s+", " ", target.raw_content):
        top = chunks[0]
        return f"[{top.breadcrumb}] {top.raw_content}", "FALLBACK_EXTRACTIVE", [(top.chunk_uid, top.raw_content)]

    allowed = norm_numbers(target.raw_content) | norm_numbers(target.breadcrumb)
    if norm_numbers(answer) - allowed:
        top = chunks[0]
        return f"[{top.breadcrumb}] {top.raw_content}", "FALLBACK_EXTRACTIVE", [(top.chunk_uid, top.raw_content)]
    return answer, "GROUNDED", [(target.chunk_uid, cited_quote)]


def evaluate_suite(
    cases: list[GoldenCase],
    search_fn_by_mode: dict[str, dict[str, list[Chunk]]],
    top_k: int = 3,
) -> EvalReport:
    modes = ("hybrid", "dense_only", "bm25_only")
    hits_cnt = {m: 0 for m in modes}
    rr_sum = {m: 0.0 for m in modes}
    valid_citations = 0
    hallucination_attempts = 0
    hallucinations_blocked = 0
    grounded_passes = 0

    for case in cases:
        for m in modes:
            ranked = search_fn_by_mode[m][case.question][:top_k]
            r = find_match_rank(case, ranked)
            if r is not None:
                hits_cnt[m] += 1
                rr_sum[m] += 1.0 / r

        hybrid_hits = search_fn_by_mode["hybrid"][case.question][:top_k]
        top = hybrid_hits[0]
        if case.simulate_hallucination:
            hallucination_attempts += 1
            raw_ans = "직통열차 요금은 19,500원이며 출발 후 전액 환불됩니다."
        else:
            raw_ans = top.raw_content

        final_ans, status, cits = verify_and_extract(hybrid_hits, raw_ans, top.chunk_uid, top.raw_content)
        if case.simulate_hallucination and status == "FALLBACK_EXTRACTIVE":
            hallucinations_blocked += 1

        by_uid = {c.chunk_uid: c for c in hybrid_hits}
        if cits and all(uid in by_uid and qt in by_uid[uid].raw_content for uid, qt in cits):
            valid_citations += 1

        expected = {n.replace(",", "") for n in case.expected_numbers}
        if status in {"GROUNDED", "FALLBACK_EXTRACTIVE"} and expected.issubset(norm_numbers(final_ans)):
            grounded_passes += 1

    total = len(cases)
    return EvalReport(
        total_cases=total,
        recall_at_k={m: round(hits_cnt[m] / total, 4) for m in modes},
        mrr={m: round(rr_sum[m] / total, 4) for m in modes},
        citation_accuracy=round(valid_citations / total, 4),
        hallucination_block_rate=(
            round(hallucinations_blocked / hallucination_attempts, 4) if hallucination_attempts else 1.0
        ),
        grounding_pass_rate=round(grounded_passes / total, 4),
    )


if __name__ == "__main__":
    c_arex = Chunk(
        "arex:01",
        "arex-rules",
        "공항철도 운송약관 > 제8조",
        "제8조",
        "직통열차 성인 운임은 11,000원이며 출발 전 환불 수수료는 무료입니다.",
    )
    c_ftc = Chunk(
        "ftc:18_2",
        "ftc-terms",
        "전자상거래 표준약관 > 제18조의2",
        "제18조의2",
        "대금 환급 지연 시 연 15%의 지연배상금을 지급합니다. 코드: FTC-DELAY-15",
    )
    c_other = Chunk("ftc:24", "ftc-terms", "전자상거래 표준약관 > 제24조", "제24조", "천재지변 면책")

    q1 = "공항철도 제8조 직통열차 운임"
    q2 = "제18조의2 FTC-DELAY-15 지연배상금"
    q3 = "마음이 바뀌어 물건 환불 기한"

    # hybrid는 3건 모두 1위, dense_only는 q2에서 오답(c_other) 1위(c_ftc 2위), bm25_only는 q3 미탐
    search_matrix = {
        "hybrid": {q1: [c_arex], q2: [c_ftc, c_other], q3: [c_arex]},
        "dense_only": {q1: [c_arex], q2: [c_other, c_ftc], q3: [c_arex]},
        "bm25_only": {q1: [c_arex], q2: [c_ftc], q3: []},
    }
    golden = [
        GoldenCase(q1, "arex-rules", "11,000원", ["11,000"], simulate_hallucination=True),
        GoldenCase(q2, "ftc-terms", "제18조의2", ["15"], simulate_hallucination=False),
        GoldenCase(q3, "arex-rules", "직통열차", ["11,000"], simulate_hallucination=False),
    ]
    report = evaluate_suite(golden, search_matrix, top_k=2)

    assert report.recall_at_k["hybrid"] == 1.0
    assert report.mrr["hybrid"] == 1.0
    assert report.mrr["dense_only"] == round((1.0 + 0.5 + 1.0) / 3, 4)
    assert report.recall_at_k["bm25_only"] == round(2 / 3, 4)
    assert report.citation_accuracy == 1.0
    assert report.hallucination_block_rate == 1.0
    assert report.grounding_pass_rate == 1.0
    print("CH4_OK", report)
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `/metrics`에서 전역 Prometheus 레지스트리를 쓰지 않고 요청마다 `CollectorRegistry()`를 새로 생성해 `Gauge` 값을 채우는 이유는 무엇입니까?**
>   **A.** `citeguard/api.py:141`에서 요청별 `CollectorRegistry()`를 생성하고 SQLite `SyncAuditLog`·`QueryAuditLog` 합계를 반영합니다. 테스트에서 `create_app()`을 여러 번 호출하더라도 `prometheus_client` 전역 레지스트리의 중복 메트릭 이름 등록 에러(`ValueError: Duplicated timeseries`)가 나지 않으며, 별도 CLI 프로세스(`citeguard sync`, `citeguard ask`)가 DB에 남긴 수치까지 `/metrics` 응답에 함께 반영하기 위해서입니다.
> - **Q. `RAGEvaluator.evaluate`가 `FALLBACK_EXTRACTIVE` 상태도 `expected_nums.issubset(ans_numbers)`를 만족하면 `grounding_pass_rate` 통과로 합산하는 이유는 무엇입니까?**
>   **A.** `citeguard/eval.py:85-88`의 평가 목표는 "소형 모델이 환각을 일으키지 않고 최종 사용자에게 기대 수치(`expected_numbers`)를 정확히 전달했는가"입니다. 검색기가 정확한 청크를 1순위로 찾아내고 `GroundingVerifier`가 모델의 오답을 차단해 원문 숫자를 복구했다면 엔드투엔드 사실성 보증 계약을 충족한 것으로 봅니다.
> - **Q. `citeguard/cli.py`에서 `typer.Option(...)`을 기본값으로 직접 대입하지 않고 `Annotated[..., typer.Option(...)]`를 사용한 이유는 무엇입니까?**
>   **A.** `pyproject.toml`의 `Ruff` 린터 규칙 `B`(`flake8-bugbear`)에 포함된 `B008` 검사는 함수 시그니처 기본값에 함수 호출을 두는 패턴을 거부합니다. `Annotated` 메타데이터로 옵션을 분리하면 `ruff check`와 `mypy --strict`를 모두 통과할 수 있습니다.

**운영 한계:**
- `/metrics` 엔드포인트가 매 스크래핑 시 `DocumentChunk` 건수와 `SyncAuditLog`, `QueryAuditLog` 전체 행 합산(`SUM`) 쿼리를 실행하므로, 질의·동기화 이력이 수백만 건으로 누적되면 `/metrics` 응답 지연이 증가할 수 있습니다.
- `api.py`의 동기 엔드포인트와 `DatabaseManager.session()`은 동기 SQLAlchemy 세션 위에서 동작하므로, 동시 요청이 많은 프로덕션 환경에서는 FastAPI 이벤트 루프 블로킹을 줄이기 위해 비동기 드라이버(`aiosqlite`/`asyncpg`) 전환 또는 스레드풀 격리를 검토해야 합니다([FastAPI async def vs def 경계](../web/python-fastapi.md#async-def-vs-def-anyio-threadpool)).

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 (수록 장) | 핵심 불변식 | 주요 장애 · 공격 시나리오 | 설계 선택 및 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **수집 · 청킹 · 증분 동기화** ([1장](#ch1-incremental-chunk-sync)) | `chunk_hash = SHA-256(breadcrumb + body)`, `qdrant_point_id = uuid5`, `(document_id, chunk_hash)` 유니크, `stale` 포인트 즉시 삭제 | 표 행 중간 절단, 상위 조항 누락 고아 청크, 재동기화 시 중복 적재, 개정 후 폐지 조항 벡터 잔류 | `NOISE_TAGS_RE` + `markdownify`, `BreadcrumbChunker` 표 원자 묶음, 해시 차분(`unchanged`/`stale`/`new`), `tenacity` 배치 재시도 |
| **한국어 Hybrid RRF 검색** ([2장](#ch2-hybrid-rrf-retrieval)) | 메타데이터 등급 단조 필터(`GRADE_ALLOWED_MAP`), 원형+어간(`len >= 2`) 동시 색인, `RRF(k=60)` 순위 합산 | Dense 단독의 조항 코드(`제18조의2`) 오판, 한국어 조사(`청약철회를`) 불일치, 패러프레이즈 BM25 0건 | `kiwipiepy` 역순 `J*` 조사 절단 + 2글자 하한, `BM25Okapi(k1=1.5, b=0.75)` + Qdrant Cosine, `RRF` + 3단 타이브레이킹 |
| **3중 근거 검증 · 발췌 폴백** ([3장](#ch3-grounding-verifier-fallback)) | `LLMRawOutput` 메타데이터 격리, `chunk_uid` 실존 · `quote` 스팬 포함 · `answer_numbers <= allowed_numbers` | `0.5B` LLM 숫자 변조(`7일→14일`), 부분 숫자 구멍(`11,000→11`, `1500→15`), 미존재 ID/지어낸 인용구 | `NUMERIC_TOKEN_RE` 단어 경계 + 쉼표 제거, `breadcrumb` 숫자 합산, 위반 시 1순위 원문 발췌(`FALLBACK_EXTRACTIVE`) |
| **FastAPI · CLI · 평가 하네스** ([4장](#ch4-api-cli-and-eval-harness)) | DI `create_app` 테스트 격리, 감사 로그 영속화, 3모드 `Recall@K`·`MRR`·`grounding_pass_rate` 측정 | 전역 싱글턴 테스트 오염, `CollectorRegistry` 중복 등록 오류, 침묵하는 검색·생성 품질 회귀 | `create_app(...)` DI 팩토리, 요청별 `CollectorRegistry`, `RAGEvaluator` 3모드 비교, `Typer` `Annotated` CLI |
