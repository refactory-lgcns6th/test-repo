-- 빈 ERP 에도 있어야 하는 메일 템플릿. Odoo 18 구매 앱이 기본으로 주는 'Purchase: Request for Quotation'과
-- 'Purchase: Purchase Order'에 해당한다. {name}, {vendor_name}, {lines}, {ship_to}, {rfq}(견적요청 본문) 를 채운다.
-- GEN 은 구매요청에 붙여 공급사에게 보내는 일반 업무 메일(재문의·독촉 등). 제목·본문은 쓰는 사람이 채우고 템플릿은 서명만 붙인다.
INSERT INTO mail_template VALUES ('C01','RFQ','[VDF디스플레이] 견적 요청 {name}',
'{vendor_name} 담당자님께,

아래와 같이 견적을 요청드립니다.

{rfq}

VDF디스플레이 구매팀 드림');
INSERT INTO mail_template VALUES ('C01','PO','[VDF디스플레이] 발주서 {name}',
'{vendor_name} 담당자님께,

아래와 같이 발주합니다. 납기 안에 납품해 주시고, 일정이 바뀌면 회신 부탁드립니다.

{lines}

납품 장소: {ship_to}
VDF디스플레이 구매팀 드림');
INSERT INTO mail_template VALUES ('C01','GEN','{subject}',
'{vendor_name} 담당자님께,

{body}

VDF디스플레이 구매팀 드림');
