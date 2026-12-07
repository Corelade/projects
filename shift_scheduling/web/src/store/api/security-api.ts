import type { SecurityAnswerInput, SecurityQuestion } from '@/types'
import { baseApi } from './base-api'
import { ENDPOINTS, METHODS } from './endpoints'

export const securityApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    /** True once the signed-in user has saved their security answers. */
    hasSecurityQuestions: build.query<boolean, void>({
      query: () => ({ url: ENDPOINTS.security.check }),
      providesTags: ['SecurityQuestions'],
    }),

    getSecurityQuestions: build.query<SecurityQuestion[], void>({
      query: () => ({ url: ENDPOINTS.security.list }),
    }),

    setSecurityAnswers: build.mutation<void, SecurityAnswerInput[]>({
      query: (answers) => ({
        url: ENDPOINTS.security.set,
        method: METHODS.create,
        body: { answers },
      }),
      invalidatesTags: ['SecurityQuestions'],
    }),
  }),
})

export const {
  useHasSecurityQuestionsQuery,
  useGetSecurityQuestionsQuery,
  useSetSecurityAnswersMutation,
} = securityApi
