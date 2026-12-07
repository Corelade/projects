/** A row of backend/models.py SecurityQuestions, as served by /security-questions. */
export interface SecurityQuestion {
  id: number
  question: string
}

export interface SecurityAnswerInput {
  security_question_id: number
  answer: string
}

/** How many questions a user must pick and answer. */
export const SECURITY_QUESTION_COUNT = 3

/** One of the user's questions, and the token that ties the answer to it. */
export interface ResetQuestion {
  token: string
  question: string
}

export interface ResetAnswerInput {
  token: string
  answer: string
}

/** Sent with the answer again so the server can re-check it before saving. */
export interface ResetPasswordInput extends ResetAnswerInput {
  password: string
}
