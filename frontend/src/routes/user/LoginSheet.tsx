import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { errorText } from '../../lib/errors'

export default function LoginSheet({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient()
  const [phone, setPhone] = useState('+387')
  const [code, setCode] = useState('')
  const [step, setStep] = useState<'phone' | 'code'>('phone')

  const request = useMutation({
    mutationFn: () => userApi.requestOtp(phone),
    onSuccess: () => setStep('code'),
  })
  const verify = useMutation({
    mutationFn: () => userApi.verifyOtp(phone, code),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['user-me'] })
      onClose()
    },
  })

  return (
    <div className="fixed inset-0 z-20 flex items-end bg-black/40" onClick={onClose}>
      <div
        className="w-full rounded-t-2xl bg-white p-6"
        onClick={(e) => e.stopPropagation()}
      >
        {step === 'phone' ? (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              request.mutate()
            }}
            className="space-y-4"
          >
            <h2 className="text-lg font-semibold">{bs.user.login.title}</h2>
            <label className="block text-sm">
              <span className="text-neutral-600">{bs.user.login.phoneLabel}</span>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
                className="mt-1 w-full rounded border border-neutral-300 px-3 py-2"
              />
            </label>
            {request.isError && <p className="text-sm text-red-600">{errorText(request.error)}</p>}
            <div className="flex gap-2">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 rounded-xl border border-neutral-300 py-3 text-sm"
              >
                {bs.user.login.cancel}
              </button>
              <button
                type="submit"
                disabled={request.isPending}
                className="flex-1 rounded-xl bg-emerald-700 py-3 text-sm font-medium text-white disabled:opacity-50"
              >
                {bs.user.login.sendCode}
              </button>
            </div>
          </form>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              verify.mutate()
            }}
            className="space-y-4"
          >
            <h2 className="text-lg font-semibold">{bs.user.login.codeTitle}</h2>
            <label className="block text-sm">
              <span className="text-neutral-600">{bs.user.login.codeLabel}</span>
              <input
                inputMode="numeric"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                className="mt-1 w-full rounded border border-neutral-300 px-3 py-2 text-center text-lg tracking-widest"
              />
            </label>
            {verify.isError && <p className="text-sm text-red-600">{errorText(verify.error)}</p>}
            <button
              type="submit"
              disabled={verify.isPending}
              className="w-full rounded-xl bg-emerald-700 py-3 text-sm font-medium text-white disabled:opacity-50"
            >
              {bs.user.login.verify}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
