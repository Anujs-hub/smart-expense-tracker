from flask import Flask, render_template, request, redirect, url_for, flash, session
import os
import csv
from flask import make_response
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
from database import create_tables, get_connection
from openpyxl import Workbook
from io import BytesIO
from flask import send_file
from prediction import predict_next_three_months
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from io import BytesIO
from datetime import timedelta

app = Flask(__name__)

# Secret key for session
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change_this_secret_key_before_deployment"
)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Create database tables
create_tables()


# ---------------- HOME ---------------- #

@app.route("/")
def home():
    return redirect(url_for("login"))


# ---------------- REGISTER ---------------- #

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = get_connection()
        cursor = conn.cursor()

        try:

            cursor.execute("""
                INSERT INTO users(username,email,password)
                VALUES(?,?,?)
            """, (username, email, hashed_password))

            conn.commit()

            flash("Registration Successful! Please Login.", "success")

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash("Email already exists.", "danger")

        finally:

            conn.close()

    return render_template("register.html")


# ---------------- LOGIN ---------------- #

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()

        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        )

        user = cursor.fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session.permanent = True

            flash("Login Successful!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid Email or Password", "danger")

    return render_template("login.html")
# ---------------- DASHBOARD ---------------- #

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    # Total Expense
    cursor.execute("""
        SELECT SUM(amount)
        FROM expenses
        WHERE user_id=?
    """, (session["user_id"],))

    total_expense = cursor.fetchone()[0]

    if total_expense is None:
        total_expense = 0

    # Total Transactions
    cursor.execute("""
        SELECT COUNT(*)
        FROM expenses
        WHERE user_id=?
    """, (session["user_id"],))

    total_transactions = cursor.fetchone()[0]

    # Category Wise Expense
    cursor.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        WHERE user_id=?
        GROUP BY category
    """, (session["user_id"],))

    category_data = cursor.fetchall()

    categories = []
    amounts = []

    for row in category_data:
        categories.append(row["category"])
        amounts.append(row[1])

    # Average Expense
    cursor.execute("""
        SELECT AVG(amount)
        FROM expenses
        WHERE user_id=?
    """, (session["user_id"],))

    average_expense = cursor.fetchone()[0]

    if average_expense is None:
        average_expense = 0

    # Highest Expense
    cursor.execute("""
        SELECT MAX(amount)
        FROM expenses
        WHERE user_id=?
    """, (session["user_id"],))

    highest_expense = cursor.fetchone()[0]

    if highest_expense is None:
        highest_expense = 0



    from datetime import timedelta

    today = datetime.now().date()

    week_start = today - timedelta(days=7)

    cursor.execute("""

    SELECT IFNULL(SUM(amount),0)

    FROM expenses

    WHERE user_id=?

    AND expense_date>=?
    
    """,(

    session["user_id"],

    week_start

    ))

    weekly_expense = cursor.fetchone()[0]

    current = datetime.now()

    if current.month == 1:

        last_month = 12
        year = current.year-1

    else:

        last_month=current.month-1
        year=current.year

    cursor.execute("""

    SELECT IFNULL(SUM(amount),0)

    FROM expenses

    WHERE user_id=?

    AND strftime('%m',expense_date)=?

    AND strftime('%Y',expense_date)=?

    """,(

    session["user_id"],    

    f"{last_month:02d}",

    str(year)

    ))

    last_month_expense=cursor.fetchone()[0]    


    # ---------------- Monthly Expense Bar Chart ---------------- #

    cursor.execute("""
        SELECT
            strftime('%Y-%m', expense_date) AS month,
            SUM(amount) AS total
        FROM expenses
        WHERE user_id=?
        GROUP BY month
        ORDER BY month
    """, (session["user_id"],))

    monthly_data = cursor.fetchall()

    months = []
    monthly_totals = []

    for row in monthly_data:
        months.append(row["month"])
        monthly_totals.append(row["total"])

    # ---------------- Current Month Budget ---------------- #

    current_month = datetime.now().month
    current_year = datetime.now().year

    cursor.execute("""
        SELECT budget
        FROM budgets
        WHERE user_id=? AND month=? AND year=?
    """, (
        session["user_id"],
        current_month,
        current_year
    ))

    budget_data = cursor.fetchone()

    if budget_data:
        monthly_budget = budget_data["budget"]
    else:
        monthly_budget = 0

    remaining_budget = monthly_budget - total_expense

    if monthly_budget > 0:
        budget_percentage = (total_expense / monthly_budget) * 100
    else:
        budget_percentage = 0

    if budget_percentage > 100:
        budget_percentage = 100

    # Budget Progress Color

    if budget_percentage < 50:
        progress_color = "success"

    elif budget_percentage < 80:
        progress_color = "warning"

    else:
        progress_color = "danger"  

    from datetime import date

    today = date.today().isoformat()

    cursor.execute("""
    SELECT IFNULL(SUM(amount),0)
    FROM expenses
    WHERE user_id=? AND expense_date=?
    """, (
        session["user_id"],
        today
    ))

    today_expense = cursor.fetchone()[0]                      
    current_month = datetime.now().strftime("%Y-%m")

    cursor.execute("""
    SELECT IFNULL(SUM(amount),0)
    FROM expenses
    WHERE user_id=?
    AND strftime('%Y-%m', expense_date)=?
    """, (
        session["user_id"],
        current_month
    ))

    this_month_expense = cursor.fetchone()[0]
    cursor.execute("""
    SELECT category,
    SUM(amount) as total
    FROM expenses
    WHERE user_id=?
    GROUP BY category
    ORDER BY total DESC
    LIMIT 1
    """, (
        session["user_id"],
    ))

    row = cursor.fetchone()

    if row:
       top_category = row["category"]
    else:
       top_category = "N/A"



    cursor.execute("""
    SELECT payment_mode,
    COUNT(*) as cnt
    FROM expenses
    WHERE user_id=?
    GROUP BY payment_mode
    ORDER BY cnt DESC
    LIMIT 1
    """, (
       session["user_id"],
    ))

    row = cursor.fetchone()

    if row:
      top_payment = row["payment_mode"]
    else:
       top_payment = "N/A"
    monthly_savings = monthly_budget - this_month_expense 

    # ---------------- Top 5 Categories ---------------- #

    cursor.execute("""
    SELECT
        category,
        SUM(amount) AS total
    FROM expenses
    WHERE user_id=?
    GROUP BY category
    ORDER BY total DESC
    LIMIT 5
    """, (session["user_id"],))

    top_categories = cursor.fetchall()

    # ---------------- Payment Mode Chart ---------------- #

    cursor.execute("""
    SELECT
        payment_mode,
        COUNT(*) as total
    FROM expenses
    WHERE user_id=?
    GROUP BY payment_mode
    """, (session["user_id"],))

    payment_data = cursor.fetchall()

    payment_modes = []
    payment_counts = []

    for row in payment_data:

        payment_modes.append(row["payment_mode"])
        payment_counts.append(row["total"])


        # ---------------- Highest Spending Day ---------------- #

    cursor.execute("""
    SELECT
        expense_date,
        SUM(amount) AS total
    FROM expenses
    WHERE user_id=?
    GROUP BY expense_date
    ORDER BY total DESC
    LIMIT 1
    """, (session["user_id"],))       

    row = cursor.fetchone()

    if row:
        highest_spending_day = row["expense_date"]
        highest_day_amount = row["total"]
    else:
        highest_spending_day = "N/A"
        highest_day_amount = 0


# ---------------- Largest Transaction ---------------- #

    cursor.execute("""
    SELECT
        category,
        amount,
        expense_date
    FROM expenses
    WHERE user_id=?
    ORDER BY amount DESC
    LIMIT 1
    """, (session["user_id"],))

    row = cursor.fetchone()
    
    if row:
        largest_transaction_category = row["category"]
        largest_transaction_amount = row["amount"]
        largest_transaction_date = row["expense_date"]
    else:
        largest_transaction_category = "N/A"
        largest_transaction_amount = 0
        largest_transaction_date = "N/A"


# ---------------- Average Daily Expense ---------------- #

    today = datetime.now()
    
    days_passed = today.day

    if days_passed > 0:
        average_daily_expense = round(this_month_expense / days_passed, 2)
    else:
        average_daily_expense = 0




# ---------------- Monthly Growth ---------------- #

    current_month = datetime.now().strftime("%Y-%m")

    if datetime.now().month == 1:
        previous_month = f"{datetime.now().year - 1}-12"
    else:
        previous_month = f"{datetime.now().year}-{datetime.now().month - 1:02d}"

# Current Month Expense
    cursor.execute("""
    SELECT IFNULL(SUM(amount),0)
    FROM expenses
    WHERE user_id=?
    AND strftime('%Y-%m', expense_date)=?
    """, (
        session["user_id"],
        current_month
    ))

    current_month_total = cursor.fetchone()[0]

# Previous Month Expense
    cursor.execute("""
    SELECT IFNULL(SUM(amount),0)
    FROM expenses
    WHERE user_id=?
    AND strftime('%Y-%m', expense_date)=?
    """, (
        session["user_id"],
        previous_month
    ))

    previous_month_total = cursor.fetchone()[0]

# Growth Percentage
    if previous_month_total > 0:
        monthly_growth = round(
            ((current_month_total - previous_month_total) / previous_month_total) * 100,
            2
        )
    else:
        monthly_growth = 0


# ---------------- Weekday vs Weekend Expense ---------------- #

    cursor.execute("""
    SELECT expense_date, amount
    FROM expenses
    WHERE user_id=?
    """, (session["user_id"],))

    expenses_data = cursor.fetchall()

    weekday_expense = 0
    weekend_expense = 0

    for expense in expenses_data:

        day = datetime.strptime(
            expense["expense_date"],
            "%Y-%m-%d"
        ).weekday()

        if day < 5:
            weekday_expense += expense["amount"]
        else:
            weekend_expense += expense["amount"]


# ---------------- Recent Transactions ---------------- #

    cursor.execute("""
    SELECT *
    FROM expenses
    WHERE user_id=?
    ORDER BY expense_date DESC
    LIMIT 5
    """, (session["user_id"],))

    recent_transactions = cursor.fetchall()


    # ---------------- Budget Utilization ---------------- #
    if monthly_budget > 0:
      budget_utilization = round((total_expense/monthly_budget)*100,2)
    else:
     budget_utilization = None


# ---------------- Most Used Payment Mode ---------------- #

    most_used_payment = "N/A"

    if payment_counts:
        max_index = payment_counts.index(max(payment_counts))
        most_used_payment = payment_modes[max_index]


# ---------------- Highest Spending Category ---------------- #

    highest_spending_category = "N/A"
    highest_spending_amount = 0

    if top_categories:
        highest_spending_category = top_categories[0]["category"]
        highest_spending_amount = top_categories[0]["total"]


# ---------------- AI Business Insights ---------------- #

    business_insights = []

    if highest_spending_category != "N/A":
        business_insights.append(
            f"Highest spending category is {highest_spending_category} (₹{highest_spending_amount:.2f})."
        )

    if most_used_payment != "N/A":
        business_insights.append(
            f"Most used payment mode is {most_used_payment}."
        )

    business_insights.append(
        f"You have used {budget_utilization}% of your monthly budget."
    )

    business_insights.append(
        f"Average daily expense is ₹{average_daily_expense}."
    )

    if monthly_growth > 0:
        business_insights.append(
            f"Your spending increased by {monthly_growth}% compared to last month."
        )
    elif monthly_growth < 0:
        business_insights.append(
            f"Your spending decreased by {abs(monthly_growth)}% compared to last month."
        )
    else:
        business_insights.append(
            "Your spending is unchanged compared to last month."
        )

    conn.close()

    return render_template(
        "dashboard.html",
        username=session["username"],
        total_expense=total_expense,
        total_transactions=total_transactions,
        categories=categories,
        amounts=amounts,
        average_expense=round(average_expense, 2),
        highest_expense=highest_expense,
        months=months,
        monthly_totals=monthly_totals,
         monthly_budget=monthly_budget,
        remaining_budget=remaining_budget,
        budget_percentage=budget_percentage,
        progress_color=progress_color,
        today_expense=today_expense,
        this_month_expense=this_month_expense,
        top_category=top_category,
        top_payment=top_payment,
        top_categories=top_categories,
        payment_modes=payment_modes,
        payment_counts=payment_counts,
        weekly_expense=weekly_expense,

        last_month_expense=last_month_expense,

        monthly_savings=monthly_savings,
        highest_spending_day=highest_spending_day,
        highest_day_amount=highest_day_amount,

        largest_transaction_category=largest_transaction_category,
        largest_transaction_amount=largest_transaction_amount,
        largest_transaction_date=largest_transaction_date,

        average_daily_expense=average_daily_expense,
        monthly_growth=monthly_growth,

        weekday_expense=weekday_expense,
        weekend_expense=weekend_expense,

        recent_transactions=recent_transactions,
        budget_utilization=budget_utilization,

        most_used_payment=most_used_payment,

        highest_spending_category=highest_spending_category,
        highest_spending_amount=highest_spending_amount,

        business_insights=business_insights,
    )
@app.route("/set-budget", methods=["GET", "POST"])
def set_budget():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        month = request.form["month"]
        year = request.form["year"]
        budget = request.form["budget"]

        conn = get_connection()
        cursor = conn.cursor()

        # Check if budget already exists
        cursor.execute("""
            SELECT id
            FROM budgets
            WHERE user_id=? AND month=? AND year=?
        """, (session["user_id"], month, year))

        existing = cursor.fetchone()

        if existing:

            cursor.execute("""
                UPDATE budgets
                SET budget=?
                WHERE id=?
            """, (budget, existing["id"]))

        else:

            cursor.execute("""
                INSERT INTO budgets(user_id, month, year, budget)
                VALUES(?,?,?,?)
            """, (
                session["user_id"],
                month,
                year,
                budget
            ))

        conn.commit()
        conn.close()

        flash("Budget Saved Successfully!", "success")

        return redirect(url_for("dashboard"))

    return render_template("set_budget.html")
# ---------------- LOGOUT ---------------- #

@app.route("/logout")
def logout():

    session.clear()

    flash("Logged Out Successfully.", "info")

    return redirect(url_for("login"))


# ---------------- RUN ---------------- #
# ---------------- ADD EXPENSE ---------------- #

@app.route("/add-expense", methods=["GET", "POST"])
def add_expense():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        expense_date = request.form["expense_date"]
        category = request.form["category"]
        amount = request.form["amount"]
        payment_mode = request.form["payment_mode"]
        description = request.form["description"]

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO expenses
            (
                user_id,
                expense_date,
                category,
                amount,
                payment_mode,
                description
            )
            VALUES(?,?,?,?,?,?)
        """,
        (
            session["user_id"],
            expense_date,
            category,
            amount,
            payment_mode,
            description
        ))

        conn.commit()
        conn.close()

        flash("Expense Added Successfully!", "success")

        return redirect(url_for("expenses"))

    return render_template("add_expense.html")
