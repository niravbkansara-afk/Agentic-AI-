# ---------- HELPER 1: CALCULATOR ----------
def calculator(expression):
    # Only these characters are allowed (numbers and maths symbols)
    allowed = "0123456789+-*/(). "

    # Check every character. If anything else is there, refuse.
    for ch in expression:
        if ch not in allowed:
            return {"error": "Only numbers and + - * / ( ) are allowed."}

    # Try to calculate. If it fails, return an error instead of crashing.
    try:
        answer = eval(expression)
        return {"result": round(answer, 2)}
    except ZeroDivisionError:
        return {"error": "Cannot divide by zero."}
    except Exception:
        return {"error": "This is not a valid maths expression."}
        # ---------- HELPER 2: EXCHANGE RATE ----------
# Example rates: how many rupees for 1 unit of each currency (not live)
RATES_IN_INR = {
    "INR": 1,
    "USD": 83,
    "EUR": 90,
    "GBP": 105,
    "AED": 22.6,
}

def get_exchange_rate(from_currency, to_currency):
    # Make it capital letters, so "usd" also works
    from_currency = from_currency.upper()
    to_currency = to_currency.upper()

    # If we don't know a currency, return an error
    if from_currency not in RATES_IN_INR or to_currency not in RATES_IN_INR:
        return {"error": "Unknown currency. I only know INR, USD, EUR, GBP, AED."}

    # Calculate the rate
    rate = RATES_IN_INR[from_currency] / RATES_IN_INR[to_currency]
    return {"from": from_currency, "to": to_currency, "rate": round(rate, 4)}
    # ---------- TEST (runs only when we run this file directly) ----------
if __name__ == "__main__":
    print(calculator("2450 * 1.18"))        # should work
    print(calculator("10 / 0"))             # should give an error
    print(calculator("hello"))              # should give an error
    print(get_exchange_rate("INR", "USD"))  # should work
    print(get_exchange_rate("INR", "JPY"))  # should give an error