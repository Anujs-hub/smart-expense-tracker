import pandas as pd
from sklearn.linear_model import LinearRegression


def predict_next_three_months(expenses):

    if len(expenses) < 2:
        return None

    df = pd.DataFrame(
        expenses,
        columns=["month", "amount"]
    )

    X = df[["month"]]
    y = df["amount"]

    model = LinearRegression()
    model.fit(X, y)

    last_month = df["month"].max()

    predictions = []
    for i in range(1, 4):


        next_month = last_month + i

        predicted_amount = model.predict([[next_month]])[0]

    # Negative prediction ko 0 se kam hone mat do
        predicted_amount = max(0, predicted_amount)

        predictions.append({
            "month": next_month,
            "amount": round(predicted_amount, 2)
        })

    return predictions