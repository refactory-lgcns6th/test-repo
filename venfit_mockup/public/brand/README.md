# Ven:Fit 웹 개발용 브랜드 에셋

확정안은 A3 ‘더 짧게’ 로고와 A안 ‘라인 배지’ 블랙 글라스 마스코트입니다.

## 바로 적용할 파일

| 화면 | 권장 파일 | 표시 크기 |
| --- | --- | --- |
| 기본 웹 헤더 | `logo/venfit-web-120x32.svg` | 120 × 32 px |
| 좁은 헤더 | `logo/venfit-web-96x24.svg` | 96 × 24 px |
| 브라우저 파비콘 | `logo/venfit-favicon-32.svg` | 32 × 32 px |
| 파비콘 PNG 대체 파일 | `logo/venfit-favicon-16.png` | 16 × 16 px |
| 채팅 아바타 | `mascot/avatar-32/venfit-mascot-a-{state}.svg` | 32 × 32 px |

SVG를 기본으로 사용하세요. PNG가 필요하면 1배 파일 또는 `@2x` 파일을 사용하세요. `@2x` 파일도 화면에서는 같은 표시 크기로 지정하면 됩니다. 헤더와 마스코트 에셋의 배경은 투명합니다. 파비콘의 검은 사각형은 아이콘에 포함되어 있습니다.

## 채팅 상태별 파일명

| 상태 | `{state}` |
| --- | --- |
| 기본 | `idle` |
| 입력 중 | `typing` |
| 분석 중 | `thinking` |
| 처리 중 | `working` |
| 승인 대기 | `awaiting-approval` |
| 완료 | `completed` |
| 확인 필요 | `needs-review` |
| 오류 | `error` |

`mascot/master-76/`에는 같은 표정의 76 × 76 px 원본 SVG와 PNG가 있습니다. `logo/venfit-a3-symbol-master.svg`는 워드마크 없이 VF 심볼만 필요한 경우에 사용하세요.

- [Figma 최종 웹 로고](https://www.figma.com/design/alYK8HIslbNBZyYuWgXxxC?node-id=99-1092)
- [Figma A안 라인 배지](https://www.figma.com/design/alYK8HIslbNBZyYuWgXxxC?node-id=91-606)
