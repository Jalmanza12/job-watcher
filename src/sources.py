"""The watch list: every employer the pipeline collects.

Focus: employers in Northwest Arkansas, Dallas / Texas and Kansas / Kansas City,
across retail & consumer goods, logistics & food, banking & finance, and
consulting -- the market for a Walton College (University of Arkansas)
business analytics graduate.

Most target employers use Workday; a second group uses Greenhouse, Lever or
Ashby. Each was checked on 2026-11-30 with unauthenticated requests that
returned JSON. Workday rate-limits GitHub Actions (HTTP 429), so on a given
day some Workday sources fail; that is recorded and causes no removals. The
non-Workday sources have worked from GitHub Actions on every run.

  name    short id used in file names (data/raw/<date>/<name>.json.gz)
  host    Workday host of the public job board
  tenant  Workday tenant id
  site    Workday career-site id
  search  search term sent with every request. Every board is requested with
          "analyst":
          - Walmart and T-Mobile are far larger than Workday will page through
            (Workday reports at most 2,000 results; their boards exceed 5,000),
            so a search term is the only way to get a complete list, as the
            assignment requires for boards over 5,000 postings;
          - Workday rate-limits GitHub Actions heavily (2026-11-30: 8 of 22 full
            boards failed with HTTP 429). Searching "analyst" cuts the requests
            about 85% and still returns every posting that could be in my role.
"""
SEARCH = "analyst"


def wd(name, employer, host, site, search=SEARCH, tenant=None):
    return {"name": name, "employer": employer, "ats": "workday", "host": host,
            "tenant": tenant or host.split(".")[0], "site": site, "search": search}


SOURCES = [
    # ---- Northwest Arkansas ----
    wd("walmart",      "Walmart",        "walmart.wd504.myworkdayjobs.com",   "WalmartExternal"),
    wd("tyson",        "Tyson Foods",    "tysonfoods.wd5.myworkdayjobs.com",  "TSN"),
    # J.B. Hunt's search does not work ("analyst" returns 0, "analytics" a tax VP),
    # so its whole board is read (about 400 postings, below the 2,000 cap).
    wd("jbhunt",       "J.B. Hunt",      "jbhunt.wd501.myworkdayjobs.com",    "Careers", search=""),
    wd("simmons",      "Simmons Bank",   "simmonsbank.wd5.myworkdayjobs.com", "SimmonsCareers"),
    wd("pg",           "P&G",            "pg.wd5.myworkdayjobs.com",          "1000"),
    wd("kraftheinz",   "Kraft Heinz",    "heinz.wd1.myworkdayjobs.com",       "KraftHeinz_Careers"),
    wd("mars",         "Mars",           "mars.wd3.myworkdayjobs.com",        "External"),
    wd("smucker",      "J.M. Smucker",   "smucker.wd5.myworkdayjobs.com",     "US_External_Careers"),
    # ---- Dallas / Texas ----
    wd("att",          "AT&T",           "att.wd1.myworkdayjobs.com",         "ATTGeneral"),
    wd("toyota",       "Toyota North America", "toyota.wd503.myworkdayjobs.com", "TMNA"),
    wd("mckesson",     "McKesson",       "mckesson.wd3.myworkdayjobs.com",    "External_Careers"),
    wd("kimberlyclark", "Kimberly-Clark", "kimberlyclark.wd1.myworkdayjobs.com", "GLOBAL"),
    wd("capitalone",   "Capital One",    "capitalone.wd12.myworkdayjobs.com", "Capital_One"),
    wd("fidelity",     "Fidelity",       "fmr.wd1.myworkdayjobs.com",         "FidelityCareers"),
    # ---- Kansas / Kansas City ----
    wd("tmobile",      "T-Mobile",       "tmobile.wd1.myworkdayjobs.com",     "External"),
    wd("commercebank", "Commerce Bank",  "commercebank.wd1.myworkdayjobs.com", "CommerceJobs"),
    wd("netsmart",     "Netsmart",       "ntst.wd1.myworkdayjobs.com",        "Careers"),
    # ---- Consulting & accounting ----
    wd("pwc",          "PwC",            "pwc.wd3.myworkdayjobs.com",         "US_Experienced_Careers"),
    wd("bakertilly",   "Baker Tilly",    "bakertilly.wd5.myworkdayjobs.com",  "BTCareers"),
    wd("rsm",          "RSM",            "rsm.wd1.myworkdayjobs.com",         "RSMCareers"),
    wd("protiviti",    "Protiviti",      "roberthalf.wd1.myworkdayjobs.com",  "ProtivitiNA"),
    wd("crowe",        "Crowe",          "crowe.wd12.myworkdayjobs.com",      "External_Careers"),
    # ---- Regional employers on Greenhouse / Lever / Ashby (whole boards) ----
    {"name": "pariveda",   "employer": "Pariveda",    "ats": "ashby",      "token": "pariveda"},    # Dallas consulting
    {"name": "matchgroup", "employer": "Match Group", "ats": "lever",      "token": "matchgroup"},  # Dallas HQ
    {"name": "tecovas",    "employer": "Tecovas",     "ats": "greenhouse", "token": "tecovas"},     # Austin, TX
    {"name": "highradius", "employer": "HighRadius",  "ats": "greenhouse", "token": "highradius"},  # Houston, TX
    {"name": "payit",      "employer": "PayIt",       "ats": "greenhouse", "token": "payit"},       # Kansas City
    {"name": "crisp",      "employer": "Crisp",       "ats": "ashby",      "token": "crisp"},       # retail / CPG data
    {"name": "spins",      "employer": "SPINS",       "ats": "greenhouse", "token": "spins"},       # retail / CPG data
    {"name": "pattern",    "employer": "Pattern",     "ats": "lever",      "token": "pattern"},     # e-commerce for brands
]

