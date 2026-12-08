-- 인수인계서 시나리오의 구매요청: 인천 설비팀 kim, 밸브 10개 + 가스켓 20개
INSERT INTO purchase_request(id,company_id,plant_code,requested_by,requested_on,need_by,reason,pa_001,dept_code)
 VALUES (1042,'C01','IC','kim','2026-12-01','2026-12-18','2라인 냉각수 밸브 누수, 교체용','10','FAC');
INSERT INTO purchase_request_line(company_id,request_id,line_no,product_code,uom_code,qty_milli) VALUES ('C01',1042,1,'VALVE-DN30','EA',10000),('C01',1042,2,'GASKET-DN30','EA',20000);
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at)
 VALUES ('C01','IC','kim','purchase_request','PR-1042',NULL,'10','구매요청 등록','2026-12-01 09:00:00');

-- ===== 시연 데이터 추가분: 목록마다 20건 안팎 =====
INSERT INTO purchase_request(id,company_id,plant_code,requested_by,requested_on,need_by,reason,pa_001,dept_code) VALUES
 (1022,'C01','IC','kim','2026-11-10','2026-11-24','클린룸 3베이 FFU 풍량 저하, 모터·필터 교체','10','FAC'),
 (1023,'C01','IC','jang','2026-11-11','2026-11-26','글라스 반송 중 정전기 파손 증가, 로더부 이오나이저 교체','20','PRD'),
 (1024,'C01','IC','kim','2026-11-12','2026-11-28','증착 챔버 정기 PM 소모품','30','FAC'),
 (1025,'C01','IC','kim','2026-11-13','2026-11-30','반송 로봇 3호기 Z축 벨트 마모','10','FAC'),
 (1026,'C01','PT','kwon','2026-11-14','2026-12-02','모듈 라미네이터 공압 실린더 누기','20','FAC'),
 (1027,'C01','IC','kim','2026-11-15','2026-12-04','기판 반송 로봇 2·3호기 정기 오버홀','30','FAC'),
 (1028,'C01','IC','kim','2026-11-16','2026-12-06','증착 챔버 도어 O링 리크, 진공도 저하','10','FAC'),
 (1029,'C01','IC','jang','2026-11-17','2026-12-08','실런트 경화 UV 램프 수명 도래(3,000시간)','20','PRD'),
 (1030,'C01','IC','song','2026-11-18','2026-12-10','ESD 불량 분석, 검사실 이오나이저 증설','30','QA'),
 (1031,'C01','PT','kwon','2026-11-19','2026-12-12','모듈 공장 제어반 릴레이·퓨즈 예비품 보충','10','FAC'),
 (1032,'C01','IC','jang','2026-11-20','2026-12-04','6세대 글라스 카세트 슬롯 변형, 투입 수량 부족','20','PRD'),
 (1033,'C01','IC','song','2026-11-21','2026-12-06','패널 외관 검사대 클린룸 소모품','30','QA'),
 (1034,'C01','IC','kim','2026-11-22','2026-12-08','PCW 순환펌프 메커니컬 씰 누수, 온도 감시 센서 동시 교체','10','FAC'),
 (1035,'C01','IC','jang','2026-11-23','2026-12-10','증착 마스크 교체 작업용 내열 테이프·와이퍼','20','PRD'),
 (1036,'C01','PT','kwon','2026-11-24','2026-12-12','모듈 3라인 신규 셋업','30','FAC'),
 (1037,'C01','IC','kim','2026-11-25','2026-12-14','증착 챔버 온도센서 드리프트, 교정 불가분 교체','10','FAC'),
 (1038,'C01','IC','jang','2026-11-26','2026-12-16','글라스 로더 흡착 패드 마모로 이송 에러 증가','20','PRD'),
 (1039,'C01','IC','song','2026-11-27','2026-12-18','클린룸 파티클 기준 초과 베이, 필터 교체','30','QA'),
 (1040,'C01','IC','kim','2026-11-28','2026-12-20','UV 경화기 램프·제어 릴레이 교체','30','FAC'),
 (1041,'C01','PT','kwon','2026-11-29','2026-12-22','모듈 공장 반송 로봇 케이블 단선','30','FAC');
