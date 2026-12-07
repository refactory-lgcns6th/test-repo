-- 인천 생산팀이 올린 청구품의 (승인 완료): 위생 밸브 10개 + 페룰 가스켓 20개
INSERT INTO approval_request(company_code,site_code,request_no,requested_by,requested_on,need_by,reason,approval_state,approved_by,approved_at)
 VALUES ('D01','IC','QP20261201001','E1001','2026-12-01','2026-12-18','CIP 라인 밸브 교체','approved','E2002','2026-12-01 14:00:00');
INSERT INTO approval_request_line VALUES ('D01','IC','QP20261201001',1,'SV-50',10000),('D01','IC','QP20261201001',2,'FG-50',20000);