# ---------------- VIEW EXPENSE ---------------- #
@app.route("/expenses")
def expenses():

    if "user_id" not in session:
        return redirect(url_for("login"))

    search = request.args.get("search", "")
    from_date = request.args.get("from_date", "")
    to_date = request.args.get("to_date", "")
    payment = request.args.get("payment", "")

    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT *
    FROM expenses
    WHERE user_id=?
    """

    params = [session["user_id"]]

    if search:

        query += " AND category LIKE ?"
        params.append("%" + search + "%")

    if from_date:

        query += " AND expense_date>=?"
        params.append(from_date)

    if to_date:

        query += " AND expense_date<=?"
        params.append(to_date)

    if payment:

        query += " AND payment_mode=?"
        params.append(payment)

    query += " ORDER BY expense_date DESC"


    cursor.execute(query, params)     

    expense_list = cursor.fetchall()

    conn.close()

    return render_template(
        "expenses.html",
        expenses=expense_list,
        search=search
    )
# ---------------- EDIT EXPENSE ---------------- #

@app.route("/edit-expense/<int:id>", methods=["GET", "POST"])
def edit_expense(id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    if request.method == "POST":

        expense_date = request.form["expense_date"]
        category = request.form["category"]
        amount = request.form["amount"]
        payment_mode = request.form["payment_mode"]
        description = request.form["description"]

        cursor.execute("""
            UPDATE expenses
            SET expense_date=?,
                category=?,
                amount=?,
                payment_mode=?,
                description=?
            WHERE id=? AND user_id=?
        """, (
            expense_date,
            category,
            amount,
            payment_mode,
            description,
            id,
            session["user_id"]
        ))

        conn.commit()
        conn.close()

        flash("Expense Updated Successfully!", "success")

        return redirect(url_for("expenses"))

    cursor.execute("""
        SELECT *
        FROM expenses
        WHERE id=? AND user_id=?
    """, (id, session["user_id"]))

    expense = cursor.fetchone()

    conn.close()

    return render_template(
        "edit_expense.html",
        expense=expense
    )
# ---------------- DELETE EXPENSE ---------------- #

@app.route("/delete-expense/<int:id>")
def delete_expense(id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    cursor = conn.cursor()

    cursor.execute(

        "DELETE FROM expenses WHERE id=?",

        (id,)

    )
    conn.commit()

    conn.close()

    flash("Expense Deleted Successfully","warning")

    return redirect(url_for("expenses"))

@app.route("/export-csv")
def export_csv():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT expense_date,
               category,
               amount,
               payment_mode,
               description
        FROM expenses
        WHERE user_id=?
        ORDER BY expense_date DESC
    """, (session["user_id"],))

    expenses = cursor.fetchall()

    conn.close()

    response = make_response()

    response.headers["Content-Disposition"] = \
        "attachment; filename=Expense_Report.csv"

    response.headers["Content-Type"] = "text/csv"

    writer = csv.writer(response)

    writer.writerow([
        "Date",
        "Category",
        "Amount",
        "Payment Mode",
        "Description"
    ])

    for expense in expenses:

        writer.writerow([
            expense["expense_date"],
            expense["category"],
            expense["amount"],
            expense["payment_mode"],
            expense["description"]
        ])

    return response

