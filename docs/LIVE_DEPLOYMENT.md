# Sharing a live Streamlit link

There are three different options. Choose according to whether the actual
local models must run.

## 1. Recommended for a real-model temporary presentation: local GPU + tunnel

Run full stack following README. Verify that Phi-3 and Donut actually work.
Populate the **fictional training dataset only**. Create an isolated clean lab
instance; do not share an instance that contains private customer, financial or
personal documents. Use the generated viewer password and do not share the
owner passphrase. Even a viewer can see all records in that workspace; viewer
is not tenant isolation.

1. Install cloudflared from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
   (or your OS package manager/Windows installer). Verify:
   `cloudflared --version`.
2. Ensure http://127.0.0.1:8501 opens and shows FULL mode.
3. Open a second terminal and run:
   ```bash
   cloudflared tunnel --url http://127.0.0.1:8501
   ```
4. The terminal prints a temporary random HTTPS URL such as
   `https://<random-name>.trycloudflare.com`. **That is your actual shareable
   link after running the command**; the placeholder is not a working URL.
5. Test the URL from another device with the viewer passphrase. If the reverse
   proxy's origin is rejected, add that *exact assigned origin* to
   `server.corsAllowedOrigins` in .streamlit/config.toml on Streamlit
   versions that support it, or set `browser.serverAddress` to the assigned
   hostname. Rebuild the app container without stopping the tunnel; retain
   CORS and XSRF protections. Do not set unrestricted origins/disable CSRF.
6. Keep your PC, Docker services and cloudflared running. Finish by stopping the
   tunnel (Ctrl+C) and rotating the viewer password if needed.

The free Quick Tunnel is not permanent: URL changes when restarted and anyone
with the address can reach its sign-in page. Only use it for time-limited,
synthetic demonstrations; it is not a production access boundary. Inference
remains local, but public browser traffic traverses the tunnel. The online
sharing option is therefore not fully offline end-to-end. If no network is
permitted, demonstrate via localhost instead.

## 2. Permanent real-model link — private access-controlled hosting

Use a named Cloudflare Tunnel with your domain and Cloudflare Access identity
authentication, pointing to the Streamlit service. Restrict to specific email
identities. Keep Neo4j and model ports private, retain app authentication and
TLS, set the specific allowed browser origin, use synthetic data for demos,
monitor resource consumption, and run a proper threat model before handling
real documents. A persistent host must be powered on to serve the model.

Alternatively rent a CUDA-capable GPU VM/managed GPU service and deploy the
same Docker Compose stack with persistent storage for Neo4j/model files and
a proper authenticated HTTPS reverse proxy. This is cloud hosting (not an
offline/no-cloud deployment), costs may apply, and the sensitive data will
reside in that hosting environment. The host needs compatible GPU VRAM,
system RAM and disk; measure the actual model allocation.

For a permanent link and real Phi-3 model use a host with GPU resources. Do
not assume a free framework hosting service has an 8 GB GPU.

## 3. Free portfolio link on Streamlit Community Cloud — fixture demo only

Streamlit Community Cloud is convenient for a shareable .streamlit.app URL but
is not the recommended environment for this full stack. The official docs
describe limited CPU/RAM resources (figures can change), so this project provides
a separate lightweight entry point that uses synthetic in-memory records and
deterministic routing instead of the real model.

1. Create a GitHub repository.
2. Upload the extracted project **source files** to GitHub with requirements.txt,
   public_demo.py, app.py, chameleon/, and .streamlit/config.toml at repo root.
   Do not upload .env, models, runtime databases, private docs or credentials.
   The bundled sample receipts are fictional.
3. Go to https://share.streamlit.io and log in/connect GitHub.
4. Create an app from your repo/branch and enter main file path **public_demo.py**.
5. Optionally choose an available subdomain; click Deploy.
6. The service will assign an actual .streamlit.app URL. No credentials or model
   downloads are required for this public demo. It explicitly displays fixture
   mode and disables document ingestion.

This public demo does NOT run Phi-3, Donut or Neo4j. Keep the full-stack
demonstration video or real local live link as separate evidence. Do not present
the lightweight Cloud link as the full model. Keep the README model instructions
visible to reviewers.

References:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://docs.streamlit.io/develop/api-reference/configuration/config.toml
