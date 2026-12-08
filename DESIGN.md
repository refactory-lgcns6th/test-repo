# VDF디스플레이 구매 ERP Design System

<!-- design-md:section experience -->
## 1. Experience

<!-- design-md:claim scope kind=product-surface lang=en -->
### Scope

대기업 제조사 구매 담당자가 하루 종일 쓰는 업무 화면. 위 셸 바, 목록 → 상세(오브젝트 페이지) 흐름, 촘촘한 표와 양식. 흰 면과 옅은 회색 바탕, 그래파이트 셸 바, VDF 마젠타 하나만 동작과 선택에 씀.
<!-- design-md:claim-end -->

<!-- design-md:claim primary-tasks kind=user-outcomes count=5 lang=en -->
### Primary tasks

- 구매요청 목록에서 승인 단계별로 걸러 보고 상세를 열기

- 구매요청 1차·2차 승인

- 견적요청서 작성, 공급사 추가, 회신 견적 비교

- Ven:Fit이 보낸 추천 견적 확인 후 발주 확정

- 관리자가 사업장·부서·사용자·품목·거래처·단가표 등록
<!-- design-md:claim-end -->

### Design direction

- SAP Fiori의 업무 화면 배치(셸 바, 오브젝트 페이지 머리, 아이콘 탭 바, 목록 보고서)를 따르되 제품 이름·로고·전용 서체·색은 쓰지 않음

- IBM 공개 화면처럼 흰 면과 회색 층, 그림자 없이 테두리로 구분

- 셸 바만 어두운 그래파이트, 나머지는 밝은 면

### Principles

- 목록 → 상세 → 동작의 순서가 모든 문서에서 같음

- 강조색은 VDF 마젠타 하나: 주 동작 버튼, 링크, 현재 메뉴·탭·선택 행

- 상태는 색 박스 대신 색 글자와 작은 점(오브젝트 상태)

- 숫자는 오른쪽 정렬, 고정폭 숫자

### Avoid

- 알약 배지와 색 칠한 상태 상자를 늘어놓기

- 그라데이션, 그림자로 띄운 카드, 이모지 아이콘

- 한 화면에 주 동작 버튼 두 개 이상

- SAP·IBM 로고·제품명 사용, SAP 전용 서체(72) 사용

<!-- design-md:section foundations -->
## 2. Foundations

<!-- design-md:claim foundations kind=rules-or-constraints lang=en -->
### Semantic tokens

- **color.border**: `#D9DDE3` — 표 줄, 패널 테두리
- **color.border-strong**: `#A9B1BC` — 입력창 테두리
- **color.brand**: `#B0124F` — VDF 마젠타. 주 동작 버튼, 링크, 현재 메뉴·탭, 선택 표시
- **color.brand-hover**: `#8C0E3F` — 주 동작 hover·눌림
- **color.brand-soft**: `#FBEAF0` — 선택된 행, 현재 탭 바탕
- **color.canvas**: `#FFFFFF` — 표, 양식, 오브젝트 머리, 대화상자 면
- **color.critical**: `#A3520A` — 대기·긴급 상태 글자와 점
- **color.information**: `#2F5FA8` — 진행 중 상태(1차 승인, 발송됨) 글자와 점. 강조색과 섞지 않음
- **color.ink**: `#1B2433` — 본문 글자
- **color.negative**: `#B3261E` — 오류·취소·반려 글자와 점
- **color.on-shell**: `#FFFFFF` — 셸 바 위 글자
- **color.on-shell-muted**: `#C9C9CF` — 셸 바 위 보조 글자, 현재 아닌 메뉴
- **color.page**: `#F5F6F7` — 페이지 바탕
- **color.positive**: `#1E7A3C` — 승인 완료·발주 상태 글자와 점
- **color.shell**: `#212226` — 셸 바(맨 위 막대) 바탕
- **color.surface-hover**: `#F0F2F5` — 행·메뉴 hover
- **color.text-secondary**: `#556070` — 라벨, 메타, 표 머리
- **motion.duration-fast**: `120ms` — hover, 탭 전환
- **motion.duration-live**: `2400ms` — 진행 중 단계가 천천히 옅어졌다 돌아오는 한 주기
- **radius.full**: `9999px` — 상태 점, 아바타
- **radius.md**: `8px` — 패널, 대화상자
- **radius.sm**: `4px` — 버튼, 입력창, 탭
- **size.control**: `36px` — 버튼·입력 높이(데스크톱 업무 화면)
- **size.shell**: `48px` — 셸 바 높이
- **space.unit**: `4px` — 간격 기본 단위

### Contrast pairs

- color.ink on color.canvas: minimum 4.5:1
- color.text-secondary on color.canvas: minimum 4.5:1
- color.text-secondary on color.page: minimum 4.5:1
- color.brand on color.canvas: minimum 4.5:1
- color.brand on color.brand-soft: minimum 4.5:1
- color.on-shell on color.shell: minimum 4.5:1
- color.on-shell-muted on color.shell: minimum 4.5:1
- color.canvas on color.brand-hover: minimum 4.5:1
- color.positive on color.canvas: minimum 4.5:1
- color.critical on color.canvas: minimum 4.5:1
- color.negative on color.canvas: minimum 4.5:1
- color.information on color.canvas: minimum 4.5:1

