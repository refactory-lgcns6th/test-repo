-- Linked fictional records for searching and navigating purchasing documents.
CREATE TEMP TABLE sample_numbers (n INTEGER PRIMARY KEY);
WITH RECURSIVE sequence(n) AS (VALUES (1) UNION ALL SELECT n+1 FROM sequence WHERE n<20)
INSERT INTO sample_numbers SELECT n FROM sequence;

INSERT INTO material_request(company_id,name,plant_code,owner,transaction_date,schedule_date,reason,docstatus,workflow_state,status)
SELECT 'C01', printf('MR-SAMPLE-%03d',n), 'IC', CASE WHEN n%3=0 THEN 'lee' ELSE 'kim' END,
       date('now',printf('-%d days',n+3)), date('now',printf('+%d days',n+4)),
       CASE n%5 WHEN 0 THEN '냉각수 배관 교체용 자재' WHEN 1 THEN '설비 예방정비 자재 보충'
                WHEN 2 THEN '공압라인 정비용 밸브 및 가스켓' WHEN 3 THEN '생산라인 긴급 보수 자재'
                ELSE '자재창고 안전재고 보충' END,
       CASE WHEN n<=14 THEN 1 ELSE 0 END,
       CASE WHEN n<=14 THEN 'Approved' WHEN n<=16 THEN 'Reviewed' WHEN n<=19 THEN 'Pending Review' ELSE 'Rejected' END,
       CASE WHEN n<=14 THEN 'Pending' ELSE 'Draft' END
FROM sample_numbers;
INSERT INTO material_request_item
SELECT 'C01',printf('MR-SAMPLE-%03d',n),1,'VALVE','EA',(12+n%5)*1000,date('now',printf('+%d days',n+4)) FROM sample_numbers
UNION ALL SELECT 'C01',printf('MR-SAMPLE-%03d',n),2,'GASKET','EA',(24+n%7)*1000,date('now',printf('+%d days',n+4)) FROM sample_numbers;

INSERT INTO request_for_quotation(company_id,name,plant_code,owner,transaction_date,currency,docstatus)
SELECT 'C01',printf('RFQ-SAMPLE-%03d',n),'IC','park',date('now',printf('-%d days',n%3+1)),'KRW',1 FROM sample_numbers;
INSERT INTO rfq_supplier
SELECT 'C01',printf('RFQ-SAMPLE-%03d',n),1,'V01','SALES' FROM sample_numbers
UNION ALL SELECT 'C01',printf('RFQ-SAMPLE-%03d',n),2,'V02','SALES' FROM sample_numbers;
INSERT INTO request_for_quotation_item
SELECT 'C01',printf('RFQ-SAMPLE-%03d',n),l.idx,l.item_code,l.uom_code,l.qty_milli,l.schedule_date,l.parent,l.idx
FROM sample_numbers JOIN material_request_item l ON l.company_id='C01' AND l.parent=printf('MR-SAMPLE-%03d',(n-1)%14+1);

INSERT INTO supplier_quotation(company_id,name,plant_code,owner,supplier,transaction_date,valid_till,currency,external_number,attachment_id,docstatus)
SELECT 'C01',printf('SQ-SAMPLE-%03d',n),'IC','park',CASE n%2 WHEN 0 THEN 'V02' ELSE 'V01' END,
       date('now','-1 day'),date('now',printf('+%d days',n+9)),'KRW',printf('VQ-%03d',n),
       CASE n%2 WHEN 0 THEN 'V02-OFFER' ELSE 'V01-OFFER' END,1
FROM sample_numbers;
INSERT INTO supplier_quotation_item
SELECT 'C01',printf('SQ-SAMPLE-%03d',n),f.idx,f.item_code,f.uom_code,f.qty_milli,
       CASE f.idx WHEN 1 THEN 115000+(n%5)*2500 ELSE 3600+(n%4)*200 END,
       1000,date('now',printf('+%d days',n+5)),f.parent,f.idx,f.material_request,f.material_request_item
FROM sample_numbers JOIN request_for_quotation_item f ON f.company_id='C01' AND f.parent=printf('RFQ-SAMPLE-%03d',n);

INSERT INTO purchase_order(company_id,name,plant_code,owner,supplier,transaction_date,currency,ship_to,docstatus,status)
SELECT 'C01',printf('PO-SAMPLE-%03d',n),'IC','park',q.supplier,date('now'),'KRW','인천 자재창고',
       CASE WHEN n%9=0 THEN 2 ELSE 1 END, CASE WHEN n%9=0 THEN 'Cancelled' ELSE 'To Receive and Bill' END
FROM sample_numbers JOIN supplier_quotation q ON q.company_id='C01' AND q.name=printf('SQ-SAMPLE-%03d',n);
INSERT INTO purchase_order_item
 (company_id,parent,idx,item_code,uom_code,qty_milli,unit_minor,tax_bp,schedule_date,supplier_quotation,supplier_quotation_item,material_request,material_request_item)
SELECT 'C01',printf('PO-SAMPLE-%03d',n),l.idx,l.item_code,l.uom_code,
       CASE l.idx WHEN 1 THEN (2+n%3)*1000 ELSE (5+n%4)*1000 END,l.unit_minor,l.tax_bp,l.delivery_on,
       l.parent,l.idx,l.material_request,l.material_request_item
FROM sample_numbers JOIN supplier_quotation_item l ON l.company_id='C01' AND l.parent=printf('SQ-SAMPLE-%03d',n);

DROP TABLE sample_numbers;
