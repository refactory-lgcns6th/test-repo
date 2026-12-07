-- 가상 데이터. 실제 회사·거래처와 관계없음.
INSERT INTO company VALUES ('C01','가람디스플레이','KRW'),('C02','가람소재','KRW');
INSERT INTO plant VALUES ('C01','IC','인천','인천 1공장 자재창고'),('C01','PT','평택','평택 공장 자재창고'),('C02','IC','인천','가람소재 인천 창고');
INSERT INTO department VALUES ('C01','IC','FAC','설비팀'),('C01','IC','PUR','구매팀'),('C01','PT','PUR','구매팀'),('C02','IC','PUR','구매팀');
INSERT INTO member VALUES
 ('C01','IC','kim','FAC','requester','김설비'),
 ('C01','IC','park','PUR','buyer','박구매'),
 ('C01','IC','choi','PUR','approver','최승인'),
 ('C01','PT','lee','PUR','buyer','이평택'),
 ('C02','IC','han','PUR','buyer','한소재');
INSERT INTO supplier VALUES ('C01','V01','한결제어',1),('C01','V02','가온유체기술',1),('C02','V01','소재상사',1);
INSERT INTO contact VALUES ('C01','V01','S1','한결 영업','sales@hangyeol.example'),('C01','V02','S1','가온 영업','quote@gaon.example'),('C02','V01','S1','소재 영업','sales@sojae.example');
INSERT INTO uom VALUES ('EA','개');
INSERT INTO item VALUES
 ('C01','VALVE-DN30','버터플라이 밸브','DN30, SUS304, 웨이퍼형','EA'),
 ('C01','GASKET-DN30','가스켓','DN30, EPDM','EA'),
 ('C02','VALVE-DN30','버터플라이 밸브','DN30','EA');
INSERT INTO supplier_price VALUES
 ('C01','V01','VALVE-DN30','2026-01-01',NULL,'KRW',120000,1000,5),
 ('C01','V02','VALVE-DN30','2026-01-01',NULL,'KRW',115000,1000,9),
 ('C01','V01','GASKET-DN30','2026-01-01',NULL,'KRW',3000,10000,5),
 ('C01','V02','GASKET-DN30','2026-01-01',NULL,'KRW',2800,10000,9);
INSERT INTO stock_hint VALUES ('C01','IC','VALVE-DN30',0),('C01','IC','GASKET-DN30',4000);
