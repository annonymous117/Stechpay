import { useCallback, useEffect, useState } from 'react'
import { api, naira } from '../lib/api'

function Badge({ tone = 'blue', children }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

export default function PublicReceiptVerify() {
  const initialCode = new URLSearchParams(window.location.search).get('code') || ''
  const [code, setCode] = useState(initialCode)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(Boolean(initialCode.trim()))

  const verifyCode = useCallback(async (target) => {
    const trimmed = String(target || '').trim()
    if (!trimmed) {
      setResult(null)
      setError('Enter the Receipt No. printed on the PDF or scan its QR code.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const data = await api(`/receipts/verify/?code=${encodeURIComponent(trimmed)}`)
      setResult(data)
    } catch (err) {
      setResult(null)
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => {
    if (!initialCode.trim()) return
    let active = true
    api(`/receipts/verify/?code=${encodeURIComponent(initialCode.trim())}`)
      .then((data) => {
        if (active) setResult(data)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setBusy(false)
      })
    return () => {
      active = false
    }
  }, [initialCode])

  function handleSubmit(event) {
    event.preventDefault()
    verifyCode(code)
  }

  const p = result?.payment
  const idLabel = p?.identifier_label || (p?.identifier_type === 'jamb' ? 'JAMB Reg. No.' : 'Matric Number')
  const idValue = p?.student_identifier || p?.matric_number || p?.jamb_number

  return (
    <section className="card verify-card" aria-labelledby="verify-title">
      <div className="auth-step">PUBLIC RECEIPT VERIFICATION</div>
      <h2 id="verify-title">Verify Payment Receipt</h2>
      <p className="muted">
        Verification results come directly from STechPay&apos;s server records, not from text printed on a PDF.
      </p>

      <form className="receipt-check" onSubmit={handleSubmit}>
        <input
          value={code}
          onChange={(e) => {
            setCode(e.target.value)
            setResult(null)
            setError('')
          }}
          placeholder="Receipt No. (e.g. 32091512-92cc-4d79-…)"
          aria-label="Receipt verification code"
          spellCheck="false"
        />
        <button className="btn primary" disabled={busy || !code.trim()} type="submit">
          {busy ? 'Checking…' : 'Verify receipt'}
        </button>
      </form>

      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}

      {result && !result.valid && (
        <div className="receipt-result bad" role="status">
          <Badge tone="red">
            {p?.mode === 'test' ? 'Not valid — test receipt' : 'Not a valid paid receipt'}
          </Badge>
          {result.reason && <p className="muted">{result.reason}</p>}
        </div>
      )}

      {result?.valid && p && (
        <div className="receipt-result ok" role="status">
          <Badge tone={p.mode === 'test' ? 'orange' : 'green'}>
            {p.mode === 'test'
              ? 'Test receipt — no real money collected'
              : 'Valid receipt — payment confirmed'}
          </Badge>
          <p className="muted verify-note">
            Confirm the name, ID number, department, level, session, and amount below match the receipt presented to you.
          </p>
        </div>
      )}

      {p && (
        <dl className="detail-list">
          {[
            ['Receipt No.', p.receipt_id, true],
            ['Reference', p.reference, true],
            ['Student Name', p.full_name, false],
            [idLabel, idValue, true],
            ['Department', p.department, false],
            ['Level', `${p.level} Level`, false],
            ['Session', p.session, false],
            ['Amount', naira(p.amount), false],
            ['Status', p.status, false],
            ['Mode', p.mode === 'test' ? 'Test (no real money)' : 'Live', false],
            ['Channel', p.channel || null, false],
            ['Paid At', p.paid_at ? new Date(p.paid_at).toLocaleString() : null, false],
            ['Last Verified', p.last_verified_at ? new Date(p.last_verified_at).toLocaleString() : null, false],
          ]
            .filter(([, v]) => v)
            .map(([label, value, mono]) => (
              <div className="detail-row" key={label}>
                <dt>{label}</dt>
                <dd className={mono ? 'mono' : ''}>{value}</dd>
              </div>
            ))}
        </dl>
      )}
    </section>
  )
}