INSERT INTO purchase_request_line(company_id,request_id,line_no,product_code,uom_code,qty_milli) VALUES
 ('C01',1022,1,'FFU-1175','EA',2000),
 ('C01',1022,2,'FILTER-ULPA','EA',2000),
 ('C01',1023,1,'ION-BAR','EA',3000),
 ('C01',1023,2,'PAD-VAC','EA',20000),
 ('C01',1024,1,'GLOVE-NIT','BOX',4000),
 ('C01',1024,2,'WIPER-CR','BOX',5000),
 ('C01',1024,3,'OIL-PFPE','EA',6000),
 ('C01',1025,1,'BELT-TIMING','EA',5000),
 ('C01',1025,2,'BEARING-6205','EA',4000),
 ('C01',1026,1,'CYL-AIR-32','EA',7000),
 ('C01',1026,2,'SOL-VALVE-24','EA',4000),
 ('C01',1027,1,'CABLE-ROBOT','RL',1000),
 ('C01',1027,2,'BELT-TIMING','EA',6000),
 ('C01',1027,3,'BEARING-6205','EA',9000),
 ('C01',1028,1,'ORING-FFKM','SET',2000),
 ('C01',1028,2,'OIL-PFPE','EA',2000),
 ('C01',1029,1,'LAMP-UV','EA',4000),
 ('C01',1030,1,'ION-BAR','EA',2000),
 ('C01',1030,2,'GLOVE-NIT','BOX',2000),
 ('C01',1030,3,'WIPER-CR','BOX',2000),
 ('C01',1031,1,'RELAY-24V','EA',20000),
 ('C01',1031,2,'FUSE-10A','BOX',3000),
 ('C01',1032,1,'CST-G6H','EA',4000),
 ('C01',1032,2,'PAD-VAC','EA',30000),
 ('C01',1033,1,'WIPER-CR','BOX',4000),
 ('C01',1033,2,'GLOVE-NIT','BOX',5000),
 ('C01',1033,3,'TAPE-KAPTON','RL',2000),
 ('C01',1034,1,'PUMP-CP20','EA',2000),
 ('C01',1034,2,'SENSOR-PT100','EA',2000),
 ('C01',1035,1,'TAPE-KAPTON','RL',8000),
 ('C01',1035,2,'WIPER-CR','BOX',3000),
 ('C01',1036,1,'CYL-AIR-32','EA',10000),
 ('C01',1036,2,'SOL-VALVE-24','EA',10000),
 ('C01',1036,3,'PAD-VAC','EA',40000),
 ('C01',1037,1,'SENSOR-PT100','EA',8000),
 ('C01',1038,1,'PAD-VAC','EA',50000),
 ('C01',1038,2,'ION-BAR','EA',1000),
 ('C01',1039,1,'FILTER-ULPA','EA',6000),
 ('C01',1039,2,'FFU-1175','EA',1000),
 ('C01',1040,1,'LAMP-UV','EA',2000),
 ('C01',1040,2,'RELAY-24V','EA',4000),
 ('C01',1041,1,'CABLE-ROBOT','RL',1000),
 ('C01',1041,2,'FUSE-10A','BOX',1000);
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at) VALUES
 ('C01','IC','kim','purchase_request','PR-1022',NULL,'10','구매요청 등록','2026-11-10 09:10:00'),
 ('C01','IC','jang','purchase_request','PR-1023',NULL,'10','구매요청 등록','2026-11-11 09:11:00'),
 ('C01','IC','ahn','purchase_request','PR-1023','10','20','1차 승인','2026-11-12 10:00:00'),
 ('C01','IC','kim','purchase_request','PR-1024',NULL,'10','구매요청 등록','2026-11-12 09:12:00'),
 ('C01','IC','jung','purchase_request','PR-1024','10','20','1차 승인','2026-11-13 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1024','20','30','2차 승인','2026-11-14 15:00:00'),
 ('C01','IC','kim','purchase_request','PR-1025',NULL,'10','구매요청 등록','2026-11-13 09:13:00'),
 ('C01','PT','kwon','purchase_request','PR-1026',NULL,'10','구매요청 등록','2026-11-14 09:14:00'),
 ('C01','PT','moon','purchase_request','PR-1026','10','20','1차 승인','2026-11-15 10:00:00'),
 ('C01','IC','kim','purchase_request','PR-1027',NULL,'10','구매요청 등록','2026-11-15 09:15:00'),
 ('C01','IC','jung','purchase_request','PR-1027','10','20','1차 승인','2026-11-16 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1027','20','30','2차 승인','2026-11-17 15:00:00'),
 ('C01','IC','kim','purchase_request','PR-1028',NULL,'10','구매요청 등록','2026-11-16 09:16:00'),
 ('C01','IC','jang','purchase_request','PR-1029',NULL,'10','구매요청 등록','2026-11-17 09:17:00'),
 ('C01','IC','ahn','purchase_request','PR-1029','10','20','1차 승인','2026-11-18 10:00:00'),
 ('C01','IC','song','purchase_request','PR-1030',NULL,'10','구매요청 등록','2026-11-18 09:18:00'),
 ('C01','IC','oh','purchase_request','PR-1030','10','20','1차 승인','2026-11-19 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1030','20','30','2차 승인','2026-11-20 15:00:00'),
 ('C01','PT','kwon','purchase_request','PR-1031',NULL,'10','구매요청 등록','2026-11-19 09:19:00'),
 ('C01','IC','jang','purchase_request','PR-1032',NULL,'10','구매요청 등록','2026-11-20 09:20:00'),
 ('C01','IC','ahn','purchase_request','PR-1032','10','20','1차 승인','2026-11-21 10:00:00'),
 ('C01','IC','song','purchase_request','PR-1033',NULL,'10','구매요청 등록','2026-11-21 09:21:00'),
 ('C01','IC','oh','purchase_request','PR-1033','10','20','1차 승인','2026-11-22 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1033','20','30','2차 승인','2026-11-23 15:00:00'),
 ('C01','IC','kim','purchase_request','PR-1034',NULL,'10','구매요청 등록','2026-11-22 09:22:00'),
 ('C01','IC','jang','purchase_request','PR-1035',NULL,'10','구매요청 등록','2026-11-23 09:23:00'),
 ('C01','IC','ahn','purchase_request','PR-1035','10','20','1차 승인','2026-11-24 10:00:00'),
 ('C01','PT','kwon','purchase_request','PR-1036',NULL,'10','구매요청 등록','2026-11-24 09:24:00'),
 ('C01','PT','moon','purchase_request','PR-1036','10','20','1차 승인','2026-11-25 10:00:00'),
 ('C01','PT','seo','purchase_request','PR-1036','20','30','2차 승인','2026-11-26 15:00:00'),
 ('C01','IC','kim','purchase_request','PR-1037',NULL,'10','구매요청 등록','2026-11-25 09:25:00'),
 ('C01','IC','jang','purchase_request','PR-1038',NULL,'10','구매요청 등록','2026-11-26 09:26:00'),
 ('C01','IC','ahn','purchase_request','PR-1038','10','20','1차 승인','2026-11-27 10:00:00'),
 ('C01','IC','song','purchase_request','PR-1039',NULL,'10','구매요청 등록','2026-11-27 09:27:00'),
 ('C01','IC','oh','purchase_request','PR-1039','10','20','1차 승인','2026-11-28 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1039','20','30','2차 승인','2026-11-29 15:00:00'),
 ('C01','IC','kim','purchase_request','PR-1040',NULL,'10','구매요청 등록','2026-11-28 09:28:00'),
 ('C01','IC','jung','purchase_request','PR-1040','10','20','1차 승인','2026-11-29 10:00:00'),
 ('C01','IC','choi','purchase_request','PR-1040','20','30','2차 승인','2026-11-30 15:00:00'),
 ('C01','PT','kwon','purchase_request','PR-1041',NULL,'10','구매요청 등록','2026-11-29 09:29:00'),
 ('C01','PT','moon','purchase_request','PR-1041','10','20','1차 승인','2026-11-30 10:00:00'),
 ('C01','PT','seo','purchase_request','PR-1041','20','30','2차 승인','2026-12-01 15:00:00');

