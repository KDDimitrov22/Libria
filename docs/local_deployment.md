# Host Libria on Windows

The local address is `http://127.0.0.1:5000`. Public mode sends HTTPS traffic from your assigned ngrok domain to that same loopback listener. Both modes use the Flask production factory, Waitress and the database in your existing environment. Keep the hosting terminal open.

## Install

Run these commands from the checkout in PowerShell. Use the existing virtual environment when present. For a fresh installation, first follow the [database setup](../README.md#local-setup) and [CPU OCR instructions](book_recognition.md).

```powershell
if (!(Test-Path .venv\Scripts\python.exe)) { py -3.11 -m venv .venv }
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-recognition.txt
.\.venv\Scripts\python -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

In the ignored `.env`, keep your existing `DATABASE_URL` and strong `SECRET_KEY`. The database URL must use PostgreSQL and a loopback host, such as `localhost` or `127.0.0.1`. Use a database role with the privileges Libria needs. For a new secret, generate one with `.\.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"` and paste it into the file privately. Changing an existing key invalidates signed sessions. Keep your Windows account and files accessible only to trusted users.

The launcher prefers the existing `instance/paddlex` model cache when present. An explicit `PADDLE_PDX_CACHE_HOME` takes precedence. For a new cache, warm the English models as described in the recognition guide before the first demonstration.

## Restrict PostgreSQL to the laptop

On the inspected laptop the Windows service is `postgresql-x64-19` and the configured cluster listened on all interfaces. Both launchers check the effective database listener setting before opening port 5000. Schedule the following one-time change for a time when other database clients can disconnect. In **Administrator PowerShell** use the PostgreSQL administrator password at the prompt:

```powershell
& 'C:\Program Files\PostgreSQL\19\bin\psql.exe' -X -h 127.0.0.1 -p 5432 -U postgres -d postgres -W -c "ALTER SYSTEM SET listen_addresses = '127.0.0.1,::1'"
if ($LASTEXITCODE -eq 0) { Restart-Service -Name postgresql-x64-19 }
Get-NetTCPConnection -State Listen -LocalPort 5432 | Select-Object LocalAddress,LocalPort
```

The final command should show only loopback addresses. On other installations use their PostgreSQL binary, port and service name. Retain password authentication in `pg_hba.conf`. Libria needs no router port forwarding or inbound Windows firewall rule. This PostgreSQL setting takes effect at service startup. [PostgreSQL connection settings](https://www.postgresql.org/docs/current/runtime-config-connection.html)

## Start locally

```powershell
.\scripts\start_libria.bat
```

From a second terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
Start-Process http://127.0.0.1:5000/
```

The launcher verifies the installed runtime modules, queries the configured PostgreSQL cluster, binds the web port exclusively and requests both the health endpoint and the database-backed catalogue through Waitress. A normal startup performs no migrations, imports or training. Local HTTP supports normal browser sessions.

## Enable public HTTPS

1. Install the ngrok agent for your Windows user if needed. Open a new terminal so the updated PATH takes effect. Older WinGet packages need an agent update.

   ```powershell
   winget install --id Ngrok.Ngrok --exact --source winget --scope user
   # In a new PowerShell window:
   ngrok update
   ngrok version
   ```

2. Sign in to your ngrok dashboard and copy the HTTPS origin assigned to your account into `LIBRIA_PUBLIC_URL` in the ignored `.env`. Use the origin only. Configure the agent credential in your user profile. This PowerShell sequence prompts without recording the token itself in command history:

   ```powershell
   $credential = Get-Credential -UserName ngrok -Message 'Paste the ngrok agent authtoken in the password field'
   ngrok config add-authtoken $credential.GetNetworkCredential().Password
   Remove-Variable credential
   ngrok config check
   ```

   The token is passed to the local configuration command once. The hosting command reads the agent's saved credentials. Keep its configuration file private. The free plan assigns a development domain and may display an interstitial on a browser's first visit. [ngrok agent CLI](https://ngrok.com/docs/gateway/agent/cli) · [Free plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits)

3. Stop the local host, then launch public mode from a normal terminal:

   ```powershell
   .\scripts\stop_libria.bat
   .\scripts\start_public.bat
   ```

   Check the printed domain and type **PUBLISH** at the prompt. Any other input cancels. The launcher checks Libria over loopback before starting an HTTPS ngrok endpoint with local HTTP request inspection disabled. Watch the agent output for a successful connection. Visit your configured HTTPS origin and test sign-in. The Flutter API base is that origin followed by `/api/v1`.

4. End hosting from a second terminal in the same Windows login session and checkout:

   ```powershell
   .\scripts\stop_libria.bat
   ```

   Ctrl+C in the hosting terminal also initiates shutdown. The supervisor closes its ngrok child, stops accepting connections and gives active requests up to two minutes to finish. A Windows Job Object closes the agent on unexpected supervisor exit. The stop script signals a checkout-specific Windows event and leaves PostgreSQL and other applications running.

## Security review

- Public mode allows the configured host, trusts the scheme header from one loopback proxy, and strips other forwarding headers. Keep the original Host header in ngrok. Plain HTTP reaching the public-mode app redirects to the configured HTTPS origin. Unlisted hosts receive HTTP 400. [Waitress reverse proxy settings](https://docs.pylonsproject.org/projects/waitress/en/stable/reverse-proxy.html)
- Session and remember-me cookies use HttpOnly and SameSite=Lax, with Secure enabled for public HTTPS. Flask-WTF validates browser writes and checks the HTTPS referrer. Private API endpoints require revocable bearer tokens. Debug and testing modes are disabled in both launchers.
- Registration grants reader access. Passwords are hashed, the admin blueprint requires an authenticated administrator, and promotion is a local CLI operation. Public registration permits new accounts during a demonstration. The application has no dedicated login or OCR rate limiter, so an exposed laptop has limited protection against sustained traffic.
- Authenticated uploads accept decoded single-frame JPEG or PNG images up to 8 MiB, with dimension and pixel limits checked before full decoding. Waitress enforces the configured total HTTP body limit, which includes multipart overhead. Stored scan results are reader-scoped. The original photograph is discarded. ngrok terminates public TLS and handles the forwarded traffic.

## Troubleshooting

| Symptom | Action |
|---|---|
| Missing interpreter or Python modules | Use this checkout's `.venv\Scripts\python.exe` and install both requirements files. |
| Database connection or listener failure | Check the service, local URL and password, then verify the effective listener after restart. |
| Catalogue readiness fails | Consult the hosting terminal, confirm the URL refers to Libria, then check `.\.venv\Scripts\python -m flask --app app db current` against `db heads`. Apply migrations separately when appropriate. |
| Address already in use | Inspect `Get-NetTCPConnection -State Listen -LocalPort 5000`. Stop the owning application through its normal controls. |
| ngrok authentication or domain error | Check the current agent, saved token, account-assigned origin and whether another agent is using it. |
| Public HTTP 400, repeated redirects or CSRF errors | Use the configured HTTPS URL, preserve Host and the agent's scheme header, and reload the sign-in form. Public-mode secure cookies require HTTPS. |
| Slow first scan | Check model cache access and CPU load. A first download can take longer. Use the same cache as the verified live OCR test. |
