INSERT INTO company VALUES ('C01','가상 제조','KRW'),('C02','별도 법인','KRW');
INSERT INTO plant VALUES ('C01','IC','인천','인천 자재창고'),('C01','CJ','청주','청주 자재창고'),('C02','IC','별도 법인 공장','별도 법인 창고');
INSERT INTO department VALUES ('C01','IC','OPS','설비'),('C01','IC','BUY','구매'),('C01','CJ','BUY','청주 구매'),('C02','IC','BUY','다른 법인 구매');
INSERT INTO member VALUES ('C01','IC','kim','OPS','requester'),('C01','IC','lee','OPS','requester'),('C01','IC','park','BUY','buyer'),('C01','IC','choi','BUY','approver'),('C01','CJ','han','BUY','buyer'),('C02','IC','yoon','BUY','buyer');
INSERT INTO supplier VALUES ('C01','V01','가상 밸브상사',1),('C01','V02','가상 산업자재',1),('C02','V99','다른 법인 업체',1);
INSERT INTO contact VALUES ('C01','V01','SALES','영업 담당','sales@v01.example'),('C01','V02','SALES','견적 담당','quotes@v02.example'),('C02','V99','SALES','담당','sales@v99.example');
INSERT INTO uom VALUES ('EA','개'),('M','미터');
INSERT INTO item VALUES ('C01','VALVE','버터플라이 밸브','DN30','EA'),('C01','GASKET','가스켓','DN30 NBR','EA'),('C02','PRIVATE','타사 내부 품목','실습','EA');
INSERT INTO supplier_price VALUES ('C01','V01','VALVE','2026-01-01',NULL,'KRW',120000,1000,5),('C01','V02','VALVE','2026-01-01',NULL,'KRW',125000,1000,3),('C01','V01','GASKET','2026-01-01',NULL,'KRW',4000,1000,5),('C01','V02','GASKET','2026-01-01',NULL,'KRW',3700,1000,3);
INSERT INTO stock_hint VALUES ('C01','IC','VALVE',2000),('C01','IC','GASKET',0);
INSERT INTO code_detail VALUES ('PR','Draft','작성 중'),('PR','Pending Review','검토 대기'),('PR','Reviewed','검토 완료'),('PR','Rejected','반려'),('PR','Approved','구매 승인'),('PR','Cancelled','취소'),('MAIL','20','발송 대기');
INSERT INTO mail_template VALUES ('C01','RFQ','DN30 자재 견적요청','수량별 단가와 납품 가능일을 알려주세요.');
INSERT INTO attachment VALUES ('C01','RFQ-SPEC','spec.txt','text/plain',CAST('DN30 specification fixture' AS BLOB)),('C01','V01-OFFER','vendor1.txt','text/plain',CAST('synthetic offer V01' AS BLOB)),('C01','V02-OFFER','vendor2.txt','text/plain',CAST('synthetic offer V02' AS BLOB));
-- Demo API keys: api_key nrg-<login>, api_secret narugyeol-demo-<login> (local demo only).
INSERT INTO api_key VALUES ('nrg-kim','C01','IC','kim','4caac0f87a6b1a5947835d0d0c9793562a77cac98cab27fe7e408c8850ee01ff',1),('nrg-lee','C01','IC','lee','c7cdc8232ee207ebc5f8b57dab7782ba0eb218fafa18358f430c89aeb8ad108a',1),('nrg-park','C01','IC','park','7248920da1a5ff549569cfe74758e24a29548f107f4cae881a1bfec8e97de2d0',1),('nrg-choi','C01','IC','choi','553ac95f9798fd158df30bc3358594e8e3dda4363268746fb637ab2cf4f3e88c',1),('nrg-han','C01','CJ','han','983ef60b38acdd3a4a505d6b2aaa41dcc84c3257d0c5a3a73844444265666504',1),('nrg-yoon','C02','IC','yoon','b39b14fea5f7e153ee595633380012b05e40d1f46bf9a519a434bb789e212906',1);