-- ===== Ven:Fit 가상 고객사 PR 양식 예시 (사용자 제공 화면, 2026-12-07): 아산 제1공장 설비보전팀 =====
-- 화면의 PR-20261207-001 은 이 ERP 의 키 형식(PR-번호)으로 PR-1043 이다. 30번은 자재코드가 없는 미등록 자재.
INSERT INTO purchase_request(id,company_id,plant_code,requested_by,requested_on,need_by,reason,title,dept_code,purchasing_dept,remark,doc_type,pa_001) VALUES
 (1043,'C01','AS','M12345','2026-12-07','2026-12-28','생산라인 A 공압 시스템 정기 보전 및 노후 부품 교체','생산라인 공압 시스템 유지보수 부품 구매','MNT','P100',
  '모든 품목은 당사 표준 사양에 적합해야 함
납품 장소: 아산 제1공장 자재창고 (창고코드: WH01)
기타 문의: 설비보전팀 김민준 (내선 4231)','ZMNT','30');
INSERT INTO purchase_request_line(company_id,request_id,line_no,product_code,item_name,specification,uom_code,qty_milli,need_by,equipment,note) VALUES
 ('C01',1043,10,'MAT-001234','','','EA',20000,'2026-12-24','생산라인 A','정기 교체 (기존 사양 동일)'),
 ('C01',1043,20,'MAT-005678','','','EA',10000,'2026-12-24','생산라인 A','마모로 인한 교체'),
 ('C01',1043,30,NULL,'디지털 압력센서','측정범위 0~1 MPa, DC 24V, 아날로그 출력(4~20 mA)','EA',5000,'2026-12-28','생산라인 B','신규 적용 (제조사 무관, 동등 사양 허용)');
-- 첨부는 작은 견본 파일이다(화면의 파일 크기 1.2 MB / 0.8 MB 와 다르다).
INSERT INTO attachment(company_id,plant_code,owner,owner_id,line_no,filename,mime_type,content,uploaded_by,uploaded_at) VALUES
 ('C01','AS','purchase_request',1043,0,'공압시스템_부품사양서.pdf','application/pdf',X'255044462D312E340A312030206F626A0A3C3C202F54797065202F436174616C6F67202F5061676573203220302052203E3E0A656E646F626A0A322030206F626A0A3C3C202F54797065202F5061676573202F4B696473205B33203020525D202F436F756E742031203E3E0A656E646F626A0A332030206F626A0A3C3C202F54797065202F50616765202F506172656E74203220302052202F4D65646961426F78205B30203020353935203834325D202F436F6E74656E7473203420302052202F5265736F7572636573203C3C202F466F6E74203C3C202F4631203520302052203E3E203E3E203E3E0A656E646F626A0A342030206F626A0A3C3C202F4C656E677468203831203E3E0A73747265616D0A4254202F4631203134205466203732203736302054642028506E65756D617469632073797374656D2070617274732073706563696669636174696F6E202864656D6F2073616D706C65292920546A2045540A656E6473747265616D0A656E646F626A0A352030206F626A0A3C3C202F54797065202F466F6E74202F53756274797065202F5479706531202F42617365466F6E74202F48656C766574696361203E3E0A656E646F626A0A787265660A3020360A303030303030303030302036353533352066200A30303030303030303039203030303030206E200A30303030303030303538203030303030206E200A30303030303030313135203030303030206E200A30303030303030323431203030303030206E200A30303030303030333732203030303030206E200A747261696C65720A3C3C202F53697A652036202F526F6F74203120302052203E3E0A7374617274787265660A3434320A2525454F460A','M12345','2026-12-07 09:10:00'),
 ('C01','AS','purchase_request',1043,0,'생산라인A_위치도.png','image/png',X'89504E470D0A1A0A0000000D49484452000000080000000808020000004B6D29DC0000001149444154789C63D0ABDD8615310C2D090059C65841C6D0C0800000000049454E44AE426082','M12345','2026-12-07 09:11:00');
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at) VALUES
 ('C01','AS','M12345','purchase_request','PR-1043',NULL,'10','구매요청 등록','2026-12-07 09:12:00'),
 ('C01','AS','M10021','purchase_request','PR-1043','10','20','요청 내용 확인, 승인합니다.','2026-12-07 10:24:00'),
 ('C01','AS','P10007','purchase_request','PR-1043','20','30','구매 진행 가능','2026-12-07 14:03:00');

