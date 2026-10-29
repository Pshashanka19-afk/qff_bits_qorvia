/* Thin wrappers around the Flask API. The browser never sees a key. */
window.Q = window.Q || {};
Q.api = (function () {
  async function call(method, url, body) {
    let res;
    try {
      res = await fetch(url, {
        method: method,
        headers: { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (e) {
      throw new Error('Cannot reach the server. Is "python run.py" running?');
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* no body */ }
    if (!res.ok) {
      const err = new Error((data && (data.message || data.error)) || "HTTP " + res.status);
      err.status = res.status;
      err.code = data && data.error;
      throw err;
    }
    return data;
  }
  return {
    config: function () { return call("GET", "/api/config"); },
    session: function (b) { return call("POST", "/api/session", b); },
    send: function (b) { return call("POST", "/api/send", b); },
    receive: function (b) { return call("POST", "/api/receive", b); },
    eveView: function (id) { return call("GET", "/api/eve-view/" + encodeURIComponent(id)); },
    circuits: function () { return call("GET", "/api/circuits"); },
    experiment: function (b) { return call("POST", "/api/experiment", b); },
  };
})();
