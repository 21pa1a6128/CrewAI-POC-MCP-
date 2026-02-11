from datetime import datetime

class Account:
    def __init__(self, account_id: str, initial_deposit: float) -> None:
        if initial_deposit < 0:
            raise ValueError("Initial deposit must be non-negative.")
        self.account_id = account_id
        self.balance = initial_deposit
        self.initial_deposit = initial_deposit
        self.portfolio = {}
        self.transactions = []

    def deposit(self, amount: float) -> bool:
        if amount <= 0:
            return False
        self.balance += amount
        return True

    def withdraw(self, amount: float) -> bool:
        if amount <= 0 or amount > self.balance:
            return False
        self.balance -= amount
        return True

    def buy_shares(self, symbol: str, quantity: int) -> bool:
        if quantity <= 0:
            return False
        try:
            price_per_share = get_share_price(symbol)
            if price_per_share <= 0:
                raise ValueError("Invalid share price.")
            total_cost = price_per_share * quantity
            if total_cost > self.balance:
                return False
            self.balance -= total_cost
            self.portfolio[symbol] = self.portfolio.get(symbol, 0) + quantity
            self.transactions.append((datetime.now(), 'buy', symbol, quantity, price_per_share))
            return True
        except Exception as e:
            print(f"Error buying shares: {e}")
            return False

    def sell_shares(self, symbol: str, quantity: int) -> bool:
        if quantity <= 0 or self.portfolio.get(symbol, 0) < quantity:
            return False
        try:
            price_per_share = get_share_price(symbol)
            if price_per_share <= 0:
                raise ValueError("Invalid share price.")
            total_gain = price_per_share * quantity
            self.balance += total_gain
            self.portfolio[symbol] -= quantity
            if self.portfolio[symbol] == 0:
                del self.portfolio[symbol]
            self.transactions.append((datetime.now(), 'sell', symbol, quantity, price_per_share))
            return True
        except Exception as e:
            print(f"Error selling shares: {e}")
            return False

    def calculate_total_value(self) -> float:
        return self.balance + self.get_portfolio_value()

    def calculate_profit_loss(self) -> float:
        return self.calculate_total_value() - self.initial_deposit

    def report_holdings(self) -> dict:
        return self.portfolio.copy()

    def report_transactions(self) -> list:
        return self.transactions.copy()

    def get_portfolio_value(self) -> float:
        total_value = 0
        for symbol, quantity in self.portfolio.items():
            price_per_share = get_share_price(symbol)
            if price_per_share > 0:
                total_value += price_per_share * quantity
        return total_value

def get_share_price(symbol: str) -> float:
    prices = {
        'AAPL': 150.0,
        'TSLA': 750.0,
        'GOOGL': 2800.0
    }
    return prices.get(symbol, 0.0)