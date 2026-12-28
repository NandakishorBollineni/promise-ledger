# Deploy notes

The app is deployed on Render as a free web service (`promise-ledger`), blueprint `render.yaml`, started with `python app.py`.

## Environment

- `MEKO_API_KEY` - a Meko API key (`mko_tkn_...`) from the Meko portal, Settings, API keys. **This key needs rotating.** The key currently in Render was used during a build session and should be treated as spent: create a new key in the portal, paste it into the Render env var, redeploy, confirm `/api/health`, then revoke the old key in the portal.
- `MEKO_DATAPACK_ID` - the datapack that holds the promise rows (`promise-ledger`).
- `PYTHON_VERSION` - 3.11.9. No Python dependencies: standard library only.

## Rotating the key safely

1. Meko portal, Settings, API keys, Generate API key.
2. Render, the service, Environment, edit `MEKO_API_KEY`, save and redeploy.
3. Check `https://<service>/api/health` returns `{"ok": true, ...}`.
4. Back in the portal, revoke the old key.

Render's env editor is a React-controlled textarea; a script that sets `.value` alone does not stick. Type or paste into the field and confirm the value is still there before saving.
