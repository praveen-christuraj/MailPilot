"""Connect, verify, and manage separate Gmail accounts."""
import streamlit as st

from mailpilot.core.account_manager import AccountManager
from mailpilot.core.paths import oauth_client_path
from mailpilot.gmail.account_service import get_profile, test_account
from mailpilot.gmail.auth import (
    _store_refresh_token,
    delete_stored_credentials,
    exchange_code_for_refresh_token,
    is_docker,
    run_oauth_flow,
    start_manual_oauth,
)
from mailpilot.ui import callout, escape, page_header, status_pill

page_header(
    "ACCOUNTS",
    "Your connected inboxes",
    "Connect Gmail once, verify the account, then switch between inboxes from the sidebar. Account data stays separated.",
    "👤",
)

mgr = AccountManager()
accounts = mgr.list_accounts()


def _register_from_refresh(refresh: str, display_name: str):
    """Verify the Google profile before registering; never trust a typed email address."""
    import uuid

    pending_id = str(uuid.uuid4())
    _store_refresh_token(pending_id, refresh)
    profile = get_profile(pending_id)
    email = profile.get("emailAddress")
    if not email:
        delete_stored_credentials(pending_id)
        raise ValueError("Google did not return an email address for this account.")
    account = mgr.register(email, display_name.strip() or email)
    _store_refresh_token(account.id, refresh)
    delete_stored_credentials(pending_id)
    mgr.set_status(account.id, "connected")
    return email, account.display_name


if accounts:
    st.markdown('<div class="mp-section-title">Connected accounts</div>', unsafe_allow_html=True)
    st.markdown('<div class="mp-section-copy">Choose the account in the left sidebar. Each inbox uses its own Gmail credentials and cached data.</div>', unsafe_allow_html=True)
    for account in accounts:
        with st.container(border=True):
            top_left, top_right = st.columns([3, 1])
            top_left.markdown(f"### {escape(account.display_name)}")
            top_left.caption(account.email)
            tone = "green" if account.status == "connected" else "amber" if account.status != "error" else "red"
            top_right.markdown(status_pill(account.status.title(), tone), unsafe_allow_html=True)
            top_right.caption(f"Last sync: {account.last_sync_at or 'Not synced yet'}")
            if account.last_error:
                st.warning(f"Last connection error: {account.last_error}")

            with st.expander("Manage this account"):
                name_col, save_col = st.columns([3, 1])
                display_name = name_col.text_input(
                    "Display name", value=account.display_name, key=f"display_name_{account.id}"
                )
                if save_col.button("Save name", key=f"save_name_{account.id}", use_container_width=True):
                    try:
                        mgr.repo.update_display_name(account.id, display_name.strip() or account.email)
                        st.success("Display name updated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update the name: {exc}")

                test_col, disconnect_col, remove_col = st.columns(3)
                if test_col.button("Test connection", key=f"test_{account.id}", use_container_width=True):
                    try:
                        result = test_account(account.id)
                        mgr.set_status(account.id, "connected")
                        st.success(f"Connected as {result['email']} · {result['messages_total']} messages · {result['labels_count']} labels")
                        st.markdown("**Gmail labels**")
                        st.dataframe(result["labels"], use_container_width=True)
                    except Exception as exc:
                        mgr.set_status(account.id, "error", f"{type(exc).__name__}: {exc}")
                        st.error(f"Connection failed: {exc}")
                if disconnect_col.button("Disconnect", key=f"disconnect_{account.id}", use_container_width=True):
                    mgr.disconnect(account.id)
                    st.success("Disconnected. Cached metadata is kept until you clear it in Settings.")
                    st.rerun()
                with remove_col:
                    with st.popover("Remove"):
                        st.warning("This removes the local account record and stored credential. Cached mail linked to the account is also removed.")
                        confirmed = st.checkbox("I understand", key=f"confirm_remove_{account.id}")
                        if st.button("Remove account", key=f"remove_{account.id}", disabled=not confirmed):
                            mgr.remove(account.id)
                            st.success("Account removed.")
                            st.rerun()
else:
    callout("No Gmail accounts connected yet. Start with the setup guide, then return here to connect your first inbox.", "aqua")
    st.page_link("pages/9_Getting_Started.py", label="Open the setup guide", icon="🧭")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Connect a new account</div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-copy">OAuth is handled by Google. MailPilot never asks you to paste a password into the app.</div>', unsafe_allow_html=True)

client_path = oauth_client_path()
if client_path.exists():
    st.markdown(status_pill("OAuth client file found", "green"), unsafe_allow_html=True)
else:
    st.markdown(status_pill("OAuth client file needed", "amber"), unsafe_allow_html=True)
if is_docker():
    st.code(f"Project folder: secrets/google_oauth_client.json\nContainer path: {client_path}", language=None)
    st.caption("Place the file in the project folder's `secrets` directory, then run `docker compose restart mailpilot` so the read-only mount is refreshed.")
else:
    st.code(str(client_path), language=None)
    st.caption("Place Google's OAuth Desktop app JSON at this path. See Getting started → Prepare Gmail access for the exact Google Cloud steps.")

display_name = st.text_input("Give this inbox a short name", value="Personal", help="For example: Personal, Work, or Projects.")

if is_docker():
    callout("Docker mode detected. The container cannot open your browser, so MailPilot uses a short manual authorization flow. The redirect page may show a connection error; copying its full URL back here is expected.", "blue")
    if st.button("1 · Generate Google sign-in URL"):
        try:
            url, verifier = start_manual_oauth()
            st.session_state["auth_url"] = url
            st.session_state["oauth_code_verifier"] = verifier
            st.session_state.pop("oauth_redirect_url", None)
        except Exception as exc:
            st.error(str(exc))

    if st.session_state.get("auth_url"):
        st.markdown("**2 · Open the Google sign-in link** in your normal browser and approve MailPilot.")
        st.link_button("Open Google sign-in", st.session_state["auth_url"], type="primary", use_container_width=False)
        with st.expander("If the sign-in button does not open, copy the URL"):
            st.code(st.session_state["auth_url"], language=None)
        st.markdown("**3 · Copy the full redirect URL** from your browser address bar and paste it below. The page may not load; that is normal for this local Docker flow.")
        pasted = st.text_area("Redirect URL (or just the code)", key="oauth_redirect_url", height=90)
        if st.button("4 · Finish connecting"):
            try:
                refresh = exchange_code_for_refresh_token(
                    pasted,
                    code_verifier=st.session_state.get("oauth_code_verifier"),
                )
                email, name = _register_from_refresh(refresh, display_name)
                st.session_state.pop("auth_url", None)
                st.session_state.pop("oauth_code_verifier", None)
                st.session_state.pop("oauth_redirect_url", None)
                st.success(f"Connected {email} as {name}.")
                st.rerun()
            except Exception as exc:
                st.error(f"OAuth did not complete: {exc}")
else:
    if st.button("Connect Gmail with Google"):
        try:
            refresh = run_oauth_flow()
            email, name = _register_from_refresh(refresh, display_name)
            st.success(f"Connected {email} as {name}.")
            st.rerun()
        except Exception as exc:
            st.error(f"OAuth did not complete: {exc}")

with st.expander("Connection and privacy notes"):
    st.markdown(
        "- Account identity is read from Google's profile after authorization.\n"
        "- OAuth refresh tokens are stored locally in the operating-system keyring when available, with a restricted local-file fallback.\n"
        "- MailPilot requests read-only Gmail access by default. Enabling write actions requires an explicit scope upgrade and a fresh Google consent.\n"
        "- Removing an account deletes its local record and cached account-linked data; disconnecting keeps the cache."
    )
