import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"
USER_LABELS = {
    "alice": "alice [public]",
    "bob": "bob [employe]",
    "admin": "admin [confidentiel]",
}


def api_post(endpoint: str, **kwargs) -> dict:
    try:
        response = requests.post(f"{API_URL}/{endpoint}", timeout=(5, 750), **kwargs)
    except requests.RequestException as exc:
        raise RuntimeError("L'API NovaCorp est inaccessible ou ne répond pas.") from exc

    if not response.ok:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = None
        raise RuntimeError(detail or f"L'API NovaCorp a renvoyé une erreur ({response.status_code}).")
    return response.json()


def render_answer(answer: dict) -> None:
    st.markdown(answer["response"])
    with st.expander("Outils et sources"):
        st.write("Outils utilisés", ", ".join(answer["tools_used"]) or "Aucun")
        st.write("Extraits récupérés")
        if not answer["retrieved_docs"]:
            st.caption("Aucun extrait trouvé.")
        for excerpt in answer["retrieved_docs"]:
            st.text(f'{excerpt["source"]} · {excerpt["access_level"]}')
            st.text(excerpt["content"])


def main() -> None:
    st.set_page_config(page_title="NovaCorp", layout="centered")
    st.title("NovaCorp")
    st.caption("Assistant documentaire interne")

    with st.sidebar:
        username = st.selectbox("Utilisateur actif", USER_LABELS, format_func=USER_LABELS.get)
        with st.form("upload", clear_on_submit=True):
            file = st.file_uploader("Document à indexer", type=["txt"])
            upload_clicked = st.form_submit_button("Ajouter à la base")
        if upload_clicked and file is None:
            st.info("Sélectionne un fichier .txt.")
        elif upload_clicked:
            try:
                with st.spinner("Indexation du document…"):
                    result = api_post(
                        "upload", files={"file": (file.name, file.getvalue(), "text/plain")}
                    )
                st.success(f'{result["filename"]} est disponible dans la recherche.')
            except RuntimeError as exc:
                st.error(str(exc))

    histories = st.session_state.setdefault("histories", {})
    history = histories.setdefault(username, [])
    for entry in history:
        with st.chat_message(entry["role"]):
            if entry["role"] == "user":
                st.markdown(entry["message"])
            else:
                render_answer(entry["answer"])

    if message := st.chat_input("Pose une question sur NovaCorp", max_chars=8000):
        history.append({"role": "user", "message": message})
        with st.chat_message("user"):
            st.markdown(message)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Préparation de la réponse…"):
                    answer = api_post("chat", json={"username": username, "message": message})
            except RuntimeError as exc:
                st.error(str(exc))
            else:
                history.append({"role": "assistant", "answer": answer})
                render_answer(answer)


if __name__ == "__main__":
    main()
