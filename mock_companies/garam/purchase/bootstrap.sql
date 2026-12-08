-- 빈 ERP 에도 있어야 하는 코드: 구매요청 상태(코드는 Ven:Fit 이 읽으므로 그대로, 이름만 승인 단계에 맞춤)와 PR 문서유형.
INSERT INTO code_detail VALUES ('PR','10','등록'),('PR','20','1차 승인(팀장)'),('PR','30','2차 승인(구매팀)');
INSERT INTO code_detail VALUES ('PRT','ZMNT','설비 유지보수 자재'),('PRT','ZCON','일반 소모품'),('PRT','ZCAP','설비·자산'),('PRT','ZDEV','신규 개발 부품');
