export default defineConfig({
  workers: 1,
  retries: 2,
  fullyParallel: false,
  use: {
    trace: 'on',
    video: 'retain-on-failure',
  },
});
