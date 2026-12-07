INSERT INTO code_detail VALUES ('PR','10','등록'),('PR','20','검토 완료'),('PR','30','구매 승인');
-- 인수인계서 시나리오의 구매요청: 인천 설비팀 kim, 밸브 10개 + 가스켓 20개
INSERT INTO purchase_request(id,company_id,plant_code,requested_by,requested_on,need_by,reason,pa_001)
 VALUES (1042,'C01','IC','kim','2026-12-01','2026-12-18','2라인 냉각수 밸브 누수, 교체용','10');
INSERT INTO purchase_request_line VALUES ('C01',1042,1,'VALVE-DN30','EA',10000),('C01',1042,2,'GASKET-DN30','EA',20000);
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at)
 VALUES ('C01','IC','kim','purchase_request','PR-1042',NULL,'10','구매요청 등록','2026-12-01 09:00:00');
