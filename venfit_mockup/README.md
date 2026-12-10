# Ven:Fit 화면 목업

벤핏 채팅형 구매 업무 앱의 작동하는 목업입니다. 피그마 「Ven:Fit · 와이어프레임 › 1. 최종 와이어프레임」의 화면대로, Claude가 대화를 받고 VDF mock ERP에 실제로 조회·등록·전송합니다.

- 피그마: [1. 최종 와이어프레임](https://www.figma.com/design/PM5PXSC5tkkuq7rWRSldFe/Ven-Fit-%C2%B7-%EC%99%80%EC%9D%B4%EC%96%B4%ED%94%84%EB%A0%88%EC%9E%84?node-id=136-17177)
- 구현 기준: [docs/FEPART.md](docs/FEPART.md) (FE 담당 작성, 토큰·컴포넌트·시연 데이터)
- 명세 대비 점검: [docs/명세_대비_점검.md](docs/명세_대비_점검.md)

## 실행

Node 20 이상, 그리고 VDF mock ERP가 떠 있어야 합니다.

```bash
# 1) 저장소 루트에서 VDF mock ERP (시연 데이터 포함)
python -B mock_companies/run.py vdf --reset --demo

# 2) 이 폴더에서
cd venfit_mockup
cp .env.example .env   # ANTHROPIC_API_KEY 채우기
npm install
npm run dev            # http://localhost:5180 (화면 + /api)
```

- `#/login`에서 회사 계정(김민준 요청자, 박민수 구매 담당자)을 골라 들어갑니다. VDF 시연 계정과 같습니다.
- 피그마를 옮긴 정적 화면 목록은 `#/screens`에 남아 있습니다.
- `npm run build && npm start`는 빌드한 화면과 /api를 한 포트(5180)에서 띄웁니다.
- Claude 없이 버튼 처리와 ERP 연동만 점검: `VENFIT_STORE=/tmp/venfit-check.json VENFIT_REPLY_MS=200 node server/selfcheck.ts` (VDF에 PR과 추천 견적이 실제로 기록됨)

## 어떻게 움직이나

- **대화**: 사용자가 보낸 말을 Claude(`claude-opus-5-5`)가 받고, 도구로 VDF ERP를 조회하고 카드를 만듭니다(`server/agent.ts`). 응답 끝의 다음 할 일 버튼, 추천 칩, Tab 자동완성 후보도 Claude가 만듭니다.
- **쓰기는 버튼으로만**: ERP 구매요청 등록, 견적요청 메일 발송, ERP 추천 견적 전송은 Claude가 직접 하지 않습니다. 카드의 승인 버튼을 눌러야 `server/actions.ts`가 실행합니다.
- **VDF 연동**: 품목 조회, PR 등록(`POST /purchase/purchase-requests`), 단가·거래처 조회, 추천 견적 전송(`POST /purchase/quote-handoffs`)을 Ven:Fit 외부 API(8101)로 부릅니다. 추천 견적은 ERP에서 2차 승인이 끝난 PR만 받습니다.
- **업체 회신**: 실제 메일 수신 대신, 보낸 지 20초 뒤 ERP 단가표와 업체 DB로 만든 견적이 도착합니다(`VENFIT_REPLY_MS`). 도착하면 대화 목록에 '회신 N'이 붙습니다.
- **신규 업체**: 중앙 업체 DB 자리에 `server/data/vendor-db.json` 예시 데이터를 둡니다.
- **법률 검토**: 저장소 `docs/law_file`의 조문 원문에서 찾아 인용합니다.
- **저장**: 대화, 발송함, 견적은 `server/data/store.json`(커밋 안 함)에 둡니다. 초기화는 `POST /api/reset`.
- 거절된 요청을 다른 모델로 다시 시도하는 server-side fallback(`fallbacks: "default"`, 베타)을 켜 두었습니다.

## 구조

```
venfit_mockup/
├─ shared/contract.ts     프론트·서버가 같이 쓰는 데이터 모양(세션, 메시지, 카드, 스트림 이벤트)
├─ server/                /api: agent(Claude·도구), actions(승인 버튼), vdf(ERP 어댑터), store, api(라우터), index(배포용)
├─ src/app/               실제 앱: 로그인, 첫 화면, 대화, 카드 렌더러, API 클라이언트
├─ src/screens/           피그마를 옮긴 정적 화면(#/screens). meta를 export하면 목록에 자동으로 붙음
├─ src/components/        ChatScreen(셸), Sidebar, Composer(Tab 자동완성), Menu, ui
├─ src/styles/            FEPART §3 토큰과 공통 클래스
└─ public/brand/          로고·파비콘·마스코트
```

## 화면을 추가하거나 고칠 때

- `src/screens/s<번호>-<slug>.tsx`를 만들고 `meta`(slug·code·title·group·figma·order)를 export합니다. 피그마에 없는 화면은 `added`에 근거 기능 ID를 적습니다.
- 대화 화면은 `ChatScreen`으로 감쌉니다. 벤핏 응답은 `BotMsg`, 사용자 말은 `UserMsg`, 결과는 `Card`·`KV`·`table.tbl`, 다음 할 일은 `NextStep`(첫 버튼만 primary)을 씁니다.
- 색은 `tokens.css`의 CSS 변수만 씁니다. 새 색이 필요하면 FEPART와 OmD 원본에 먼저 반영합니다.
- 추천 칩은 `chips`(최대 3개), 빈 입력창 자동완성은 `predictions`로 줍니다. 칩 문장은 입력 중 자동완성 후보로도 쓰입니다.

## 알아 둘 점

- 모든 회사·사람·금액·메일 주소는 가상 데이터입니다. 결제 조건·최소 주문 수량, 견적 원본 문장, 진공그립텍 메일 전문은 피그마에 없어 예시로 채웠습니다.
- 법률 검토(10-F)의 조문 발췌는 저장소 `docs/law_file`의 하도급법 원문을 옮겼고, 판정 내용은 예시입니다.
- Pretendard는 CDN(jsDelivr)에서 불러옵니다.