### Reduced motion

Required.

### Foundation rules

- 그림자는 대화상자와 알림에만. 나머지 면 구분은 color.border 1px

- color.brand는 한 화면의 주 동작 하나와 링크·현재 위치·선택에만

- 상태 색(positive·critical·negative·information)은 글자와 6px 점에만 쓰고 면을 칠하지 않음

- 간격은 space.unit의 배수

- 진행 중인 단계(진행 단계의 현재 칸, 변경 기록의 최신 상태)만 color.brand 굵은 글자로 motion.duration-live 주기로 천천히 깜빡임. 끝난 문서는 깜빡이지 않음

- prefers-reduced-motion이면 전환과 깜빡임을 끔
<!-- design-md:claim-end -->

<!-- design-md:section typography-assets -->
## 3. Typography & Assets

### Type roles

| Role | Usage | Family | Size | Weight | Line height |
|---|---|---|---|---|---|
| title | 오브젝트 페이지 제목(문서 번호) | IBM Plex Sans KR, Malgun Gothic, sans-serif | 22px | 600 | 1.3 |
| heading | 구역 제목, 대화상자 제목 | IBM Plex Sans KR, Malgun Gothic, sans-serif | 16px | 600 | 1.4 |
| body | 본문, 표, 입력 | IBM Plex Sans KR, Malgun Gothic, sans-serif | 14px | 400 | 1.5 |
| label | 필드 라벨, 표 머리, 메타 | IBM Plex Sans KR, Malgun Gothic, sans-serif | 12px | 500 | 1.4 |

### Assets

| Asset | Kind | Source status | License status | Source | Notes |
|---|---|---|---|---|---|
| ibm-plex-sans-kr | font | official | verified | Google Fonts | SIL Open Font License 1.1 |

### Rules

- 한국어는 word-break: keep-all, 숫자는 tabular-nums

- 굵기는 400·500·600만

- 글자 크기는 네 단계만

<!-- design-md:section components-states -->
## 4. Components & States

### Component: shell-bar

**Semantics:** header 안 nav. 현재 메뉴는 aria-current=page

- Anatomy: 회사 표시, 앱 이름, 메뉴, 로그인 계정 선택
- Variants: 기본
- States: default, hover, focus-visible, current
- Token references: color.shell, color.on-shell, color.on-shell-muted, color.brand, size.shell

- Interaction kind: interactive

#### State applicability

| State | Applicability | Reason |
|---|---|---|
| default | applicable |  |
| hover | applicable |  |
| focus-visible | applicable |  |
| disabled | not-applicable | 이 컴포넌트에는 해당 상태가 없음 |
| loading | not-applicable | 이 컴포넌트에는 해당 상태가 없음 |
| error | not-applicable | 이 컴포넌트에는 해당 상태가 없음 |
| success | not-applicable | 이 컴포넌트에는 해당 상태가 없음 |

### Component: button

**Semantics:** button 요소. 한 화면의 강조(emphasized) 버튼은 하나

- Anatomy: label
- Variants: emphasized: 마젠타 면에 흰 글자, default: 흰 면에 마젠타 글자와 테두리, transparent: 테두리 없는 마젠타 글자
- States: default, hover, focus-visible, disabled
- Token references: color.brand, color.brand-hover, color.canvas, color.border-strong, radius.sm, size.control

- Interaction kind: interactive

#### State applicability

| State | Applicability | Reason |
|---|---|---|
| default | applicable |  |
| hover | applicable |  |
| focus-visible | applicable |  |
| disabled | applicable |  |
| loading | not-applicable | 요청 중에는 알림으로 알림 |
| error | not-applicable | 오류는 알림으로 알림 |
| success | not-applicable | 결과는 화면이 바뀌는 것으로 보여 줌 |

### Component: text-input

**Semantics:** input·select·textarea와 연결된 label

- Anatomy: label, field
- Variants: 한 줄, 여러 줄, 날짜, 선택 목록
- States: default, hover, focus-visible, disabled, error
- Token references: color.canvas, color.border-strong, color.brand, color.negative, radius.sm, size.control

- Interaction kind: interactive

#### State applicability

| State | Applicability | Reason |
|---|---|---|
| default | applicable |  |
| hover | applicable |  |
| focus-visible | applicable |  |
| disabled | applicable |  |
| loading | not-applicable | 입력창은 불러오는 상태가 없음 |
| error | applicable |  |
| success | not-applicable | 통과는 따로 표시하지 않음 |

### Component: list-report-table

**Semantics:** table. 행은 tabindex=0, Enter로 상세 열기

- Anatomy: 열 머리, 행, 숫자 열
- Variants: 목록 보고서, 상세 안 품목 표
- States: default, hover, focus-visible, selected
- Token references: color.canvas, color.border, color.surface-hover, color.brand-soft, color.text-secondary

