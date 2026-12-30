// Only catalogue reads can be retried. Never replay cart or order mutations.
export async function loadCatalogue(path, request, signal, onRetry) {
  if (!/^(web\/browse|restaurants)\?/.test(path)) {
    throw new Error("Expected a catalogue search");
  }
  const delays = [2000, 5000, 10000, 15000];
  for (let i = 0; ; i++) {
    signal.throwIfAborted();
    try {
      return await request(path, "GET", undefined, signal);
    } catch (error) {
      signal.throwIfAborted();
      if (i >= delays.length || ![0, 502, 503, 504].includes(error.status))
        throw error;
      onRetry();
      await new Promise((resolve, reject) => {
        const abort = () => {
          clearTimeout(timer);
          reject(signal.reason);
        };
        const timer = setTimeout(() => {
          signal.removeEventListener("abort", abort);
          resolve();
        }, delays[i]);
        signal.addEventListener("abort", abort, { once: true });
      });
    }
  }
}
