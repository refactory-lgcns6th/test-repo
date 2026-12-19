-- Material Request approval workflow (configurable, like Frappe's Workflow doctype). Roles: requester, buyer, approver.
INSERT INTO workflow VALUES ('C01','Material Request Approval','Material Request','workflow_state',1),('C02','Material Request Approval','Material Request','workflow_state',1);
INSERT INTO workflow_document_state
SELECT c.id,'Material Request Approval',s.idx,s.state,s.doc_status,s.allow_edit FROM company c, (
 SELECT 1 AS idx,'Draft' AS state,0 AS doc_status,'requester' AS allow_edit UNION ALL
 SELECT 2,'Pending Review',0,'buyer' UNION ALL SELECT 3,'Reviewed',0,'approver' UNION ALL
 SELECT 4,'Rejected',0,'requester' UNION ALL SELECT 5,'Approved',1,'approver' UNION ALL
 SELECT 6,'Cancelled',2,'approver') s;
INSERT INTO workflow_transition
SELECT c.id,'Material Request Approval',t.idx,t.state,t.action,t.next_state,t.allowed FROM company c, (
 SELECT 1 AS idx,'Draft' AS state,'Submit for Review' AS action,'Pending Review' AS next_state,'requester' AS allowed UNION ALL
 SELECT 2,'Pending Review','Review','Reviewed','buyer' UNION ALL
 SELECT 3,'Pending Review','Reject','Rejected','buyer' UNION ALL
 SELECT 4,'Reviewed','Approve','Approved','approver' UNION ALL
 SELECT 5,'Reviewed','Reject','Rejected','approver' UNION ALL
 SELECT 6,'Rejected','Revise','Draft','requester' UNION ALL
 SELECT 7,'Approved','Cancel','Cancelled','approver') t;

INSERT INTO material_request(company_id,name,plant_code,owner,transaction_date,schedule_date,reason,docstatus,workflow_state,status)
VALUES ('C01','MR-1042','IC','kim','2026-12-04','2026-12-14','설비 예방정비',0,'Pending Review','Draft');
INSERT INTO material_request_item VALUES ('C01','MR-1042',1,'VALVE','EA',10000,'2026-12-14'),('C01','MR-1042',2,'GASKET','EA',20000,'2026-12-14');

-- Fictional purchase records: every workflow state, a multi-request RFQ, an amended quotation and a partial order.
INSERT INTO material_request(company_id,name,plant_code,owner,transaction_date,schedule_date,reason,docstatus,workflow_state,status) VALUES
 ('C01','MR-DEMO-001','IC','kim',date('now','-1 day'),date('now','+5 days'),'냉각수 배관 정기 점검용 가스켓 보충',0,'Pending Review','Draft'),
 ('C01','MR-DEMO-002','IC','lee',date('now','-2 days'),date('now','+7 days'),'2라인 차단 밸브 교체',0,'Pending Review','Draft'),
 ('C01','MR-DEMO-003','IC','kim',date('now','-3 days'),date('now','+9 days'),'공압 설비 정비용 예비 부품 구매',0,'Reviewed','Draft'),
 ('C01','MR-DEMO-004','IC','lee',date('now','-4 days'),date('now','+10 days'),'유틸리티 구역 정비 자재 확보',1,'Approved','Pending'),
 ('C01','MR-DEMO-005','IC','kim',date('now','-6 days'),date('now','+4 days'),'정비 일정 변경으로 반려된 구매요청',0,'Rejected','Draft'),
 ('C01','MR-DEMO-006','IC','kim',date('now','-7 days'),date('now','+8 days'),'순환수 설비 보수용 밸브·가스켓 입고 준비',1,'Approved','Pending'),
 ('C01','MR-DEMO-007','IC','kim',date('now'),date('now','+12 days'),'작성 중인 예비품 요청',0,'Draft','Draft'),
 ('C01','MR-DEMO-008','IC','kim',date('now','-4 days'),date('now','+10 days'),'유틸리티 구역 밸브 추가분',1,'Approved','Pending');
INSERT INTO material_request_item
SELECT 'C01',r.name,v.idx,v.item,'EA',v.qty,r.schedule_date FROM material_request r JOIN (
 SELECT 'MR-DEMO-001' AS name,1 AS idx,'GASKET' AS item,48000 AS qty UNION ALL
 SELECT 'MR-DEMO-002',1,'VALVE',8000 UNION ALL SELECT 'MR-DEMO-003',1,'VALVE',12000 UNION ALL
 SELECT 'MR-DEMO-003',2,'GASKET',32000 UNION ALL SELECT 'MR-DEMO-004',1,'GASKET',24000 UNION ALL
 SELECT 'MR-DEMO-005',1,'VALVE',4000 UNION ALL SELECT 'MR-DEMO-006',1,'VALVE',16000 UNION ALL
 SELECT 'MR-DEMO-006',2,'GASKET',24000 UNION ALL SELECT 'MR-DEMO-007',1,'GASKET',6000 UNION ALL
 SELECT 'MR-DEMO-008',1,'VALVE',6000) v ON v.name=r.name WHERE r.company_id='C01';

INSERT INTO request_for_quotation(company_id,name,plant_code,owner,transaction_date,currency,message_for_supplier,docstatus)
VALUES ('C01','RFQ-DEMO-006','IC','park',date('now','-6 days'),'KRW','',1),
       ('C01','RFQ-DEMO-004','IC','park',date('now','-2 days'),'KRW','두 구매요청을 한 번에 견적 요청합니다.',1);
INSERT INTO rfq_supplier VALUES ('C01','RFQ-DEMO-006',1,'V01','SALES'),('C01','RFQ-DEMO-006',2,'V02','SALES'),
 ('C01','RFQ-DEMO-004',1,'V01','SALES'),('C01','RFQ-DEMO-004',2,'V02','SALES');
INSERT INTO request_for_quotation_item
SELECT 'C01','RFQ-DEMO-006',idx,item_code,uom_code,qty_milli,schedule_date,parent,idx FROM material_request_item
WHERE company_id='C01' AND parent='MR-DEMO-006';
INSERT INTO request_for_quotation_item
SELECT 'C01','RFQ-DEMO-004',row_number() OVER (ORDER BY parent,idx),item_code,uom_code,qty_milli,schedule_date,parent,idx
FROM material_request_item WHERE company_id='C01' AND parent IN ('MR-DEMO-004','MR-DEMO-008');

-- SQ-DEMO-062 was cancelled after V02 corrected its delivery date, and SQ-DEMO-062-1 amends it.
INSERT INTO supplier_quotation(company_id,name,plant_code,owner,supplier,transaction_date,valid_till,currency,external_number,attachment_id,docstatus,amended_from) VALUES
 ('C01','SQ-DEMO-061','IC','park','V01',date('now','-5 days'),date('now','+7 days'),'KRW','V01-DEMO-061','V01-OFFER',1,NULL),
 ('C01','SQ-DEMO-062','IC','park','V02',date('now','-5 days'),date('now','+7 days'),'KRW','V02-DEMO-062','V02-OFFER',2,NULL),
 ('C01','SQ-DEMO-062-1','IC','park','V02',date('now','-4 days'),date('now','+7 days'),'KRW','V02-DEMO-062','V02-OFFER',1,'SQ-DEMO-062');
INSERT INTO supplier_quotation_item
SELECT 'C01',q.name,f.idx,f.item_code,f.uom_code,f.qty_milli,
       CASE WHEN q.supplier='V01' THEN CASE f.item_code WHEN 'VALVE' THEN 120000 ELSE 4000 END
            ELSE CASE f.item_code WHEN 'VALVE' THEN 125000 ELSE 3700 END END,
       1000,date('now',CASE q.name WHEN 'SQ-DEMO-061' THEN '+5 days' WHEN 'SQ-DEMO-062' THEN '+6 days' ELSE '+3 days' END),
       f.parent,f.idx,f.material_request,f.material_request_item
FROM supplier_quotation q JOIN request_for_quotation_item f ON f.company_id=q.company_id AND f.parent='RFQ-DEMO-006'
WHERE q.company_id='C01' AND q.name IN ('SQ-DEMO-061','SQ-DEMO-062','SQ-DEMO-062-1');

INSERT INTO purchase_order(company_id,name,plant_code,owner,supplier,transaction_date,currency,ship_to,docstatus,status)
VALUES ('C01','PO-DEMO-006','IC','park','V01',date('now','-3 days'),'KRW','인천 자재창고',1,'To Receive and Bill');
INSERT INTO purchase_order_item
 (company_id,parent,idx,item_code,uom_code,qty_milli,unit_minor,tax_bp,schedule_date,supplier_quotation,supplier_quotation_item,material_request,material_request_item)
SELECT company_id,'PO-DEMO-006',1,item_code,uom_code,8000,unit_minor,tax_bp,delivery_on,parent,idx,material_request,material_request_item
FROM supplier_quotation_item WHERE company_id='C01' AND parent='SQ-DEMO-061' AND idx=1;
