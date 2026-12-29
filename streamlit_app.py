import streamlit as st

from app.agent_runner import answer_question
from app.llm.factory import get_llm_provider

st.set_page_config(
    page_title="Database AI Assistant",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 Database AI Assistant")
st.caption(
    "Ask questions about customers, products, orders, "
    "revenue, and inventory."
)

with st.sidebar:
    st.header("About")
    st.write(
        "This assistant converts natural-language questions "
        "into SQL and executes validated queries using a "
        "read-only PostgreSQL connection."
    )

    st.subheader("Example questions")
    st.markdown(
        """
        - Show the top 5 customers by spending.
        - Which products have less than 10 units in stock?
        - Show pending orders from Pune.
        - What is the average order value for completed orders?
        - Show monthly revenue for the last 3 months.
        """
    )

    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

def display_message(message: dict) -> None:
    """Render a saved conversation message."""

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if message["role"] == "assistant" and message.get("sql"):
            with st.expander("View generated SQL"):
                st.code(message["sql"], language="sql")

        data = message.get("data")
        if message["role"] == "assistant" and data:
            if data.get("rows"):
                with st.expander("View query results"):
                 st.dataframe(
    data["rows"],
    width="stretch",
    hide_index=True,
)    

# Render previous messages.
for saved_message in st.session_state.messages:
    display_message(saved_message)

question = st.chat_input(
    "Ask a question about your sales database..."
)

if question:
    st.session_state.messages.append(
        {"role": "user", "content": question}
    )

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing your question..."):
            try:
                llm = get_llm_provider()
                result = answer_question(llm, question)

                answer = result.get(
                    "answer",
                    "I couldn't generate an answer.",
                )

                st.markdown(answer)

                if result.get("sql"):
                    with st.expander("View generated SQL"):
                        st.code(result["sql"], language="sql")

                data = result.get("data")
                if data and data.get("rows"):
                    with st.expander("View query results"):
                        st.dataframe(
                            data["rows"],
                            use_container_width=True,
                            hide_index=True,
                        )

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "sql": result.get("sql"),
                        "data": data,
                        "status": result.get("status"),
                    }
                )

            except Exception:
                st.error(
                    "Something went wrong while processing your "
                    "question. Check that Ollama and the database "
                    "connection are available, then try again."
                )