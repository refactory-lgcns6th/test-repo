-- 가상 데이터. 실제 회사·거래처와 관계없음.
-- C01 회사와 EA 단위는 bootstrap.sql 에 있다.
INSERT INTO company VALUES ('C02','VDF소재','KRW');
INSERT INTO plant(company_id,code,name,ship_to) VALUES ('C01','IC','인천 OLED 1공장','인천 1공장 자재창고'),('C01','PT','평택 모듈공장','평택 공장 자재창고'),('C02','IC','인천','VDF소재 인천 창고');
INSERT INTO department VALUES ('C01','IC','FAC','설비팀'),('C01','IC','PUR','구매팀'),('C01','PT','PUR','구매팀'),('C02','IC','PUR','구매팀');
INSERT INTO member VALUES
 ('C01','IC','kim','FAC','requester','김설비'),
 ('C01','IC','park','PUR','buyer','박구매'),
 ('C01','IC','choi','PUR','approver','최승인'),
 ('C01','PT','lee','PUR','buyer','이평택'),
 ('C02','IC','han','PUR','buyer','한소재');
INSERT INTO supplier VALUES ('C01','V01','한결제어',1),('C01','V02','가온유체기술',1),('C02','V01','소재상사',1);
INSERT INTO contact VALUES ('C01','V01','S1','한결 영업','sales@hangyeol.example'),('C01','V02','S1','가온 영업','quote@gaon.example'),('C02','V01','S1','소재 영업','sales@sojae.example');
INSERT INTO item(company_id,code,name,specification,uom_code) VALUES
 ('C01','VALVE-DN30','버터플라이 밸브','DN30, SUS316L, 웨이퍼형, PCW(공정냉각수) 배관용','EA'),
 ('C01','GASKET-DN30','가스켓','DN30, EPDM, PCW 배관용','EA'),
 ('C02','VALVE-DN30','버터플라이 밸브','DN30','EA');
INSERT INTO supplier_price VALUES
 ('C01','V01','VALVE-DN30','2026-01-01',NULL,'KRW',120000,1000,5),
 ('C01','V02','VALVE-DN30','2026-01-01',NULL,'KRW',115000,1000,9),
 ('C01','V01','GASKET-DN30','2026-01-01',NULL,'KRW',3000,10000,5),
 ('C01','V02','GASKET-DN30','2026-01-01',NULL,'KRW',2800,10000,9);
INSERT INTO stock_hint VALUES ('C01','IC','VALVE-DN30',0),('C01','IC','GASKET-DN30',4000);

-- ===== 시연 데이터 추가분: 목록마다 20건 안팎 =====
INSERT INTO uom VALUES
 ('BOX','박스'),
 ('RL','롤'),
 ('SET','세트');
INSERT INTO department VALUES
 ('C01','IC','PRD','OLED 생산팀'),
 ('C01','IC','QA','패널 품질팀'),
 ('C01','PT','FAC','설비팀');
INSERT INTO member VALUES
 ('C01','IC','jang','PRD','requester','장생산'),
 ('C01','IC','song','QA','requester','송품질'),
 ('C01','IC','yoo','PUR','buyer','유구매'),
 ('C01','PT','kwon','FAC','requester','권설비'),
 ('C01','PT','seo','PUR','approver','서승인');
