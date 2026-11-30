"""The title rule: is a posting "in my role"?

My role: financial and data ANALYST work at internship, entry and mid level --
corporate finance / FP&A, data / BI analytics, investing / markets, accounting /
tax / risk, and the retail & supply-chain analytics jobs at the heart of the
Northwest Arkansas market (category, CPFR, supply chain, sales, merchandising).
Engineers, scientists, IT systems analysts and managers are out.

The rule reads only the job title (lower-cased, whole words), in this order:

  1. SENIOR-LEVEL word present (e.g. "manager", "director")  -> OUT
  2. STRONG phrase present (e.g. "fp&a", "data analyst")     -> IN
  3. EXCLUDE word present (e.g. "engineer", "security")       -> OUT
  4. "analytics" present (e.g. "Marketing Analytics Intern")  -> IN
  5. "analyst" AND a DOMAIN word (e.g. "Risk Analyst")         -> IN
  6. anything else                                             -> OUT

It is deterministic: the same title always gives the same answer, and a change
here applies to every day of history the next time the history is rebuilt.
"""
import re

# 1. Manager-and-above titles are out, whatever else the title says.
#    ("Senior Analyst" and "Senior Associate" stay in: that is mid level.)
SENIOR_WORDS = [
    "manager", "mgr", "lead", "director", "head", "vp", "vice president",
    "president", "chief", "principal", "staff", "executive director",
]

# 2. Always in my role, even if an exclude word also appears
#    ("AMER Data Analyst - Sales Strategy" is still a data analyst).
STRONG_PHRASES = [
    "fp&a", "fp & a", "financial planning",
    "financial analyst", "finance analyst", "financial data analyst",
    "data analyst", "business intelligence",
    "strategic finance",
    "quantitative analyst", "quant analyst",
    "investment analyst", "credit analyst",
    "supply chain analyst", "category analyst", "pricing analyst",
]

# 3. Jobs that are not analyst work, or are analyst work outside finance/data.
EXCLUDE_WORDS = [
    "engineer", "engineering", "developer", "scientist",          # build/model roles
    "security", "cyber", "threat",                                  # security analysts
    "systems analyst", "it", "network", "site reliability",         # IT analysts
    "compliance", "kyc", "kyb", "aml", "edd", "financial crimes",   # compliance ops
    "fraud", "scam", "complaints", "privacy",
    "account executive", "sales development", "recruiter", "talent",
    "compensation", "hris",
    "product manager",
]

# 5. Words that make an "analyst" title finance- or data-flavoured.
DOMAIN_WORDS = [
    "finance", "financial", "financing", "data", "business", "investment",
    "credit", "risk", "quantitative", "quant", "treasury", "pricing",
    "revenue", "monetization", "accounting", "valuation", "tax", "cost",
    "accounts payable", "accounts receivable", "ar", "reporting", "insights",
    "portfolio", "fund", "equity", "capital", "macro", "sector",
    "research", "fundamental", "trading", "banking", "deal", "economic",
    "strategy", "forecasting", "budget", "payments", "audit",
    # retail & supply-chain analytics (Walmart / supplier / logistics jobs)
    "supply chain", "category", "cpfr", "sales", "merchandising", "ecommerce",
    "e-commerce", "procurement", "sourcing", "inventory", "demand", "planning",
    "replenishment", "marketing", "logistics", "transportation", "retail", "customer",
]


def _has(title: str, phrase: str) -> bool:
    """Whole-word match: 'data' matches 'Data Analyst' but not 'database'."""
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", title) is not None


def in_role(title: str) -> bool:
    t = " ".join((title or "").lower().split())
    if not t:
        return False
    if any(_has(t, w) for w in SENIOR_WORDS):
        return False
    if any(_has(t, p) for p in STRONG_PHRASES):
        return True
    if any(_has(t, w) for w in EXCLUDE_WORDS):
        return False
    if _has(t, "analytics"):
        return True
    return _has(t, "analyst") and any(_has(t, w) for w in DOMAIN_WORDS)
