import unittest
from accounts import Account, Transaction, get_share_price

class TestAccount(unittest.TestCase):

    def test_init(self):
        account = Account(1000)
        self.assertEqual(account.initial_deposit, 1000)
        self.assertEqual(account.balance, 1000)
        self.assertEqual(account.holdings, {})
        self.assertEqual(account.transactions, [])

    def test_deposit(self):
        account = Account(1000)
        account.deposit(500)
        self.assertEqual(account.balance, 1500)

    def test_withdraw(self):
        account = Account(1000)
        account.withdraw(500)
        self.assertEqual(account.balance, 500)

    def test_withdraw_insufficient_funds(self):
        account = Account(1000)
        with self.assertRaises(Exception):
            account.withdraw(1500)

    def test_buy(self):
        account = Account(1000)
        account.buy('AAPL', 5)
        self.assertIn('AAPL', account.holdings)
        self.assertEqual(account.holdings['AAPL'], 5)
        self.assertEqual(len(account.transactions), 1)
        transaction = account.transactions[0]
        self.assertEqual(transaction.symbol, 'AAPL')
        self.assertEqual(transaction.quantity, 5)
        self.assertEqual(transaction.type, 'buy')

    def test_buy_insufficient_funds(self):
        account = Account(1000)
        with self.assertRaises(Exception):
            account.buy('GOOGL', 1)

    def test_sell(self):
        account = Account(1000)
        account.buy('AAPL', 10)
        account.sell('AAPL', 5)
        self.assertEqual(account.holdings['AAPL'], 5)
        self.assertEqual(len(account.transactions), 2)
        transaction = account.transactions[1]
        self.assertEqual(transaction.symbol, 'AAPL')
        self.assertEqual(transaction.quantity, 5)
        self.assertEqual(transaction.type, 'sell')

    def test_sell_insufficient_shares(self):
        account = Account(1000)
        account.buy('AAPL', 5)
        with self.assertRaises(Exception):
            account.sell('AAPL', 10)

    def test_get_holdings(self):
        account = Account(1000)
        account.buy('AAPL', 5)
        account.buy('TSLA', 2)
        self.assertEqual(account.get_holdings(), {'AAPL': 5, 'TSLA': 2})

    def test_get_balance(self):
        account = Account(1000)
        account.deposit(500)
        self.assertEqual(account.get_balance(), 1500)

    def test_get_profit_loss(self):
        account = Account(1000)
        account.deposit(500)
        self.assertEqual(account.get_profit_loss(), 500)

    def test_get_transactions(self):
        account = Account(1000)
        account.buy('AAPL', 5)
        account.sell('AAPL', 2)
        self.assertEqual(len(account.get_transactions()), 2)

    def test_get_share_price(self):
        self.assertEqual(get_share_price('AAPL'), 150.0)
        self.assertEqual(get_share_price('TSLA'), 200.0)
        self.assertEqual(get_share_price('GOOGL'), 2500.0)
        self.assertEqual(get_share_price('Unknown'), 0.0)

if __name__ == '__main__':
    unittest.main()