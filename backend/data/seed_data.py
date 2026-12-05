from typing import List, Dict, Any
try:
    from backend.models.schemas import Transaction, Account, Goal, Subscription, CategorySpend
except ImportError:
    from models.schemas import Transaction, Account, Goal, Subscription, CategorySpend

SEED_ACCOUNTS: List[Account] = [
    Account(
        id="acc_chk_01",
        name="Operating Treasury (Checking)",
        type="checking",
        balance=14820.50,
        institution="Mercury / Evolve Bank",
        mask="••8402"
    ),
    Account(
        id="acc_hysa_01",
        name="High-Yield Vault Reserve",
        type="high_yield_savings",
        balance=38450.00,
        institution="Marcus by Goldman Sachs",
        mask="••2190",
        apr=4.85
    ),
    Account(
        id="acc_inv_01",
        name="Index Core & Tech Equities",
        type="investment",
        balance=86240.00,
        institution="Interactive Brokers",
        mask="••9384",
        apr=8.2
    ),
    Account(
        id="acc_crd_01",
        name="Reserve Black Card",
        type="credit",
        balance=-2180.40,
        institution="Chase Sapphire Reserve",
        mask="••4811",
        apr=21.99
    ),
]

SEED_GOALS: List[Goal] = [
    Goal(
        id="goal_01",
        title="6-Month Emergency Runway",
        category="emergency",
        target_amount=40000.00,
        current_amount=38450.00,
        target_date="2026-12-31",
        monthly_contribution=800.00,
        priority="high",
        status="active"
    ),
    Goal(
        id="goal_02",
        title="Primary Residence Equity Fund",
        category="property",
        target_amount=120000.00,
        current_amount=54000.00,
        target_date="2028-06-30",
        monthly_contribution=1600.00,
        priority="high",
        status="active"
    ),
    Goal(
        id="goal_03",
        title="Long-Term Index Compounder",
        category="investment",
        target_amount=250000.00,
        current_amount=86240.00,
        target_date="2030-01-01",
        monthly_contribution=1200.00,
        priority="medium",
        status="active"
    ),
    Goal(
        id="goal_04",
        title="Tokyo & Kyoto Autumn Residency",
        category="lifestyle",
        target_amount=9500.00,
        current_amount=7800.00,
        target_date="2026-10-15",
        monthly_contribution=450.00,
        priority="medium",
        status="active"
    ),
]

SEED_SUBSCRIPTIONS: List[Subscription] = [
    Subscription(
        id="sub_01",
        name="Claude & AI Workspace Pro",
        category="Software",
        amount=40.00,
        billing_cycle="monthly",
        next_billing_date="2026-12-01",
        status="active",
        annual_cost=480.00,
        detected_usage="frequent"
    ),
    Subscription(
        id="sub_02",
        name="AWS Cloud Infrastructure",
        category="Cloud & Dev",
        amount=148.50,
        billing_cycle="monthly",
        next_billing_date="2026-12-03",
        status="active",
        annual_cost=1782.00,
        detected_usage="frequent"
    ),
    Subscription(
        id="sub_03",
        name="Equinox Fitness & Recovery",
        category="Health & Wellness",
        amount=310.00,
        billing_cycle="monthly",
        next_billing_date="2026-12-05",
        status="active",
        annual_cost=3720.00,
        detected_usage="frequent"
    ),
    Subscription(
        id="sub_04",
        name="Bloomberg Financial Terminal Digital",
        category="Market Data",
        amount=79.99,
        billing_cycle="monthly",
        next_billing_date="2026-12-12",
        status="flagged_unused",
        annual_cost=959.88,
        detected_usage="idle"
    ),
    Subscription(
        id="sub_05",
        name="Figma Organization Seat",
        category="Software",
        amount=45.00,
        billing_cycle="monthly",
        next_billing_date="2026-12-15",
        status="active",
        annual_cost=540.00,
        detected_usage="frequent"
    ),
    Subscription(
        id="sub_06",
        name="The Information Executive Access",
        category="Publications",
        amount=39.00,
        billing_cycle="monthly",
        next_billing_date="2026-12-20",
        status="flagged_unused",
        annual_cost=468.00,
        detected_usage="low"
    ),
]

