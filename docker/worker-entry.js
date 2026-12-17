import worker from './index.js';

// PUBLIC_ORIGIN is a server setting, never an untrusted forwarded header.
// It preserves Origin validation and Secure cookies behind an HTTPS proxy.
export default {
  ...worker,
  fetch(request, env, ctx) {
    if (env.PUBLIC_ORIGIN) {
      const url = new URL(request.url);
      const origin = new URL(env.PUBLIC_ORIGIN);
      url.protocol = origin.protocol;
      url.host = origin.host;
      request = new Request(url, request);
    }
    return worker.fetch(request, env, ctx);
  },
};
