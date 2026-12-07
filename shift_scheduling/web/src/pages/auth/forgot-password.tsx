import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import Button from '@/components/button/button'
import ErrorPanel from '@/components/error-panel/error-panel'
import Field from '@/components/field/field'
import Input from '@/components/input/input'
import PasswordInput from '@/components/password-input/password-input'
import { useAppDispatch } from '@/store'
import {
  useCompletePasswordResetMutation,
  useGetResetQuestionMutation,
  useVerifyResetAnswerMutation,
} from '@/store/api/auth-api'
import { errorMessage } from '@/store/api/base-api'
import { pushToast } from '@/store/slices/ui-slice'
import type { ResetQuestion } from '@/types'
import AuthLayout from './auth-layout'
import { useAuthForm } from './use-auth-form'
import { validatePassword } from './validate'

const LINK = 'focus-ring rounded-sm font-medium text-brand-700'

const VALIDATORS = {
  password: validatePassword,
  confirm: (v: string, values: { password: string }) =>
    v === values.password ? undefined : "Passwords don't match.",
}

/**
 * Admin password reset, as one three-step page:
 *
 *   1. Username — the server answers with one of their security questions,
 *      picked at random, and a short-lived token tied to that question.
 *   2. Answer — checked against the token's question.
 *   3. New password — the answer goes along again so the server re-checks it
 *      rather than trusting that step 2 happened.
 *
 * Success sends them to sign in with the new password.
 */
export default function ForgotPasswordPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()

  const [username, setUsername] = useState('')
  const [usernameError, setUsernameError] = useState<string>()
  /** Set once the server has found the account and picked a question. */
  const [reset, setReset] = useState<ResetQuestion | null>(null)
  const [answer, setAnswer] = useState('')
  const [answerError, setAnswerError] = useState<string>()
  /** Set once the server accepts the answer. */
  const [verifiedAnswer, setVerifiedAnswer] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const [getQuestion, questionState] = useGetResetQuestionMutation()
  const [verifyAnswer, verifyState] = useVerifyResetAnswerMutation()
  const [completeReset, completeState] = useCompletePasswordResetMutation()

  const { values, errors, setValue, blur, validateAll } = useAuthForm(
    { password: '', confirm: '' },
    VALIDATORS,
  )

  function startOver() {
    setReset(null)
    setAnswer('')
    setAnswerError(undefined)
    setVerifiedAnswer(null)
    setFormError(null)
  }

  async function submitUsername(event: React.FormEvent) {
    event.preventDefault()
    const trimmed = username.trim()
    if (!trimmed) return setUsernameError('Enter your username.')
    setUsernameError(undefined)

    try {
      setReset(await getQuestion(trimmed).unwrap())
    } catch (err) {
      setUsernameError(errorMessage(err, "Couldn't find that account."))
    }
  }

  async function submitAnswer(event: React.FormEvent) {
    event.preventDefault()
    if (!reset) return
    const trimmed = answer.trim()
    if (!trimmed) return setAnswerError('Enter your answer.')
    setAnswerError(undefined)

    try {
      await verifyAnswer({ token: reset.token, answer: trimmed }).unwrap()
      setVerifiedAnswer(trimmed)
    } catch (err) {
      setAnswerError(errorMessage(err, "That answer doesn't match."))
    }
  }

  async function submitPassword(event: React.FormEvent) {
    event.preventDefault()
    setFormError(null)

    const valid = validateAll()
    if (!valid || !reset || !verifiedAnswer) return

    try {
      await completeReset({
        token: reset.token,
        answer: verifiedAnswer,
        password: valid.password,
      }).unwrap()
      dispatch(pushToast('success', 'Password reset. Sign in with your new password.'))
      navigate('/sign-in', { replace: true })
    } catch (err) {
      setFormError(errorMessage(err, "Couldn't reset your password."))
    }
  }

  const footer = (
    <>
      Remembered it?{' '}
      <Link to="/sign-in" className={LINK}>
        Sign in
      </Link>
    </>
  )

  /** Who this reset is for, with a way back to step 1. */
  const accountRow = (disabled: boolean) => (
    <div className="flex items-end justify-between gap-3">
      <div className="flex min-w-0 flex-col gap-1.5">
        <span className="caption">Username</span>
        <span className="truncate text-body font-medium text-fg">{username.trim()}</span>
      </div>
      <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={startOver}>
        Change
      </Button>
    </div>
  )

  if (!reset) {
    return (
      <AuthLayout
        title="Forgot password"
        description="Enter your username and answer one of your security questions to set a new password."
        footer={footer}
      >
        <form className="flex flex-col gap-4" onSubmit={submitUsername} noValidate>
          <Field id="username" label="Username" error={usernameError} required>
            {(props) => (
              <Input
                {...props}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                autoFocus
                value={username}
                invalid={Boolean(usernameError)}
                disabled={questionState.isLoading}
                onChange={(e) => {
                  setUsername(e.target.value)
                  setUsernameError(undefined)
                }}
              />
            )}
          </Field>

          <Button type="submit" variant="primary" loading={questionState.isLoading} fullWidth>
            Continue
          </Button>
        </form>
      </AuthLayout>
    )
  }

  if (!verifiedAnswer) {
    return (
      <AuthLayout
        title="Forgot password"
        description="Answer your security question to continue."
        footer={footer}
      >
        <form className="flex flex-col gap-4" onSubmit={submitAnswer} noValidate>
          {accountRow(verifyState.isLoading)}

          <Field id="answer" label={reset.question} error={answerError} required>
            {(props) => (
              <Input
                {...props}
                autoComplete="off"
                autoFocus
                value={answer}
                invalid={Boolean(answerError)}
                disabled={verifyState.isLoading}
                onChange={(e) => {
                  setAnswer(e.target.value)
                  setAnswerError(undefined)
                }}
              />
            )}
          </Field>

          <Button type="submit" variant="primary" loading={verifyState.isLoading} fullWidth>
            Continue
          </Button>
        </form>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Choose a new password" footer={footer}>
      <form className="flex flex-col gap-4" onSubmit={submitPassword} noValidate>
        {formError && <ErrorPanel title="Couldn't reset password" message={formError} />}

        {accountRow(completeState.isLoading)}

        {/* Lets password managers file the new password under the right account. */}
        <input type="text" autoComplete="username" value={username.trim()} readOnly hidden />

        <Field
          id="password"
          label="New password"
          hint="At least 8 characters: letters, numbers and @ ! _ -"
          error={errors.password}
          required
        >
          {(props) => (
            <PasswordInput
              {...props}
              autoComplete="new-password"
              autoFocus
              value={values.password}
              invalid={Boolean(errors.password)}
              disabled={completeState.isLoading}
              onChange={(e) => setValue('password', e.target.value)}
              onBlur={() => blur('password')}
            />
          )}
        </Field>

        <Field id="confirm" label="Confirm password" error={errors.confirm} required>
          {(props) => (
            <PasswordInput
              {...props}
              autoComplete="new-password"
              value={values.confirm}
              invalid={Boolean(errors.confirm)}
              disabled={completeState.isLoading}
              onChange={(e) => setValue('confirm', e.target.value)}
              onBlur={() => blur('confirm')}
            />
          )}
        </Field>

        <Button type="submit" variant="primary" loading={completeState.isLoading} fullWidth>
          Reset password
        </Button>
      </form>
    </AuthLayout>
  )
}
