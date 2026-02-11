import unittest
from unittest.mock import patch, MagicMock
from accounts import Account, get_share_price

class TestAccount(unittest.TestCase):

    def setUp(self):
        self.account = Account("Test User")

    def test_create_account(self):
        self.assertIsInstance(self.account, Account)
        self.assertEqual(self.account.owner, "Test User")

    def test_deposit_funds(self):
        self.account.deposit(100)
        self.assertEqual(self.account.balance, 100)

    def test_withdraw_funds(self):
        self.account.deposit(100)
        result = self.account.withdraw(50)
        self.assertTrue(result)
        self.assertEqual(self.account.balance, 50)
        result = self.account.withdraw(100)
        self.assertFalse(result)
        self.assertEqual(self.account.balance, 50)

    @patch('accounts.get_share_price', return_value=10.0)
    def test_buy_shares(self, mock_get_share_price):
        self.account.deposit(100)
        success = self.account.buy_shares("AAPL", 5, mock_get_share_price("AAPL"))
        self.assertTrue(success)
        self.assertEqual(self.account.balance, 50)
        self.assertEqual(self.account.shares["AAPL"], 5)

    @patch('accounts.get_share_price', return_value=10.0)
    def test_sell_shares(self, mock_get_share_price):
        self.account.deposit(100)
        self.account.buy_shares("AAPL", 5, mock_get_share_price("AAPL"))
        success = self.account.sell_shares("AAPL", 3, mock_get_share_price("AAPL"))
        self.assertTrue(success)
        self.assertEqual(self.account.shares["AAPL"], 2)
        self.assertEqual(self.account.balance, 80)
        success = self.account.sell_shares("AAPL", 5, mock_get_share_price("AAPL"))
        self.assertFalse(success)

    def test_get_portfolio_summary(self):
        self.account.deposit(100)
        self.account.buy_shares("AAPL", 5, 10)
        summary = self.account.get_portfolio_summary()
        self.assertIn("AAPL", summary)
        self.assertIn("5 shares", summary)

    def test_list_transactions(self):
        self.account.deposit(100)
        self.account.withdraw(20)
        transactions = self.account.list_transactions()
        self.assertEqual(len(transactions), 2)
        self.assertIn("Deposited $100", transactions[0])
        self.assertIn("Withdrew $20", transactions[1])

    @patch('accounts.get_share_price', side_effect=lambda symbol: 10.0 if symbol == "AAPL" else 15.0)
    def test_calculate_profit_loss(self, mock_get_share_price):
        self.account.deposit(150)
        self.account.buy_shares("AAPL", 5, 10)  # No profit/loss
        profit_loss = self.account.calculate_profit_loss()
        self.assertEqual(profit_loss, 0)
        self.account.buy_shares("TSLA", 5, 12)  # Loss
        profit_loss = self.account.calculate_profit_loss()
        self.assertEqual(profit_loss, -10)

if __name__ == '__main__':
    unittest.main()