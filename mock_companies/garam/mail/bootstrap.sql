-- 빈 ERP 에도 있어야 하는 메일 템플릿. Odoo 18 구매 앱이 기본으로 주는 'Purchase: Request for Quotation'과
-- 'Purchase: Purchase Order'에 해당한다. {name}, {vendor_name}, {lines}, {ship_to} 를 채운다.
INSERT INTO mail_template VALUES ('C01','RFQ','[가람디스플레이] 견적 요청 {name}',
'{vendor_name} 담당자님께,

아래 품목의 견적을 요청드립니다. 회신 시 단가, 납품 가능일, 견적 유효기간을 적어 주세요.

{lines}

납품 장소: {ship_to}
가람디스플레이 구매팀 드림');
INSERT INTO mail_template VALUES ('C01','PO','[가람디스플레이] 발주서 {name}',
'{vendor_name} 담당자님께,

아래와 같이 발주합니다. 납기 안에 납품해 주시고, 일정이 바뀌면 회신 부탁드립니다.

{lines}

납품 장소: {ship_to}
가람디스플레이 구매팀 드림');