@app.route("/export-excel")
def export_excel():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT expense_date,
               category,
               amount,
               payment_mode,
               description
        FROM expenses
        WHERE user_id=?
        ORDER BY expense_date DESC
    """, (session["user_id"],))

    expenses = cursor.fetchall()
    conn.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "Expenses"

    ws.append([
        "Date",
        "Category",
        "Amount",
        "Payment Mode",
        "Description"
    ])

    for expense in expenses:

        ws.append([
            expense["expense_date"],
            expense["category"],
            expense["amount"],
            expense["payment_mode"],
            expense["description"]
        ])

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        download_name="Expense_Report.xlsx",
        as_attachment=True,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@app.route("/export-pdf")
def export_pdf():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT expense_date,
               category,
               amount,
               payment_mode,
               description
        FROM expenses
        WHERE user_id=?
        ORDER BY expense_date DESC
    """, (session["user_id"],))

    expenses = cursor.fetchall()

    conn.close()

    buffer = BytesIO()

    doc = SimpleDocTemplate(buffer)

    elements = []

    styles = getSampleStyleSheet()

    elements.append(
        Paragraph(
            "<b>Smart Expense Tracker Report</b>",
            styles["Title"]
        )
    )

    elements.append(
        Paragraph(
            f"User : {session['username']}",
            styles["Normal"]
        )
    )

    data = [
        [
            "Date",
            "Category",
            "Amount",
            "Payment",
            "Description"
        ]
    ]

    total = 0

    for expense in expenses:

        total += expense["amount"]

        data.append([

            expense["expense_date"],

            expense["category"],

            f"₹ {expense['amount']}",

            expense["payment_mode"],

            expense["description"]

        ])

    data.append([
        "",
        "",
        "",
        "Total",
        f"₹ {total}"
    ])

    table = Table(data)

    table.setStyle(TableStyle([

        ("BACKGROUND", (0,0), (-1,0), colors.darkblue),

        ("TEXTCOLOR", (0,0), (-1,0), colors.white),

        ("GRID", (0,0), (-1,-1), 1, colors.grey),

        ("BACKGROUND", (0,1), (-1,-2), colors.beige),

        ("BACKGROUND", (0,-1), (-1,-1), colors.lightgrey),

        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),

        ("BOTTOMPADDING",(0,0),(-1,0),10)

    ]))

    elements.append(table)

    doc.build(elements)

    buffer.seek(0)

    return send_file(

        buffer,

        as_attachment=True,

        download_name="Expense_Report.pdf",

        mimetype="application/pdf"
    )

@app.route("/predict")
def predict():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            CAST(strftime('%m', expense_date) AS INTEGER) AS month,
            SUM(amount) AS total
        FROM expenses
        WHERE user_id=?
        GROUP BY month
        ORDER BY month
    """, (session["user_id"],))

    data = cursor.fetchall()

    conn.close()

    months = []
    amounts = []
    ml_data = []

    for row in data:

        month = row["month"]
        amount = row["total"]

        months.append(month)
        amounts.append(amount)

        ml_data.append([month, amount])

    predictions = predict_next_three_months(ml_data)

    return render_template(
        "predict.html",
        months=months,
        amounts=amounts,
        predictions=predictions
    )        


if __name__ == "__main__":
    app.run(debug=True)