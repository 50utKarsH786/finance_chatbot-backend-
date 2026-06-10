from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
import requests
import os

load_dotenv()

app = FastAPI()

API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")

if not API_KEY:
    raise ValueError("ALPHA_VANTAGE_API_KEY is missing in .env file")


class ChatRequest(BaseModel):
    query: str


def detect_intent(query: str) -> str:
    q = query.lower()

    if "price" in q or "stock" in q or "share" in q:
        return "stock_lookup"
    elif "overview" in q or "company" in q or "about" in q:
        return "company_overview"
    else:
        return "general_finance"


def extract_symbol(query: str) -> str | None:
    q = query.lower()

    company_to_symbol = {
        "apple": "AAPL",
        "microsoft": "MSFT",
        "tesla": "TSLA",
        "amazon": "AMZN",
        "google": "GOOGL",
        "meta": "META",
        "nvidia": "NVDA"
    }

    for company, symbol in company_to_symbol.items():
        if company in q:
            return symbol

    words = query.upper().split()
    for word in words:
        if word.isalpha() and 1 < len(word) <= 5:
            return word

    return None


def fetch_daily_stock(symbol: str) -> dict:
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "apikey": API_KEY
    }

    response = requests.get(url, params=params, timeout=15)
    data = response.json()

    if "Error Message" in data:
        raise HTTPException(status_code=400, detail="Invalid stock symbol")

    if "Note" in data:
        raise HTTPException(status_code=429, detail="API rate limit reached")

    time_series = data.get("Time Series (Daily)")
    if not time_series:
        raise HTTPException(status_code=500, detail="No stock data returned")

    latest_date = sorted(time_series.keys(), reverse=True)[0]
    latest = time_series[latest_date]

    return {
        "symbol": symbol.upper(),
        "date": latest_date,
        "open": latest["1. open"],
        "high": latest["2. high"],
        "low": latest["3. low"],
        "close": latest["4. close"],
        "volume": latest["5. volume"]
    }


def fetch_company_overview(symbol: str) -> dict:
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "OVERVIEW",
        "symbol": symbol,
        "apikey": API_KEY
    }

    response = requests.get(url, params=params, timeout=15)
    data = response.json()

    if not data or "Symbol" not in data:
        raise HTTPException(status_code=404, detail="Company overview not found")

    return {
        "symbol": data.get("Symbol"),
        "name": data.get("Name"),
        "sector": data.get("Sector"),
        "industry": data.get("Industry"),
        "market_cap": data.get("MarketCapitalization"),
        "pe_ratio": data.get("PERatio"),
        "description": data.get("Description")
    }


@app.get("/")
def home():
    return {"message": "Finance chatbot API is running"}


@app.get("/stock/{symbol}")
def get_stock(symbol: str):
    return fetch_daily_stock(symbol)


@app.post("/chat")
def chat(req: ChatRequest):
    intent = detect_intent(req.query)
    symbol = extract_symbol(req.query)

    if intent == "stock_lookup":
        if not symbol:
            return {"answer": "I could not detect the stock symbol or company name."}

        stock_data = fetch_daily_stock(symbol)

        answer = (
            f"The latest available closing price for {stock_data['symbol']} "
            f"on {stock_data['date']} is {stock_data['close']}. "
            f"The high was {stock_data['high']} and the low was {stock_data['low']}. "
            f"This is for informational purposes only, not financial advice."
        )

        return {
            "intent": intent,
            "symbol": stock_data["symbol"],
            "data": stock_data,
            "answer": answer
        }

    elif intent == "company_overview":
        if not symbol:
            return {"answer": "I could not detect the company name or symbol."}

        overview = fetch_company_overview(symbol)

        answer = (
            f"{overview['name']} belongs to the {overview['sector']} sector "
            f"and {overview['industry']} industry. "
            f"Its market cap is {overview['market_cap']} and PE ratio is {overview['pe_ratio']}. "
            f"This is informational only."
        )

        return {
            "intent": intent,
            "symbol": overview["symbol"],
            "data": overview,
            "answer": answer
        }

    return {
        "intent": "general_finance",
        "answer": (
            "This looks like a general finance question. "
            "In the next version, you can send this to an LLM or a finance knowledge base."
        )
    }