-- ===== 정책 §9 일반 물품 RFQ 작성 예시: RFQ-20261207-001, 공급사 세 곳에 보낼 발송 건(아직 draft) =====
INSERT INTO rfq(id,company_id,plant_code,name,rfq_type,title,urgent,requested_on,buyer,contact,due_at,currency,payment_terms,valid_days,partial_ok,remark) VALUES
 (1,'C01','AS','RFQ-20261207-001','STANDARD','생산라인 공압 부품 구매 견적 요청',0,'2026-12-07','P10031','구매팀 박민수','2026-12-10 18:00','KRW','납품 및 검수 완료 후 30일',30,1,
  '배송비 및 부가가치세 포함 여부 명시
기존 설비와의 호환 여부 확인
대체품 제안 시 제품 사양서 첨부
요청 수량 전체를 공급하기 어려운 경우 공급 가능 수량 명시
견적 유효기간 및 지급 조건 명시');
INSERT INTO rfq_line(company_id,rfq_id,line_no,request_id,request_idx,item_code,item_name,specification,model_no,qty_milli,uom_code,need_by,ship_to,substitute_ok) VALUES
 ('C01',1,10,1043,10,'MAT-001234','공압 실린더','복동형, Ø32 × 100mm','CDQ2B32-100DZ',20000,'EA','2026-12-24','아산 제1공장 자재창고',1),
 ('C01',1,20,1043,20,'MAT-005678','솔레노이드 밸브','5포트, DC 24V','SY5120-5LZ-01',10000,'EA','2026-12-24','아산 제1공장 자재창고',1),
 ('C01',1,30,1043,30,NULL,'디지털 압력센서','0~1MPa, DC 24V','',5000,'EA','2026-12-28','아산 제1공장 자재창고',1);
INSERT INTO purchase_order(id,company_id,name,rfq_id,alternative_group,partner_id,contact_code,plant_code,currency,ship_to,state) VALUES
 (1,'C01','RFQ-20261207-001-V14',1,'RFQ-20261207-001','V14','S1','AS','KRW','아산 제1공장 자재창고','draft'),
 (2,'C01','RFQ-20261207-001-V16',1,'RFQ-20261207-001','V16','S1','AS','KRW','아산 제1공장 자재창고','draft'),
 (3,'C01','RFQ-20261207-001-V07',1,'RFQ-20261207-001','V07','S1','AS','KRW','아산 제1공장 자재창고','draft');
INSERT INTO purchase_order_line(company_id,order_id,line_no,request_id,request_idx,product_code,uom_code,qty_milli)
 SELECT o.company_id, o.id, l.line_no, l.request_id, l.request_idx, l.item_code, l.uom_code, l.qty_milli FROM purchase_order o JOIN rfq_line l ON l.company_id=o.company_id AND l.rfq_id=o.rfq_id WHERE o.rfq_id=1;
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at) VALUES
 ('C01','AS','P10031','rfq','1',NULL,'created','견적요청서 작성 (일반 물품 견적)','2026-12-07 15:20:00');

