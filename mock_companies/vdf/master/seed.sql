-- 가상 데이터. 실제 회사·거래처와 관계없음.
-- C01 회사와 EA 단위는 bootstrap.sql 에 있다.
INSERT INTO company VALUES ('C02','VDF소재','KRW');
INSERT INTO plant(company_id,code,name,ship_to) VALUES ('C01','IC','인천','인천 1공장 자재창고'),('C01','PT','평택','평택 공장 자재창고'),('C02','IC','인천','VDF소재 인천 창고');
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
 ('C01','VALVE-DN30','버터플라이 밸브','DN30, SUS304, 웨이퍼형','EA'),
 ('C01','GASKET-DN30','가스켓','DN30, EPDM','EA'),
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
 ('C01','IC','PRD','생산팀'),
 ('C01','IC','QA','품질팀'),
 ('C01','PT','FAC','설비팀');
INSERT INTO member VALUES
 ('C01','IC','jang','PRD','requester','장생산'),
 ('C01','IC','song','QA','requester','송품질'),
 ('C01','IC','yoo','PUR','buyer','유구매'),
 ('C01','PT','kwon','FAC','requester','권설비'),
 ('C01','PT','seo','PUR','approver','서승인');
INSERT INTO item(company_id,code,name,specification,uom_code) VALUES
 ('C01','BEARING-6205','볼베어링','6205ZZ, 25x52x15','EA'),
 ('C01','MOTOR-0.75K','유도전동기','0.75kW, 4P, 380V','EA'),
 ('C01','FILTER-HEPA','HEPA 필터','610x610x150, H13','EA'),
 ('C01','PUMP-CP20','원심펌프','20A, 0.4kW, SUS304','EA'),
 ('C01','SENSOR-PT100','온도센서','PT100, 3선식, 100mm','EA'),
 ('C01','RELAY-24V','릴레이','24VDC, 2C, 소켓 포함','EA'),
 ('C01','CABLE-CV4','전력 케이블','CV 4sq x 4C, 100m','RL'),
 ('C01','GLOVE-NIT','니트릴 장갑','L, 100매','BOX'),
 ('C01','TAPE-KAPTON','캡톤 테이프','25mm x 33m','RL'),
 ('C01','OIL-ISO68','유압유','ISO VG68, 20L','EA'),
 ('C01','BELT-V-B50','V벨트','B-50','EA'),
 ('C01','SOL-VALVE-24','솔레노이드 밸브','15A, 24VDC, NC','EA'),
 ('C01','FUSE-10A','퓨즈','10A, 250V, 6x30, 10개','BOX'),
 ('C01','NOZZLE-AIR','에어 노즐','1/4인치, 알루미늄','EA'),
 ('C01','CYL-AIR-32','공압 실린더','φ32 x 100st','EA'),
 ('C01','LAMP-LED-24','표시등','LED, 24V, 적색','EA'),
 ('C01','WIPER-CR','클린룸 와이퍼','9x9인치, 150매','BOX'),
 ('C01','SEAL-ORING','O링 세트','NBR, 382종','SET');
INSERT INTO supplier VALUES
 ('C01','V03','대성베어링',1),
 ('C01','V04','미래모터',1),
 ('C01','V05','청정필터텍',1),
 ('C01','V06','한빛펌프',1),
 ('C01','V07','정밀센서',1),
 ('C01','V08','동일전기',1),
 ('C01','V09','서해케이블',1),
 ('C01','V10','안전산업',1),
 ('C01','V11','신진테이프',1),
 ('C01','V12','대한유화',1),
 ('C01','V13','금강벨트',1),
 ('C01','V14','유니공압',1),
 ('C01','V15','서울퓨즈',1),
 ('C01','V16','에어텍',1),
 ('C01','V17','광명조명',1),
 ('C01','V18','클린룸솔루션',1),
 ('C01','V19','씰테크',1),
 ('C01','V20','종합상사',0);
INSERT INTO contact VALUES
 ('C01','V03','S1','대성베어링 영업','sales@v03.example'),
 ('C01','V04','S1','미래모터 영업','sales@v04.example'),
 ('C01','V05','S1','청정필터텍 영업','sales@v05.example'),
 ('C01','V06','S1','한빛펌프 영업','sales@v06.example'),
 ('C01','V07','S1','정밀센서 영업','sales@v07.example'),
 ('C01','V08','S1','동일전기 영업','sales@v08.example'),
 ('C01','V09','S1','서해케이블 영업','sales@v09.example'),
 ('C01','V10','S1','안전산업 영업','sales@v10.example'),
 ('C01','V11','S1','신진테이프 영업','sales@v11.example'),
 ('C01','V12','S1','대한유화 영업','sales@v12.example'),
 ('C01','V13','S1','금강벨트 영업','sales@v13.example'),
 ('C01','V14','S1','유니공압 영업','sales@v14.example'),
 ('C01','V15','S1','서울퓨즈 영업','sales@v15.example'),
 ('C01','V16','S1','에어텍 영업','sales@v16.example'),
 ('C01','V17','S1','광명조명 영업','sales@v17.example'),
 ('C01','V18','S1','클린룸솔루션 영업','sales@v18.example'),
 ('C01','V19','S1','씰테크 영업','sales@v19.example'),
 ('C01','V20','S1','종합상사 영업','sales@v20.example');
