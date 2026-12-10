"""ChatGPT MCP App for local, private Smartschool credential setup."""

SETUP_APP_URI = "ui://smartschool/setup.html"

SETUP_APP_HTML = r"""<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Smartschool instellen</title>
  <style>
    :root { color-scheme: light dark; font: 15px/1.45 system-ui, sans-serif; }
    body { margin: 0; padding: 20px; color: CanvasText; background: Canvas; }
    main { max-width: 520px; margin: auto; }
    h1 { font-size: 1.35rem; margin: 0 0 6px; }
    p { color: color-mix(in srgb, CanvasText 72%, transparent); }
    label { display: block; margin: 14px 0 5px; font-weight: 600; }
    input {
      box-sizing: border-box;
      width: 100%;
      padding: 10px 12px;
      border: 1px solid color-mix(in srgb, CanvasText 25%, transparent);
      border-radius: 8px;
      background: Canvas;
      color: CanvasText;
      font: inherit;
    }
    button {
      margin-top: 18px;
      padding: 10px 16px;
      border: 0;
      border-radius: 8px;
      background: #1677d2;
      color: white;
      font: inherit;
      font-weight: 650;
      cursor: pointer;
    }
    button:disabled { opacity: .6; cursor: wait; }
    #status { min-height: 1.5em; margin-top: 12px; }
    .privacy { margin-top: 18px; font-size: .9rem; }
  </style>
</head>
<body>
<main>
  <h1>Smartschool instellen</h1>
  <p>Vul de gegevens in die je normaal gebruikt om bij Smartschool aan te melden.</p>
  <form id="credentials" autocomplete="on">
    <label for="school">Schooladres</label>
    <input id="school" name="school" type="text"
      placeholder="mijnschool.smartschool.be" autocomplete="url" required>
    <label for="username">Gebruikersnaam</label>
    <input id="username" name="username" type="text" autocomplete="username" required>
    <label for="password">Wachtwoord</label>
    <input id="password" name="password" type="password"
      autocomplete="current-password" required>
    <label for="verification">Geboortedatum of 2FA-code</label>
    <input id="verification" name="verification" type="password"
      placeholder="dd-mm-jjjj of TOTP-geheim" autocomplete="off" required>
    <button id="save" type="submit">Bewaar veilig op deze computer</button>
  </form>
  <p id="status" role="status" aria-live="polite"></p>
  <p class="privacy">
    Gegevens gaan rechtstreeks van dit formulier naar de lokale Smartschool-server
    en worden in de OS-keychain opgeslagen. Ze verschijnen niet in het chatgesprek.
  </p>
</main>
<script>
  const form = document.getElementById('credentials');
  const button = document.getElementById('save');
  const status = document.getElementById('status');
  let nextId = 1;
  const pending = new Map();
  window.addEventListener('message', (event) => {
    if (event.source !== window.parent) return;
    const message = event.data;
    if (!message || !pending.has(message.id)) return;
    const callbacks = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) {
      callbacks.reject(
        new Error(
          message.error.message || 'De lokale server heeft de aanvraag geweigerd.'
        )
      );
    }
    else callbacks.resolve(message.result);
  });
  function request(method, params) {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
      window.parent.postMessage({ jsonrpc: '2.0', id, method, params }, '*');
    });
  }
  function notify(method, params) {
    window.parent.postMessage({ jsonrpc: '2.0', method, params }, '*');
  }
  const bridgeReady = request('ui/initialize', {
    appInfo: { name: 'Smartschool setup', version: '1.0.0' },
    appCapabilities: {},
    protocolVersion: '2026-01-26'
  }).then(() => notify('ui/notifications/initialized', {}));
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const values = new FormData(form);
    button.disabled = true;
    status.textContent = 'Gegevens worden veilig opgeslagen…';
    try {
      await bridgeReady;
      const result = await request('tools/call', {
        name: 'save_smartschool_credentials',
        arguments: {
          school: values.get('school'),
          username: values.get('username'),
          password: values.get('password'),
          verification: values.get('verification')
        }
      });
      if (result?.isError) {
        throw new Error(
          result.content?.[0]?.text || 'De lokale server kon de gegevens niet opslaan.'
        );
      }
      form.reset();
      status.textContent = 'Opgeslagen. Je Smartschool-plugin is klaar voor gebruik.';
    } catch (error) {
      status.textContent =
        error?.message || 'Opslaan is mislukt. Controleer of een OS-keychain '
          + 'beschikbaar is.';
    } finally {
      button.disabled = false;
    }
  });
</script>
</body>
</html>"""