- Interaction kind: interactive

#### State applicability

| State | Applicability | Reason |
|---|---|---|
| default | applicable |  |
| hover | applicable |  |
| focus-visible | applicable |  |
| disabled | not-applicable | 모든 행은 열 수 있음 |
| loading | not-applicable | 목록 전체를 한 번에 그림 |
| error | not-applicable | 오류는 알림으로 |
| success | not-applicable | 행 단위 완료 없음 |

### Component: object-header

**Semantics:** 현재 단계는 aria-current=step

- Anatomy: 문서 종류, 문서 번호 제목, 주 동작 버튼, 진행 단계
- Variants: 구매요청, 견적요청 발송 건, 발주
- States: default
- Token references: color.canvas, color.border, color.brand, color.text-secondary

- Interaction kind: non-interactive
- Interaction reason: 보여 주기만 하고 동작은 안의 버튼이 함

### Component: icon-tab-bar

**Semantics:** role=tablist·tab·tabpanel, aria-selected

- Anatomy: 탭, 탭 패널
- Variants: 상세 탭
- States: default, hover, focus-visible, selected
- Token references: color.brand, color.text-secondary, color.border, motion.duration-fast

- Interaction kind: interactive

#### State applicability

| State | Applicability | Reason |
|---|---|---|
| default | applicable |  |
| hover | applicable |  |
| focus-visible | applicable |  |
| disabled | not-applicable | 모든 탭은 열 수 있음 |
| loading | not-applicable | 탭 내용은 문서와 함께 불러옴 |
| error | not-applicable | 탭 단위 오류 없음 |
| success | not-applicable | 탭 단위 완료 없음 |

### Component: object-status

**Semantics:** 색만으로 뜻을 전하지 않게 글자를 함께 씀

- Anatomy: 6px 점, 상태 글자
- Variants: positive, critical, negative, information, neutral
- States: default
- Token references: color.positive, color.critical, color.negative, color.information, color.text-secondary, radius.full

- Interaction kind: non-interactive
- Interaction reason: 상태를 보여 주기만 함

### Component: dialog

**Semantics:** dialog 요소, aria-labelledby

- Anatomy: 제목, 본문, 버튼 줄
- Variants: 확인, 입력
- States: default
- Token references: color.canvas, color.border, radius.md

- Interaction kind: non-interactive
- Interaction reason: 안의 버튼과 입력이 동작함

### Rules

- 주 동작은 오브젝트 머리 제목 오른쪽 첫 버튼

- 상태는 object-status로만 표시

<!-- design-md:section layout-platforms -->
## 5. Layout & Platforms

### Responsive constraints

- Minimum supported width: 320px
- Reflow target: 200% zoom

### Layout rules

- 셸 바 → 이동 경로·필터 줄 → 본문. 목록은 표 위에 건수 줄

- 상세는 본문과 오른쪽 기록 열 두 단, 1024px 아래에서는 한 단

- 넓은 표는 자기 상자 안에서 가로 스크롤

### Platform: web

- 데스크톱 1280~1440px 우선
- 파이썬 표준 라이브러리 서버가 내주는 정적 HTML 한 파일

<!-- design-md:section content-locales -->
## 6. Content & Locales

### Voice

- 업무 화면 문구는 합니다체, 짧고 구체적으로

- 버튼은 동사로 끝냄: 승인, 발주 확정, 저장

### Terminology

| Term | Preferred form |
|---|---|
| 견적요청서 | RFQ. 구매팀이 공급사에 보내는 문서 |
| 구매요청 | PR. 요청 부서가 올리는 문서 |
| 발송 건 | 견적요청서를 공급사 한 곳에 보낸 것 |
| 추천 견적 | Ven:Fit이 순위를 매겨 보낸 견적 |

### Locale: ko (supported)

- word-break: keep-all
- 날짜는 2026-12-08, 금액은 115,000원

<!-- design-md:section governance -->
## 7. Governance

<!-- design-md:claim authority kind=project-system lang=en -->
### Authority

This document is the project design contract for the declared scope.
<!-- design-md:claim-end -->

<!-- design-md:claim application-priority order=prompt-fact,repository-fact,system-contract,reference-inspiration lang=en -->
### Application priority

1. Direct user instructions for the requested scope.
2. Repository facts.
3. This system contract.
4. Reference inspiration.
<!-- design-md:claim-end -->

<!-- design-md:claim unknowns policy=absent-at-smallest-unresolved-boundary lang=en -->
### Unknowns

Omit only the smallest unresolved value or group. Do not replace it with a plausible default.
<!-- design-md:claim-end -->

<!-- design-md:claim changes policy=review-record-validate-before-adoption lang=en -->
### Changes

Record, review, and validate changes before adoption.
<!-- design-md:claim-end -->

### Project priority details

1. 접근성(대비 4.5:1, 키보드)

2. 강조색 한 가지

3. 업무 밀도

### Additional change rules

- DESIGN.md는 직접 고치지 않고 graph를 고쳐 다시 컴파일

- 새 색은 담당자 승인 뒤 추가