INSERT INTO item(company_id,code,name,specification,uom_code) VALUES
 ('C01','BEARING-6205','볼베어링','6205ZZ, 25x52x15, 진공 그리스, 기판 반송 로봇용','EA'),
 ('C01','FFU-1175','팬 필터 유닛(FFU)','1175x575, EC 모터, 클린룸 천장 설치형','EA'),
 ('C01','FILTER-ULPA','ULPA 필터','1170x570x69, U15, FFU 교체용','EA'),
 ('C01','PUMP-CP20','원심펌프','20A, 0.4kW, SUS304, PCW 순환용','EA'),
 ('C01','SENSOR-PT100','온도센서','PT100, 3선식, 100mm, 증착 챔버 감시용','EA'),
 ('C01','RELAY-24V','릴레이','24VDC, 2C, 소켓 포함','EA'),
 ('C01','CABLE-ROBOT','로봇 케이블','고굴곡, 0.5sq x 4C, 100m, 반송 로봇용','RL'),
 ('C01','GLOVE-NIT','클린룸 니트릴 장갑','L, 클래스 100, 100매','BOX'),
 ('C01','TAPE-KAPTON','캡톤 테이프','25mm x 33m, 내열 260℃','RL'),
 ('C01','OIL-PFPE','진공펌프 오일','PFPE, 1kg, 드라이·로터리 펌프용','EA'),
 ('C01','BELT-TIMING','타이밍 벨트','HTD 5M, 폭 15mm, 반송 로봇용','EA'),
 ('C01','SOL-VALVE-24','솔레노이드 밸브','15A, 24VDC, NC','EA'),
 ('C01','FUSE-10A','퓨즈','10A, 250V, 6x30, 10개','BOX'),
 ('C01','PAD-VAC','진공 흡착 패드','φ20, 도전성 실리콘, 글라스 이송용','EA'),
 ('C01','CYL-AIR-32','공압 실린더','φ32 x 100st','EA'),
 ('C01','LAMP-UV','UV 경화 램프','메탈할라이드 6kW, 실런트 경화용','EA'),
 ('C01','WIPER-CR','클린룸 와이퍼','9x9인치, 극세사, 클래스 10, 150매','BOX'),
 ('C01','ORING-FFKM','진공 O링 세트','FFKM, 증착 챔버 도어용, 12종','SET');
INSERT INTO supplier VALUES
 ('C01','V03','대성베어링',1),
 ('C01','V04','미래클린에어',1),
 ('C01','V05','청정필터텍',1),
 ('C01','V06','한빛펌프',1),
 ('C01','V07','정밀센서',1),
 ('C01','V08','동일전기',1),
 ('C01','V09','서해케이블',1),
 ('C01','V10','클린웨어산업',1),
 ('C01','V11','신진테이프',1),
 ('C01','V12','대한진공화학',1),
 ('C01','V13','금강벨트',1),
 ('C01','V14','유니공압',1),
 ('C01','V15','서울퓨즈',1),
 ('C01','V16','진공그립텍',1),
 ('C01','V17','광명UV',1),
 ('C01','V18','클린룸솔루션',1),
 ('C01','V19','씰테크',1),
 ('C01','V20','종합상사',0);
INSERT INTO contact VALUES
 ('C01','V03','S1','대성베어링 영업','sales@v03.example'),
 ('C01','V04','S1','미래클린에어 영업','sales@v04.example'),
 ('C01','V05','S1','청정필터텍 영업','sales@v05.example'),
 ('C01','V06','S1','한빛펌프 영업','sales@v06.example'),
 ('C01','V07','S1','정밀센서 영업','sales@v07.example'),
 ('C01','V08','S1','동일전기 영업','sales@v08.example'),
 ('C01','V09','S1','서해케이블 영업','sales@v09.example'),
 ('C01','V10','S1','클린웨어산업 영업','sales@v10.example'),
 ('C01','V11','S1','신진테이프 영업','sales@v11.example'),
 ('C01','V12','S1','대한진공화학 영업','sales@v12.example'),
 ('C01','V13','S1','금강벨트 영업','sales@v13.example'),
 ('C01','V14','S1','유니공압 영업','sales@v14.example'),
 ('C01','V15','S1','서울퓨즈 영업','sales@v15.example'),
 ('C01','V16','S1','진공그립텍 영업','sales@v16.example'),
 ('C01','V17','S1','광명UV 영업','sales@v17.example'),
 ('C01','V18','S1','클린룸솔루션 영업','sales@v18.example'),
 ('C01','V19','S1','씰테크 영업','sales@v19.example'),
 ('C01','V20','S1','종합상사 영업','sales@v20.example');
