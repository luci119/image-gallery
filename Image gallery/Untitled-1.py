"""
Safe Synthetic Card + Mock Payment Processor (educational only)

Features:
- Luhn check digit generation & validation
- Deterministic simulated CVV (HMAC with a fixed demo secret) so payments can be validated in-demo
- Synthetic PAN generator from BIN prefixes
- Random expiry generator
- DemoCard class with balance and transaction history
- process_payment and refund_payment (offline, simulated)
- Export transaction history to CSV

WARNING: This is for education/testing only. These cards are synthetic and will NOT work on real networks.
"""

import random
import hmac
import hashlib
import datetime
import secrets
import csv
from dataclasses import dataclass, field
from typing import List, Dict

# --------------------------
# Luhn utilities (clean)
# --------------------------
def luhn_checksum_digit(number_without_check: str) -> str:
    """Return Luhn check digit for given numeric string (without check digit)."""
    digits = [int(d) for d in number_without_check]
    # Luhn from right: double every second digit from the right
    total = 0
    parity = (len(digits) + 1) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            doubled = d * 2
            total += doubled - 9 if doubled > 9 else doubled
        else:
            total += d
    check = (10 - (total % 10)) % 10
    return str(check)

def luhn_validate(number: str) -> bool:
    """Validate full number (including check digit) using Luhn."""
    digits = [int(d) for d in number]
    total = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            doubled = d * 2
            total += doubled - 9 if doubled > 9 else doubled
        else:
            total += d
    return total % 10 == 0

# --------------------------
# Synthetic PAN + expiry
# --------------------------
def generate_pan(bin_prefix: str, length: int = 16) -> str:
    remaining = length - len(bin_prefix) - 1
    account = ''.join(str(random.randint(0,9)) for _ in range(remaining))
    without_check = bin_prefix + account
    check = luhn_checksum_digit(without_check)
    return without_check + check

def generate_expiry(years_valid: int = 5) -> str:
    today = datetime.date.today()
    future_year = today.year + random.randint(1, years_valid)
    month = random.randint(1, 12)
    return f"{month:02d}/{str(future_year)[-2:]}"

# --------------------------
# Deterministic simulated CVV (educational only)
# --------------------------
# We use a fixed demo secret so CVV can be re-generated/verified in this sandbox.
DEMO_HMAC_SECRET = b"demo-synthetic-secret-please-change"  # educational only

def simulate_cvv_for_storage(pan: str, expiry: str, digits: int = 3) -> str:
    """
    Deterministically simulate a CVV using a fixed demo secret.
    This makes it possible to validate the CVV during the mock payment flow.
    """
    msg = (pan + "|" + expiry).encode("utf-8")
    h = hmac.new(DEMO_HMAC_SECRET, msg, hashlib.sha256).hexdigest()
    cvv = int(h[:10], 16) % (10**digits)
    return f"{cvv:0{digits}d}"

# --------------------------
# DemoCard and transaction logic
# --------------------------
@dataclass
class Transaction:
    tx_id: str
    timestamp: str
    pan: str
    merchant: str
    amount: float
    status: str  # "APPROVED", "DECLINED", "REFUNDED", "ERROR"
    reason: str = ""
    balance_after: float = 0.0

@dataclass
class DemoCard:
    card_type: str
    pan: str
    expiry: str  # MM/YY
    cvv: str     # stored simulated CVV
    balance: float = 0.0
    transactions: List[Transaction] = field(default_factory=list)

    def is_expired(self) -> bool:
        """Check expiry against today's date (MM/YY)."""
        try:
            m, y = self.expiry.split("/")
            exp_month = int(m)
            exp_year = 2000 + int(y)
            # expiration is end of month
            last_day = datetime.date(exp_year, exp_month, 1) + datetime.timedelta(days=40)
            # find last day of month safely
            last_day = last_day.replace(day=1) - datetime.timedelta(days=1)
            return datetime.date.today() > last_day
        except Exception:
            return True  # treat parse errors as expired

    def process_payment(self, amount: float, merchant: str, presented_cvv: str) -> Transaction:
        """Attempt to process a payment against this demo card."""
        tx_id = secrets.token_hex(8)
        ts = datetime.datetime.utcnow().isoformat() + "Z"
        reason = ""
        status = "ERROR"

        # Basic validations
        if not luhn_validate(self.pan):
            status = "DECLINED"
            reason = "Invalid PAN (Luhn failed)"
        elif self.is_expired():
            status = "DECLINED"
            reason = "Card expired"
        elif presented_cvv != self.cvv:
            status = "DECLINED"
            reason = "CVV mismatch"
        elif amount <= 0:
            status = "DECLINED"
            reason = "Invalid amount"
        elif self.balance < amount:
            status = "DECLINED"
            reason = "Insufficient funds"
        else:
            # Approve: deduct balance
            self.balance -= amount
            status = "APPROVED"
            reason = "Payment approved"

        tx = Transaction(
            tx_id=tx_id,
            timestamp=ts,
            pan=self.pan,
            merchant=merchant,
            amount=amount,
            status=status,
            reason=reason,
            balance_after=round(self.balance, 2)
        )
        self.transactions.append(tx)
        return tx

    def refund_payment(self, tx_id: str, amount: float, merchant: str) -> Transaction:
        """Simulate refund: create a refund transaction and increase balance (if valid)."""
        txid = secrets.token_hex(8)
        ts = datetime.datetime.utcnow().isoformat() + "Z"
        # Very permissive: refunds always succeed in this sandbox if amount>0
        if amount <= 0:
            status = "DECLINED"
            reason = "Invalid refund amount"
        else:
            self.balance += amount
            status = "REFUNDED"
            reason = f"Refund from {merchant}"

        tx = Transaction(
            tx_id=txid,
            timestamp=ts,
            pan=self.pan,
            merchant=merchant,
            amount=amount,
            status=status,
            reason=reason,
            balance_after=round(self.balance, 2)
        )
        self.transactions.append(tx)
        return tx

