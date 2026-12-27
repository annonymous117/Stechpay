import { test, expect } from '@playwright/test'

test('students without a matric number can pay using JAMB, department, and 100L/200L DE', async ({ page }) => {
  let checkout
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/meta/') {
      return route.fulfill({
        json: {
          session: '2026/27',
          session_start: 2026,
          payment_mode: 'test',
          departments: [
            { code: 'CSC', name: 'Computer Science' },
            { code: 'STA', name: 'Statistics' },
          ],
          fee_map: {
            'CSC/100': '25000.00',
            'CSC/200': '22000.00',
            'STA/100': '24000.00',
          },
        },
      })
    }
    if (path === '/api/payments/initiate/') {
      checkout = route.request().postDataJSON()
      return route.fulfill({ status: 503, json: { detail: 'Stopped in test.' } })
    }
    return route.fulfill({ json: {} })
  })

  await page.goto('/')
  await page.getByLabel('Full name').fill('Fresh Student')
  await page.getByLabel('Email address').fill('fresh@example.invalid')
  await page.getByRole('button', { name: 'No matric number (JAMB)' }).click()
  await page.getByLabel('JAMB registration number').fill('202612345678ab')
  await page.getByLabel('Department / Course').selectOption('CSC')
  await page.getByLabel('Level').selectOption('200')
  await expect(page.getByText('NGN 22,000.00', { exact: true })).toBeVisible()

  await expect(page.getByText('School of Science')).toHaveCount(0)
  await expect(page.getByText(/Paystack/i)).toHaveCount(0)
  await page.getByRole('button', { name: /^Pay NGN 22,000\.00$/ }).click()
  expect(checkout).toEqual({
    full_name: 'Fresh Student',
    email: 'fresh@example.invalid',
    identifier_type: 'jamb',
    jamb_number: '202612345678AB',
    department_code: 'CSC',
    level: 200,
  })
})

test('scanning QR /verify link shows server-backed record publicly without admin sign-in', async ({ page }) => {
  const receiptId = '32091512-92cc-4d79-9157-8ea97d9f7110'
  await page.route('**/api/**', route => {
    const url = new URL(route.request().url())
    if (url.pathname === '/api/receipts/verify/') {
      expect(url.searchParams.get('code')).toBe(receiptId)
      return route.fulfill({
        json: {
          valid: true,
          payment: {
            receipt_id: receiptId,
            reference: 'STECH-LIVE-ABC123',
            mode: 'live',
            status: 'successful',
            allocation: 'applied',
            full_name: 'Ada Obi',
            identifier_type: 'jamb',
            jamb_number: '202612345678AB',
            student_identifier: '202612345678AB',
            identifier_label: 'JAMB Reg. No.',
            department: 'Computer Science',
            level: 100,
            session: '2026/27',
            amount: '25000.00',
            paid_at: '2026-12-27T06:00:00Z',
            last_verified_at: '2026-12-27T06:05:00Z',
          },
        },
      })
    }
    if (url.pathname === '/api/meta/') {
      return route.fulfill({ json: { session: '2026/27', session_start: 2026, payment_mode: 'live', departments: [], fee_map: {} } })
    }
    return route.fulfill({ json: {} })
  })

  await page.goto(`/verify?code=${receiptId}`)
  await expect(page.getByText('Valid receipt — payment confirmed')).toBeVisible()
  await expect(page.getByText('Ada Obi')).toBeVisible()
  await expect(page.getByText('202612345678AB')).toBeVisible()
  await expect(page.getByText('NGN 25,000.00')).toBeVisible()
  await expect(page.getByLabel('Password')).toHaveCount(0)
})