-- ===== 지난 확정 발주 (2026-12-08, 수행계획서 v1.0 §3.4 거래 실적): 구매 이력이 비지 않게 =====
-- PR-1024·PR-1027 품목으로 견적요청서 하나, 공급사 세 곳에 각자 한 품목씩 단가표 단가로 발주 확정. 다른 줄은 발주 수량 0(award 와 같은 모양).
INSERT INTO rfq(id,company_id,plant_code,name,rfq_type,title,urgent,requested_on,buyer,contact,due_at,currency,valid_days,partial_ok) VALUES
 (2,'C01','IC','RFQ-20261115-001','STANDARD','설비 점검·고장 교체 소모품 견적 요청',0,'2026-11-15','park','구매팀 박구매','2026-11-17 18:00','KRW',30,1);
INSERT INTO rfq_line(company_id,rfq_id,line_no,request_id,request_idx,item_code,item_name,specification,qty_milli,uom_code,need_by,ship_to) VALUES
 ('C01',2,10,1024,1,'GLOVE-NIT','클린룸 니트릴 장갑','L, 클래스 100, 100매',4000,'BOX','2026-11-28','인천 1공장 자재창고'),
 ('C01',2,20,1024,3,'OIL-PFPE','진공펌프 오일','PFPE, 1kg, 드라이·로터리 펌프용',6000,'EA','2026-11-28','인천 1공장 자재창고'),
 ('C01',2,30,1027,3,'BEARING-6205','볼베어링','6205ZZ, 25x52x15, 진공 그리스, 기판 반송 로봇용',9000,'EA','2026-12-04','인천 1공장 자재창고');