INSERT INTO supplier_price VALUES
 ('C01','V03','BEARING-6205','2026-01-01',NULL,'KRW',8500,1000,3),
 ('C01','V08','BEARING-6205','2026-01-01',NULL,'KRW',8755,1000,7),
 ('C01','V04','MOTOR-0.75K','2026-01-01',NULL,'KRW',310000,1000,4),
 ('C01','V09','MOTOR-0.75K','2026-01-01',NULL,'KRW',322400,1000,8),
 ('C01','V05','FILTER-HEPA','2026-01-01',NULL,'KRW',185000,1000,5),
 ('C01','V10','FILTER-HEPA','2026-01-01',NULL,'KRW',194250,1000,9),
 ('C01','V06','PUMP-CP20','2026-01-01',NULL,'KRW',420000,1000,6),
 ('C01','V11','PUMP-CP20','2026-01-01',NULL,'KRW',445200,1000,10),
 ('C01','V07','SENSOR-PT100','2026-01-01',NULL,'KRW',42000,1000,7),
 ('C01','V12','SENSOR-PT100','2026-01-01',NULL,'KRW',44940,1000,11),
 ('C01','V08','RELAY-24V','2026-01-01',NULL,'KRW',9800,1000,3),
 ('C01','V13','RELAY-24V','2026-01-01',NULL,'KRW',10584,1000,12),
 ('C01','V09','CABLE-CV4','2026-01-01',NULL,'KRW',520000,1000,4),
 ('C01','V14','CABLE-CV4','2026-01-01',NULL,'KRW',566800,1000,7),
 ('C01','V10','GLOVE-NIT','2026-01-01',NULL,'KRW',12000,1000,5),
 ('C01','V15','GLOVE-NIT','2026-01-01',NULL,'KRW',12360,1000,8),
 ('C01','V11','TAPE-KAPTON','2026-01-01',NULL,'KRW',15000,1000,6),
 ('C01','V16','TAPE-KAPTON','2026-01-01',NULL,'KRW',15600,1000,9),
 ('C01','V12','OIL-ISO68','2026-01-01',NULL,'KRW',98000,1000,7),
 ('C01','V17','OIL-ISO68','2026-01-01',NULL,'KRW',102900,1000,10),
 ('C01','V13','BELT-V-B50','2026-01-01',NULL,'KRW',11000,1000,3),
 ('C01','V18','BELT-V-B50','2026-01-01',NULL,'KRW',11660,1000,11),
 ('C01','V14','SOL-VALVE-24','2026-01-01',NULL,'KRW',67000,1000,4),
 ('C01','V19','SOL-VALVE-24','2026-01-01',NULL,'KRW',71690,1000,12),
 ('C01','V15','FUSE-10A','2026-01-01',NULL,'KRW',6500,1000,5),
 ('C01','V03','FUSE-10A','2026-01-01',NULL,'KRW',7020,1000,7),
 ('C01','V16','NOZZLE-AIR','2026-01-01',NULL,'KRW',7200,1000,6),
 ('C01','V04','NOZZLE-AIR','2026-01-01',NULL,'KRW',7848,1000,8),
 ('C01','V17','CYL-AIR-32','2026-01-01',NULL,'KRW',88000,1000,7),
 ('C01','V05','CYL-AIR-32','2026-01-01',NULL,'KRW',90640,1000,9),
 ('C01','V18','LAMP-LED-24','2026-01-01',NULL,'KRW',13500,1000,3),
 ('C01','V06','LAMP-LED-24','2026-01-01',NULL,'KRW',14040,1000,10),
 ('C01','V19','WIPER-CR','2026-01-01',NULL,'KRW',21000,1000,4),
 ('C01','V07','WIPER-CR','2026-01-01',NULL,'KRW',22050,1000,11),
 ('C01','V03','SEAL-ORING','2026-01-01',NULL,'KRW',54000,1000,5),
 ('C01','V08','SEAL-ORING','2026-01-01',NULL,'KRW',57240,1000,12);
INSERT INTO stock_hint VALUES
 ('C01','IC','BEARING-6205',0),
 ('C01','IC','MOTOR-0.75K',7000),
 ('C01','IC','FILTER-HEPA',1000),
 ('C01','IC','PUMP-CP20',8000),
 ('C01','IC','SENSOR-PT100',2000),
 ('C01','IC','RELAY-24V',9000),
 ('C01','IC','CABLE-CV4',3000),
 ('C01','IC','GLOVE-NIT',10000),
 ('C01','IC','TAPE-KAPTON',4000),
 ('C01','IC','OIL-ISO68',11000);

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
