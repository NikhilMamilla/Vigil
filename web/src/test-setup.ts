import { cleanup } from '@testing-library/react'
import { afterEach, expect } from 'vitest'

// Checked after every test, on whatever screen it ended: the app never asks for a PIN or password.
export function expectNoSecretInputs() {
  expect(document.querySelectorAll('input[type="password"]')).toHaveLength(0)
  for (const field of document.querySelectorAll('input')) {
    const words = [field.id, field.name, field.autocomplete, field.closest('label, .field')?.textContent].join(' ')
    expect(words).not.toMatch(/\b(pin|otp|password|passcode|cvv)\b/i)
  }
}

afterEach(() => {
  expectNoSecretInputs()
  cleanup()
})