INSERT INTO purchase_order(id,company_id,name,rfq_id,alternative_group,partner_id,contact_code,plant_code,currency,ship_to,state,confirmed_at) VALUES
 (4,'C01','RFQ-20261115-001-V10',2,'RFQ-20261115-001','V10','S1','IC','KRW','인천 1공장 자재창고','purchase','2026-11-18 10:00:00'),
 (5,'C01','RFQ-20261115-001-V12',2,'RFQ-20261115-001','V12','S1','IC','KRW','인천 1공장 자재창고','purchase','2026-11-18 10:05:00'),
 (6,'C01','RFQ-20261115-001-V03',2,'RFQ-20261115-001','V03','S1','IC','KRW','인천 1공장 자재창고','purchase','2026-11-19 09:30:00');
INSERT INTO purchase_order_line(company_id,order_id,line_no,request_id,request_idx,product_code,uom_code,qty_milli)
 SELECT o.company_id, o.id, l.line_no, l.request_id, l.request_idx, l.item_code, l.uom_code, 0 FROM purchase_order o JOIN rfq_line l ON l.company_id=o.company_id AND l.rfq_id=o.rfq_id WHERE o.rfq_id=2;
UPDATE purchase_order_line SET qty_milli=4000, unit_minor=12000, tax_bp=1000, delivery_on='2026-11-23' WHERE company_id='C01' AND order_id=4 AND line_no=10;
UPDATE purchase_order_line SET qty_milli=6000, unit_minor=98000, tax_bp=1000, delivery_on='2026-11-25' WHERE company_id='C01' AND order_id=5 AND line_no=20;
UPDATE purchase_order_line SET qty_milli=9000, unit_minor=8500, tax_bp=1000, delivery_on='2026-11-22' WHERE company_id='C01' AND order_id=6 AND line_no=30;
INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason,happened_at) VALUES
 ('C01','IC','park','rfq','2',NULL,'created','견적요청서 작성 (일반 물품 견적)','2026-11-15 11:00:00'),
 ('C01','IC','park','purchase_order','4','draft','purchase','단가표 단가로 바로 발주 확정','2026-11-18 10:00:00'),
 ('C01','IC','park','purchase_order','5','draft','purchase','단가표 단가로 바로 발주 확정','2026-11-18 10:05:00'),
 ('C01','IC','park','purchase_order','6','draft','purchase','단가표 단가로 바로 발주 확정','2026-11-19 09:30:00');
