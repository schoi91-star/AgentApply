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
- 커밋 8개, 최신: `8fe3362 review: apply all efficiency and security findings`

## 작동 상태

- `python -c "from app.main import app"` 통과 — 라우트 16개 전부 마운트
- `npm run typecheck && npm run build` 통과
- 에러 경로 검증 완료 (fake docx → 400, 손상 pdf → 400, 용량 초과 → 413,
  8회 초과 업로드 → 429, LLM 미설정 → 503, DB 미설정 → 503)
- DOCX/PDF 렌더 한글 이름 포함 정상 (`정수영 (Suyong Choi)` 테스트됨)

## 바로 돌려 보고 싶을 때 (제일 빠른 경로)

1. `.env`에 실제 값 채우기 — 현재는 `REPLACE_ME` 플레이스홀더
   - `ANTHROPIC_API_KEY=sk-ant-...`
   - `SUPABASE_URL=https://<프로젝트>.supabase.co`
   - `SUPABASE_KEY=<service-role 또는 anon>`
2. Supabase SQL 에디터에서 `backend/migrations/0001_initial.sql` 1회 실행
   (resumes/jds/matches/rewrites 테이블 + rewrite_status enum)
3. Backend:
   ```bash
   cd backend
   . .venv/Scripts/activate
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
4. Frontend:
   ```bash
   cd frontend
   npm run dev
   ```
5. http://localhost:5173 → Home에서 Anthropic/Supabase 모두 녹색 `true`면 준비 완료

## 아직 안 건드린 것 (= 다음 작업 후보)

우선순위 순:

1. **실제 end-to-end 스모크**: 사용자가 직접 이력서 업로드→JD→매치→
   재작성→export까지 한 번 돌려본 뒤 프롬프트 품질을 보고 튜닝.
   이 단계에서 LLM 출력이 기대대로인지(특히 rewrite의 impact 분포,
   match의 justification 구체성) 체감 검증이 필요.
2. **M6 — rewrite generate delete+insert 경합**: 단일 사용자 전제라
   의도적으로 남겨둠. 멀티 탭에서 동시에 Generate를 누르면 중복 가능.
   해결하려면 Postgres RPC/transaction 필요. 긴급하진 않음.
3. **v2 후보** (PROJECT_CLAUDE.md의 "Out of scope for v1" 항목):
   Chrome Extension / cover letter / company research / JD scouting /
   application tracking / interview prep.
4. **Rewrite 재생성이 이전 reject 결정을 참고하지 않는 문제**:
   같은 bullet에 reject된 제안을 다시 제안할 수 있음. 프롬프트에
   rejected IDs를 넣어주면 해결 가능.
5. **배포**: `deploy/README_DEPLOY.md` 대로 VPS 올릴 때. 사용자 직접
   수행하기로 되어 있어 Claude Code가 자동으로 하지 않음.

## 중요한 설계 결정 (혼동 방지)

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
- `backend/app/services/` — 파일 검증/파싱/렌더/merge.
- `frontend/src/pages/` — 4페이지 (Home, Upload, JobMatch, Review).
- `frontend/src/lib/types.ts` — 백엔드 Pydantic 스키마 거울.
  localStorage 키는 `LAST_RESUME_KEY` / `LAST_JD_KEY` / `LAST_MATCH_KEY`.

## 되짚어야 할 파일 (건드릴 때 주의)

- `PROJECT_CLAUDE.md` — 설계 결정의 source of truth. 코드와 충돌 시
  문서 먼저 업데이트.
- `backend/app/llm.py` — 모든 LLM 호출의 관문. 타임아웃/캐싱/
  retry-once-on-parse-failure/에러 매핑 전부 여기.
- `backend/app/rate_limit.py` — 공유 Limiter. 새 LLM 엔드포인트
  추가하면 여기서 import해서 `@limiter.limit("...")` 붙이기.
- `backend/migrations/0001_initial.sql` — 스키마 변경 시 새 파일
  (`0002_*.sql`) 추가. 기존 파일 수정 금지.
