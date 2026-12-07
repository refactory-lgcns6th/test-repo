INSERT INTO material_request VALUES ('C01','MR-1042','IC','kim','2026-12-04','2026-12-14','설비 예방정비','submitted');
INSERT INTO material_request_item VALUES ('C01','MR-1042',1,'VALVE','EA',10000),('C01','MR-1042',2,'GASKET','EA',20000);

-- Fictional purchase records for the worklist and a completed partial-order example.
INSERT INTO material_request VALUES
 ('C01','MR-DEMO-001','IC','kim',date('now','-1 day'),date('now','+5 days'),'냉각수 배관 정기 점검용 가스켓 보충','submitted'),
 ('C01','MR-DEMO-002','IC','lee',date('now','-2 days'),date('now','+7 days'),'2라인 차단 밸브 교체','submitted'),
 ('C01','MR-DEMO-003','IC','kim',date('now','-3 days'),date('now','+9 days'),'공압 설비 정비용 예비 부품 구매','reviewed'),
 ('C01','MR-DEMO-004','IC','lee',date('now','-4 days'),date('now','+10 days'),'유틸리티 구역 정비 자재 확보','approved'),
 ('C01','MR-DEMO-005','IC','kim',date('now','-6 days'),date('now','+4 days'),'정비 일정 변경으로 구매요청 철회','cancelled'),
 ('C01','MR-DEMO-006','IC','kim',date('now','-7 days'),date('now','+8 days'),'순환수 설비 보수용 밸브·가스켓 입고 준비','approved');
INSERT INTO material_request_item VALUES
 ('C01','MR-DEMO-001',1,'GASKET','EA',48000),
 ('C01','MR-DEMO-002',1,'VALVE','EA',8000),
 ('C01','MR-DEMO-003',1,'VALVE','EA',12000),
 ('C01','MR-DEMO-003',2,'GASKET','EA',32000),
 ('C01','MR-DEMO-004',1,'GASKET','EA',24000),
 ('C01','MR-DEMO-005',1,'VALVE','EA',4000),
 ('C01','MR-DEMO-006',1,'VALVE','EA',16000),
 ('C01','MR-DEMO-006',2,'GASKET','EA',24000);

INSERT INTO request_for_quotation VALUES ('C01','RFQ-DEMO-006','MR-DEMO-006','KRW');
INSERT INTO rfq_supplier VALUES ('C01','RFQ-DEMO-006','V01','SALES'),('C01','RFQ-DEMO-006','V02','SALES');
INSERT INTO request_for_quotation_item VALUES
 ('C01','RFQ-DEMO-006',1,'MR-DEMO-006',1,'VALVE','EA'),
 ('C01','RFQ-DEMO-006',2,'MR-DEMO-006',2,'GASKET','EA');
INSERT INTO supplier_quotation VALUES
 ('C01','SQ-DEMO-061','RFQ-DEMO-006','V01','V01-DEMO-061',date('now','+7 days'),'V01-OFFER'),
 ('C01','SQ-DEMO-062','RFQ-DEMO-006','V02','V02-DEMO-062',date('now','+7 days'),'V02-OFFER');
INSERT INTO supplier_quotation_item VALUES
 ('C01','SQ-DEMO-061',1,'RFQ-DEMO-006',1,'MR-DEMO-006',1,16000,120000,1000,date('now','+5 days')),
 ('C01','SQ-DEMO-061',2,'RFQ-DEMO-006',2,'MR-DEMO-006',2,24000,4000,1000,date('now','+5 days')),
 ('C01','SQ-DEMO-062',1,'RFQ-DEMO-006',1,'MR-DEMO-006',1,16000,125000,1000,date('now','+3 days')),
 ('C01','SQ-DEMO-062',2,'RFQ-DEMO-006',2,'MR-DEMO-006',2,24000,3700,1000,date('now','+3 days'));
INSERT INTO purchase_order VALUES ('C01','PO-DEMO-006','SQ-DEMO-061','V01','IC','KRW','인천 자재창고','ordered');
INSERT INTO purchase_order_item
 (company_id,parent,idx,quote,quote_idx,request_name,request_idx,qty_milli,unit_minor,tax_bp,delivery_on)
 VALUES ('C01','PO-DEMO-006',1,'SQ-DEMO-061',1,'MR-DEMO-006',1,8000,120000,1000,date('now','+5 days'));
