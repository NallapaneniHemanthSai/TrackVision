import { cleanup } from "@testing-library/react"
import { afterEach } from "vitest"

// Our vitest config uses globals: false, so Testing Library's automatic
// afterEach cleanup never registers. Unmount rendered trees between tests so
// their DOM doesn't leak into the next test.
afterEach(() => {
  cleanup()
})
