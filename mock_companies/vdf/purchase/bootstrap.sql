-- 빈 ERP 에도 있어야 하는 코드: PR 문서유형(고객사 구매요청서 양식)과 회사 구매 설정(주문 승인 사용, 500만 원 이상).
INSERT INTO code_detail VALUES ('PRT','ZMNT','설비 유지보수 자재'),('PRT','ZCON','일반 소모품'),('PRT','ZCAP','설비·자산'),('PRT','ZDEV','신규 개발 부품');
INSERT INTO purchase_setting(company_id) VALUES ('C01');
