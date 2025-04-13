"""
Example test script for the EveryDollar API with note support
"""
from everydollar_api import EveryDollarAPI
from datetime import datetime

# Replace with your actual credentials or import from a secure location
USERNAME = "your_email@example.com"
PASSWORD = "your_password"

# Initialize API in headless mode
api = EveryDollarAPI(headless=True)

try:
    # Login to EveryDollar
    print("Logging in to EveryDollar...")
    api.login(USERNAME, PASSWORD)
    
    # Example 1: Add a basic expense transaction
    api.add_transaction(
        date=datetime.now(),
        merchant='Grocery Store',
        amount=45.67,
        type='expense'
    )
    
    # Example 2: Add an expense transaction with a note
    api.add_transaction(
        date=datetime.now(),
        merchant='Amazon',
        amount=28.74,
        type='expense',
        note='Monthly subscription'
    )
    
    # Example 3: Add an income transaction with a note
    api.add_transaction(
        date=datetime.now(),
        merchant='Employer',
        amount=1000.00,
        type='income',
        note='Paycheck for April 2025'
    )
    
    print("Transactions added successfully!")
    
finally:
    # Always close the browser
    api.close()
    print("Test completed.")