-- 1순위는 그 품목 전문 업체, 2순위는 취급 범위가 겹치는 업체. UV 램프·글라스 카세트는 전문 업체 한 곳뿐이다.
INSERT INTO supplier_price VALUES
 ('C01','V03','BEARING-6205','2026-01-01',NULL,'KRW',8500,1000,3),
 ('C01','V13','BEARING-6205','2026-01-01',NULL,'KRW',8755,1000,7),
 ('C01','V04','FFU-1175','2026-01-01',NULL,'KRW',310000,1000,4),
 ('C01','V18','FFU-1175','2026-01-01',NULL,'KRW',322400,1000,8),
 ('C01','V05','FILTER-ULPA','2026-01-01',NULL,'KRW',185000,1000,5),
 ('C01','V04','FILTER-ULPA','2026-01-01',NULL,'KRW',194250,1000,9),
 ('C01','V06','PUMP-CP20','2026-01-01',NULL,'KRW',420000,1000,6),
 ('C01','V20','PUMP-CP20','2026-01-01',NULL,'KRW',445200,1000,10),
 ('C01','V07','SENSOR-PT100','2026-01-01',NULL,'KRW',42000,1000,7),
 ('C01','V08','SENSOR-PT100','2026-01-01',NULL,'KRW',44940,1000,11),
 ('C01','V08','RELAY-24V','2026-01-01',NULL,'KRW',9800,1000,3),
 ('C01','V15','RELAY-24V','2026-01-01',NULL,'KRW',10584,1000,12),
 ('C01','V09','CABLE-ROBOT','2026-01-01',NULL,'KRW',520000,1000,4),
 ('C01','V08','CABLE-ROBOT','2026-01-01',NULL,'KRW',566800,1000,7),
 ('C01','V10','GLOVE-NIT','2026-01-01',NULL,'KRW',12000,1000,5),
 ('C01','V18','GLOVE-NIT','2026-01-01',NULL,'KRW',12360,1000,8),
 ('C01','V11','TAPE-KAPTON','2026-01-01',NULL,'KRW',15000,1000,6),
 ('C01','V10','TAPE-KAPTON','2026-01-01',NULL,'KRW',15600,1000,9),
 ('C01','V12','OIL-PFPE','2026-01-01',NULL,'KRW',98000,1000,7),
 ('C01','V19','OIL-PFPE','2026-01-01',NULL,'KRW',102900,1000,10),
 ('C01','V13','BELT-TIMING','2026-01-01',NULL,'KRW',11000,1000,3),
 ('C01','V03','BELT-TIMING','2026-01-01',NULL,'KRW',11660,1000,11),
 ('C01','V14','SOL-VALVE-24','2026-01-01',NULL,'KRW',67000,1000,4),
 ('C01','V16','SOL-VALVE-24','2026-01-01',NULL,'KRW',71690,1000,12),
 ('C01','V15','FUSE-10A','2026-01-01',NULL,'KRW',6500,1000,5),
 ('C01','V08','FUSE-10A','2026-01-01',NULL,'KRW',7020,1000,7),
 ('C01','V16','PAD-VAC','2026-01-01',NULL,'KRW',7200,1000,6),
 ('C01','V14','PAD-VAC','2026-01-01',NULL,'KRW',7848,1000,8),
 ('C01','V14','CYL-AIR-32','2026-01-01',NULL,'KRW',88000,1000,7),
 ('C01','V16','CYL-AIR-32','2026-01-01',NULL,'KRW',90640,1000,9),
 ('C01','V17','LAMP-UV','2026-01-01',NULL,'KRW',680000,1000,14),
 ('C01','V18','WIPER-CR','2026-01-01',NULL,'KRW',21000,1000,4),
 ('C01','V10','WIPER-CR','2026-01-01',NULL,'KRW',22050,1000,11),
 ('C01','V19','ORING-FFKM','2026-01-01',NULL,'KRW',1450000,1000,21),
 ('C01','V12','ORING-FFKM','2026-01-01',NULL,'KRW',1520000,1000,28);
