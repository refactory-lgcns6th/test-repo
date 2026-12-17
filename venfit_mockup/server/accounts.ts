import type { User } from '../shared/contract.ts'

// VDF 시연 계정(mock_companies/vdf/make_seed.py MEMBERS). 회사 SSO 자리.
export const USERS: User[] = [
  { id: 'M12345', erpUser: 'C01/AS/M12345', name: '김민준', role: 'requester', dept: '설비보전팀 · VDF디스플레이 아산 제1공장' },
  { id: 'P10031', erpUser: 'C01/AS/P10031', name: '박민수', role: 'buyer', dept: '아산 구매팀 · VDF디스플레이 아산 제1공장' },
]

export const BUYER = USERS[1]
