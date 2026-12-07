-- 가상 데이터. 실제 회사·거래처와 관계없음. 사업자번호는 형식만 흉내 낸 가짜 값.
INSERT INTO site VALUES ('D01','IC','인천 1공장'),('D01','AS','안성 2공장');
INSERT INTO employee VALUES
 ('D01','E1001','정생산','생산팀'),('D01','E2001','윤구매','구매팀'),('D01','E2002','오승인','구매팀'),
 ('D01','E3001','서자재','자재팀'),('D01','E3002','남품질','품질팀'),('D01','E9001','안구매','안성 구매팀');
INSERT INTO site_permission VALUES
 ('D01','IC','E1001','PUR_REQ','create'),('D01','IC','E1001','PUR_REQ','read'),('D01','IC','E1001','MST','read'),
 ('D01','IC','E2001','PUR_REQ','read'),('D01','IC','E2001','PUR_REQ','create'),('D01','IC','E2001','PUR_ORD','create'),('D01','IC','E2001','PUR_ORD','read'),
 ('D01','IC','E2001','PUR_ORD','close'),('D01','IC','E2001','QT_IN','create'),('D01','IC','E2001','QT_IN','read'),('D01','IC','E2001','MST','read'),('D01','IC','E2001','RCV','read'),
 ('D01','IC','E2002','PUR_REQ','read'),('D01','IC','E2002','PUR_REQ','approve'),('D01','IC','E2002','PUR_REQ','close'),('D01','IC','E2002','PUR_ORD','read'),
 ('D01','IC','E3001','RCV','create'),('D01','IC','E3001','RCV','read'),('D01','IC','E3001','RCV','post'),('D01','IC','E3001','PUR_ORD','read'),
 ('D01','IC','E3002','QC','create'),('D01','IC','E3002','RCV','read'),
 ('D01','AS','E9001','PUR_REQ','read'),('D01','AS','E9001','PUR_ORD','create'),('D01','AS','E9001','PUR_ORD','read'),('D01','AS','E9001','MST','read');
INSERT INTO item VALUES
 ('D01','SV-50','위생 버터플라이 밸브','50A, SUS316L, 클램프형','EA'),
 ('D01','FG-50','페룰 가스켓','50A, EPDM','EA'),
 ('D01','CL-50','헤룰 클램프','50A, SUS304','EA');
INSERT INTO vendor VALUES ('D01','V100','한맥위생','000-00-00001'),('D01','V200','청솔기계','000-00-00002');
INSERT INTO item_price_version VALUES
 ('D01','P-SV50-STD','SV-50',NULL,'KRW',98000,'2026-01-01',NULL),
 ('D01','P-SV50-V100-25','SV-50','V100','KRW',90000,'2025-01-01','2026-01-01'),
 ('D01','P-SV50-V100','SV-50','V100','KRW',95000,'2026-01-01',NULL),
 ('D01','P-SV50-V200','SV-50','V200','KRW',99000,'2026-01-01',NULL),
 ('D01','P-FG50-STD','FG-50',NULL,'KRW',1500,'2026-01-01',NULL),
 ('D01','P-FG50-V100','FG-50','V100','KRW',1400,'2026-01-01',NULL);
-- 인천: 입고의뢰 없이 바로 입고, 검사 필수 / 안성: 입고의뢰 필수, 검사 생략
INSERT INTO purchase_stage_policy VALUES ('D01','IC',1,0,1),('D01','AS',1,1,0);
