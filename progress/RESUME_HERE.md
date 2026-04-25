# 다음에 이어서 시작할 때 제일 먼저 열어볼 문서

이 프로젝트에 다시 들어왔다면 **이 문서와 `PROJECT_CLAUDE.md` 두 개만
먼저 읽으세요.** 나머지는 필요할 때 참조.

## 지금까지 뭐가 끝났나

- Stage 1–7 전부 완료 (`progress/stage_1_summary.md` … `stage_7_summary.md`)
- Stage 7까지 끝낸 뒤 **전체 효율성/보안 리뷰 반영**
  (`progress/review_fixes_summary.md`): H1 LLM 타임아웃, H2 텍스트 cap,
  H3 slowapi rate limit, M1 stage-gate import 제거, M2 lifespan,
  M3 파서 예외→400, M4 DOCX 내부구조 검증, M5 size 사전 체크,
  M7 list_resumes projection, M8 docx 죽은 코드, M9 RFC 5987 파일명,
  P1 Anthropic prompt caching.
- **Supabase → SQLite 마이그레이션 완료** (2026-04-23). 로컬 단일 사용자
  툴이라 호스팅 Postgres 의존성을 덜어냈다. 스키마는 `app/db.py`에
  인라인으로 정의돼 있고 첫 요청에 `data/agentapply.db`로 자동 생성.
  외부 마이그레이션 스텝 없음.

## 작동 상태

- `python -c "from app.main import app"` 통과 — 라우트 전부 마운트
- `npm run typecheck && npm run build` 통과
- `/api/health` → `{anthropic_configured:true, db_configured:true}`
- DOCX/PDF 렌더 한글 이름 포함 정상 (유니코드/RFC 5987 파일명 인코딩 확인)

## 바로 돌려 보고 싶을 때 (제일 빠른 경로)

1. `.env`에 `ANTHROPIC_API_KEY=sk-ant-...` 채우기. 끝. SQLite 경로는
   기본값(`data/agentapply.db`)이라 건드릴 필요 없음.
2. Backend:
   ```bash
   cd backend
   . .venv/Scripts/activate
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   → 첫 요청에 `data/agentapply.db` 자동 생성, 4개 테이블 + 인덱스
     자동 세팅.
3. Frontend:
   ```bash
   cd frontend
   npm run dev
   ```
4. http://localhost:5173 → Home에서 Anthropic/Database 모두 녹색 `true`면
   준비 완료.

## 아직 안 건드린 것 (= 다음 작업 후보)

우선순위 순:

1. **실제 end-to-end 스모크**: 사용자가 직접 이력서 업로드→JD→매치→
   재작성→export까지 한 번 돌려본 뒤 프롬프트 품질을 보고 튜닝.
   이 단계에서 LLM 출력이 기대대로인지(특히 rewrite의 impact 분포,
   match의 justification 구체성) 체감 검증이 필요.
2. **M6 — rewrite generate delete+insert 경합**: 단일 사용자 전제라
   의도적으로 남겨둠. 멀티 탭에서 동시에 Generate를 누르면 중복 가능.
   SQLite로 옮긴 지금 `BEGIN IMMEDIATE` 한 번 감싸면 쉽게 해결됨.
3. **v2 후보** (PROJECT_CLAUDE.md의 "Out of scope for v1" 항목):
   Chrome Extension / cover letter / company research / JD scouting /
   application tracking / interview prep.
4. **Rewrite 재생성이 이전 reject 결정을 참고하지 않는 문제**:
   같은 bullet에 reject된 제안을 다시 제안할 수 있음. 프롬프트에
   rejected IDs를 넣어주면 해결 가능.
5. **배포**: `deploy/README_DEPLOY.md` 대로 VPS 올릴 때. SQLite 파일은
   `/var/lib/agentapply/` 같은 영속 경로로 `SQLITE_PATH` 지정하면 됨.
   사용자 직접 수행.

## 중요한 설계 결정 (혼동 방지)

- **DB는 SQLite (not Supabase)**: 단일 사용자 로컬 툴이라 호스팅
  Postgres 불필요. 스키마는 `backend/app/db.py`의 `_SCHEMA_DDL` 상수,
  첫 연결 시 `CREATE TABLE IF NOT EXISTS`로 자동 세팅. 별도 마이그레이션
  파일/폴더 없음. JSON 컬럼은 TEXT + `json.dumps`/`json.loads`, UUID는
  Python `uuid4().hex`, timestamp는 ISO-8601 문자열.
- **PDF 렌더는 reportlab (not weasyprint)**: 윈도우에서 GTK3 강제
  요구를 피하려고 Stage 2에서 교체. `PROJECT_CLAUDE.md`에 반영됨.
- **API 응답 body 필드명은 `resume` (not `json`)**: Pydantic v2의
  `.json()` 메서드 충돌 회피용. DB 컬럼명은 여전히 `json`.
- **LLM 응답은 서버가 재검증**: 점수 clamp, bullet ID 화이트리스트
  필터, 원본 텍스트는 resume JSON 권위본에서 가져옴.
- **"Decided" rewrite는 재생성 시 보존**: 이미 accept/reject/edit
  한 rewrite는 regenerate가 건드리지 않음 (히스토리).

## 프로젝트 전체 구조 힌트

자세한 구조는 `progress/final_summary.md`의 "Repo layout" 섹션에
있음. 핵심만:

- `backend/app/agents/` — 4개 에이전트 (resume_parser, jd_analyzer,
  match_scorer, rewrite). 모두 `app/llm.py`의 `call_json`을 통함.
- `backend/app/routes/` — 5개 리소스 (resume, jd, match, rewrite,
  export). 전부 `main.py`에서 직접 import됨.
- `backend/app/db.py` — SQLite 연결 싱글톤 + 테이블별 헬퍼 함수.
  라우트는 이 모듈의 함수만 호출하고 raw SQL은 쓰지 않음.
- `backend/app/services/` — 파일 검증/파싱/렌더/merge.
- `frontend/src/pages/` — 4페이지 (Home, Upload, JobMatch, Review).
- `frontend/src/lib/types.ts` — 백엔드 Pydantic 스키마 거울.
  localStorage 키는 `LAST_RESUME_KEY` / `LAST_JD_KEY` / `LAST_MATCH_KEY`.

## 되짚어야 할 파일 (건드릴 때 주의)

- `PROJECT_CLAUDE.md` — 설계 결정의 source of truth. 코드와 충돌 시
  문서 먼저 업데이트.
- `backend/app/db.py` — 스키마와 모든 DB 접근의 관문. 컬럼 추가/변경
  시 `_SCHEMA_DDL`과 헬퍼 함수 둘 다 손대야 함. 기존 DB 파일이 있으면
  `CREATE TABLE IF NOT EXISTS`만으로는 반영이 안 되니, 개발 중에는
  `data/agentapply.db`를 지우고 재시작하거나 `ALTER TABLE` DDL을
  `_SCHEMA_DDL` 끝에 append.
- `backend/app/llm.py` — 모든 LLM 호출의 관문. 타임아웃/캐싱/
  retry-once-on-parse-failure/에러 매핑 전부 여기.
- `backend/app/rate_limit.py` — 공유 Limiter. 새 LLM 엔드포인트
  추가하면 여기서 import해서 `@limiter.limit("...")` 붙이기.