SEED_TRANSACTIONS: List[Transaction] = [
    Transaction(
        id="tx_01",
        date="2026-11-21",
        amount=6500.00,
        description="Bi-Weekly Engineering Lead Retainer",
        category="Income",
        merchant="Stripe Direct Payout",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["income", "salary", "direct-deposit"]
    ),
    Transaction(
        id="tx_02",
        date="2026-11-20",
        amount=-148.50,
        description="Cloud Compute & Database Cluster",
        category="Software & Cloud",
        merchant="Amazon Web Services",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["infra", "dev", "recurring"]
    ),
    Transaction(
        id="tx_03",
        date="2026-11-19",
        amount=-84.20,
        description="Omakase Tasting & Team Dinner",
        category="Dining",
        merchant="Morimoto Omakase",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        tags=["dining", "client-entertaining"]
    ),
    Transaction(
        id="tx_04",
        date="2026-11-18",
        amount=-310.00,
        description="Tier-X Monthly Athletic Membership",
        category="Wellness",
        merchant="Equinox Hudson Yards",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        is_recurring=True,
        tags=["fitness", "recurring"]
    ),
    Transaction(
        id="tx_05",
        date="2026-11-17",
        amount=-1200.00,
        description="Auto DCA Monthly Vanguard VOO",
        category="Investments",
        merchant="Interactive Brokers",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["investment", "dca", "wealth-building"]
    ),
    Transaction(
        id="tx_06",
        date="2026-11-16",
        amount=-2450.00,
        description="High-Rise Loft Monthly Lease",
        category="Housing",
        merchant="Equity Residential",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["fixed-rent", "essential"]
    ),
    Transaction(
        id="tx_07",
        date="2026-11-15",
        amount=1850.00,
        description="Strategic Advisory - Fintech Architecture",
        category="Income",
        merchant="Fintech Ventures LLC",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        tags=["advisory", "consulting"]
    ),
    Transaction(
        id="tx_08",
        date="2026-11-14",
        amount=-42.80,
        description="Single-Origin Pour Over & Beans",
        category="Dining",
        merchant="Sey Coffee Brooklyn",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        tags=["coffee", "lifestyle"]
    ),
    Transaction(
        id="tx_09",
        date="2026-11-12",
        amount=-79.99,
        description="Market Intel Digital Subscription",
        category="Software & Cloud",
        merchant="Bloomberg Digital",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        is_recurring=True,
        tags=["subscriptions", "flagged-low-usage"]
    ),
    Transaction(
        id="tx_10",
        date="2026-11-10",
        amount=-380.00,
        description="Ergonomic Monitor Arm & Keycaps",
        category="Equipment",
        merchant="Studio Hardware Co.",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        tags=["setup", "hardware"]
    ),
    Transaction(
        id="tx_11",
        date="2026-11-08",
        amount=142.10,
        description="High-Yield Vault Monthly Accrued Interest",
        category="Income",
        merchant="Marcus Goldman Sachs",
        account_id="acc_hysa_01",
        account_name="High-Yield Vault Reserve",
        is_recurring=True,
        tags=["interest", "passive-income"]
    ),
    Transaction(
        id="tx_12",
        date="2026-11-05",
        amount=-620.00,
        description="JFK to HND Autumn Flight Deposit",
        category="Travel",
        merchant="All Nippon Airways",
        account_id="acc_crd_01",
        account_name="Reserve Black Card",
        tags=["travel", "vacation", "goal-tokyo"]
    ),
    Transaction(
        id="tx_13",
        date="2026-11-03",
        amount=-95.00,
        description="Organic Farmers Market & Pantry Restock",
        category="Groceries",
        merchant="Union Square Greenmarket",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        tags=["groceries", "essential"]
    ),
    Transaction(
        id="tx_14",
        date="2026-11-01",
        amount=6500.00,
        description="Bi-Weekly Engineering Lead Retainer",
        category="Income",
        merchant="Stripe Direct Payout",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["income", "salary"]
    ),
    Transaction(
        id="tx_15",
        date="2026-10-28",
        amount=-118.00,
        description="High-Speed Fiber Gigabit Connection",
        category="Housing",
        merchant="Verizon Fios",
        account_id="acc_chk_01",
        account_name="Operating Treasury",
        is_recurring=True,
        tags=["utilities", "fixed"]
    ),
]

SEED_CATEGORIES: List[CategorySpend] = [
    CategorySpend(category="Housing", amount=2568.00, percentage=41.2, previous_period_amount=2568.00, change_pct=0.0, budget=2600.00),
    CategorySpend(category="Investments", amount=1200.00, percentage=19.2, previous_period_amount=1000.00, change_pct=20.0, budget=1200.00),
    CategorySpend(category="Travel", amount=620.00, percentage=9.9, previous_period_amount=250.00, change_pct=148.0, budget=800.00),
    CategorySpend(category="Wellness", amount=310.00, percentage=5.0, previous_period_amount=310.00, change_pct=0.0, budget=350.00),
    CategorySpend(category="Equipment", amount=380.00, percentage=6.1, previous_period_amount=95.00, change_pct=300.0, budget=400.00),
    CategorySpend(category="Software & Cloud", amount=268.49, percentage=4.3, previous_period_amount=285.00, change_pct=-5.8, budget=300.00),
    CategorySpend(category="Dining", amount=540.20, percentage=8.7, previous_period_amount=620.00, change_pct=-12.9, budget=650.00),
    CategorySpend(category="Groceries", amount=345.50, percentage=5.5, previous_period_amount=360.00, change_pct=-4.0, budget=400.00),
]
