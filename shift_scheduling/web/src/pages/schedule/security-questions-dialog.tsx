import { useState } from 'react'

import Button from '@/components/button/button'
import ErrorPanel from '@/components/error-panel/error-panel'
import Field from '@/components/field/field'
import Input from '@/components/input/input'
import Modal from '@/components/modal/modal'
import Select from '@/components/select/select'
import Spinner from '@/components/spinner/spinner'
import { useAppDispatch } from '@/store'
import { errorMessage } from '@/store/api/base-api'
import {
  useGetSecurityQuestionsQuery,
  useSetSecurityAnswersMutation,
} from '@/store/api/security-api'
import { pushToast } from '@/store/slices/ui-slice'
import { SECURITY_QUESTION_COUNT } from '@/types'

interface Row {
  /** '' until a question is picked; <select> values are strings. */
  questionId: string
  answer: string
}

const emptyRows = (): Row[] =>
  Array.from({ length: SECURITY_QUESTION_COUNT }, () => ({ questionId: '', answer: '' }))

/**
 * Asks a user with no recovery questions to pick three different ones and
 * answer them. Each question can only be chosen once across the three slots.
 */
export default function SecurityQuestionsDialog({ onClose }: { onClose: () => void }) {
  const dispatch = useAppDispatch()
  const questions = useGetSecurityQuestionsQuery()
  const [setAnswers, setState] = useSetSecurityAnswersMutation()

  const [rows, setRows] = useState<Row[]>(emptyRows)
  const [submitted, setSubmitted] = useState(false)

  function update(index: number, patch: Partial<Row>) {
    setRows((prev) => prev.map((r, i) => (i === index ? { ...r, ...patch } : r)))
  }

  function rowError(row: Row): { question?: string; answer?: string } {
    if (!submitted) return {}
    return {
      question: row.questionId ? undefined : 'Pick a question.',
      answer: row.answer.trim() ? undefined : 'Enter an answer.',
    }
  }

  const isComplete = rows.every((r) => r.questionId && r.answer.trim())

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitted(true)
    if (!isComplete) return
    try {
      await setAnswers(
        rows.map((r) => ({
          security_question_id: Number(r.questionId),
          answer: r.answer.trim(),
        })),
      ).unwrap()
      dispatch(pushToast('success', 'Security questions saved.'))
      onClose()
    } catch (err) {
      dispatch(pushToast('error', errorMessage(err, "Couldn't save your security questions.")))
    }
  }

  const options = questions.data ?? []
  const notEnough = questions.isSuccess && options.length < SECURITY_QUESTION_COUNT

  return (
    <Modal
      title="Set your security questions"
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose} disabled={setState.isLoading}>
            Remind me later
          </Button>
          <Button
            variant="primary"
            type="submit"
            form="security-questions-form"
            loading={setState.isLoading}
            disabled={!questions.isSuccess || notEnough}
          >
            Save
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <p>
          These let you recover your account if you forget your password. Pick{' '}
          {SECURITY_QUESTION_COUNT} different questions and answer each one.
        </p>

        {questions.isError ? (
          <ErrorPanel
            title="Couldn't load security questions"
            message={errorMessage(questions.error)}
            onRetry={questions.refetch}
            retrying={questions.isFetching}
          />
        ) : questions.isLoading ? (
          <div className="flex justify-center py-4">
            <Spinner />
          </div>
        ) : notEnough ? (
          <ErrorPanel
            title="Not enough questions"
            message={`At least ${SECURITY_QUESTION_COUNT} security questions need to exist before you can set yours.`}
          />
        ) : (
          <form
            id="security-questions-form"
            className="flex flex-col gap-5"
            onSubmit={submit}
            noValidate
          >
            {rows.map((row, i) => {
              // Questions picked in the other slots aren't offered here.
              const takenElsewhere = new Set(
                rows.filter((_, j) => j !== i).map((r) => r.questionId),
              )
              const errors = rowError(row)
              return (
                <div key={i} className="flex flex-col gap-3">
                  <Field
                    id={`security-question-${i}`}
                    label={`Question ${i + 1}`}
                    error={errors.question}
                    required
                  >
                    {(props) => (
                      <Select
                        {...props}
                        value={row.questionId}
                        invalid={Boolean(errors.question)}
                        onChange={(e) => update(i, { questionId: e.target.value })}
                      >
                        <option value="" disabled>
                          Choose a question
                        </option>
                        {options
                          .filter((q) => !takenElsewhere.has(String(q.id)))
                          .map((q) => (
                            <option key={q.id} value={q.id}>
                              {q.question}
                            </option>
                          ))}
                      </Select>
                    )}
                  </Field>
                  <Field
                    id={`security-answer-${i}`}
                    label="Answer"
                    error={errors.answer}
                    required
                  >
                    {(props) => (
                      <Input
                        {...props}
                        value={row.answer}
                        autoComplete="off"
                        invalid={Boolean(errors.answer)}
                        onChange={(e) => update(i, { answer: e.target.value })}
                      />
                    )}
                  </Field>
                </div>
              )
            })}
          </form>
        )}
      </div>
    </Modal>
  )
}
