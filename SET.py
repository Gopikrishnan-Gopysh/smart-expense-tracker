
import json
import sqlite3
from datetime import datetime
import re
import os

class Expense:
    """Represents a single expense"""
    def __init__(self, amount=0.0, description="", category="uncategorized", 
                 date="", merchant="", source="manual"):
        self.amount = amount
        self.description = description
        self.category = category
        self.date = date if date else datetime.now().strftime("%Y-%m-%d")
        self.merchant = merchant
        self.source = source

class ExpenseDatabase:
    """Database manager - like the ant colony's central nest"""
    
    def __init__(self, db_path="expenses.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                description TEXT,
                category TEXT,
                date TEXT,
                merchant TEXT,
                source TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                keywords TEXT,
                budget_limit REAL DEFAULT 0
            )
        """)
        
        # Insert default categories
        default_categories = [
            ("Food & Dining", "restaurant,food,dining,lunch,dinner,coffee,grocery", 500),
            ("Transportation", "uber,taxi,gas,parking,metro,bus,flight", 300),
            ("Shopping", "amazon,store,retail,clothing,electronics", 400),
            ("Utilities", "electric,water,internet,phone,cable", 200),
            ("Entertainment", "movie,theater,streaming,game,concert", 150),
            ("Healthcare", "doctor,pharmacy,medical,hospital,insurance", 200),
            ("Business", "office,supplies,software,subscription,saas", 300)
        ]
        
        for category, keywords, budget in default_categories:
            cursor.execute("""
                INSERT OR IGNORE INTO categories (name, keywords, budget_limit) 
                VALUES (?, ?, ?)
            """, (category, keywords, budget))
        
        conn.commit()
        conn.close()
        print("Database initialized successfully")
    
    def add_expense(self, expense):
        """Add an expense to the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO expenses (amount, description, category, date, merchant, source)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            expense.amount, expense.description, expense.category, 
            expense.date, expense.merchant, expense.source
        ))
        
        expense_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        print(f"💰 Added expense: ${expense.amount} - {expense.description}")
        return expense_id
    
    def get_expenses(self, start_date=None, end_date=None):
        """Retrieve expenses within date range"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if start_date and end_date:
            cursor.execute("SELECT * FROM expenses WHERE date BETWEEN ? AND ?", 
                         (start_date, end_date))
        else:
            cursor.execute("SELECT * FROM expenses")
        
        rows = cursor.fetchall()
        conn.close()
        
        expenses = []
        for row in rows:
            expense = Expense(
                amount=row[1], description=row[2], category=row[3], 
                date=row[4], merchant=row[5], source=row[6]
            )
            expenses.append(expense)
        
        return expenses

class ExpenseAnalyzer:
    """AI-powered expense categorization"""
    
    def __init__(self, db):
        self.db = db
        self.category_keywords = self._load_category_keywords()
    
    def _load_category_keywords(self):
        """Load category keywords from database"""
        conn = sqlite3.connect(self.db.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name, keywords FROM categories")
        rows = cursor.fetchall()
        conn.close()
        
        return {name: keywords.split(',') for name, keywords in rows}
    
    def categorize_expense(self, description, merchant=""):
        """Categorize expense based on description and merchant"""
        text = f"{description} {merchant}".lower()
        
        best_category = "uncategorized"
        best_score = 0.0
        
        for category, keywords in self.category_keywords.items():
            score = 0
            matches = 0
            
            for keyword in keywords:
                if keyword.strip().lower() in text:
                    matches += 1
                    score += 1
            
            if matches > 0:
                confidence = matches / len(keywords)
                if confidence > best_score:
                    best_score = confidence
                    best_category = category
        
        return best_category, best_score

class ReceiptScanner:
    """Email and receipt scanner"""
    
    def __init__(self, analyzer):
        self.analyzer = analyzer
    
    def scan_email_receipts(self, email_content):
        """Scan email content for receipts and extract expenses"""
        expenses = []
        
        # Find dollar amounts
        amounts = re.findall(r'\$(\d+\.?\d*)', email_content)
        amounts = [float(amt) for amt in amounts if float(amt) > 0]
        
        # Find dates
        dates = re.findall(r'(\d{4}-\d{2}-\d{2})', email_content)
        
        if amounts:
            amount = max(amounts)  # Usually the total is the largest
            date = dates[0] if dates else datetime.now().strftime("%Y-%m-%d")
            
            # Try to find merchant name
            merchant_match = re.search(r'at ([A-Z][A-Za-z\s&]+)', email_content)
            merchant = merchant_match.group(1) if merchant_match else "Unknown Merchant"
            
            # Categorize
            category, confidence = self.analyzer.categorize_expense(email_content, merchant)
            
            expense = Expense(
                amount=amount,
                description=f"Email receipt - {merchant}",
                category=category,
                date=date,
                merchant=merchant,
                source="email"
            )
            
            expenses.append(expense)
        
        return expenses

class BudgetManager:
    """Budget tracking and optimization"""
    
    def __init__(self, db):
        self.db = db
    
    def check_budget_status(self, month_year=None):
        """Check current budget status for all categories"""
        if not month_year:
            month_year = datetime.now().strftime("%Y-%m")
        
        conn = sqlite3.connect(self.db.db_path)
        cursor = conn.cursor()
        
        # Get category budgets
        cursor.execute("SELECT name, budget_limit FROM categories WHERE budget_limit > 0")
        budgets = dict(cursor.fetchall())
        
        # Get current spending
        start_date = f"{month_year}-01"
        end_date = f"{month_year}-31"
        
        cursor.execute("""
            SELECT category, SUM(amount) 
            FROM expenses 
            WHERE date BETWEEN ? AND ? 
            GROUP BY category
        """, (start_date, end_date))
        
        spending = dict(cursor.fetchall())
        conn.close()
        
        budget_status = {}
        for category, limit in budgets.items():
            spent = spending.get(category, 0)
            remaining = limit - spent
            percentage = (spent / limit * 100) if limit > 0 else 0
            
            status = "good"
            if percentage >= 90:
                status = "critical"
            elif percentage >= 75:
                status = "warning"
            
            budget_status[category] = {
                "limit": limit,
                "spent": spent,
                "remaining": remaining,
                "percentage": percentage,
                "status": status
            }
        
        return budget_status
    
    def get_budget_alerts(self):
        """Get budget alerts for overspending categories"""
        budget_status = self.check_budget_status()
        alerts = []
        
        for category, status in budget_status.items():
            if status["status"] in ["warning", "critical"]:
                alerts.append({
                    "category": category,
                    "message": f"{category}: ${status['spent']:.2f} of ${status['limit']:.2f} ({status['percentage']:.1f}%)",
                    "severity": status["status"],
                    "remaining": status["remaining"]
                })
        
        return alerts

class ReportGenerator:
    """Generate insights and reports"""
    
    def __init__(self, db, budget_manager):
        self.db = db
        self.budget_manager = budget_manager
    
    def generate_monthly_report(self, month_year=None):
        """Generate comprehensive monthly expense report"""
        if not month_year:
            month_year = datetime.now().strftime("%Y-%m")
        
        start_date = f"{month_year}-01"
        end_date = f"{month_year}-31"
        
        expenses = self.db.get_expenses(start_date, end_date)
        
        # Calculate totals by category
        category_totals = {}
        total_spent = 0
        
        for expense in expenses:
            category_totals[expense.category] = category_totals.get(expense.category, 0) + expense.amount
            total_spent += expense.amount
        
        # Get budget status
        budget_status = self.budget_manager.check_budget_status(month_year)
        
        # Calculate insights
        top_categories = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)[:5]
        avg_transaction = total_spent / len(expenses) if expenses else 0
        
        report = {
            "month": month_year,
            "total_spent": total_spent,
            "total_transactions": len(expenses),
            "average_transaction": avg_transaction,
            "category_breakdown": category_totals,
            "top_categories": top_categories,
            "budget_status": budget_status,
            "alerts": self.budget_manager.get_budget_alerts(),
            "generated_at": datetime.now().isoformat()
        }
        
        return report
    
    def export_report_json(self, report, filename=None):
        """Export report as JSON file"""
        if not filename:
            filename = f"expense_report_{report['month']}.json"
        
        with open(filename, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"Report exported to {filename}")

class SmartExpenseTracker:
    """Main application class - the ant colony coordinator"""
    
    def __init__(self):
        # Initialize components
        self.db = ExpenseDatabase()
        self.analyzer = ExpenseAnalyzer(self.db)
        self.scanner = ReceiptScanner(self.analyzer)
        self.budget_manager = BudgetManager(self.db)
        self.report_generator = ReportGenerator(self.db, self.budget_manager)
        
        print("🐜 Smart Expense Tracker initialized")
    
    def add_manual_expense(self, amount, description, category=None):
        """Manually add an expense"""
        if not category:
            category, confidence = self.analyzer.categorize_expense(description)
        
        expense = Expense(
            amount=amount,
            description=description,
            category=category or "uncategorized",
            source="manual"
        )
        
        return self.db.add_expense(expense)
    
    def process_email_receipts(self, email_content):
        """Process email receipts and add expenses"""
        expenses = self.scanner.scan_email_receipts(email_content)
        expense_ids = []
        
        for expense in expenses:
            expense_id = self.db.add_expense(expense)
            expense_ids.append(expense_id)
        
        return expense_ids
    
    def generate_monthly_report(self, month_year=None):
        """Generate and export monthly report"""
        report = self.report_generator.generate_monthly_report(month_year)
        self.report_generator.export_report_json(report)
        return report

def demo():
    """Demonstrate the Smart Expense Tracker capabilities"""
    print("Smart Expense Tracker - Ant Colony Automation Demo")
    print("=" * 60)
    
    # Initialize tracker
    tracker = SmartExpenseTracker()
    
    # Add some demo expenses
    sample_expenses = [
        (45.67, "Starbucks Coffee Downtown"),
        (12.50, "Uber ride to airport"),
        (89.99, "Amazon Prime subscription"),
        (156.78, "Grocery shopping at Whole Foods"),
        (25.00, "Netflix monthly subscription")
    ]
    
    print("\nAdding sample expenses...")
    for amount, description in sample_expenses:
        expense_id = tracker.add_manual_expense(amount, description)
    
    # Demo email receipt processing
    email_receipt = """
    Thank you for your purchase at CAFE MOCHA on 2024-12-15
    
    Order Summary:
    - Latte Grande: $4.75
    - Blueberry Muffin: $3.25
    Total: $8.00
    
    Transaction ID: 12345
    """
    
    print("\nProcessing email receipt...")
    tracker.process_email_receipts(email_receipt)
    
    # Generate monthly report
    print("\nGenerating monthly report...")
    report = tracker.generate_monthly_report()
    
    print(f"\nSUMMARY:")
    print(f"   Total spent this month: ${report['total_spent']:.2f}")
    print(f"   Total transactions: {report['total_transactions']}")
    print(f"   Average per transaction: ${report['average_transaction']:.2f}")
    
    print("\nTop spending categories:")
    for category, amount in report['top_categories']:
        print(f"   - {category}: ${amount:.2f}")
    
    # Check for budget alerts
    print("\nBudget alerts:")
    alerts = tracker.budget_manager.get_budget_alerts()
    if alerts:
        for alert in alerts:
            print(f"   - {alert['message']} ({alert['severity']})")
    else:
        print("   No budget alerts - you're doing great! 🎉")
    
    print("\nDemo completed! Check expenses.db for stored data.")
    print("\nKey Features Demonstrated:")
    print("   Automated expense categorization")
    print("   Email receipt scanning")
    print("   Budget tracking and alerts")
    print("   Monthly reporting")
    print("   Database storage")
    print("  JSON export functionality")

if __name__ == "__main__":
    demo()