-- 인천 생산팀이 올린 청구품의 (승인 완료): 위생 밸브 10개 + 페룰 가스켓 20개
INSERT INTO approval_request(company_code,site_code,request_no,requested_by,requested_on,need_by,reason,approval_state,approved_by,approved_at,title,doc_type,dept,remark)
 VALUES ('D01','IC','QP20261201001','E1001','2026-12-01','2026-12-18','CIP 라인 밸브 교체','approved','E2002','2026-12-01 14:00:00',
         'CIP 라인 위생 밸브·가스켓 교체','ZMNT','생산팀','기존 사양과 같은 품목으로 교체');
INSERT INTO approval_request_line(company_code,site_code,request_no,line_no,item_code,requested_qty_milli) VALUES ('D01','IC','QP20261201001',1,'SV-50',10000),('D01','IC','QP20261201001',2,'FG-50',20000);

-- ===== 시연 데이터 추가분: 목록마다 20건 안팎 =====
INSERT INTO approval_request(company_code,site_code,request_no,requested_by,requested_on,need_by,reason,approval_state,approved_by,approved_at,closed_at,closed_by,closure_reason) VALUES
 ('D01','IC','QP20261103001','E1001','2026-11-03','2026-11-15','클린룸 소모품 보충','approved','E2002','2026-11-04 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261104001','E1002','2026-11-04','2026-11-16','신규 라인 셋업','submitted',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261105001','E1001','2026-11-05','2026-11-17','고장 부품 교체','approved','E2002','2026-11-06 11:00:00',NULL,NULL,NULL),
 ('D01','AS','QP20261107001','E9002','2026-11-07','2026-11-19','분기 정비 계획','draft',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261108001','E1001','2026-11-08','2026-11-20','품질 이슈 대응','approved','E2002','2026-11-09 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261109001','E1002','2026-11-09','2026-11-21','작업장 안전 개선','rejected',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261111001','E1001','2026-11-11','2026-11-23','재고 부족 알림','approved','E2002','2026-11-12 11:00:00',NULL,NULL,NULL),
 ('D01','AS','QP20261112001','E9002','2026-11-12','2026-11-24','정기 예비품 보충','submitted',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261113001','E1001','2026-11-13','2026-11-25','라인 정지 대비 안전재고','approved','E2002','2026-11-14 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261115001','E1002','2026-11-15','2026-11-27','설비 점검 중 교체 필요','approved','E2002','2026-11-16 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261116001','E1001','2026-11-16','2026-11-28','클린룸 소모품 보충','submitted',NULL,NULL,NULL,NULL,NULL),
 ('D01','AS','QP20261117001','E9002','2026-11-17','2026-11-29','신규 라인 셋업','approved','E9003','2026-11-18 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261119001','E1001','2026-11-19','2026-12-01','고장 부품 교체','draft',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261120001','E1002','2026-11-20','2026-12-02','분기 정비 계획','approved','E2002','2026-11-21 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261121001','E1001','2026-11-21','2026-12-03','품질 이슈 대응','submitted',NULL,NULL,NULL,NULL,NULL),
 ('D01','AS','QP20261123001','E9002','2026-11-23','2026-12-05','작업장 안전 개선','approved','E9003','2026-11-24 11:00:00',NULL,NULL,NULL),
 ('D01','IC','QP20261124001','E1001','2026-11-24','2026-12-06','재고 부족 알림','rejected',NULL,NULL,NULL,NULL,NULL),
 ('D01','IC','QP20261125001','E1002','2026-11-25','2026-12-07','정기 예비품 보충','approved','E2002','2026-11-26 11:00:00','2026-12-04 17:00:00','E2002','사양 변경으로 남은 수량 취소'),
 ('D01','IC','QP20261127001','E1001','2026-11-27','2026-12-09','라인 정지 대비 안전재고','draft',NULL,NULL,NULL,NULL,NULL);
INSERT INTO approval_request_line(company_code,site_code,request_no,line_no,item_code,requested_qty_milli) VALUES
 ('D01','IC','QP20261103001',1,'PK-FILM-500',3000),
 ('D01','IC','QP20261104001',1,'LBL-100',6000),
 ('D01','IC','QP20261104001',2,'GLV-NIT-M',7000),
 ('D01','IC','QP20261105001',1,'CAP-HAIR',9000),
 ('D01','AS','QP20261107001',1,'DET-CIP',12000),
 ('D01','AS','QP20261107001',2,'FLT-BAG-5',13000),
 ('D01','IC','QP20261108001',1,'HOSE-FD-25',15000),
 ('D01','IC','QP20261109001',1,'PMP-SEAL',3000),
 ('D01','IC','QP20261109001',2,'THM-DGT',4000),
 ('D01','IC','QP20261111001',1,'BRG-6204',6000),
 ('D01','AS','QP20261112001',1,'OIL-H1',9000),
 ('D01','AS','QP20261112001',2,'SCALE-30',10000),
 ('D01','IC','QP20261113001',1,'TRAY-SUS',12000),
 ('D01','IC','QP20261115001',1,'BOX-A4',15000),
 ('D01','IC','QP20261115001',2,'LBL-100',16000),
 ('D01','IC','QP20261116001',1,'GLV-NIT-M',3000),
 ('D01','AS','QP20261117001',1,'SAN-ALC70',6000),
 ('D01','AS','QP20261117001',2,'DET-CIP',7000),
 ('D01','IC','QP20261119001',1,'FLT-BAG-5',9000),
 ('D01','IC','QP20261120001',1,'GSK-TR-25',12000),
 ('D01','IC','QP20261120001',2,'PMP-SEAL',13000),
 ('D01','IC','QP20261121001',1,'THM-DGT',15000),
 ('D01','AS','QP20261123001',1,'CBL-TIE',3000),
 ('D01','AS','QP20261123001',2,'OIL-H1',4000),
 ('D01','IC','QP20261124001',1,'SCALE-30',6000),
 ('D01','IC','QP20261125001',1,'PK-FILM-500',9000),
 ('D01','IC','QP20261125001',2,'BOX-A4',10000),
 ('D01','IC','QP20261127001',1,'LBL-100',12000);
INSERT INTO purchase_order(company_code,site_code,order_no,vendor_code,policy_version,ordered_on,ordered_by,order_state,closed_at,closed_by,closure_reason) VALUES
 ('D01','IC','PO20261105001','V300',1,'2026-11-05','E2001','issued',NULL,NULL,NULL),
 ('D01','IC','PO20261110001','V380',1,'2026-11-10','E2001','issued',NULL,NULL,NULL),
 ('D01','IC','PO20261113001','V420',1,'2026-11-13','E2001','issued',NULL,NULL,NULL),
 ('D01','IC','PO20261117001','V310',1,'2026-11-17','E2001','issued',NULL,NULL,NULL),
 ('D01','IC','PO20261122001','V390',1,'2026-11-22','E2001','issued',NULL,NULL,NULL),
 ('D01','AS','PO20261125001','V430',1,'2026-11-25','E9001','issued',NULL,NULL,NULL);
INSERT INTO purchase_order_line(company_code,site_code,order_no,line_no,source_request,source_request_line,ordered_qty_milli,price_basis,price_id,prior_order_site,prior_order_no,prior_order_line,currency,unit_price_minor) VALUES
 ('D01','IC','PO20261105001',1,'QP20261103001',1,1500,'vendor','P-PK-FILM-500-V300',NULL,NULL,NULL,'KRW',81700),
 ('D01','IC','PO20261110001',1,'QP20261108001',1,7500,'vendor','P-HOSE-FD-25-V380',NULL,NULL,NULL,'KRW',128250),
 ('D01','IC','PO20261113001',1,'QP20261111001',1,3000,'vendor','P-BRG-6204-V420',NULL,NULL,NULL,'KRW',6460),
 ('D01','IC','PO20261117001',1,'QP20261115001',1,15000,'vendor','P-BOX-A4-V310',NULL,NULL,NULL,'KRW',855),
 ('D01','IC','PO20261117001',2,'QP20261115001',2,16000,'item','P-LBL-100-STD',NULL,NULL,NULL,'KRW',14000),
 ('D01','IC','PO20261122001',1,'QP20261120001',1,12000,'vendor','P-GSK-TR-25-V390',NULL,NULL,NULL,'KRW',1710),
 ('D01','IC','PO20261122001',2,'QP20261120001',2,13000,'item','P-PMP-SEAL-STD',NULL,NULL,NULL,'KRW',165000),
 ('D01','AS','PO20261125001',1,'QP20261123001',1,3000,'vendor','P-CBL-TIE-V430',NULL,NULL,NULL,'KRW',8360),
 ('D01','AS','PO20261125001',2,'QP20261123001',2,4000,'item','P-OIL-H1-STD',NULL,NULL,NULL,'KRW',23000);
INSERT INTO order_line_receipt VALUES
 ('D01','IC','PO20261105001',1,'GR20261108001',750,'2026-11-09 09:00:00'),
 ('D01','IC','PO20261113001',1,'GR20261116003',3000,'2026-11-17 09:00:00'),
 ('D01','IC','PO20261117001',1,'GR20261120004',7500,'2026-11-21 09:00:00'),
 ('D01','IC','PO20261117001',2,'GR20261120005',15000,'2026-11-21 09:00:00'),
 ('D01','IC','PO20261122001',2,'GR20261125007',6500,'2026-11-26 09:00:00'),
 ('D01','AS','PO20261125001',1,'GR20261128008',3000,'2026-11-29 09:00:00'),
 ('D01','AS','PO20261125001',2,'GR20261128009',4000,'2026-11-29 09:00:00');

-- 결재 이력: 시드 품의마다 작성 → 상신 → 승인·반려 → 종결 순서로 채운다
INSERT INTO approval_request_event(company_code,site_code,request_no,seq,action,emp,happened_at,comment)
 SELECT company_code, site_code, request_no, 1, 'create', requested_by, requested_on || ' 09:00:00', '' FROM approval_request;
INSERT INTO approval_request_event(company_code,site_code,request_no,seq,action,emp,happened_at,comment)
 SELECT company_code, site_code, request_no, 2, 'submit', requested_by, requested_on || ' 09:10:00', '' FROM approval_request WHERE approval_state <> 'draft';
INSERT INTO approval_request_event(company_code,site_code,request_no,seq,action,emp,happened_at,comment)
 SELECT company_code, site_code, request_no, 3, 'approve', approved_by, approved_at, '' FROM approval_request WHERE approval_state = 'approved';
INSERT INTO approval_request_event(company_code,site_code,request_no,seq,action,emp,happened_at,comment)
 SELECT company_code, site_code, request_no, 3, 'reject', CASE site_code WHEN 'AS' THEN 'E9003' ELSE 'E2002' END, requested_on || ' 15:00:00', '수량 재검토 필요'
 FROM approval_request WHERE approval_state = 'rejected';
INSERT INTO approval_request_event(company_code,site_code,request_no,seq,action,emp,happened_at,comment)
 SELECT company_code, site_code, request_no, 4, 'close', closed_by, closed_at, closure_reason FROM approval_request WHERE closed_at IS NOT NULL;