# Verified backups (2026-11-30), in the order we would swap them in.
BACKUP_SOURCES = [
    wd("target", "Target", "target.wd5.myworkdayjobs.com", "targetcareers"),
    wd("cboe",   "Cboe",   "cboe.wd1.myworkdayjobs.com",   "External_Career_CBOE"),
]

# Watched from 2026-11-26 to 2026-11-29, then dropped to focus on the regional
# list above. Their raw files stay in data/raw/ (they record that the pipeline
# ran on those dates), but the history builder only uses raw files of the
# CURRENT watch list, so their postings are not frozen as "open" forever.
RETIRED_SOURCES = [
    {"name": n, "employer": e, "ats": a, "token": n} for n, e, a in [
        ("robinhood", "Robinhood", "greenhouse"), ("stripe", "Stripe", "greenhouse"),
        ("affirm", "Affirm", "greenhouse"), ("sofi", "SoFi", "greenhouse"),
        ("chime", "Chime", "greenhouse"), ("brex", "Brex", "greenhouse"),
        ("coinbase", "Coinbase", "greenhouse"), ("toast", "Toast", "greenhouse"),
        ("carta", "Carta", "greenhouse"), ("block", "Block", "greenhouse"),
        ("janestreet", "Jane Street", "greenhouse"), ("point72", "Point72", "greenhouse"),
        ("ramp", "Ramp", "ashby"), ("plaid", "Plaid", "ashby"),
        ("wealthsimple", "Wealthsimple", "ashby"), ("palantir", "Palantir", "lever"),
    ]
]
ACTIVE_NAMES = {s["name"] for s in SOURCES}


def source_by_name(name: str) -> dict:
    """Look up any source (active, backup or retired) by its short name."""
    for s in SOURCES + BACKUP_SOURCES + RETIRED_SOURCES:
        if s["name"] == name:
            return s
    raise KeyError(f"raw file for unknown source '{name}' -- add it to src/sources.py")
