```python
# app.py
import gradio as gr
from accounts import Account, get_share_price  # Assuming these are defined in accounts.py

def create_account(name):
    global user_account
    user_account = Account(name)
    return f"Account created for {name}."

def deposit_funds(amount):
    user_account.deposit(amount)
    return f"Deposited ${amount}. Current balance: ${user_account.balance}."

def withdraw_funds(amount):
    success = user_account.withdraw(amount)
    if success:
        return f"Withdrew ${amount}. Current balance: ${user_account.balance}."
    else:
        return "Withdrawal unsuccessful. Insufficient funds."

def buy_shares(symbol, quantity):
    current_price = get_share_price(symbol)
    success = user_account.buy_shares(symbol, quantity, current_price)
    if success:
        return f"Bought {quantity} shares of {symbol} at ${current_price} each."
    else:
        return "Purchase unsuccessful. Insufficient funds."

def sell_shares(symbol, quantity):
    current_price = get_share_price(symbol)
    success = user_account.sell_shares(symbol, quantity, current_price)
    if success:
        return f"Sold {quantity} shares of {symbol} at ${current_price} each."
    else:
        return "Sale unsuccessful. Insufficient shares."

def get_portfolio_summary():
    return user_account.get_portfolio_summary()

def list_transactions():
    return "\n".join(user_account.list_transactions())

def calculate_profit_loss():
    return user_account.calculate_profit_loss()

demo = gr.Blocks()

with demo:
    with gr.Row():
        gr.Markdown("## Account Management")
        with gr.Column():
            gr.Markdown("### Create Account")
            name_input = gr.Textbox(label="Enter Name")
            create_button = gr.Button("Create Account")
            create_output = gr.Markdown("")
            
            create_button.click(create_account, name_input, create_output)

            gr.Markdown("### Deposit Funds")
            deposit_amount = gr.Number(label="Amount to Deposit")
            deposit_button = gr.Button("Deposit")
            deposit_output = gr.Markdown("")

            deposit_button.click(deposit_funds, deposit_amount, deposit_output)

            gr.Markdown("### Withdraw Funds")
            withdraw_amount = gr.Number(label="Amount to Withdraw")
            withdraw_button = gr.Button("Withdraw")
            withdraw_output = gr.Markdown("")
            withdraw_button.click(withdraw_funds, withdraw_amount, withdraw_output)

    with gr.Row():
        gr.Markdown("## Trading")
        with gr.Column():
            gr.Markdown("### Buy Shares")
            buy_symbol = gr.Dropdown(["AAPL", "TSLA", "GOOGL"], label="Symbol")
            buy_quantity = gr.Number(label="Quantity")
            buy_button = gr.Button("Buy")
            buy_output = gr.Markdown("")

            buy_button.click(buy_shares, [buy_symbol, buy_quantity], buy_output)

            gr.Markdown("### Sell Shares")
            sell_symbol = gr.Dropdown(["AAPL", "TSLA", "GOOGL"], label="Symbol")
            sell_quantity = gr.Number(label="Quantity")
            sell_button = gr.Button("Sell")
            sell_output = gr.Markdown("")

            sell_button.click(sell_shares, [sell_symbol, sell_quantity], sell_output)

    with gr.Row():
        gr.Markdown("## Portfolio Summary")
        summary_button = gr.Button("Get Portfolio Summary")
        summary_output = gr.Markdown("")
        summary_button.click(get_portfolio_summary, [], summary_output)

        gr.Markdown("## Transactions")
        transactions_button = gr.Button("List Transactions")
        transactions_output = gr.Markdown("")
        transactions_button.click(list_transactions, [], transactions_output)

        gr.Markdown("## Calculate Profit/Loss")
        profit_loss_button = gr.Button("Calculate Profit/Loss")
        profit_loss_output = gr.Markdown("")
        profit_loss_button.click(calculate_profit_loss, [], profit_loss_output)

demo.launch(server_port=7861, server_name="127.0.0.1", share=False)
```