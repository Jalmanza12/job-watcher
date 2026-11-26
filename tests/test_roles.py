"""The title rule (src/roles.py). Titles are real ones seen on 2026-11-26."""
import pytest

from src.roles import in_role

IN = [
    "Data Analyst",
    "Senior Financial Analyst, FP&A",
    "Senior Financial Analyst, Corporate Finance & Strategy",
    "Strategic Finance Manager, Credit Card",
    "Credit Analyst",
    "Quantitative Analyst, Private Credit",
    "Fund Reporting Analyst",
    "Senior Analyst, Pricing & Monetization",
    "Manager, Marketing Analytics",
    "Accounting Analyst",
    "Senior Tax Analyst",
    "AMER Data Analyst - Sales Strategy and Operations",   # strong phrase beats "sales"
    "Quantitative Analyst / Software Developer",           # strong phrase beats "developer"
    "Investment Analyst MBA Intern, Robinhood Ventures (Summer 2027)",
    "Enterprise Risk Management Analyst",
    "AR Analyst",
    "business intelligence analyst",                       # case-insensitive
]

OUT = [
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
