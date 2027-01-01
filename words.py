"""Plain meanings for the terms used on the site."""
import streamlit as st

WORDS = {
    "NAV": "The price of one unit of a fund, worked out once a day.",
    "Direct plan": "Bought straight from the fund house. No commission, so it costs less.",
    "Regular plan": "Sold through an agent or bank. Their commission is taken from your money every year.",
    "Return a year": "The steady yearly growth that gives the same end result.",
    "Ups and downs (volatility)": "How much the NAV swings in a normal year.",
    "Worst fall": "The biggest drop from a high point to a later low point.",
    "Index fund": "Copies a list of shares such as the Nifty 50, cheaply, without trying to beat it.",
    "Active fund": "A manager picks the shares and tries to beat the index. Costs more.",
    "Typical fund": "The one in the middle when similar funds are lined up from best to worst.",
    "SIP": "Investing the same amount every month.",
    "XIRR": "Your yearly return when money went in on different dates, as in a SIP.",
    "IDCW": "An option that pays money out to you. Left out of this site.",
    "Points": "The gap between two percentages. 12% is 2 points more than 10%.",
}


def explain_sidebar():
    with st.sidebar.expander("What do these words mean?"):
        for word, meaning in WORDS.items():
            st.markdown(f"**{word}:** {meaning}")
