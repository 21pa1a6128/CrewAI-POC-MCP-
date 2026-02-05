import gradio as gr
from accounts import Account, get_share_price

demo = gr.Blocks()

account = Account(1000)

with demo:
    gr.Markdown("## Account Management System")
    gr.Markdown("---")
    
    gr.Markdown("## Deposit/Withdraw Funds")
    with gr.Row():
        gr.Markdown("Deposit: ")
        deposit_amount = gr.Number(label="Deposit Amount")
        deposit_button = gr.Button("Deposit")
    with gr.Row():
        gr.Markdown("Withdraw: ")
        withdraw_amount = gr.Number(label="Withdraw Amount")
        withdraw_button = gr.Button("Withdraw")
    balance_text = gr.Textbox(label="Balance")
    
    gr.Markdown("---")
    
    gr.Markdown("## Buy/Sell Shares")
    with gr.Row():
        gr.Markdown("Symbol: ")
        symbol_dropdown = gr.Dropdown(['AAPL', 'TSLA', 'GOOGL'], label="Symbol")
        gr.Markdown("Quantity: ")
        quantity_number = gr.Number(label="Quantity")
        buy_button = gr.Button("Buy")
    with gr.Row():
        sell_button = gr.Button("Sell")
    
    holdings_text = gr.Textbox(label="Holdings")
    
    gr.Markdown("---")
    
    gr.Markdown("## Get Account Information")
    with gr.Row():
        get_balance_button = gr.Button("Get Balance")
        get_profit_loss_button = gr.Button("Get Profit/Loss")
        get_transactions_button = gr.Button("Get Transactions")
    balance_info_text = gr.Textbox(label="Balance Info")
    profit_loss_text = gr.Textbox(label="Profit/Loss")
    transactions_text = gr.Textbox(label="Transactions")
    
    deposit_button.click(
        lambda deposit_amount: update_balance(deposit_amount),
        inputs=[deposit_amount],
        outputs=[balance_text]
    )
    
    withdraw_button.click(
        lambda withdraw_amount: update_balance_withdraw(withdraw_amount),
        inputs=[withdraw_amount],
        outputs=[balance_text]
    )
    
    buy_button.click(
        lambda symbol, quantity: update_holdings_buy(symbol, quantity),
        inputs=[symbol_dropdown, quantity_number],
        outputs=[holdings_text, balance_text]
    )
    
    sell_button.click(
        lambda symbol, quantity: update_holdings_sell(symbol, quantity),
        inputs=[symbol_dropdown, quantity_number],
        outputs=[holdings_text, balance_text]
    )
    
    get_balance_button.click(
        lambda: update_balance_info(),
        inputs=[],
        outputs=[balance_info_text]
    )
    
    get_profit_loss_button.click(
        lambda: update_profit_loss(),
        inputs=[],
        outputs=[profit_loss_text]
    )
    
    get_transactions_button.click(
        lambda: update_transactions(),
        inputs=[],
        outputs=[transactions_text]
    )
    
def update_balance(deposit_amount):
    global account
    account.deposit(deposit_amount)
    return str(account.get_balance())
    
def update_balance_withdraw(withdraw_amount):
    global account
    try:
        account.withdraw(withdraw_amount)
        return str(account.get_balance())
    except Exception as e:
        return str(e)
    
def update_holdings_buy(symbol, quantity):
    global account
    try:
        account.buy(symbol, quantity)
        return str(account.get_holdings()), str(account.get_balance())
    except Exception as e:
        return str(e), str(account.get_balance())
    
def update_holdings_sell(symbol, quantity):
    global account
    try:
        account.sell(symbol, quantity)
        return str(account.get_holdings()), str(account.get_balance())
    except Exception as e:
        return str(e), str(account.get_balance())
    
def update_balance_info():
    global account
    return str(account.get_balance())
    
def update_profit_loss():
    global account
    return str(account.get_profit_loss())
    
def update_transactions():
    global account
    return str(account.get_transactions())

demo.launch(server_port=7861, server_name="127.0.0.1", share=False)