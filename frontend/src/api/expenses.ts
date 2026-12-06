import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from './client'
import { settlementKeys } from './keys'
import type { ExpenseDetail, ExpenseUpdate } from './types'

export const expenseKeys = {
  list: (orgId: number) => ['orgs', orgId, 'expenses'] as const,
  detail: (orgId: number, expenseId: number) => ['orgs', orgId, 'expenses', expenseId] as const,
  // version = 영수증 올린 시각. 지운 지출 번호를 새 지출이 다시 쓰면(SQLite) 예전 사진을 보여주지 않게
  image: (orgId: number, expenseId: number, version: string) => ['orgs', orgId, 'expenses', expenseId, 'image', version] as const,
}

const pathOf = (orgId: number, expenseId: number) => ({ path: { org_id: orgId, expense_id: expenseId } })

/** 내가 볼 수 있는 지출 목록 (총무·승인자는 전체, 구성원은 내가 올렸거나 결제자인 것) */
export function useExpenses(orgId: number) {
  return useQuery({
    queryKey: expenseKeys.list(orgId),
    queryFn: async () =>
      unwrap(await api.GET('/api/v1/orgs/{org_id}/expenses', { params: { path: { org_id: orgId } } })),
  })
}

export function useExpense(orgId: number, expenseId: number) {
  return useQuery({
    queryKey: expenseKeys.detail(orgId, expenseId),
    queryFn: async () =>
      unwrap(await api.GET('/api/v1/orgs/{org_id}/expenses/{expense_id}', { params: pathOf(orgId, expenseId) })),
    retry: false, // 404(못 보는 지출)는 다시 시도해도 같음
  })
}

/** 지출 하나가 바뀌었을 때: 상세는 응답으로 바로 교체, 목록·정산 요약은 다시 불러오기 */
function useExpenseChanged(orgId: number) {
  const queryClient = useQueryClient()
  return (expense: ExpenseDetail) => {
    queryClient.setQueryData(expenseKeys.detail(orgId, expense.id), expense)
    queryClient.invalidateQueries({ queryKey: expenseKeys.list(orgId), exact: true })
    queryClient.invalidateQueries({ queryKey: settlementKeys.summary(orgId) })
  }
}

/** 영수증 사진 업로드 → OCR → 작성 중 지출 생성 */
export function useUploadReceipt(orgId: number) {
  const onSuccess = useExpenseChanged(orgId)
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData()
      formData.append('image', file)
      return unwrap(
        await api.POST('/api/v1/orgs/{org_id}/receipts', {
          params: { path: { org_id: orgId } },
          // 파일은 JSON이 아니라 FormData로 보낸다 (Content-Type·boundary는 브라우저가 붙임).
          // 자동 생성 타입은 파일을 string으로 표시해서 형변환이 필요함
          body: formData as unknown as { image: string },
        }),
      )
    },
    onSuccess,
  })
}

export function useSaveExpense(orgId: number, expenseId: number) {
  const onSuccess = useExpenseChanged(orgId)
  return useMutation({
    mutationFn: async (body: ExpenseUpdate) =>
      unwrap(await api.PUT('/api/v1/orgs/{org_id}/expenses/{expense_id}', { params: pathOf(orgId, expenseId), body })),
    onSuccess,
  })
}

export function useSubmitExpense(orgId: number, expenseId: number) {
  const onSuccess = useExpenseChanged(orgId)
  return useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/submit', { params: pathOf(orgId, expenseId) }),
      ),
    onSuccess,
  })
}

export function useDeleteExpense(orgId: number, expenseId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () =>
      unwrap(await api.DELETE('/api/v1/orgs/{org_id}/expenses/{expense_id}', { params: pathOf(orgId, expenseId) })),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: expenseKeys.detail(orgId, expenseId) })
      queryClient.invalidateQueries({ queryKey: expenseKeys.list(orgId), exact: true })
      queryClient.invalidateQueries({ queryKey: settlementKeys.summary(orgId) })
    },
  })
}

/** 제출 뒤 상태 바꾸기 (서버가 권한·순서를 다시 확인하고, 안 맞으면 403·409) */
export type ExpenseAction =
  | { type: 'withdraw' }
  | { type: 'approve'; comment?: string }
  | { type: 'reject'; reason: string }
  | { type: 'unapprove'; comment?: string }
  | { type: 'reimburse' }
  | { type: 'unreimburse' }

export function useExpenseAction(orgId: number, expenseId: number) {
  const onSuccess = useExpenseChanged(orgId)
  return useMutation({
    mutationFn: async (action: ExpenseAction) => {
      const params = pathOf(orgId, expenseId)
      switch (action.type) {
        case 'withdraw':
          return unwrap(await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/withdraw', { params }))
        case 'approve':
          return unwrap(
            await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/approve', {
              params,
              body: { comment: action.comment || null },
            }),
          )
        case 'reject':
          return unwrap(
            await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/reject', {
              params,
              body: { reason: action.reason },
            }),
          )
        case 'unapprove':
          return unwrap(
            await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/unapprove', {
              params,
              body: { comment: action.comment || null },
            }),
          )
        case 'reimburse':
          return unwrap(await api.POST('/api/v1/orgs/{org_id}/expenses/{expense_id}/reimbursement', { params }))
        case 'unreimburse':
          return unwrap(await api.DELETE('/api/v1/orgs/{org_id}/expenses/{expense_id}/reimbursement', { params }))
      }
    },
    onSuccess,
  })
}

/**
 * 영수증 원본 이미지 → 화면에 쓸 임시 주소(blob:). <img src>로는 로그인 토큰을 못 보내서
 * 토큰을 붙여 받은 뒤 임시 주소로 바꿔 쓴다. 임시 주소 해제는 queryClient.ts가 캐시에서 빠질 때 처리.
 */
export function useReceiptImage(orgId: number, expenseId: number, version: string) {
  return useQuery({
    queryKey: expenseKeys.image(orgId, expenseId, version),
    queryFn: async () => {
      const blob = unwrap(
        await api.GET('/api/v1/orgs/{org_id}/expenses/{expense_id}/image', {
          params: pathOf(orgId, expenseId),
          parseAs: 'blob',
          cache: 'no-cache', // 예전 응답(max-age 하루)이 브라우저에 남아 있어도 서버에 확인하고 받음
        }),
      ) as Blob
      return { url: URL.createObjectURL(blob) }
    },
    meta: { objectUrl: true },
    staleTime: Infinity, // 같은 지출의 원본 이미지는 바뀌지 않음
    retry: false,
  })
}
