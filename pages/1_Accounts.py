"""Accounts — add/connect/test/disconnect Gmail accounts (one at a time).
Native: browser auto-flow. Docker: manual code flow (URL → paste redirect URL)."""
import streamlit as st
from mailpilot.core.account_manager import AccountManager
from mailpilot.gmail.auth import run_oauth_flow, start_manual_oauth, exchange_code_for_refresh_token, _store_refresh_token, delete_stored_credentials, is_docker
from mailpilot.gmail.account_service import test_account, get_profile
from mailpilot.core.paths import oauth_client_path

st.title("Accounts")
mgr = AccountManager()
accounts = mgr.list_accounts()

def _register_from_refresh(refresh: str, display_name: str):
    """Verifies identity via getProfile BEFORE registering — never trusts typed email."""
    import uuid
    pending_id = str(uuid.uuid4())
    _store_refresh_token(pending_id, refresh)
    profile = get_profile(pending_id)
    email = profile.get("emailAddress")
    acc = mgr.register(email, display_name or email)
    _store_refresh_token(acc.id, refresh)
    delete_stored_credentials(pending_id)
    mgr.set_status(acc.id, "connected")
    return email, acc.display_name

st.subheader("Connected accounts")
if not accounts:
    st.info("No accounts yet. Connect your first account below.")
for a in accounts:
    with st.expander(f"{a.display_name} — {a.email} [{a.status}]"):
        st.write(f"ID: `{a.id}` · Last sync: {a.last_sync_at or 'never'}")
        if a.last_error: st.error(a.last_error)
        c1, c2, c3 = st.columns(3)
        if c1.button("Test connection", key=f"test_{a.id}"):
            try:
                r = test_account(a.id)
                mgr.set_status(a.id, "connected")
                st.success(f"✅ {r['email']} — {r['messages_total']} messages, {r['labels_count']} labels")
                with st.expander(f"Gmail labels for {r['email']}"):
                    st.dataframe(r["labels"], use_container_width=True)
            except Exception as e:
                mgr.set_status(a.id, "error", f"{type(e).__name__}: {e}")
                st.error(f"Connection failed: {e}")
        if c2.button("Disconnect", key=f"disc_{a.id}"):
            mgr.disconnect(a.id); st.success("Disconnected. Credential reference removed."); st.rerun()
        if c3.button("Remove account", key=f"rem_{a.id}"):
            mgr.remove(a.id); st.success("Account removed."); st.rerun()

st.divider()
st.subheader("Connect a new account")
st.caption(f"OAuth client JSON must be at: `{oauth_client_path()}` — see docs/OAUTH_SETUP.md (Docker manual flow: docs/DOCKER_SETUP.md)")
display_name = st.text_input("Display name (e.g. Personal / Work)", value="Personal")

if is_docker():
    st.info("🐳 Docker mode detected — using the manual OAuth flow (the container cannot open your browser).")
    if st.button("🔗 Step 1: Generate Google sign-in URL"):
        try:
            url, verifier = start_manual_oauth()
            st.session_state["auth_url"] = url
            st.session_state["oauth_code_verifier"] = verifier
        except Exception as e: st.error(str(e))
    if st.session_state.get("auth_url"):
        st.write("**Step 2:** Open this URL in your host browser, sign in, and Allow:")
        st.code(st.session_state["auth_url"])
        st.write("**Step 3:** Google redirects to `http://localhost:8765/?code=...` and the browser shows “can't connect” — **this is expected**. Copy the **full URL** from the address bar and paste it below:")
        pasted = st.text_area("Redirect URL (or just the code)", height=80)
        if st.button("✅ Step 4: Complete connection"):
            try:
                refresh = exchange_code_for_refresh_token(pasted, code_verifier=st.session_state.get("oauth_code_verifier"))
                email, name = _register_from_refresh(refresh, display_name)
                st.session_state.pop("auth_url", None)
                st.session_state.pop("oauth_code_verifier", None)
                st.success(f"✅ Connected {email} as '{name}'"); st.rerun()
            except Exception as e: st.error(f"OAuth failed: {e}")
else:
    if st.button("🔐 Connect Gmail account (opens browser)"):
        try:
            refresh = run_oauth_flow()
            email, name = _register_from_refresh(refresh, display_name)
            st.success(f"✅ Connected {email} as '{name}'"); st.rerun()
        except Exception as e:
            st.error(f"OAuth failed: {e}")
