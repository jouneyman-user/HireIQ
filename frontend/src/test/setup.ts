import '@testing-library/jest-dom'

// jsdom does not implement ResizeObserver; recharts' ResponsiveContainer needs it.
globalThis.ResizeObserver = class {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
} as unknown as typeof ResizeObserver