INSERT INTO stock_hint VALUES
 ('C01','IC','BEARING-6205',0),
 ('C01','IC','FFU-1175',7000),
 ('C01','IC','FILTER-ULPA',1000),
 ('C01','IC','PUMP-CP20',8000),
 ('C01','IC','SENSOR-PT100',2000),
 ('C01','IC','RELAY-24V',9000),
 ('C01','IC','CABLE-ROBOT',3000),
 ('C01','IC','GLOVE-NIT',10000),
 ('C01','IC','TAPE-KAPTON',4000),
 ('C01','IC','OIL-PFPE',11000);

-- ===== 1차 승인자: 요청 부서 팀장 (2차 승인은 사업장 구매팀 승인자 choi, seo) =====
INSERT INTO member VALUES
 ('C01','IC','jung','FAC','approver','정설비'),
 ('C01','IC','ahn','PRD','approver','안생산'),
 ('C01','IC','oh','QA','approver','오품질'),
 ('C01','PT','moon','FAC','approver','문설비');

-- ===== Ven:Fit 가상 고객사 PR 양식 예시: 아산 제1공장 설비보전팀의 공압 부품 구매 (2026-12-07) =====
INSERT INTO plant(company_id,code,name,ship_to,purchasing_dept) VALUES ('C01','AS','아산 제1공장','아산 제1공장 자재창고','P100');
INSERT INTO department VALUES ('C01','AS','MNT','설비보전팀'),('C01','AS','P100','구매팀');
INSERT INTO member VALUES
 ('C01','AS','M12345','MNT','requester','김민준'),
 ('C01','AS','M10021','MNT','approver','이성민'),
 ('C01','AS','P10007','P100','approver','박지현'),
 ('C01','AS','P10031','P100','buyer','박민수');
INSERT INTO item(company_id,code,name,specification,uom_code) VALUES
 ('C01','MAT-001234','공압 실린더','CDQ2B32-100DZ (복동형, Ø32 × 100mm)','EA'),
 ('C01','MAT-005678','솔레노이드 밸브','SY5120-5LZ-01 (5포트, DC 24V)','EA');

-- 포장 정보(2026-12-08, 수행계획서 v1.0 §3.4): 박스로 사는 품목. 나머지는 낱개.
UPDATE item SET pack_uom_code='BOX', pack_qty_milli=10000 WHERE company_id='C01' AND code IN ('GASKET-DN30','BEARING-6205');
UPDATE item SET pack_uom_code='BOX', pack_qty_milli=20000 WHERE company_id='C01' AND code='RELAY-24V';

-- ===== 디스플레이 패널 공장 전용 품목 (2026-12-08): 글라스 이송·정전기 관리 =====
INSERT INTO item(company_id,code,name,specification,uom_code) VALUES
 ('C01','CST-G6H','글라스 카세트','6세대 하프(1500x1850), 20슬롯, 정전기 방지 PEEK','EA'),
 ('C01','ION-BAR','이오나이저 바','1200mm, AC 방식, 글라스 정전기 제거용','EA');
INSERT INTO supplier VALUES ('C01','V21','한국카세트',1),('C01','V22','이온테크',1);
INSERT INTO contact VALUES ('C01','V21','S1','한국카세트 영업','sales@v21.example'),('C01','V22','S1','이온테크 영업','sales@v22.example');
INSERT INTO supplier_price VALUES
 ('C01','V21','CST-G6H','2026-01-01',NULL,'KRW',2400000,1000,21),
 ('C01','V22','ION-BAR','2026-01-01',NULL,'KRW',780000,1000,10),
 ('C01','V18','ION-BAR','2026-01-01',NULL,'KRW',812000,1000,14);
UPDATE item SET pack_uom_code='BOX', pack_qty_milli=10000 WHERE company_id='C01' AND code='PAD-VAC';