# --------------------------
# Export utilities
# --------------------------
def export_transactions_to_csv(cards: List[DemoCard], filename: str = "transactions_export.csv"):
    """Write all transactions from provided cards to a CSV file."""
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["tx_id", "timestamp", "pan", "merchant", "amount", "status", "reason", "balance_after"])
        for card in cards:
            for tx in card.transactions:
                writer.writerow([tx.tx_id, tx.timestamp, tx.pan, tx.merchant, tx.amount, tx.status, tx.reason, tx.balance_after])
    return filename

# --------------------------
# Demo run
# --------------------------
if __name__ == "__main__":
    # Define BINs (educational)
    bins = [
        ("Visa", "4539", 16),
        ("MasterCard", "521234", 16),
        ("AmEx", "371234", 15),
        ("Discover", "601100", 16)
    ]

    # Create demo cards with random balances
    random.seed(42)
    demo_cards: List[DemoCard] = []
    for label, bp, ln in bins:
        pan = generate_pan(bp, ln)
        expiry = generate_expiry()
        cvv = simulate_cvv_for_storage(pan, expiry)
        balance = round(random.uniform(50, 2000), 2)  # fake balance between $50 and $2000
        card = DemoCard(card_type=label, pan=pan, expiry=expiry, cvv=cvv, balance=balance)
        demo_cards.append(card)

    # Print generated cards (note: CVV deterministic for validation in-demo)
    print("\n=== GENERATED DEMO CARDS (sandbox only) ===\n")
    for c in demo_cards:
        print(f"Type: {c.card_type}  PAN: {c.pan}  Exp: {c.expiry}  CVV: {c.cvv}  Balance: {c.balance:.2f}")

    # Simulate sample payments
    print("\n=== SIMULATED PAYMENTS ===\n")
    merchants = ["Demo Store", "Books Inc.", "Online Course", "Coffee Shop"]
    # Attempt payments with correct CVV and sometimes wrong CVV & insufficient funds
    # 1) successful payment from first card
    tx1 = demo_cards[0].process_payment(amount=30.00, merchant=merchants[0], presented_cvv=demo_cards[0].cvv)
    print(f"Payment 1: {tx1.tx_id} {tx1.status} - {tx1.reason} - balance after: {tx1.balance_after}")

    # 2) wrong CVV on second card
    tx2 = demo_cards[1].process_payment(amount=100.00, merchant=merchants[1], presented_cvv="000")
    print(f"Payment 2: {tx2.tx_id} {tx2.status} - {tx2.reason}")

    # 3) large payment to force insufficient funds on third card
    tx3 = demo_cards[2].process_payment(amount=5000.00, merchant=merchants[2], presented_cvv=demo_cards[2].cvv)
    print(f"Payment 3: {tx3.tx_id} {tx3.status} - {tx3.reason}")

    # 4) successful payment and then refund on first card
    tx4 = demo_cards[0].process_payment(amount=15.75, merchant=merchants[3], presented_cvv=demo_cards[0].cvv)
    print(f"Payment 4: {tx4.tx_id} {tx4.status} - balance after: {tx4.balance_after}")
    refund = demo_cards[0].refund_payment(tx_id=tx4.tx_id, amount=15.75, merchant=merchants[3])
    print(f"Refund: {refund.tx_id} {refund.status} - balance after: {refund.balance_after}")

    # Export transactions to CSV
    csv_file = export_transactions_to_csv(demo_cards, filename="demo_transactions.csv")
    print(f"\nTransactions exported to: {csv_file}")

    # Summary
    print("\n=== SUMMARY ===")
    for c in demo_cards:
        print(f"{c.card_type} ({c.pan[:6]}...): balance={c.balance:.2f}, tx_count={len(c.transactions)}")
