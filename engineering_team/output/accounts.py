# accounts.py

class Transaction:
    def __init__(self, symbol, quantity, price, type):
        self.symbol = symbol
        self.quantity = quantity
        self.price = price
        self.type = type

class Account:
    def __init__(self, initial_deposit):
        self.initial_deposit = initial_deposit
        self.balance = initial_deposit
        self.holdings = {}
        self.transactions = []

    def deposit(self, amount):
        self.balance += amount

    def withdraw(self, amount):
        if amount > self.balance:
            raise Exception("Insufficient funds")
        self.balance -= amount

    def buy(self, symbol, quantity):
        price = get_share_price(symbol)
        cost = price * quantity
        if cost > self.balance:
            raise Exception("Cannot afford purchase")
        self.balance -= cost
        if symbol in self.holdings:
            self.holdings[symbol] += quantity
        else:
            self.holdings[symbol] = quantity
        self.transactions.append(Transaction(symbol, quantity, price, 'buy'))

    def sell(self, symbol, quantity):
        if symbol not in self.holdings or self.holdings[symbol] < quantity:
            raise Exception("Do not own enough shares")
        price = get_share_price(symbol)
        revenue = price * quantity
        self.balance += revenue
        self.holdings[symbol] -= quantity
        if self.holdings[symbol] == 0:
            del self.holdings[symbol]
        self.transactions.append(Transaction(symbol, quantity, price, 'sell'))

    def get_holdings(self):
        return self.holdings

    def get_balance(self):
        return self.balance

    def get_profit_loss(self):
        return self.balance - self.initial_deposit

    def get_transactions(self):
        return self.transactions

def get_share_price(symbol):
    # Test implementation
    prices = {
        'AAPL': 150.0,
        'TSLA': 200.0,
        'GOOGL': 2500.0
    }
    return prices.get(symbol, 0.0)

# Example usage:
account = Account(1000)
print("Initial balance:", account.get_balance())
account.deposit(500)
print("Balance after deposit:", account.get_balance())
account.buy('AAPL', 10)
print("Holdings after buying AAPL:", account.get_holdings())
account.sell('AAPL', 5)
print("Holdings after selling AAPL:", account.get_holdings())
print("Balance after selling AAPL:", account.get_balance())
print("Profit/Loss:", account.get_profit_loss())
print("Transactions:", account.get_transactions())