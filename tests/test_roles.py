"""The title rule (src/roles.py). Titles are real ones seen on 2026-11-26."""
import pytest

from src.roles import in_role

IN = [
    "Data Analyst",
    "Senior Financial Analyst, FP&A",
    "Senior Financial Analyst, Corporate Finance & Strategy",
    "Credit Analyst",
    "Quantitative Analyst, Private Credit",
    "Fund Reporting Analyst",
    "Senior Analyst, Pricing & Monetization",
    "Marketing Analytics Intern",
    "Senior Associate, Strategic Finance",            # mid level stays in
    "Operations Insights, Business Partner Analyst",
    "Internal Audit Analytics Intern",
    "Accounting Analyst",
    "Senior Tax Analyst",
    "AMER Data Analyst - Sales Strategy and Operations",   # strong phrase beats "sales"
    "Quantitative Analyst / Software Developer",           # strong phrase beats "developer"
    "Investment Analyst MBA Intern, Robinhood Ventures (Summer 2027)",
    "Enterprise Risk Management Analyst",
    "AR Analyst",
    "business intelligence analyst",                       # case-insensitive
    "Senior Analyst - Walmart CPFR",
    "Senior Analyst, Category Advisory",
    "Sr. Analyst - Supply Chain",
    "Senior Sales Analyst – Walmart Poultry",
    "Sr. Analyst, Ecommerce Sales and Customer Marketing",
    "Senior Analyst, Procurement",
    # full-time summer internships in my fields
    "Finance Internship, Summer 2027",
    "Supply Chain & Logistics Intern",
    "Operations Intern Summer 2027",
    "Intern - Commercial Banking, Springfield (Summer 2027)",
    "Demand Planning Intern",
    "Spring/Summer 2027 Finance Intern",                   # says summer
]

OUT = [
    # internships that are not full-time summer ones, or not my field
    "Operations Internship, Fall 2026",
    "Operations Internship January 2027",
    "Finance Winter Internship Summit",
    "Sales Intern (6 Months)",
    "IT Commercial Analytics Intern (Semester 2027) - P&G Management Internship Program",
    "Research and Development Intern",
    "Backend Engineer Intern",
    "Intern - Human Resources (Summer 2027)",
    "International Benefits Analyst",                      # "international" is not "intern"
    "Senior Software Engineer, Frontend (Consumer Engineering)",
    "Account Executive, Small Business",
    "Security Analyst",
    "Compliance Analyst",
    "Network Analyst",
    "Sr. Systems Analyst, Finance, Enterprise Apps",
    "Analytics Engineer",
    "Staff Data Scientist, Marketing Analytics",
    "Talent Acquisition Analyst",
    "Senior Analyst",                 # analyst with no finance/data word
    "Workplace Operations Analyst",
    "Fraud Intelligence Analyst",
    # manager and above are out, even with strong finance words
    "Strategic Finance Manager, Credit Card",
    "Manager, Marketing Analytics",
    "Senior Manager, Strategic Finance, Sales",
    "Director, Global People Analytics",
    "Analytics Lead, Full Stack",
    "Lead Analyst, Financial Crimes",
    "Senior Enterprise Product Manager, FP&A",
    "Head of Data Analytics",
    "VP, Financial Planning & Analysis",
    "Staff Data Analyst",
    "Senior Manager, Advanced Analytics",                  # manager-level retail analytics
    "Systems Analyst - Commerce Trust",                    # IT systems analyst
    "Talent Acquisition Analyst, External Workforce",
    "Database Administrator",         # 'data' must match a whole word only
    "",
]


@pytest.mark.parametrize("title", IN)
def test_in_role(title):
    assert in_role(title) is True


@pytest.mark.parametrize("title", OUT)
def test_not_in_role(title):
    assert in_role(title) is False


def test_none_title():
    assert in_role(None) is False
